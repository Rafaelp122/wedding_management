"""Testes de regressão para integridade financeira e sincronização PAYMENT (PR A)."""

import datetime as dt
from datetime import timedelta
from decimal import Decimal
from typing import Any, cast

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.contracts.models import Contract, ContractAddendum
from apps.contracts.tests.factories import (
    ContractAddendumFactory as _ContractAddendumFactory,
)
from apps.contracts.tests.factories import ContractFactory as _ContractFactory
from apps.core.exceptions import BusinessRuleViolation
from apps.finances.interfaces import add_expense_adjustment_from_addendum
from apps.finances.models import BudgetCategory, Expense, Installment
from apps.finances.schemas import ExpenseIn, InstallmentAdjustIn, InstallmentPatchIn
from apps.finances.services.expense_service import ExpenseService
from apps.finances.services.installment_service import InstallmentService
from apps.finances.tests.factories import (
    BudgetCategoryFactory as _BudgetCategoryFactory,
)
from apps.finances.tests.factories import BudgetFactory as _BudgetFactory
from apps.finances.tests.factories import ExpenseFactory as _ExpenseFactory
from apps.finances.tests.factories import InstallmentFactory as _InstallmentFactory
from apps.scheduler.models import Event
from apps.tenants.context import tenant_context
from apps.users.tests.factories import UserFactory as _UserFactory
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


def ContractFactory(*args: Any, **kwargs: Any) -> Contract:
    return cast(Contract, _ContractFactory(*args, **kwargs))


def ContractAddendumFactory(*args: Any, **kwargs: Any) -> ContractAddendum:
    return cast(ContractAddendum, _ContractAddendumFactory(*args, **kwargs))


def BudgetCategoryFactory(*args: Any, **kwargs: Any) -> BudgetCategory:
    return cast(BudgetCategory, _BudgetCategoryFactory(*args, **kwargs))


def ExpenseFactory(*args: Any, **kwargs: Any) -> Expense:
    return cast(Expense, _ExpenseFactory(*args, **kwargs))


def InstallmentFactory(*args: Any, **kwargs: Any) -> Installment:
    return cast(Installment, _InstallmentFactory(*args, **kwargs))


@pytest.mark.django_db
class TestFinancesIntegrityGuards:
    """Valida BR-F01/F02, limpeza/sync de eventos PAYMENT, lookup e benchmark."""

    def test_expense_clean_rejects_zero_actual_amount_with_positive_installments(
        self, user: Any
    ) -> None:
        wedding = WeddingFactory(user_context=user)
        category = BudgetCategoryFactory(wedding=wedding)
        expense = ExpenseFactory(
            wedding=wedding, category=category, actual_amount=Decimal("100.00")
        )
        InstallmentFactory(expense=expense, wedding=wedding, amount=Decimal("100.00"))
        expense.actual_amount = Decimal("0.00")

        with tenant_context(user.company):
            with pytest.raises(ValidationError):
                expense.clean()

    def test_create_from_document_and_lookup_use_effective_amount(
        self, auth_client: Any, user: Any
    ) -> None:
        wedding = WeddingFactory(user_context=user)
        category = BudgetCategoryFactory(wedding=wedding)
        contract = ContractFactory(
            wedding=wedding,
            total_amount=Decimal("2000.00"),
            status="SIGNED",
            signed_date=dt.date.today(),
        )
        ContractAddendumFactory(
            contract=contract,
            amount=Decimal("500.00"),
            status="SIGNED",
            signed_date=dt.date.today(),
        )

        with tenant_context(user.company):
            suggestion = ExpenseService.from_document(contract.uuid)
            assert suggestion["actual_amount"] == Decimal("2500.00")

            with pytest.raises(BusinessRuleViolation) as exc_info:
                ExpenseService.create(
                    ExpenseIn(
                        category=category.uuid,
                        contract=contract.uuid,
                        name="Buffet",
                        estimated_amount=Decimal("2000.00"),
                        actual_amount=Decimal("2000.00"),
                    )
                )
            assert exc_info.value.code == "br_f02_violation"

            expense = ExpenseService.create(
                ExpenseIn(
                    category=category.uuid,
                    contract=contract.uuid,
                    name="Buffet",
                    estimated_amount=Decimal("2500.00"),
                    actual_amount=Decimal("2500.00"),
                    num_installments=1,
                    first_due_date=dt.date.today() + timedelta(days=10),
                )
            )
            assert expense.actual_amount == Decimal("2500.00")

        res_lookup = auth_client.get(
            f"/api/v1/finances/expenses/contracts-lookup/?wedding_id={wedding.uuid}"
        )
        assert res_lookup.status_code == 200
        assert Decimal(res_lookup.json()["items"][0]["total_amount"]) == Decimal(
            "2500.00"
        )

    def test_delete_expense_removes_payment_events_and_adjust_syncs_event(
        self, user: Any
    ) -> None:
        wedding = WeddingFactory(user_context=user)
        category = BudgetCategoryFactory(wedding=wedding)
        due_1 = dt.date.today() + timedelta(days=10)
        due_2 = dt.date.today() + timedelta(days=40)

        with tenant_context(user.company):
            expense = ExpenseService.create(
                ExpenseIn(
                    category=category.uuid,
                    name="Fotografia",
                    estimated_amount=Decimal("1000.00"),
                    actual_amount=Decimal("1000.00"),
                    num_installments=2,
                    first_due_date=due_1,
                )
            )
            insts = list(
                Installment.objects.filter(expense=expense).order_by(
                    "installment_number"
                )
            )
            assert (
                Event.objects.filter(
                    wedding=wedding, event_type=Event.TypeChoices.PAYMENT
                ).count()
                == 2
            )

            new_due = due_1 + timedelta(days=5)
            InstallmentService.adjust(insts[0], InstallmentAdjustIn(due_date=new_due))
            ev1 = Event.objects.get(source_installment=insts[0])
            assert timezone.localtime(ev1.start_time).date() == new_due

            new_due_2 = due_2 + timedelta(days=3)
            InstallmentService.update(insts[1], InstallmentPatchIn(due_date=new_due_2))
            ev2 = Event.objects.get(source_installment=insts[1])
            assert timezone.localtime(ev2.start_time).date() == new_due_2

            ExpenseService.delete(expense)
            assert (
                Event.objects.filter(
                    wedding=wedding, event_type=Event.TypeChoices.PAYMENT
                ).count()
                == 0
            )

    def test_add_expense_adjustment_rejects_non_positive_amount(
        self, user: Any
    ) -> None:
        wedding = WeddingFactory(user_context=user)
        contract = ContractFactory(wedding=wedding, total_amount=Decimal("1000.00"))

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                add_expense_adjustment_from_addendum(
                    contract_uuid=contract.uuid,
                    addendum_amount=Decimal("-100.00"),
                )

        assert exc_info.value.code == "invalid_addendum_amount"

    def test_budget_for_wedding_endpoint_returns_benchmark_metrics(
        self, auth_client: Any, user: Any
    ) -> None:
        wedding_1 = WeddingFactory(company=user.company)
        wedding_2 = WeddingFactory(company=user.company)
        _BudgetFactory(wedding=wedding_1, total_estimated=Decimal("100000.00"))
        _BudgetFactory(wedding=wedding_2, total_estimated=Decimal("50000.00"))

        res = auth_client.get(f"/api/v1/finances/budgets/for-wedding/{wedding_1.uuid}/")
        assert res.status_code == 200
        body = res.json()
        assert Decimal(body["tenant_average_budget"]) == Decimal("75000.00")
        assert body["comparison_percentage"] == pytest.approx(33.3, abs=0.1)

    def test_mark_overdue_installments_includes_expense_id_in_link(
        self, user: Any, mocker: Any
    ) -> None:
        wedding = WeddingFactory(user_context=user)
        category = BudgetCategoryFactory(wedding=wedding)
        expense = ExpenseFactory(
            wedding=wedding, category=category, actual_amount=Decimal("500.00")
        )
        inst = InstallmentFactory(
            expense=expense,
            wedding=wedding,
            amount=Decimal("500.00"),
            due_date=dt.date.today() - timedelta(days=3),
            status=Installment.StatusChoices.PENDING,
        )
        # Garante usuário ativo na empresa
        _ = _UserFactory(company=user.company, is_active=True)
        spy_notify = mocker.patch(
            "apps.notifications.interfaces.notify_installment_overdue"
        )

        InstallmentService.mark_overdue_installments(company=user.company)

        spy_notify.assert_called_once()
        kwargs = spy_notify.call_args.kwargs
        assert kwargs["installment_uuid"] == inst.uuid
        assert kwargs["expense_uuid"] == expense.uuid
