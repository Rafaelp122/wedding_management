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
    status: str | None = None,
    due_date_gte: date | None = None,
    due_date_lte: date | None = None,
    exclude_paid: bool = False,
) -> InstallmentQuerySet:
    """Lista parcelas vinculadas ao tenant ativo com filtros opcionais."""
    qs = cast(
        "InstallmentQuerySet",
        Installment.objects.select_related("expense", "wedding"),
    )
    if expense_id:
        qs = qs.for_expense(expense_id)
    if wedding_id:
        qs = qs.for_wedding(wedding_id)
    if exclude_paid:
        qs = qs.exclude(status=Installment.StatusChoices.PAID)
    if status:
        if status == Installment.StatusChoices.PENDING:
            qs = qs.pending()
        elif status == Installment.StatusChoices.PAID:
            qs = qs.paid()
        elif status == Installment.StatusChoices.OVERDUE:
            qs = qs.overdue()
        else:
            qs = qs.filter(status=status)
    if due_date_gte is not None or due_date_lte is not None:
        qs = qs.due_in_range(start_date=due_date_gte, end_date=due_date_lte)
    return qs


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
        select_related=["expense", "wedding"],
        detail="Parcela não encontrada.",
        code="installment_not_found_or_denied",
    )
