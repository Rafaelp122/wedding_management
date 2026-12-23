"""
Testes unitários e de integração para Selectors e QuerySets do Scheduler.
"""

from datetime import date, timedelta
from typing import Any, cast
from uuid import uuid4

import pytest
from django.test import override_settings
from django.utils import timezone

from apps.core.exceptions import ObjectNotFoundError
from apps.scheduler.managers import TaskQuerySet
from apps.scheduler.models import Event, Task
from apps.scheduler.selectors import (
    event_get_selector,
    event_list_selector,
    get_wedding_timeline_compression_selector,
    planning_summary_selector,
    scheduler_summary_selector,
    task_get_selector,
    task_list_selector,
    task_urgent_list_selector,
)
from apps.scheduler.tests.factories import EventFactory as _EventFactory
from apps.scheduler.tests.factories import TaskFactory as _TaskFactory
from apps.tenants.context import tenant_context
from apps.users.models import User
from apps.users.tests.factories import UserFactory as _UserFactory
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def EventFactory(*args: Any, **kwargs: Any) -> Event:
    return cast(Event, _EventFactory(*args, **kwargs))


def TaskFactory(*args: Any, **kwargs: Any) -> Task:
    return cast(Task, _TaskFactory(*args, **kwargs))


def UserFactory(*args: Any, **kwargs: Any) -> User:
    return cast(User, _UserFactory(*args, **kwargs))


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


@pytest.mark.django_db
class TestTaskQuerySet:
    """Testes dos métodos encadeáveis do TaskQuerySet."""

    def test_for_wedding_with_instance(self, user: Any) -> None:
        wedding1 = WeddingFactory(user_context=user)
        wedding2 = WeddingFactory(user_context=user)
        t1 = TaskFactory(wedding=wedding1, title="Tarefa W1")
        TaskFactory(wedding=wedding2, title="Tarefa W2")

        with tenant_context(user.company):
            qs = Task.objects.for_wedding(wedding1)
            assert isinstance(qs, TaskQuerySet)
            assert list(qs) == [t1]

    def test_for_wedding_with_uuid_and_str_and_int(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        t = TaskFactory(wedding=wedding)

        with tenant_context(user.company):
            qs_uuid = Task.objects.for_wedding(wedding.uuid)
            assert list(qs_uuid) == [t]

            qs_str = Task.objects.for_wedding(str(wedding.uuid))
            assert list(qs_str) == [t]

            qs_int = Task.objects.for_wedding(wedding.id)
            assert list(qs_int) == [t]

    def test_completed_and_pending(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        t_done = TaskFactory(wedding=wedding, is_completed=True, title="Feita")
        t_pending = TaskFactory(wedding=wedding, is_completed=False, title="Pendente")

        with tenant_context(user.company):
            completed_qs = Task.objects.completed()
            pending_qs = Task.objects.pending()

            assert list(completed_qs) == [t_done]
            assert list(pending_qs) == [t_pending]

    def test_urgent(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        today = date(2026, 8, 16)

        t_overdue = TaskFactory(
            wedding=wedding,
            due_date=today - timedelta(days=2),
            is_completed=False,
            title="Atrasada",
        )
        t_today = TaskFactory(
            wedding=wedding,
            due_date=today,
            is_completed=False,
            title="Hoje",
        )
        # Concluída não deve entrar
        TaskFactory(
            wedding=wedding,
            due_date=today - timedelta(days=1),
            is_completed=True,
            title="Atrasada Concluída",
        )
        # Futura não deve entrar
        TaskFactory(
            wedding=wedding,
            due_date=today + timedelta(days=1),
            is_completed=False,
            title="Futura",
        )

        with tenant_context(user.company):
            urgent_qs = Task.objects.urgent(today)
            assert set(urgent_qs) == {t_overdue, t_today}

    def test_due_in_range(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        d1 = date(2026, 8, 10)
        d2 = date(2026, 8, 20)

        TaskFactory(wedding=wedding, due_date=date(2026, 8, 5))
        t_mid = TaskFactory(wedding=wedding, due_date=date(2026, 8, 15))
        TaskFactory(wedding=wedding, due_date=date(2026, 8, 25))

        with tenant_context(user.company):
            qs = Task.objects.due_in_range(d1, d2)
            assert list(qs) == [t_mid]


@pytest.mark.django_db
class TestEventQuerySet:
    """Testes dos métodos encadeáveis do EventQuerySet."""

    def test_for_wedding_with_various_types(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        e = EventFactory(wedding=wedding)

        with tenant_context(user.company):
            qs = Event.objects.all()
            assert list(qs.for_wedding(wedding)) == [e]
            assert list(qs.for_wedding(wedding.uuid)) == [e]
            assert list(qs.for_wedding(str(wedding.uuid))) == [e]
            assert list(qs.for_wedding(wedding.id)) == [e]

    def test_chronological(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        now = timezone.now()
        e3 = EventFactory(wedding=wedding, start_time=now + timedelta(days=3))
        e1 = EventFactory(wedding=wedding, start_time=now + timedelta(days=1))
        e2 = EventFactory(wedding=wedding, start_time=now + timedelta(days=2))

        with tenant_context(user.company):
            qs = Event.objects.chronological()
            assert list(qs) == [e1, e2, e3]

    def test_in_period(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        now = timezone.now()

        EventFactory(wedding=wedding, start_time=now - timedelta(days=5))
        e_in = EventFactory(wedding=wedding, start_time=now + timedelta(days=2))
        EventFactory(wedding=wedding, start_time=now + timedelta(days=10))

        start_dt = now
        end_dt = now + timedelta(days=5)

        with tenant_context(user.company):
            qs = Event.objects.in_period(start_dt, end_dt)
            assert list(qs) == [e_in]

    def test_by_type(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        e_meeting = EventFactory(wedding=wedding, event_type=Event.TypeChoices.MEETING)
        EventFactory(wedding=wedding, event_type=Event.TypeChoices.TASTING)

        with tenant_context(user.company):
            qs = Event.objects.by_type(Event.TypeChoices.MEETING)
            assert list(qs) == [e_meeting]


@pytest.mark.django_db
class TestTaskSelectors:
    """Testes para task selectors."""

    def test_task_list_selector_multitenancy(self) -> None:
        user_a = UserFactory()
        user_b = UserFactory()
        wedding_a = WeddingFactory(user_context=user_a)
        wedding_b = WeddingFactory(user_context=user_b)

        TaskFactory(wedding=wedding_a, title="Tarefa A")
        TaskFactory(wedding=wedding_b, title="Tarefa B")

        with tenant_context(user_a.company):
            qs_a = task_list_selector()
            assert qs_a.count() == 1
            t_a = qs_a.first()
            assert t_a is not None and t_a.title == "Tarefa A"

        with tenant_context(user_b.company):
            qs_b = task_list_selector()
            assert qs_b.count() == 1
            t_b = qs_b.first()
            assert t_b is not None and t_b.title == "Tarefa B"

    def test_task_list_selector_filters(self, user: Any) -> None:
        wedding1 = WeddingFactory(user_context=user)
        wedding2 = WeddingFactory(user_context=user)

        t1 = TaskFactory(wedding=wedding1, is_completed=True, title="T1")
        TaskFactory(wedding=wedding1, is_completed=False, title="T2")
        TaskFactory(wedding=wedding2, is_completed=True, title="T3")

        with tenant_context(user.company):
            qs = task_list_selector(wedding_id=wedding1.uuid, is_completed=True)
            assert list(qs) == [t1]

    def test_task_get_selector_success(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        task = TaskFactory(wedding=wedding, title="Revisar Contratos")

        with tenant_context(user.company):
            result = task_get_selector(uuid=task.uuid)
        assert result.uuid == task.uuid
        assert result.title == "Revisar Contratos"

    def test_task_get_selector_not_found(self, user: Any) -> None:
        with tenant_context(user.company):
            with pytest.raises(ObjectNotFoundError):
                task_get_selector(uuid=uuid4())

    def test_task_get_selector_multitenancy_isolation(self) -> None:
        user_a = UserFactory()
        user_b = UserFactory()
        wedding_b = WeddingFactory(user_context=user_b)
        task_b = TaskFactory(wedding=wedding_b)

        with tenant_context(user_a.company):
            with pytest.raises(ObjectNotFoundError):
                task_get_selector(uuid=task_b.uuid)

    def test_task_urgent_list_selector(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        today = date(2026, 8, 16)

        t_urgent = TaskFactory(
            wedding=wedding,
            due_date=today - timedelta(days=1),
            is_completed=False,
        )
        TaskFactory(
            wedding=wedding,
            due_date=today + timedelta(days=5),
            is_completed=False,
        )
        TaskFactory(
            wedding=wedding,
            due_date=today - timedelta(days=1),
            is_completed=True,
        )

        with tenant_context(user.company):
            qs = task_urgent_list_selector(today=today)
            assert list(qs) == [t_urgent]

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_task_selectors_fail_closed_without_context(self, user: Any) -> None:
        """Fora de tenant_context, task selectors falham fechados."""
        wedding = WeddingFactory(user_context=user)
        task = TaskFactory(
            wedding=wedding,
            due_date=date(2026, 8, 15),
            is_completed=False,
        )

        assert task_list_selector().count() == 0
        assert task_urgent_list_selector(today=date(2026, 8, 16)).count() == 0
        with pytest.raises(ObjectNotFoundError):
            task_get_selector(uuid=task.uuid)
        with pytest.raises(ObjectNotFoundError):
            get_wedding_timeline_compression_selector(wedding_uuid=wedding.uuid)


@pytest.mark.django_db
class TestEventSelectors:
    """Testes para event selectors."""

    def test_event_list_selector_multitenancy(self) -> None:
        user_a = UserFactory()
        user_b = UserFactory()
        wedding_a = WeddingFactory(user_context=user_a)
        wedding_b = WeddingFactory(user_context=user_b)

        EventFactory(wedding=wedding_a, title="Evento A")
        EventFactory(wedding=wedding_b, title="Evento B")

        with tenant_context(user_a.company):
            qs_a = event_list_selector()
            assert qs_a.count() == 1
            ev_a = qs_a.first()
            assert ev_a is not None and ev_a.title == "Evento A"

        with tenant_context(user_b.company):
            qs_b = event_list_selector()
            assert qs_b.count() == 1
            ev_b = qs_b.first()
            assert ev_b is not None and ev_b.title == "Evento B"

    def test_event_list_selector_filter_by_wedding_and_dates(self, user: Any) -> None:
        wedding1 = WeddingFactory(user_context=user)
        wedding2 = WeddingFactory(user_context=user)
        now = timezone.now()

        e1 = EventFactory(
            wedding=wedding1,
            start_time=now + timedelta(days=2),
            title="Evento no Período",
        )
        EventFactory(
            wedding=wedding1,
            start_time=now + timedelta(days=20),
            title="Evento Fora",
        )
        EventFactory(
            wedding=wedding2,
            start_time=now + timedelta(days=2),
            title="Outro Casamento",
        )

        start_d = (now + timedelta(days=1)).date()
        end_d = (now + timedelta(days=5)).date()

        with tenant_context(user.company):
            qs = event_list_selector(
                wedding_id=wedding1.uuid,
                start_date=start_d,
                end_date=end_d,
            )
            assert list(qs) == [e1]

    def test_event_get_selector_success(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        event = EventFactory(wedding=wedding, title="Degustação")

        with tenant_context(user.company):
            result = event_get_selector(uuid=event.uuid)
        assert result.uuid == event.uuid
        assert result.title == "Degustação"

    def test_event_get_selector_not_found(self, user: Any) -> None:
        with tenant_context(user.company):
            with pytest.raises(ObjectNotFoundError):
                event_get_selector(uuid=uuid4())

    def test_event_get_selector_multitenancy_isolation(self) -> None:
        user_a = UserFactory()
        user_b = UserFactory()
        wedding_b = WeddingFactory(user_context=user_b)
        event_b = EventFactory(wedding=wedding_b)

        with tenant_context(user_a.company):
            with pytest.raises(ObjectNotFoundError):
                event_get_selector(uuid=event_b.uuid)

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_event_selectors_fail_closed_without_context(self, user: Any) -> None:
        """Fora de tenant_context, event selectors falham fechados."""
        wedding = WeddingFactory(user_context=user)
        event = EventFactory(wedding=wedding)

        assert event_list_selector().count() == 0
        with pytest.raises(ObjectNotFoundError):
            event_get_selector(uuid=event.uuid)


@pytest.mark.django_db
class TestSchedulerSummarySelector:
    """Testes para o seletor scheduler_summary_selector."""

    def test_scheduler_summary_selector_counts(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        now = timezone.now()

        # 1. Evento hoje com lembrete (entra em total, upcoming_7_days, with_reminder)
        EventFactory(
            wedding=wedding,
            start_time=now + timedelta(hours=2),
            reminder_enabled=True,
        )
        # 2. Evento em 3 dias sem lembrete (entra em total, upcoming_7_days)
        EventFactory(
            wedding=wedding,
            start_time=now + timedelta(days=3),
            reminder_enabled=False,
        )
        # 3. Evento em 6 dias com lembrete (total, upcoming_7_days, with_reminder)
        EventFactory(
            wedding=wedding,
            start_time=now + timedelta(days=6),
            reminder_enabled=True,
        )
        # 4. Evento em 15 dias com lembrete (total, with_reminder - fora dos 7 dias)
        EventFactory(
            wedding=wedding,
            start_time=now + timedelta(days=15),
            reminder_enabled=True,
        )

        # Evento de outro tenant (não deve afetar)
        other_user = UserFactory()
        other_wedding = WeddingFactory(user_context=other_user)
        EventFactory(
            wedding=other_wedding,
            start_time=now + timedelta(days=1),
            reminder_enabled=True,
        )

        with tenant_context(user.company):
            summary = scheduler_summary_selector()
        assert summary["total"] == 4
        assert summary["upcoming_7_days"] == 3
        assert summary["with_reminder"] == 3

    def test_scheduler_summary_selector_empty(self, user: Any) -> None:
        with tenant_context(user.company):
            summary = scheduler_summary_selector()
        assert summary == {
            "total": 0,
            "upcoming_7_days": 0,
            "with_reminder": 0,
        }

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_scheduler_summary_selector_fail_closed_without_context(
        self, user: Any
    ) -> None:
        """Fora de tenant_context, resumo retorna contagens zeradas (fail-closed)."""
        wedding = WeddingFactory(user_context=user)
        EventFactory(wedding=wedding, reminder_enabled=True)

        assert scheduler_summary_selector() == {
            "total": 0,
            "upcoming_7_days": 0,
            "with_reminder": 0,
        }


@pytest.mark.django_db
class TestPlanningPaginationSelectors:
    """Testes dos filtros de paginação e resumo consolidado da aba Planejamento."""

    def test_task_list_selector_status_filters(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        today = timezone.localdate()

        t_overdue = TaskFactory(
            wedding=wedding,
            is_completed=False,
            due_date=today - timedelta(days=2),
            title="Atrasada",
        )
        t_pending_future = TaskFactory(
            wedding=wedding,
            is_completed=False,
            due_date=today + timedelta(days=3),
            title="Pendente",
        )
        t_completed = TaskFactory(
            wedding=wedding,
            is_completed=True,
            due_date=today - timedelta(days=1),
            title="Concluída",
        )

        with tenant_context(user.company):
            assert list(
                task_list_selector(wedding_id=wedding.uuid, status="overdue")
            ) == [t_overdue]
            assert set(
                task_list_selector(wedding_id=wedding.uuid, status="pending")
            ) == {
                t_overdue,
                t_pending_future,
            }
            assert list(
                task_list_selector(wedding_id=wedding.uuid, status="completed")
            ) == [t_completed]

    def test_event_list_selector_event_type_filter(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        e_meeting = EventFactory(
            wedding=wedding, event_type=Event.TypeChoices.MEETING, title="Reunião"
        )
        EventFactory(
            wedding=wedding, event_type=Event.TypeChoices.PAYMENT, title="Pagamento"
        )

        with tenant_context(user.company):
            qs = event_list_selector(
                wedding_id=wedding.uuid,
                event_type=Event.TypeChoices.MEETING,
            )
            assert list(qs) == [e_meeting]

    def test_planning_summary_selector_counts_and_isolation(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        other_wedding = WeddingFactory(user_context=user)
        other_user = UserFactory()
        foreign_wedding = WeddingFactory(user_context=other_user)
        today = timezone.localdate()
        now = timezone.now()

        TaskFactory(
            wedding=wedding,
            is_completed=False,
            due_date=today - timedelta(days=3),
        )
        TaskFactory(
            wedding=wedding,
            is_completed=False,
            due_date=today + timedelta(days=5),
        )
        TaskFactory(wedding=wedding, is_completed=True)
        TaskFactory(wedding=other_wedding, is_completed=False)

        EventFactory(wedding=wedding, start_time=now + timedelta(days=2))
        EventFactory(wedding=wedding, start_time=now - timedelta(days=2))
        EventFactory(wedding=other_wedding, start_time=now + timedelta(days=2))

        with tenant_context(user.company):
            summary = planning_summary_selector(wedding_id=wedding.uuid)
        assert summary == {
            "tasks_total": 3,
            "tasks_pending": 2,
            "tasks_completed": 1,
            "tasks_overdue": 1,
            "events_total": 2,
            "events_upcoming": 1,
        }

        with tenant_context(user.company):
            with pytest.raises(ObjectNotFoundError):
                planning_summary_selector(wedding_id=foreign_wedding.uuid)
