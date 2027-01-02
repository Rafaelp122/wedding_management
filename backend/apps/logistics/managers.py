"""
QuerySets customizados para o domínio logístico.
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from django.db.models import Q

from apps.tenants.managers import TenantManager, WeddingOwnedQuerySet


if TYPE_CHECKING:
    from apps.contracts.models.contract import Contract
    from apps.finances.models.expense import Expense
    from apps.logistics.models import SupplyItem  # noqa: F401


__all__ = [
    "ItemManager",
    "ItemQuerySet",
]


class ItemQuerySet(WeddingOwnedQuerySet["SupplyItem"]):
    """QuerySet customizado para itens de logística."""

    def for_contract(
        self, contract: UUID | str | Contract | None = None
    ) -> ItemQuerySet:
        """Filtra itens associados a um contrato específico."""
        if not contract:
            return self
        if hasattr(contract, "uuid"):
            return self.filter(contract__uuid=contract.uuid)
        return self.filter(contract__uuid=contract)

    def for_expense(self, expense: UUID | str | Expense | None = None) -> ItemQuerySet:
        """Filtra itens avulsos associados a uma despesa específica."""
        if not expense:
            return self
        if hasattr(expense, "uuid"):
            return self.filter(expense__uuid=expense.uuid)
        return self.filter(expense__uuid=expense)

    def unlinked(self) -> ItemQuerySet:
        """Filtra itens sem vínculo com contrato nem com despesa avulsa."""
        return self.filter(contract__isnull=True, expense__isnull=True)

    def by_status(self, status: str | None = None) -> ItemQuerySet:
        """Filtra itens pelo status de aquisição."""
        if not status:
            return self
        return self.filter(acquisition_status=status)

    def by_procurement_status(self, status: str | None = None) -> ItemQuerySet:
        """Filtra itens pelo status de cotação/contratação."""
        if not status:
            return self
        return self.filter(procurement_status=status)

    def search(self, query: str | None = None) -> ItemQuerySet:
        """Filtra itens por busca textual no nome ou descrição."""
        if not query:
            return self
        return self.filter(Q(name__icontains=query) | Q(description__icontains=query))

    def with_details(self) -> ItemQuerySet:
        """Carrega relacionamentos para evitar N+1 na serialização de itens."""
        return self.select_related(
            "wedding",
            "contract",
            "contract__supplier",
            "expense",
            "supplier",
        )


ItemManager = TenantManager.from_queryset(ItemQuerySet)
