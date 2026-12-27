from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from django.db.models import Count, Q

from apps.logistics.managers import ItemQuerySet
from apps.logistics.models import SupplyItem
from apps.tenants.shortcuts import get_object_or_404_scoped


if TYPE_CHECKING:
    from apps.contracts.models import Contract
    from apps.weddings.models import Wedding


def item_list_selector(
    wedding_id: UUID | str | Wedding | None = None,
    status: str | None = None,
    search: str | None = None,
    contract_id: UUID | str | Contract | None = None,
    expense_id: UUID | str | None = None,
    unlinked_only: bool = False,
    scope_status: str | None = None,
    delivery_status: str | None = None,
    procurement_status: str | None = None,
) -> ItemQuerySet:
    """Lista os itens de logística pertencentes ao tenant ativo com filtros aplicados."""
    qs = SupplyItem.objects.with_details()
    if wedding_id:
        qs = qs.for_wedding(wedding_id)
    if status:
        qs = qs.by_status(status)
    if scope_status:
        qs = qs.filter(scope_status=scope_status)
    if delivery_status:
        qs = qs.filter(delivery_status=delivery_status)
    if procurement_status:
        qs = qs.by_procurement_status(procurement_status)
    if search:
        qs = qs.search(search)
    if unlinked_only:
        qs = qs.unlinked()
    else:
        if contract_id:
            qs = qs.for_contract(contract_id)
        if expense_id:
            qs = qs.for_expense(expense_id)
    return qs


def item_summary_selector(
    wedding_id: UUID | str | Wedding | None = None,
) -> dict[str, int]:
    """Agrega contadores de itens logísticos por escopo, aquisição, entrega e cotação."""
    qs = SupplyItem.objects.all()
    if wedding_id:
        qs = qs.for_wedding(wedding_id)

    agg: dict[str, int] = qs.aggregate(
        total=Count("id"),
        scope_included=Count(
            "id", filter=Q(scope_status=SupplyItem.ScopeStatus.INCLUDED)
        ),
        scope_desired=Count(
            "id", filter=Q(scope_status=SupplyItem.ScopeStatus.DESIRED)
        ),
        scope_discarded=Count(
            "id", filter=Q(scope_status=SupplyItem.ScopeStatus.DISCARDED)
        ),
        acquisition_pending=Count(
            "id", filter=Q(acquisition_status=SupplyItem.AcquisitionStatus.PENDING)
        ),
        acquisition_in_progress=Count(
            "id", filter=Q(acquisition_status=SupplyItem.AcquisitionStatus.IN_PROGRESS)
        ),
        acquisition_done=Count(
            "id", filter=Q(acquisition_status=SupplyItem.AcquisitionStatus.DONE)
        ),
        delivery_pending=Count(
            "id", filter=Q(delivery_status=SupplyItem.DeliveryStatus.PENDING)
        ),
        delivery_delivered=Count(
            "id", filter=Q(delivery_status=SupplyItem.DeliveryStatus.DELIVERED)
        ),
        delivery_returned=Count(
            "id", filter=Q(delivery_status=SupplyItem.DeliveryStatus.RETURNED)
        ),
        procurement_a_cotar=Count(
            "id", filter=Q(procurement_status=SupplyItem.ProcurementStatus.A_COTAR)
        ),
        procurement_em_negociacao=Count(
            "id",
            filter=Q(procurement_status=SupplyItem.ProcurementStatus.EM_NEGOCIACAO),
        ),
        procurement_contratado=Count(
            "id", filter=Q(procurement_status=SupplyItem.ProcurementStatus.CONTRATADO)
        ),
    )
    return agg


def item_get_selector(uuid: UUID | str) -> SupplyItem:
    """
    Recupera um item de logística específico pelo UUID com isolamento por tenant.

    Raises:
        ObjectNotFoundError: Se o item não for encontrado ou não pertencer ao tenant.
    """
    return get_object_or_404_scoped(
        SupplyItem,
        uuid,
        select_related=[
            "wedding",
            "contract",
            "contract__supplier",
            "expense",
            "supplier",
        ],
        detail="Item de logística não encontrado.",
    )
