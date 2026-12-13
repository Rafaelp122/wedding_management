"""Testes para os comandos de seed (seed_db e seed_e2e).

Verifica se os comandos populam o banco corretamente e de forma
idempotente com dados de desenvolvimento e suíte E2E.
"""

from datetime import date, timedelta

import pytest
from django.core.management import call_command
from django.test import override_settings

from apps.contracts.models import Contract
from apps.finances.models import Budget, BudgetCategory, Expense, Installment
from apps.logistics.models import Item
from apps.notifications.models import Notification
from apps.scheduler.models import Event, Task
from apps.suppliers.models import Supplier
from apps.tenants.context import (
    get_current_tenant_id,
    is_tenant_bypass_active,
    tenant_bypass,
    tenant_context,
)
from apps.users.models import User
from apps.weddings.models import Wedding


@pytest.mark.django_db
class TestSeedDbCommand:
    def test_seed_db_creates_superuser(self) -> None:
        call_command("seed_db", planners=0, weddings=0)

        assert User.objects.filter(is_superuser=True).exists()

    def test_seed_db_creates_planners(self) -> None:
        call_command("seed_db", planners=3, weddings=0)

        planners = User.objects.filter(is_superuser=False, is_staff=False)
        assert planners.count() == 4  # 3 batch + 1 E2E

    def test_seed_db_creates_weddings_with_mixed_statuses(self) -> None:
        call_command("seed_db", planners=1, weddings=3)

        with tenant_bypass():
            weddings = Wedding.objects.order_by("-created_at")[:3]
            assert weddings.count() == 3

            statuses = {w.status for w in weddings}
        assert Wedding.StatusChoices.COMPLETED in statuses
        assert Wedding.StatusChoices.IN_PROGRESS in statuses

    @pytest.mark.parametrize("num_weddings", [1, 3])
    def test_seed_db_creates_critical_wedding_for_each_planner(
        self, num_weddings: int
    ) -> None:
        call_command("seed_db", planners=1, weddings=num_weddings)

        planners = User.objects.filter(is_superuser=False, is_staff=False)
        for planner in planners:
            with tenant_context(planner.company):
                wedding = (
                    Wedding.objects.filter(
                        company=planner.company,
                        status=Wedding.StatusChoices.IN_PROGRESS,
                    )
                    .order_by("created_at")
                    .first()
                )
            assert wedding is not None
            assert date.today() <= wedding.date <= date.today() + timedelta(days=90)

    def test_seed_db_creates_suppliers_with_tenant_context(self) -> None:
        call_command("seed_db", planners=1, weddings=1)

        with tenant_bypass():
            wedding = Wedding.objects.order_by("-created_at").first()
        assert wedding is not None

        with tenant_context(wedding.company):
            suppliers = Supplier.objects.filter(company=wedding.company)
            assert suppliers.count() == 5

    def test_seed_db_creates_contracts_with_mixed_statuses(self) -> None:
        call_command("seed_db", planners=1, weddings=1)

        with tenant_bypass():
            wedding = Wedding.objects.order_by("-created_at").first()
        assert wedding is not None

        with tenant_context(wedding.company):
            contracts = Contract.objects.filter(wedding=wedding)
            assert contracts.count() == 3
            statuses = {c.status for c in contracts}
        assert Contract.StatusChoices.SIGNED in statuses
        assert Contract.StatusChoices.DRAFT in statuses

    def test_seed_db_creates_items_for_contracts(self) -> None:
        call_command("seed_db", planners=1, weddings=1)

        with tenant_bypass():
            wedding = Wedding.objects.order_by("-created_at").first()
        assert wedding is not None

        with tenant_context(wedding.company):
            items = Item.objects.filter(wedding=wedding)
            assert items.count() == 6

    def test_seed_db_creates_expenses_linked_to_contracts(self) -> None:
        call_command("seed_db", planners=1, weddings=1)

        with tenant_bypass():
            wedding = Wedding.objects.order_by("-created_at").first()
        assert wedding is not None

        with tenant_context(wedding.company):
            expenses = list(Expense.objects.filter(wedding=wedding))
        assert len(expenses) == 3
        for expense in expenses:
            assert expense.contract is not None

    def test_seed_db_creates_installments_with_mixed_statuses(self) -> None:
        call_command("seed_db", planners=1, weddings=1)

        with tenant_bypass():
            wedding = Wedding.objects.order_by("-created_at").first()
        assert wedding is not None

        with tenant_context(wedding.company):
            installments = Installment.objects.filter(wedding=wedding)
            assert installments.count() == 9
            statuses = set(installments.values_list("status", flat=True))
        assert Installment.StatusChoices.PAID in statuses
        assert Installment.StatusChoices.PENDING in statuses
        assert Installment.StatusChoices.OVERDUE in statuses

    def test_seed_db_creates_budget_and_categories(self) -> None:
        call_command("seed_db", planners=1, weddings=1)

        with tenant_bypass():
            wedding = Wedding.objects.order_by("-created_at").first()
        assert wedding is not None

        with tenant_context(wedding.company):
            budgets = Budget.objects.filter(wedding=wedding)
            categories = BudgetCategory.objects.filter(wedding=wedding)
            assert budgets.count() == 1
            assert categories.count() == 3

    def test_seed_db_creates_tasks_with_mixed_completion(self) -> None:
        call_command("seed_db", planners=1, weddings=1)

        with tenant_bypass():
            wedding = Wedding.objects.order_by("-created_at").first()
        assert wedding is not None

        with tenant_context(wedding.company):
            tasks = Task.objects.filter(wedding=wedding)
            assert tasks.count() == 5
            assert tasks.filter(is_completed=True).count() == 3
            assert tasks.filter(is_completed=False).count() == 2

    def test_seed_db_creates_calendar_events(self) -> None:
        call_command("seed_db", planners=1, weddings=1)

        with tenant_bypass():
            wedding = Wedding.objects.order_by("-created_at").first()
        assert wedding is not None

        with tenant_context(wedding.company):
            events = Event.objects.filter(wedding=wedding)
            assert events.count() == 4

    def test_seed_db_generates_no_errors_on_default_run(self) -> None:
        call_command("seed_db")

        with tenant_bypass():
            assert Wedding.objects.count() > 0
        assert User.objects.filter(is_superuser=True).exists()

    def test_seed_db_creates_e2e_planner(self) -> None:
        call_command("seed_db", planners=0, weddings=0)

        e2e = User.objects.filter(email="planner@example.com").first()
        assert e2e is not None
        assert e2e.is_active is True
        assert e2e.is_staff is False
        assert e2e.is_superuser is False

    def test_seed_db_is_idempotent(self) -> None:
        call_command("seed_db", planners=1, weddings=1)
        call_command("seed_db", planners=1, weddings=1)

        e2e_planners = User.objects.filter(email="planner@example.com")
        assert e2e_planners.count() == 1

        superusers = User.objects.filter(is_superuser=True)
        assert superusers.count() == 1

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_seed_db_works_under_fail_closed(self) -> None:
        """Execução do seed_db propaga tenant_context por planner sob fail-closed."""
        call_command("seed_db", planners=1, weddings=2)

        assert User.objects.filter(is_superuser=True).exists()
        planner = User.objects.get(email="planner@example.com")
        company = planner.company

        with tenant_context(company):
            assert Wedding.objects.filter(company=company).count() == 2
            assert Supplier.objects.filter(company=company).count() == 5
            assert Contract.objects.filter(company=company).count() == 6
            assert Item.objects.filter(company=company).count() == 12
            assert Expense.objects.filter(company=company).count() == 6
            assert Installment.objects.filter(company=company).count() == 18
            assert Budget.objects.filter(company=company).count() == 2
            assert BudgetCategory.objects.filter(company=company).count() == 6
            assert Task.objects.filter(company=company).count() == 10
            assert Event.objects.filter(company=company).count() == 8
            assert Notification.objects.filter(company=company).count() == 8

        assert get_current_tenant_id() is None
        assert is_tenant_bypass_active() is False


@pytest.mark.django_db
class TestSeedE2ECommand:
    def test_seed_e2e_creates_expected_entities(self) -> None:
        call_command("seed_e2e")

        assert User.objects.filter(email="admin@admin.com", is_superuser=True).exists()
        planner = User.objects.filter(email="planner@example.com").first()
        assert planner is not None
        assert User.objects.filter(email="staff@example.com", is_staff=True).exists()

        with tenant_context(planner.company):
            weddings = Wedding.objects.filter(company=planner.company)
            assert weddings.count() == 2

            active_wedding = weddings.get(status=Wedding.StatusChoices.IN_PROGRESS)
            assert active_wedding.groom_name == "João"
            assert active_wedding.bride_name == "Maria"

            completed_wedding = weddings.get(status=Wedding.StatusChoices.COMPLETED)
            assert completed_wedding.groom_name == "Carlos"

            budget = Budget.objects.get(wedding=active_wedding)
            assert budget.categories.count() == 3

            contract = Contract.objects.get(wedding=active_wedding)
            assert contract.status == Contract.StatusChoices.SIGNED

            installments = Installment.objects.filter(wedding=active_wedding)
            assert (
                installments.filter(status=Installment.StatusChoices.PAID).count() == 1
            )
            assert (
                installments.filter(status=Installment.StatusChoices.OVERDUE).count()
                == 1
            )
            assert (
                installments.filter(status=Installment.StatusChoices.PENDING).count()
                == 1
            )

            tasks = Task.objects.filter(wedding=active_wedding)
            assert tasks.filter(is_completed=False).count() == 2

    def test_seed_e2e_is_idempotent(self) -> None:
        call_command("seed_e2e")
        call_command("seed_e2e")

        assert User.objects.filter(email="planner@example.com").count() == 1
        planner = User.objects.get(email="planner@example.com")
        company = planner.company

        with tenant_context(company):
            assert Wedding.objects.filter(company=company).count() == 2
            assert Budget.objects.filter(company=company).count() == 1
            assert Contract.objects.filter(company=company).count() == 1
            assert Expense.objects.filter(company=company).count() == 1
            assert Installment.objects.filter(company=company).count() == 3
            assert Task.objects.filter(wedding__company=company).count() == 5
            assert Event.objects.filter(wedding__company=company).count() == 4

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_seed_e2e_is_idempotent_under_fail_closed(self) -> None:
        """Execuções consecutivas de seed_e2e são idempotentes sob fail-closed."""
        call_command("seed_e2e")
        call_command("seed_e2e")

        assert User.objects.filter(email="planner@example.com").count() == 1
        planner = User.objects.get(email="planner@example.com")
        company = planner.company

        with tenant_context(company):
            assert Wedding.objects.filter(company=company).count() == 2
            assert Supplier.objects.filter(company=company).count() == 1
            assert Budget.objects.filter(company=company).count() == 1
            assert Contract.objects.filter(company=company).count() == 1
            assert Expense.objects.filter(company=company).count() == 1
            assert Installment.objects.filter(company=company).count() == 3
            assert Task.objects.filter(wedding__company=company).count() == 5
            assert Event.objects.filter(wedding__company=company).count() == 4

        assert get_current_tenant_id() is None
        assert is_tenant_bypass_active() is False
