from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.test import Client, override_settings

from apps.core.cron import cron_registry
from apps.finances.models import Installment
from apps.finances.tests.factories import (
    BudgetCategoryFactory,
    BudgetFactory,
    ExpenseFactory,
    InstallmentFactory,
)
from apps.notifications.models import Notification, NotificationType
from apps.scheduler.tests.factories import TaskFactory
from apps.tenants.context import (
    get_current_tenant_id,
    is_tenant_bypass_active,
    tenant_context,
)
from apps.users.tests.factories import UserFactory
from apps.weddings.tests.factories import WeddingFactory


@pytest.mark.django_db
class TestCronApi:
    """Testes para o router de Cron Diário em Lote (/internal/cron/)."""

    def test_daily_batch_cron_endpoint_success(self, client: Client) -> None:
        """Verifica se o endpoint de batch é executado com sucesso e retorna 200 OK."""
        response = client.post(
            "/api/v1/internal/cron/daily-batch/",
            HTTP_AUTHORIZATION="Bearer dev-cron-token",
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "completed"
        assert "timestamp" in data
        assert isinstance(data["tasks"], list)
        task_names = {t["task"] for t in data["tasks"]}
        assert {"mark_overdue_installments", "notify_due_tasks"} <= task_names

    def test_daily_batch_cron_missing_token_returns_401(self, client: Client) -> None:
        """Verifica se a ausência de token OIDC retorna HTTP 401."""
        response = client.post("/api/v1/internal/cron/daily-batch/")

        assert response.status_code == 401
        data = response.json()
        assert data["code"] == "missing_token"

    def test_daily_batch_cron_invalid_token_returns_403(self, client: Client) -> None:
        """Verifica se um token OIDC inválido retorna HTTP 403."""
        response = client.post(
            "/api/v1/internal/cron/daily-batch/",
            HTTP_AUTHORIZATION="Bearer token-invalido-errado",
        )

        assert response.status_code == 403
        data = response.json()
        assert data["code"] == "invalid_token"

    def test_cron_registry_dynamic_task_execution(self, client: Client) -> None:
        """Verifica execução dinâmica de tarefas registradas no CronRegistry."""
        executed = []

        @cron_registry.register("test_custom_task", description="Tarefa de teste")
        def custom_task() -> str:
            executed.append(True)
            return "Tarefa customizada rodou com sucesso."

        try:
            response = client.post(
                "/api/v1/internal/cron/daily-batch/",
                HTTP_AUTHORIZATION="Bearer dev-cron-token",
            )
        finally:
            cron_registry._registry.pop("test_custom_task", None)

        assert response.status_code == 200
        data = response.json()
        assert len(executed) == 1

        task_names = [t["task"] for t in data["tasks"]]
        assert "test_custom_task" in task_names

    def test_daily_batch_cron_task_failure_returns_207(self, client: Client) -> None:
        """Verifica se falha em uma tarefa do lote retorna HTTP 207 Multi-Status."""

        @cron_registry.register("failing_task", description="Tarefa que lança exceção")
        def failing_task() -> None:
            raise RuntimeError("Falha intencional de teste no lote")

        try:
            response = client.post(
                "/api/v1/internal/cron/daily-batch/",
                HTTP_AUTHORIZATION="Bearer dev-cron-token",
            )
        finally:
            cron_registry._registry.pop("failing_task", None)

        assert response.status_code == 207
        data = response.json()
        assert data["status"] == "completed_with_errors"

        failing_results = [t for t in data["tasks"] if t["task"] == "failing_task"]
        assert len(failing_results) == 1
        assert failing_results[0]["status"] == "error"
        assert failing_results[0]["message"] == "Erro interno ao executar a tarefa."


@pytest.mark.django_db(transaction=True)
class TestCronApiFailClosed:
    """Valida execução completa do batch de cron sob TENANCY_FAIL_CLOSED=True."""

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_daily_batch_runs_both_jobs_and_persists_notifications_under_fail_closed(
        self, client: Client
    ) -> None:
        """Daily batch executa parcelas vencidas e tarefas sob fail-closed sem vazar contexto."""
        user: Any = UserFactory(is_active=True)
        wedding: Any = WeddingFactory(company=user.company)
        budget: Any = BudgetFactory(wedding=wedding, company=user.company)
        category: Any = BudgetCategoryFactory(
            budget=budget, wedding=wedding, company=user.company
        )
        expense: Any = ExpenseFactory(
            wedding=wedding,
            company=user.company,
            category=category,
            contract=None,
            actual_amount=Decimal("300.00"),
        )
        installment: Any = InstallmentFactory(
            expense=expense,
            company=user.company,
            wedding=wedding,
            amount=Decimal("300.00"),
            due_date=date.today() - timedelta(days=2),
            status=Installment.StatusChoices.PENDING,
        )
        TaskFactory(
            wedding=wedding,
            company=user.company,
            is_completed=False,
            due_date=date.today() - timedelta(days=1),
            title="Confirmar Buffet Cron",
        )

        response = client.post(
            "/api/v1/internal/cron/daily-batch/",
            HTTP_AUTHORIZATION="Bearer dev-cron-token",
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "completed"
        tasks_by_name = {t["task"]: t for t in data["tasks"]}
        assert tasks_by_name["mark_overdue_installments"]["status"] == "success"
        assert tasks_by_name["notify_due_tasks"]["status"] == "success"

        installment.refresh_from_db()
        assert installment.status == Installment.StatusChoices.OVERDUE

        with tenant_context(user.company):
            notifications = Notification.objects.all()
            assert notifications.count() == 2
            types = set(notifications.values_list("type", flat=True))
        assert types == {
            NotificationType.OVERDUE_INSTALLMENT,
            NotificationType.CHECKLIST_ITEM_OVERDUE,
        }
        assert get_current_tenant_id() is None
        assert is_tenant_bypass_active() is False
