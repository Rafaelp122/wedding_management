"""
Selectors de leitura para o domínio de Orçamento (Budget).
Consultas otimizadas e encapsuladas de leitura para Budget.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db.models import Avg, Count, Q, Sum

from apps.core.exceptions import ObjectNotFoundError
from apps.finances.managers import BudgetQuerySet
from apps.finances.models import Budget, BudgetCategory, Expense, Installment


def _attach_tenant_budget_metrics(budget: Budget) -> None:
    """Calcula e anota a média do orçamento e percentual comparativo do tenant ativo."""
    avg = Budget.objects.aggregate(avg=Avg("total_estimated"))["avg"]
    if avg is not None and not isinstance(avg, Decimal):
        avg = Decimal(str(avg))
    budget._tenant_average_budget = avg  # type: ignore[attr-defined]
    if avg and avg > Decimal("0.00") and budget.total_estimated is not None:
        budget._comparison_percentage = round(  # type: ignore[attr-defined]
            float(((budget.total_estimated - avg) / avg) * 100), 1
        )
    else:
        budget._comparison_percentage = None  # type: ignore[attr-defined]


def budget_list_selector(
    wedding_id: UUID | str | None = None,
) -> BudgetQuerySet:
    """
    Lista os orçamentos pertencentes ao tenant ativo com filtros opcionais
    e anotação de gasto total.
    """
    qs: BudgetQuerySet = Budget.objects.with_total_spent().select_related("wedding")
    if wedding_id:
        qs = qs.for_wedding(wedding_id)
    return qs


def budget_get_selector(
    *,
    uuid: UUID | str | None = None,
    wedding_id: int | UUID | str | None = None,
) -> Budget:
    """
    Recupera um orçamento específico pelo UUID ou pelo casamento com o
    total gasto anotado.

    Raises:
        ObjectNotFoundError: Se o orçamento não for encontrado, não pertencer
            ao tenant ativo ou não houver contexto de tenant.
        ValueError: Se nem uuid nem wedding_id forem informados.
    """
    if uuid is None and wedding_id is None:
        raise ValueError("É necessário informar uuid ou wedding_id.")

    try:
        qs = Budget.objects.with_total_spent().select_related("wedding")
        if uuid is not None:
            budget = qs.get(uuid=uuid)
        elif isinstance(wedding_id, int):
            budget = qs.get(wedding_id=wedding_id)
        elif wedding_id is not None:
            budget = qs.get(wedding__uuid=wedding_id)
        else:
            raise ValueError("É necessário informar uuid ou wedding_id.")
        _attach_tenant_budget_metrics(budget)
        return budget
    except (Budget.DoesNotExist, ValueError, ValidationError) as e:
        raise ObjectNotFoundError(
            detail="Orçamento não encontrado ou acesso negado.",
            code="budget_not_found_or_denied",
        ) from e


def budget_get_for_wedding_selector(
    wedding_uuid: UUID | str,
) -> Budget:
    """
    Recupera o orçamento de um casamento específico pelo UUID do casamento.

    Raises:
        ObjectNotFoundError: Se o orçamento não for encontrado para
            o casamento informado no tenant ativo.
    """
    try:
        budget = (
            Budget.objects.with_total_spent()
            .select_related("wedding")
            .get(wedding__uuid=wedding_uuid)
        )
        _attach_tenant_budget_metrics(budget)
        return budget
    except (Budget.DoesNotExist, ValueError, ValidationError) as e:
        raise ObjectNotFoundError(
            detail="Orçamento não encontrado para o casamento informado.",
            code="budget_not_found_or_denied",
        ) from e


def finances_summary_selector(
    wedding_id: UUID | str | None = None,
) -> dict[str, Any]:
    """
    Consolida KPIs financeiros do casamento ou da carteira do tenant ativo.

    Nota: total_pending representa todo o saldo em aberto (PENDING + OVERDUE),
    permitindo que total_paid + total_pending feche com os compromissos parcelados.
    """
    today = date.today()
    seven_days = today + timedelta(days=7)

    budget_qs = Budget.objects.get_queryset()
    category_qs = BudgetCategory.objects.get_queryset()
    expense_qs = Expense.objects.get_queryset()
    installment_qs = Installment.objects.get_queryset()

    if wedding_id:
        budget_qs = budget_qs.for_wedding(wedding_id)
        category_qs = category_qs.for_wedding(wedding_id)
        expense_qs = expense_qs.for_wedding(wedding_id)
        installment_qs = installment_qs.for_wedding(wedding_id)

    total_estimated = budget_qs.aggregate(total=Sum("total_estimated"))[
        "total"
    ] or Decimal("0.00")

    category_agg = category_qs.aggregate(
        total_allocated=Sum("allocated_budget"),
        categories_count=Count("id"),
    )
    total_allocated = category_agg["total_allocated"] or Decimal("0.00")
    categories_count = int(category_agg["categories_count"] or 0)

    expense_agg = expense_qs.aggregate(
        total_committed=Sum("actual_amount"),
        expenses_count=Count("id"),
    )
    total_committed = expense_agg["total_committed"] or Decimal("0.00")
    expenses_count = int(expense_agg["expenses_count"] or 0)

    overdue_q = Q(status=Installment.StatusChoices.OVERDUE) | Q(
        status=Installment.StatusChoices.PENDING, due_date__lt=today
    )
    upcoming_q = Q(
        status=Installment.StatusChoices.PENDING,
        due_date__gte=today,
        due_date__lte=seven_days,
    )
    unpaid_q = Q(
        status__in=[
            Installment.StatusChoices.PENDING,
            Installment.StatusChoices.OVERDUE,
        ]
    )

    inst_agg = installment_qs.aggregate(
        total_paid=Sum("amount", filter=Q(status=Installment.StatusChoices.PAID)),
        total_pending=Sum("amount", filter=unpaid_q),
        total_overdue=Sum("amount", filter=overdue_q),
        overdue_count=Count("id", filter=overdue_q),
        upcoming_7d_count=Count("id", filter=upcoming_q),
        upcoming_7d_amount=Sum("amount", filter=upcoming_q),
    )

    return {
        "total_estimated": total_estimated,
        "total_allocated": total_allocated,
        "unallocated_budget": max(Decimal("0.00"), total_estimated - total_allocated),
        "total_committed": total_committed,
        "total_paid": inst_agg["total_paid"] or Decimal("0.00"),
        "total_pending": inst_agg["total_pending"] or Decimal("0.00"),
        "total_overdue": inst_agg["total_overdue"] or Decimal("0.00"),
        "overdue_count": int(inst_agg["overdue_count"] or 0),
        "upcoming_7d_count": int(inst_agg["upcoming_7d_count"] or 0),
        "upcoming_7d_amount": inst_agg["upcoming_7d_amount"] or Decimal("0.00"),
        "expenses_count": expenses_count,
        "categories_count": categories_count,
    }
