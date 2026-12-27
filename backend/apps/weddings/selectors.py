"""
Selectors para o domínio de casamentos (Weddings).
Consultas otimizadas e encapsuladas de leitura para Wedding.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db.models import Count, Prefetch

from apps.contracts.interfaces import contract_queryset_for_tenant
from apps.core.exceptions import ObjectNotFoundError
from apps.tenants.context import (
    get_current_tenant_id,
    is_tenant_bypass_active,
)
from apps.weddings.models import Wedding, WeddingClient


if TYPE_CHECKING:
    from apps.weddings.managers import WeddingQuerySet


def wedding_prefetch_relations() -> tuple[
    Prefetch[Any, Any, Any], Prefetch[Any, Any, Any]
]:
    """Retorna objetos Prefetch escopados ao tenant ativo para contratos e participantes."""
    return (
        Prefetch(
            "contracts",
            queryset=contract_queryset_for_tenant(),
        ),
        Prefetch(
            "participants",
            queryset=WeddingClient.objects.select_related("client"),
        ),
    )


def wedding_list_selector(
    *,
    search: str = "",
    status: str = "",
) -> WeddingQuerySet:
    """Retorna o QuerySet encadeável de casamentos do tenant ativo com filtros aplicados."""
    if get_current_tenant_id() is None and not is_tenant_bypass_active():
        return Wedding.objects.none().search(search).by_status(status)
    return (
        Wedding.objects.select_related("company")
        .prefetch_related(*wedding_prefetch_relations())
        .search(search)
        .by_status(status)
    )


def wedding_get_selector(
    *,
    uuid: UUID | str,
) -> Wedding:
    """
    Recupera um casamento específico pelo UUID garantindo o isolamento multitenant.

    Raises:
        ObjectNotFoundError: Se o casamento não existir, pertencer a outro tenant
            ou não houver contexto de tenant ativo.
    """
    try:
        return wedding_list_selector().get(uuid=uuid)
    except (Wedding.DoesNotExist, ValueError, ValidationError) as e:
        raise ObjectNotFoundError(
            detail="Casamento não encontrado ou acesso negado.",
            code="wedding_not_found_or_denied",
        ) from e


def wedding_lookup_selector() -> WeddingQuerySet:
    """Retorna uma lista simplificada de casamentos para seleção rápida (comboboxes)."""
    return Wedding.objects.only_lookup()


def wedding_count_by_month_selector(
    *,
    year: int,
) -> Sequence[dict[str, int]]:
    """Agrupa e conta a quantidade de casamentos por mês para um determinado ano."""
    qs = (
        Wedding.objects.filter(date__year=year)
        .values("date__month")
        .annotate(count=Count("id"))
        .order_by("date__month")
    )
    return [{"month": item["date__month"], "count": item["count"]} for item in qs]
