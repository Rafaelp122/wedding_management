"""Selectors de leitura para o domínio de fornecedores (apps.suppliers)."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from django.core.exceptions import ValidationError

from apps.core.exceptions import ObjectNotFoundError
from apps.suppliers.models import Supplier


if TYPE_CHECKING:
    from apps.suppliers.managers import SupplierQuerySet


def supplier_list_selector(
    search: str = "",
    is_active: bool | None = None,
) -> SupplierQuerySet:
    """Lista os fornecedores do tenant ativo com suporte a filtros e busca."""
    qs = Supplier.objects.with_contracts_count()
    if search:
        qs = qs.search(search)
    if is_active is not None:
        qs = qs.filter(is_active=is_active)
    return qs


def supplier_get_selector(uuid: UUID | str) -> Supplier:
    """Busca um fornecedor específico pelo UUID com isolamento multi-tenant implícito.

    Raises:
        ObjectNotFoundError: Se o fornecedor não for encontrado, acesso for negado
            ou não houver contexto de tenant ativo.
    """
    try:
        return Supplier.objects.with_contracts_count().get(uuid=uuid)
    except (Supplier.DoesNotExist, ValueError, ValidationError) as exc:
        raise ObjectNotFoundError(
            detail="Fornecedor não encontrado ou acesso negado.",
            code="supplier_not_found_or_denied",
        ) from exc
