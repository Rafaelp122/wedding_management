"""Fachada pública (Interface) do Bounded Context de Fornecedores (apps.suppliers).

Centraliza operações síncronas invocadas por outros contextos (ADR-031),
como contratos e logística.
"""

from __future__ import annotations

from uuid import UUID

from apps.suppliers.models import Supplier
from apps.tenants.shortcuts import resolve_tenant_resource


def get_supplier_for_company(
    *,
    supplier_uuid_or_id: UUID | str | Supplier,
) -> Supplier:
    """Recupera um fornecedor validando o isolamento pelo tenant ativo.

    Raises:
        ObjectNotFoundError: Se o fornecedor não existir, pertencer a outra empresa
            ou não houver contexto de tenant ativo.
    """
    return resolve_tenant_resource(
        Supplier,
        supplier_uuid_or_id,
        detail="Fornecedor inválido ou acesso negado.",
        code="supplier_not_found_or_denied",
    )


def list_active_suppliers_for_company() -> list[Supplier]:
    """Lista todos os fornecedores ativos da organização tenant ativa."""
    return list(Supplier.objects.filter(is_active=True).order_by("name"))


__all__ = [
    "get_supplier_for_company",
    "list_active_suppliers_for_company",
]
