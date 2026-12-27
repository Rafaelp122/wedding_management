"""
Selectors de leitura para o domínio de Parcelas (Installment).
Consultas otimizadas e encapsuladas de leitura para Installment.
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, cast
from uuid import UUID

from apps.finances.models import Installment
from apps.tenants.shortcuts import get_object_or_404_scoped


if TYPE_CHECKING:
    from apps.finances.managers import InstallmentQuerySet


def installment_list_selector(
    expense_id: UUID | str | None = None,
    wedding_id: UUID | str | None = None,
    category_id: UUID | str | None = None,
    status: str | None = None,
    due_date_gte: date | None = None,
    due_date_lte: date | None = None,
    exclude_paid: bool = False,
    overdue_only: bool = False,
    search: str | None = None,
    ordering: str | None = None,
) -> InstallmentQuerySet:
    """Lista parcelas vinculadas ao tenant ativo com filtros opcionais."""
    qs = cast(
        "InstallmentQuerySet",
        Installment.objects.select_related("expense", "expense__category", "wedding"),
    )
    if expense_id:
        qs = qs.for_expense(expense_id)
    if wedding_id:
        qs = qs.for_wedding(wedding_id)
    if category_id:
        qs = qs.by_category(category_id)
    if exclude_paid:
        qs = qs.exclude(status=Installment.StatusChoices.PAID)
    if overdue_only:
        qs = qs.overdue_only()
    if status:
        status_filters = {
            Installment.StatusChoices.PENDING.value: qs.pending,
            Installment.StatusChoices.PAID.value: qs.paid,
            Installment.StatusChoices.OVERDUE.value: qs.overdue,
        }
        status_fn = status_filters.get(status)
        qs = status_fn() if status_fn else qs.filter(status=status)
    if due_date_gte is not None or due_date_lte is not None:
        qs = qs.due_in_range(start_date=due_date_gte, end_date=due_date_lte)
    if search:
        qs = qs.search(search)
    return qs.order_by_safe(ordering)


def installment_get_selector(uuid: UUID | str) -> Installment:
    """
    Recupera uma parcela específica pelo UUID, garantindo isolamento multitenant.

    Raises:
        ObjectNotFoundError: Se a parcela não existir, pertencer a outro tenant
            ou não houver contexto de tenant ativo.
    """
    return get_object_or_404_scoped(
        Installment,
        uuid,
        select_related=["expense", "expense__category", "wedding"],
        detail="Parcela não encontrada.",
        code="installment_not_found_or_denied",
    )
