"""Testes para a task assíncrona de geração de checklist e comando de lembretes."""

import io
from datetime import timedelta
from typing import Any, cast
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.core.exceptions import BusinessRuleViolation
from apps.scheduler.models import ChecklistItem
from apps.scheduler.services.templates import (
    CHECKLIST_TEMPLATES,
    DEFAULT_CHECKLIST_TEMPLATES,
)
from apps.scheduler.tasks import generate_checklist_from_template_task
from apps.scheduler.tests.factories import EventFactory, TaskFactory
from apps.tenants.context import tenant_context
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


@pytest.mark.django_db
class TestGenerateChecklistFromTemplateTask:
    """Valida geração assíncrona de checklist respeitando template e idempotência."""

    @pytest.mark.parametrize(
        "template_name", ["religious_12m", "beach_6m", "civil_buffet_3m"]
    )
    def test_uses_selected_template_items(self, user: Any, template_name: str) -> None:
        """A task gera exatamente os itens do template informado."""
        wedding = WeddingFactory(
            user_context=user,
            date=timezone.localdate() + timedelta(days=400),
        )

        generate_checklist_from_template_task.call(
            user.company.id, str(wedding.uuid), template_name
        )

        expected = CHECKLIST_TEMPLATES[template_name]
        with tenant_context(user.company):
            items = list(ChecklistItem.objects.filter(wedding=wedding))
        assert len(items) == len(expected)
        assert {item.title for item in items} == {e["title"] for e in expected}

    def test_uses_default_checklist_when_template_is_none(self, user: Any) -> None:
        """Sem template, utiliza o conjunto padrão de 9 itens."""
        wedding = WeddingFactory(
            user_context=user,
            date=timezone.localdate() + timedelta(days=400),
        )

        generate_checklist_from_template_task.call(
            user.company.id, str(wedding.uuid), None
        )

        with tenant_context(user.company):
            assert ChecklistItem.objects.filter(wedding=wedding).count() == len(
                DEFAULT_CHECKLIST_TEMPLATES
            )

    def test_skips_when_checklist_already_exists(self, user: Any) -> None:
        """Não duplica itens quando o casamento já possui checklist."""
        wedding = WeddingFactory(user_context=user)
        TaskFactory(wedding=wedding, title="Item manual")

        generate_checklist_from_template_task.call(
            user.company.id, str(wedding.uuid), "beach_6m"
        )

        with tenant_context(user.company):
            assert ChecklistItem.objects.filter(wedding=wedding).count() == 1

    def test_compresses_past_due_dates_to_seven_days_from_today(
        self, user: Any
    ) -> None:
        """Offsets que resultam em datas passadas são ajustados para hoje + 7 dias."""
        today = timezone.localdate()
        wedding = WeddingFactory(
            user_context=user,
            date=today + timedelta(days=10),
        )

        generate_checklist_from_template_task.call(
            user.company.id, str(wedding.uuid), "civil_buffet_3m"
        )

        with tenant_context(user.company):
            due_dates = [
                item.due_date
                for item in ChecklistItem.objects.filter(wedding=wedding)
                if item.due_date is not None
            ]
            assert due_dates
            assert all(d >= today for d in due_dates)
            assert ChecklistItem.objects.filter(
                wedding=wedding,
                title=CHECKLIST_TEMPLATES["civil_buffet_3m"][0]["title"],
                due_date=today + timedelta(days=7),
            ).exists()

    def test_invalid_template_raises(self, user: Any) -> None:
        """Template inválido propaga BusinessRuleViolation('template_not_found')."""
        wedding = WeddingFactory(user_context=user)

        with pytest.raises(BusinessRuleViolation) as exc_info:
            generate_checklist_from_template_task.call(
                user.company.id, str(wedding.uuid), "template_desconhecido"
            )

        assert exc_info.value.code == "template_not_found"


@pytest.mark.django_db
class TestNotifyUpcomingEventsCommand:
    """Testes para o comando notify_upcoming_events e registro no cron."""

    @patch("apps.scheduler.services.events.send_notification_async")
    def test_command_notifies_upcoming_events(self, mock_send: Any, user: Any) -> None:
        """Executa o comando e confirma envio de lembrete para evento nas próximas 24h."""
        wedding = WeddingFactory(user_context=user)
        EventFactory(
            wedding=wedding,
            title="Visita Técnica",
            start_time=timezone.now() + timedelta(hours=6),
            reminder_enabled=True,
            reminder_sent_at=None,
        )

        out = io.StringIO()
        call_command(
            "notify_upcoming_events",
            f"--company-id={user.company.id}",
            stdout=out,
        )

        assert "1 evento(s) geraram lembretes" in out.getvalue()
        assert mock_send.call_count == 1

    def test_scheduler_cron_tasks_registered(self) -> None:
        """Confirma que notify_due_tasks e notify_upcoming_events estão no CronRegistry."""
        from apps.core.cron import cron_registry

        registered = set(cron_registry._registry.keys())
        assert "notify_due_tasks" in registered
        assert "notify_upcoming_events" in registered
