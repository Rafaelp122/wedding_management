from datetime import date, timedelta
from decimal import Decimal
from typing import Any, cast
from unittest.mock import MagicMock

import pytest

from apps.contracts.models import Contract, ContractAddendum
from apps.contracts.tests.factories import (
    ContractAddendumFactory as _ContractAddendumFactory,
)
from apps.contracts.tests.factories import SupplierFactory as _SupplierFactory
from apps.core.exceptions import ObjectNotFoundError
from apps.finances.interfaces import (
    add_expense_adjustment_from_addendum,
    create_expense_from_contract,
    create_expense_from_planner_contract,
    freeze_budget_baseline_for_wedding,
)
from apps.finances.models import Budget, BudgetCategory, Expense, Installment
from apps.finances.schemas import ExpenseIn
from apps.finances.tests.factories import (
    BudgetCategoryFactory as _BudgetCategoryFactory,
)
from apps.finances.tests.factories import (
    BudgetFactory as _BudgetFactory,
)
from apps.finances.tests.factories import (
    ExpenseFactory as _ExpenseFactory,
)
from apps.finances.tests.factories import (
    InstallmentFactory as _InstallmentFactory,
)
from apps.logistics.tests.factories import ContractFactory as _ContractFactory
from apps.scheduler.models import Event
from apps.suppliers.models import Supplier
from apps.tenants.context import get_current_tenant_id, tenant_context
from apps.tenants.exceptions import TenantContextMissingError
from apps.users.models import User
from apps.users.tests.factories import UserFactory as _UserFactory
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


def BudgetFactory(*args: Any, **kwargs: Any) -> Budget:
    return cast(Budget, _BudgetFactory(*args, **kwargs))


def BudgetCategoryFactory(*args: Any, **kwargs: Any) -> BudgetCategory:
    return cast(BudgetCategory, _BudgetCategoryFactory(*args, **kwargs))


def ExpenseFactory(*args: Any, **kwargs: Any) -> Expense:
    return cast(Expense, _ExpenseFactory(*args, **kwargs))


def InstallmentFactory(*args: Any, **kwargs: Any) -> Installment:
    return cast(Installment, _InstallmentFactory(*args, **kwargs))


def SupplierFactory(*args: Any, **kwargs: Any) -> Supplier:
    return cast(Supplier, _SupplierFactory(*args, **kwargs))


def ContractFactory(*args: Any, **kwargs: Any) -> Contract:
    return cast(Contract, _ContractFactory(*args, **kwargs))


def ContractAddendumFactory(*args: Any, **kwargs: Any) -> ContractAddendum:
    return cast(ContractAddendum, _ContractAddendumFactory(*args, **kwargs))


def UserFactory(*args: Any, **kwargs: Any) -> User:
    return cast(User, _UserFactory(*args, **kwargs))


@pytest.mark.django_db
class TestFinancesInterfaces:
    """Testes de integração das fachadas públicas (interfaces) de finanças."""

    def test_create_expense_from_planner_contract_freezes_baseline(
        self, user: Any
    ) -> None:
        """create_expense_from_planner_contract deve congelar o baseline_amount do orçamento."""
        wedding = WeddingFactory(user_context=user)
        contract = MagicMock()
        contract.total_amount = Decimal("8000.00")
        contract.service_tier = "COMPLETA"
        contract.installments_count = 2
        contract.signed_date = None
        contract.uuid = None
        contract.get_service_tier_display.return_value = "Assessoria Completa"

        with tenant_context(user.company):
            expense = create_expense_from_planner_contract(
                wedding=wedding,
                planner_contract=contract,
            )
            budget = Budget.objects.get(wedding=wedding)

        assert budget.baseline_amount == Decimal("8000.00")
        assert budget.total_estimated == Decimal("8000.00")
        assert expense.actual_amount == Decimal("8000.00")

    def test_create_expense_from_planner_contract_with_existing_category_freezes_baseline(
        self, user: Any
    ) -> None:
        """Quando category_id é fornecido, o orçamento vinculado à categoria também é congelado."""
        wedding = WeddingFactory(user_context=user)
        budget = BudgetFactory(
            wedding=wedding,
            total_estimated=Decimal("15000.00"),
            baseline_amount=None,
        )
        category = BudgetCategoryFactory(
            budget=budget,
            wedding=wedding,
            allocated_budget=Decimal("5000.00"),
        )

        contract = MagicMock()
        contract.total_amount = Decimal("5000.00")
        contract.service_tier = "PARCIAL"
        contract.installments_count = 1
        contract.signed_date = None
        contract.uuid = None
        contract.get_service_tier_display.return_value = "Assessoria Parcial"

        with tenant_context(user.company):
            create_expense_from_planner_contract(
                wedding=wedding,
                planner_contract=contract,
                category_id=category.uuid,
            )

        budget.refresh_from_db()
        assert budget.baseline_amount == Decimal("15000.00")

    def test_create_expense_from_contract_delegates_without_company(
        self, user: Any
    ) -> None:
        """create_expense_from_contract usa contexto implícito sem exigir parâmetro company."""
        wedding = WeddingFactory(user_context=user)
        budget = BudgetFactory(wedding=wedding)
        category = BudgetCategoryFactory(budget=budget, wedding=wedding)
        supplier = SupplierFactory(company=user.company)
        contract = ContractFactory(
            wedding=wedding,
            supplier=supplier,
            total_amount=Decimal("2500.00"),
        )

        payload = ExpenseIn(
            category=category.uuid,
            name="Despesa Logística",
            estimated_amount=Decimal("2500.00"),
            actual_amount=Decimal("2500.00"),
        )

        with tenant_context(user.company):
            expense = create_expense_from_contract(
                payload=payload,
                contract_uuid=contract.uuid,
            )

        assert expense.contract == contract
        assert expense.company_id == user.company.id

    def test_freeze_budget_baseline_for_wedding(self, user: Any) -> None:
        """freeze_budget_baseline_for_wedding congela o baseline apenas no tenant ativo."""
        wedding = WeddingFactory(user_context=user)
        budget = BudgetFactory(
            wedding=wedding,
            total_estimated=Decimal("22000.00"),
            baseline_amount=None,
        )

        with pytest.raises(TenantContextMissingError):
            freeze_budget_baseline_for_wedding(wedding=wedding)

        other_user = UserFactory()
        with tenant_context(other_user.company):
            with pytest.raises(ObjectNotFoundError):
                freeze_budget_baseline_for_wedding(wedding=wedding)

        with tenant_context(user.company):
            freeze_budget_baseline_for_wedding(wedding=wedding)

        budget.refresh_from_db()
        assert budget.baseline_amount == Decimal("22000.00")

    def test_add_expense_adjustment_from_addendum_executes_on_commit_with_tenant_context(
        self, user: Any, django_capture_on_commit_callbacks: Any
    ) -> None:
        """Callback on_commit de ajuste de aditivo reabre tenant_context após o commit."""
        wedding = WeddingFactory(user_context=user)
        budget = BudgetFactory(wedding=wedding)
        category = BudgetCategoryFactory(budget=budget, wedding=wedding)
        supplier = SupplierFactory(company=user.company)
        contract = ContractFactory(
            wedding=wedding,
            supplier=supplier,
            total_amount=Decimal("2000.00"),
        )
        expense = ExpenseFactory(
            wedding=wedding,
            category=category,
            contract=contract,
            actual_amount=Decimal("2000.00"),
            name="Buffet Casamento",
        )
        due_1 = date.today() + timedelta(days=15)
        InstallmentFactory(
            expense=expense,
            wedding=wedding,
            company=user.company,
            installment_number=1,
            amount=Decimal("2000.00"),
            due_date=due_1,
        )
        ContractAddendumFactory(
            contract=contract,
            wedding=wedding,
            company=user.company,
            amount=Decimal("500.00"),
            status=ContractAddendum.StatusChoices.SIGNED,
            signed_date=date.today(),
        )

        with django_capture_on_commit_callbacks(execute=False) as callbacks:
            with tenant_context(user.company):
                updated = add_expense_adjustment_from_addendum(
                    contract_uuid=contract.uuid,
                    addendum_amount=Decimal("500.00"),
                )

        assert updated is not None
        assert updated.actual_amount == Decimal("2500.00")
        assert get_current_tenant_id() is None
        assert len(callbacks) == 1

        # Executa callback fora do tenant_context original, simulando pós-commit HTTP/RLS.
        callbacks[0]()
        assert get_current_tenant_id() is None

        with tenant_context(user.company):
            installments = list(
                Installment.objects.filter(expense=expense).order_by(
                    "installment_number"
                )
            )
            assert len(installments) == 2
            adj_inst = installments[1]
            assert adj_inst.amount == Decimal("500.00")
            assert adj_inst.due_date == due_1 + timedelta(days=30)

            events = list(
                Event.objects.filter(
                    wedding=wedding,
                    event_type=Event.TypeChoices.PAYMENT,
                    source_installment=adj_inst,
                )
            )
            assert len(events) == 1

    def test_add_expense_adjustment_from_addendum_cross_tenant_returns_none(
        self, user: Any
    ) -> None:
        """Contrato de outro tenant não sofre ajuste financeiro."""
        other_user = UserFactory()
        other_wedding = WeddingFactory(user_context=other_user)
        other_budget = BudgetFactory(wedding=other_wedding)
        other_category = BudgetCategoryFactory(
            budget=other_budget, wedding=other_wedding
        )
        other_supplier = SupplierFactory(company=other_user.company)
        other_contract = ContractFactory(
            wedding=other_wedding,
            supplier=other_supplier,
            total_amount=Decimal("3000.00"),
        )
        other_expense = ExpenseFactory(
            wedding=other_wedding,
            category=other_category,
            contract=other_contract,
            actual_amount=Decimal("3000.00"),
        )

        with tenant_context(user.company):
            result = add_expense_adjustment_from_addendum(
                contract_uuid=other_contract.uuid,
                addendum_amount=Decimal("400.00"),
            )

        assert result is None
        other_expense.refresh_from_db()
        assert other_expense.actual_amount == Decimal("3000.00")
