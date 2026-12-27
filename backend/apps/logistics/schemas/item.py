"""Schemas Pydantic/Ninja para a entidade de Item de Logística (Item)."""

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING

from ninja import Field, Schema
from pydantic import UUID4, ConfigDict


if TYPE_CHECKING:
    from apps.logistics.models.item import SupplyItem


class ItemIn(Schema):
    """Schema de entrada para criação de item de logística."""

    model_config = ConfigDict(str_strip_whitespace=True)

    wedding: UUID4 | None = None
    contract: UUID4 | None = None
    name: str = Field(min_length=1, max_length=255)
    description: str = ""
    quantity: int = Field(default=1, gt=0)
    scope_status: str = "INCLUDED"
    rejection_reason: str = ""
    procurement_status: str = "CONTRATADO"
    delivery_status: str = "PENDING"
    acquisition_status: str = "PENDING"


class ItemStatusTransitionIn(Schema):
    """Schema de entrada para transição de status de aquisição do item."""

    model_config = ConfigDict(str_strip_whitespace=True)

    acquisition_status: str = Field(min_length=1)


class ItemDiscardIn(Schema):
    """Schema de entrada para descarte justificado de item de suprimento (RF-15)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    rejection_reason: str = Field(min_length=1, max_length=1000)


class ItemProcurementTransitionIn(Schema):
    """Schema de entrada para transição de status de cotação/contratação do item."""

    model_config = ConfigDict(str_strip_whitespace=True)

    procurement_status: str = Field(min_length=1)


class ItemSummaryOut(Schema):
    """Schema consolidado de contadores de itens logísticos por dimensão."""

    total: int = 0
    scope_included: int = 0
    scope_desired: int = 0
    scope_discarded: int = 0
    acquisition_pending: int = 0
    acquisition_in_progress: int = 0
    acquisition_done: int = 0
    delivery_pending: int = 0
    delivery_delivered: int = 0
    delivery_returned: int = 0
    procurement_a_cotar: int = 0
    procurement_em_negociacao: int = 0
    procurement_contratado: int = 0


class ItemPatchIn(Schema):
    """Schema de entrada para atualização parcial de item de logística."""

    model_config = ConfigDict(str_strip_whitespace=True)

    contract: UUID4 | None = None
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    quantity: int | None = Field(default=None, gt=0)
    scope_status: str | None = None
    rejection_reason: str | None = None
    procurement_status: str | None = None
    delivery_status: str | None = None
    acquisition_status: str | None = None


class ItemOut(Schema):
    """Schema de saída para exibição de item de logística."""

    uuid: UUID4
    wedding: UUID4 = Field(alias="wedding.uuid")
    contract: UUID4 | None = Field(None, alias="contract.uuid")
    contract_name: str = ""
    supplier_name: str = ""
    name: str
    description: str
    quantity: int
    scope_status: str = "INCLUDED"
    rejection_reason: str = ""
    procurement_status: str = "CONTRATADO"
    delivery_status: str = "PENDING"
    acquisition_status: str
    created_at: datetime.datetime
    updated_at: datetime.datetime

    @staticmethod
    def resolve_contract_name(obj: SupplyItem) -> str:
        """Resolve o nome do contrato associado, quando carregado."""
        contract = getattr(obj, "contract", None)
        if not contract:
            return ""
        return str(contract.name or contract.description or "")

    @staticmethod
    def resolve_supplier_name(obj: SupplyItem) -> str:
        """Resolve o nome do fornecedor via contrato associado, quando carregado."""
        contract = getattr(obj, "contract", None)
        supplier = getattr(contract, "supplier", None) if contract else None
        if not supplier:
            return ""
        return str(supplier.name or "")


# Aliases canônicos alinhados com a RFC-001 (RF-15)
SupplyItemIn = ItemIn
SupplyItemPatchIn = ItemPatchIn
SupplyItemOut = ItemOut
SupplyItemDiscardIn = ItemDiscardIn
