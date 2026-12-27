"""Testes de regressão para métricas de casamento, upcoming() e overdue (PR A)."""

from datetime import timedelta
from decimal import Decimal
from typing import Any, cast

import pytest
from django.utils import timezone

from apps.finances.models import BudgetCategory, Expense, Installment
from apps.finances.tests.factories import (
    BudgetCategoryFactory as _BudgetCategoryFactory,
)
from apps.finances.tests.factories import BudgetFactory as _BudgetFactory
from apps.finances.tests.factories import ExpenseFactory as _ExpenseFactory
from apps.finances.tests.factories import InstallmentFactory as _InstallmentFactory
from apps.reporting.selectors.summaries.wedding import WeddingSummarySelector
from apps.tenants.context import tenant_context
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


def BudgetCategoryFactory(*args: Any, **kwargs: Any) -> BudgetCategory:
    return cast(BudgetCategory, _BudgetCategoryFactory(*args, **kwargs))


def ExpenseFactory(*args: Any, **kwargs: Any) -> Expense:
    return cast(Expense, _ExpenseFactory(*args, **kwargs))


def InstallmentFactory(*args: Any, **kwargs: Any) -> Installment:
    return cast(Installment, _InstallmentFactory(*args, **kwargs))


@pytest.mark.django_db
class TestReportingIntegrityGuards:
    """Valida total_budget em retrieve_wedding, upcoming() e paridade de overdue."""

    def test_retrieve_wedding_includes_total_budget(
        self, auth_client: Any, user: Any
    ) -> None:
        wedding = WeddingFactory(company=user.company)
        _BudgetFactory(wedding=wedding, total_estimated=Decimal("85000.00"))

        res = auth_client.get(f"/api/v1/weddings/{wedding.uuid}/")
        assert res.status_code == 200
        assert Decimal(res.json()["total_budget"]) == Decimal("85000.00")

    def test_wedding_upcoming_excludes_past_weddings(self, user: Any) -> None:
        today = timezone.localdate()
        past_wedding = WeddingFactory(
            company=user.company,
            date=today + timedelta(days=5),
            status=Wedding.StatusChoices.IN_PROGRESS,
        )
        Wedding.unscoped.filter(pk=past_wedding.pk).update(
            date=today - timedelta(days=10)
        )
        future_wedding = WeddingFactory(
            company=user.company,
            date=today + timedelta(days=20),
            status=Wedding.StatusChoices.IN_PROGRESS,
        )

        with tenant_context(user.company):
            result = list(Wedding.objects.upcoming(today=today, days=90))

        assert result == [future_wedding]

    def test_wedding_summary_counts_pending_past_due_as_overdue(
        self, user: Any
    ) -> None:
        today = timezone.localdate()
        wedding = WeddingFactory(
            company=user.company,
            date=today + timedelta(days=15),
            status=Wedding.StatusChoices.IN_PROGRESS,
        )
        category = BudgetCategoryFactory(wedding=wedding)
        expense = ExpenseFactory(
            wedding=wedding, category=category, actual_amount=Decimal("1000.00")
        )
        InstallmentFactory(
            expense=expense,
            wedding=wedding,
            amount=Decimal("500.00"),
            due_date=today - timedelta(days=5),
            status=Installment.StatusChoices.PENDING,
        )
        InstallmentFactory(
            expense=expense,
            wedding=wedding,
            amount=Decimal("500.00"),
            due_date=today - timedelta(days=1),
            status=Installment.StatusChoices.OVERDUE,
        )

        with tenant_context(user.company):
            listed = WeddingSummarySelector.list_weddings_with_metrics().get(
                pk=wedding.pk
            )
            critical = list(
                WeddingSummarySelector.critical_weddings(today=today, limit=5)
            )

        assert listed.overdue_installments == 2  # type: ignore[attr-defined]
        assert len(critical) == 1
        assert critical[0].overdue_installments == 2  # type: ignore[attr-defined]
