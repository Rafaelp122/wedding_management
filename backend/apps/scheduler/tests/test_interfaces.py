"""
Testes unitários para as interfaces públicas do app scheduler
(apps/scheduler/interfaces.py).
"""

from datetime import date, timedelta
from decimal import Decimal
from typing import Any, cast

import pytest
from django.test import override_settings
from django.utils import timezone

from apps.core.exceptions import ObjectNotFoundError
from apps.finances.tests.factories import (
    BudgetCategoryFactory,
    BudgetFactory,
    ExpenseFactory,
    InstallmentFactory,
)
from apps.scheduler.interfaces import (
    apply_wedding_schedule_template,
    create_payment_events_for_installments,
    delete_payment_event_for_installment,
    delete_payment_events_for_expense,
)
from apps.scheduler.models import Event
from apps.tenants.context import tenant_context
from apps.tenants.exceptions import TenantContextMissingError
from apps.tenants.models import Company
from apps.tenants.tests.factories import CompanyFactory as _CompanyFactory
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def CompanyFactory(*args: Any, **kwargs: Any) -> Company:
    return cast(Company, _CompanyFactory(*args, **kwargs))


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


@pytest.mark.django_db
class TestSchedulerInterfaces:
    """Valida as operações expostas na fachada do scheduler."""

    def test_create_and_delete_payment_events_for_installments(self, user: Any) -> None:
        today = date.today()
        wedding = WeddingFactory(company=user.company)
        budget = BudgetFactory(wedding=wedding, company=user.company)
        category = BudgetCategoryFactory(
            budget=budget, wedding=wedding, company=user.company
        )
        expense = cast(
            Any,
            ExpenseFactory(
                wedding=wedding, category=category, contract=None, company=user.company
            ),
        )

        i1 = cast(
            Any,
            InstallmentFactory(
                expense=expense,
                wedding=wedding,
                company=user.company,
                amount=Decimal("500.00"),
                due_date=today + timedelta(days=10),
                installment_number=1,
            ),
        )
        i2 = cast(
            Any,
            InstallmentFactory(
                expense=expense,
                wedding=wedding,
                company=user.company,
                amount=Decimal("500.00"),
                due_date=today + timedelta(days=40),
                installment_number=2,
            ),
        )

        with tenant_context(user.company):
            create_payment_events_for_installments(
                expense=expense, installments=[i1, i2]
            )

            events = Event.objects.for_wedding(wedding).filter(event_type="pagamento")
            assert events.count() == 2

            # Deleta apenas da parcela 1
            delete_payment_event_for_installment(installment=i1)
            assert events.count() == 1
            first_event = events.first()
            assert first_event is not None
            assert first_event.source_installment_id == i2.id

            # Deleta todos da despesa
            delete_payment_events_for_expense(expense=expense)
            assert events.count() == 0

    def test_apply_wedding_schedule_template(self, user: Any) -> None:
        today = timezone.localdate()
        wedding = WeddingFactory(
            company=user.company,
            date=today + timedelta(days=200),
        )

        with tenant_context(user.company):
            created_count = apply_wedding_schedule_template(
                wedding=wedding,
                template_name="religious_12m",
            )

            events = Event.objects.for_wedding(wedding)
            assert created_count == 10
            assert events.count() == created_count

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_interfaces_fail_closed_without_context(self, user: Any) -> None:
        """Fora de tenant_context, interfaces do scheduler falham ruidosamente."""
        today = timezone.localdate()
        wedding = WeddingFactory(
            company=user.company,
            date=today + timedelta(days=200),
        )
        budget = BudgetFactory(wedding=wedding, company=user.company)
        category = BudgetCategoryFactory(
            budget=budget, wedding=wedding, company=user.company
        )
        expense = cast(
            Any,
            ExpenseFactory(
                wedding=wedding, category=category, contract=None, company=user.company
            ),
        )
        installment = cast(
            Any,
            InstallmentFactory(
                expense=expense,
                wedding=wedding,
                company=user.company,
                due_date=today + timedelta(days=10),
            ),
        )

        with pytest.raises(TenantContextMissingError):
            create_payment_events_for_installments(
                expense=expense, installments=[installment]
            )

        with pytest.raises(TenantContextMissingError):
            apply_wedding_schedule_template(
                wedding=wedding, template_name="religious_12m"
            )

        with pytest.raises(ObjectNotFoundError):
            delete_payment_events_for_expense(expense=expense)

        with pytest.raises(ObjectNotFoundError):
            delete_payment_event_for_installment(installment=installment)

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_interfaces_cross_tenant_isolation(self, user: Any) -> None:
        """Interfaces bloqueiam recursos pertencentes a outro tenant (404)."""
        today = timezone.localdate()
        wedding = WeddingFactory(
            company=user.company,
            date=today + timedelta(days=200),
        )
        budget = BudgetFactory(wedding=wedding, company=user.company)
        category = BudgetCategoryFactory(
            budget=budget, wedding=wedding, company=user.company
        )
        expense = cast(
            Any,
            ExpenseFactory(
                wedding=wedding, category=category, contract=None, company=user.company
            ),
        )
        installment = cast(
            Any,
            InstallmentFactory(
                expense=expense,
                wedding=wedding,
                company=user.company,
                due_date=today + timedelta(days=10),
            ),
        )
        other_company = CompanyFactory()

        with tenant_context(other_company):
            with pytest.raises(ObjectNotFoundError):
                create_payment_events_for_installments(
                    expense=expense, installments=[installment]
                )

            with pytest.raises(ObjectNotFoundError):
                delete_payment_events_for_expense(expense=expense)

            with pytest.raises(ObjectNotFoundError):
                delete_payment_event_for_installment(installment=installment)

            with pytest.raises(ObjectNotFoundError):
                apply_wedding_schedule_template(
                    wedding=wedding, template_name="religious_12m"
                )
