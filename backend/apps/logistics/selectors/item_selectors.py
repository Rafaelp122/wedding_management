from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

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
    scope_status: str | None = None,
    delivery_status: str | None = None,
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
    if search:
        qs = qs.search(search)
    if contract_id:
        qs = qs.for_contract(contract_id)
    return qs


def item_get_selector(uuid: UUID | str) -> SupplyItem:
    """
    Recupera um item de logística específico pelo UUID com isolamento por tenant.

    Raises:
        ObjectNotFoundError: Se o item não for encontrado ou não pertencer ao tenant.
    """
    return get_object_or_404_scoped(
        SupplyItem,
        uuid,
        select_related=["wedding", "contract", "contract__supplier"],
        detail="Item de logística não encontrado.",
    )
