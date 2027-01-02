"""
Fachada pública (Interface) do Bounded Context de Logística.
Centraliza operações síncronas invocadas por outros contextos (ex: finances, contracts).
"""

from __future__ import annotations

from typing import Any
from uuid import UUID


def create_item_for_contract(
    *,
    payload: Any,
    contract_uuid: UUID | str | None = None,
    wedding_uuid: UUID | str | None = None,
) -> Any:
    """Cria um item de suprimento vinculado a um contrato."""
    from apps.logistics.schemas import ItemIn
    from apps.logistics.services.item_service import ItemService

    if isinstance(payload, ItemIn):
        data = payload.model_dump()
    elif hasattr(payload, "model_dump"):
        data = payload.model_dump()
    elif hasattr(payload, "dict"):
        data = payload.dict()
    elif isinstance(payload, dict):
        data = payload.copy()
    else:
        data = {
            "name": getattr(payload, "name", ""),
            "quantity": getattr(payload, "quantity", 1),
            "description": getattr(payload, "description", ""),
        }

    raw_c = contract_uuid or data.get("contract")
    raw_w = wedding_uuid or data.get("wedding")
    c_uuid = UUID(str(raw_c)) if raw_c else None
    w_uuid = UUID(str(raw_w)) if raw_w else None
    item_kwargs: dict[str, Any] = {
        "name": data["name"],
        "quantity": data.get("quantity", 1),
        "description": data.get("description", ""),
        "contract": c_uuid,
        "wedding": w_uuid,
    }
    for optional_field in (
        "scope_status",
        "rejection_reason",
        "procurement_status",
        "delivery_status",
        "acquisition_status",
        "estimated_unit_price",
    ):
        if optional_field in data and data[optional_field] is not None:
            item_kwargs[optional_field] = data[optional_field]

    item_in = ItemIn(**item_kwargs)
    return ItemService.create(payload=item_in)


def link_existing_items_to_contract(
    *,
    item_uuids: list[UUID],
    contract_uuid: UUID | str,
) -> list[Any]:
    """Vincula itens existentes (sem contrato) a um contrato do mesmo casamento."""
    from apps.logistics.services.item_service import ItemService

    return ItemService.link_existing_to_contract(
        item_uuids=item_uuids,
        contract_uuid=contract_uuid,
    )


def get_wedding_items_summary(*, wedding_uuid: UUID | str) -> dict[str, int]:
    """Retorna os contadores agregados de itens logísticos de um casamento."""
    from apps.logistics.selectors.item_selectors import item_summary_selector

    return item_summary_selector(wedding_id=wedding_uuid)


__all__ = [
    "create_item_for_contract",
    "get_wedding_items_summary",
    "link_existing_items_to_contract",
]
