from datetime import date, timedelta
from typing import Any, cast

import pytest

from apps.core.exceptions import ObjectNotFoundError
from apps.scheduler.models import Task
from apps.scheduler.tests.factories import TaskFactory as _TaskFactory
from apps.tenants.context import tenant_context
from apps.tenants.models import Company
from apps.tenants.tests.factories import CompanyFactory as _CompanyFactory
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def CompanyFactory(*args: Any, **kwargs: Any) -> Company:
    return cast(Company, _CompanyFactory(*args, **kwargs))


def TaskFactory(*args: Any, **kwargs: Any) -> Task:
    return cast(Task, _TaskFactory(*args, **kwargs))


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


@pytest.mark.django_db
class TestTaskModelMetadata:
    """Testes de representação e metadados do modelo Task."""

    def test_task_str_shows_checkbox_and_title(self, user: Any) -> None:
        """__str__ deve conter [ ] ou [x] e o título."""
        wedding = WeddingFactory(user_context=user)
        task_pending = Task(
            company=user.company,
            wedding=wedding,
            title="Contratar Buffet",
            is_completed=False,
        )
        assert str(task_pending) == "[ ] Contratar Buffet"

        task_done = Task(
            company=user.company,
            wedding=wedding,
            title="Enviar Convites",
            is_completed=True,
        )
        assert str(task_done) == "[x] Enviar Convites"

    def test_task_ordering_pending_first(self, user: Any) -> None:
        """Ordenação: is_completed (False primeiro), due_date, created_at."""
        wedding = WeddingFactory(user_context=user)
        today = date.today()

        t_completed = TaskFactory(wedding=wedding, is_completed=True, title="Feito")
        t_pending_late = TaskFactory(
            wedding=wedding,
            is_completed=False,
            title="Pendente Tarde",
            due_date=today + timedelta(days=30),
        )
        t_pending_soon = TaskFactory(
            wedding=wedding,
            is_completed=False,
            title="Pendente Urgente",
            due_date=today + timedelta(days=5),
        )

        with tenant_context(user.company):
            tasks = list(Task.objects.all())
        # Pendentes primeiro, ordenados por due_date
        assert tasks[0] == t_pending_soon
        assert tasks[1] == t_pending_late
        assert tasks[2] == t_completed

    def test_task_is_completed_default_false(self, user: Any) -> None:
        """is_completed padrão deve ser False."""
        wedding = WeddingFactory(user_context=user)
        task = Task(company=user.company, wedding=wedding, title="Teste")
        assert task.is_completed is False

    def test_task_due_date_nullable(self, user: Any) -> None:
        """due_date pode ser nulo (tarefa sem prazo)."""
        wedding = WeddingFactory(user_context=user)
        task = TaskFactory(wedding=wedding, due_date=None)
        task.full_clean()


@pytest.mark.django_db
class TestTaskRichDomainModel:
    """Testes dos métodos de ciclo de vida e propriedades de domínio de Task."""

    def test_complete_and_reopen(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        task = TaskFactory(wedding=wedding, is_completed=False)
        assert task.is_completed is False

        task.complete()
        assert task.is_completed is True

        task.reopen()
        assert task.is_completed is False

    def test_is_overdue_and_days_overdue(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        today = date.today()

        # Tarefa atrasada não concluída
        task_overdue = TaskFactory(
            wedding=wedding,
            is_completed=False,
            due_date=today - timedelta(days=4),
        )
        assert task_overdue.is_overdue is True
        assert task_overdue.days_overdue == 4

        # Tarefa com prazo futuro
        task_future = TaskFactory(
            wedding=wedding,
            is_completed=False,
            due_date=today + timedelta(days=3),
        )
        assert task_future.is_overdue is False
        assert task_future.days_overdue == 0

        # Tarefa hoje
        task_today = TaskFactory(
            wedding=wedding,
            is_completed=False,
            due_date=today,
        )
        assert task_today.is_overdue is False
        assert task_today.days_overdue == 0

        # Tarefa vencida mas já concluída
        task_done_past = TaskFactory(
            wedding=wedding,
            is_completed=True,
            due_date=today - timedelta(days=5),
        )
        assert task_done_past.is_overdue is False
        assert task_done_past.days_overdue == 0

        # Tarefa sem prazo
        task_no_date = TaskFactory(
            wedding=wedding,
            is_completed=False,
            due_date=None,
        )
        assert task_no_date.is_overdue is False
        assert task_no_date.days_overdue == 0

    def test_update_details(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        task = TaskFactory(wedding=wedding, title="Antigo", description="Desc Antiga")
        new_due = date.today() + timedelta(days=10)

        task.update_details(
            title="Novo", description="Nova Desc", due_date=new_due, priority="URGENT"
        )
        assert task.title == "Novo"
        assert task.description == "Nova Desc"
        assert task.due_date == new_due
        assert task.priority == "URGENT"

    def test_completed_at_timestamp(self, user: Any) -> None:
        """complete() deve registrar completed_at e reopen() deve limpar."""
        wedding = WeddingFactory(user_context=user)
        task = TaskFactory(wedding=wedding, is_completed=False)
        assert task.completed_at is None

        task.complete()
        assert task.is_completed is True
        assert task.completed_at is not None

        task.reopen()
        assert task.is_completed is False
        assert task.completed_at is None

    def test_default_priority(self, user: Any) -> None:
        """Prioridade padrão deve ser MEDIUM."""
        wedding = WeddingFactory(user_context=user)
        task = TaskFactory(wedding=wedding)
        assert task.priority == "MEDIUM"


@pytest.mark.django_db
class TestTimelineCompressionSelector:
    """Testes do selector get_wedding_timeline_compression_selector."""

    def test_compressed_timeline_under_90_days(self, user: Any) -> None:
        from apps.scheduler.selectors import get_wedding_timeline_compression_selector

        today = date.today()
        wedding = WeddingFactory(user_context=user, date=today + timedelta(days=45))

        with tenant_context(user.company):
            diag = get_wedding_timeline_compression_selector(
                wedding_uuid=wedding.uuid,
            )
        assert diag["is_timeline_compressed"] is True
        assert diag["days_until_wedding"] == 45
        assert "Atenção: Cronograma comprimido" in diag["compressed_timeline_message"]

    def test_not_compressed_timeline_over_90_days(self, user: Any) -> None:
        from apps.scheduler.selectors import get_wedding_timeline_compression_selector

        today = date.today()
        wedding = WeddingFactory(user_context=user, date=today + timedelta(days=180))

        with tenant_context(user.company):
            diag = get_wedding_timeline_compression_selector(
                wedding_uuid=wedding.uuid,
            )
        assert diag["is_timeline_compressed"] is False
        assert diag["days_until_wedding"] == 180
        assert diag["compressed_timeline_message"] is None

    def test_timeline_compression_isolation_and_fail_closed(self, user: Any) -> None:
        from apps.scheduler.selectors import get_wedding_timeline_compression_selector

        wedding = WeddingFactory(
            user_context=user, date=date.today() + timedelta(days=45)
        )
        other_company = CompanyFactory()

        with pytest.raises(ObjectNotFoundError):
            get_wedding_timeline_compression_selector(wedding_uuid=wedding.uuid)

        with tenant_context(other_company):
            with pytest.raises(ObjectNotFoundError):
                get_wedding_timeline_compression_selector(wedding_uuid=wedding.uuid)
