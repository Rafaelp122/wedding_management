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

from apps.contracts.selectors import contract_queryset_for_tenant
from apps.core.exceptions import ObjectNotFoundError
from apps.weddings.models import Wedding, WeddingClient


if TYPE_CHECKING:
    from apps.tenants.models import Company
    from apps.weddings.managers import WeddingQuerySet


def wedding_prefetch_relations(
    company: Company,
) -> tuple[Prefetch[Any, Any, Any], Prefetch[Any, Any, Any]]:
    """Retorna objetos Prefetch escopados ao tenant para contratos e participantes."""
    return (
        Prefetch("contracts", queryset=contract_queryset_for_tenant(company)),
        Prefetch(
            "participants",
            queryset=WeddingClient.objects.for_tenant(company).select_related("client"),
        ),
    )


def wedding_list_selector(
    *,
    company: Company,
    search: str = "",
    status: str = "",
) -> WeddingQuerySet:
    """Retorna o QuerySet encadeável de casamentos do tenant com filtros aplicados."""
    qs = Wedding.objects.for_tenant(company)
    return (
        qs.select_related("company")
        .prefetch_related(*wedding_prefetch_relations(company))
        .search(search)
        .by_status(status)
    )


def wedding_get_selector(
    *,
    company: Company,
    uuid: UUID | str,
) -> Wedding:
    """
    Recupera um casamento específico pelo UUID garantindo o isolamento multitenant.

    Raises:
        ObjectNotFoundError: Se o casamento não existir ou pertencer a outro tenant.
    """
    try:
        return wedding_list_selector(company=company).get(uuid=uuid)
    except (Wedding.DoesNotExist, ValueError, ValidationError) as e:
        raise ObjectNotFoundError(
            detail="Casamento não encontrado ou acesso negado.",
            code="wedding_not_found_or_denied",
        ) from e


def wedding_lookup_selector(
    *,
    company: Company,
) -> WeddingQuerySet:
    """Retorna uma lista simplificada de casamentos para seleção rápida (comboboxes)."""
    qs = Wedding.objects.for_tenant(company)
    return qs.only_lookup()


def wedding_count_by_month_selector(
    *,
    company: Company,
    year: int,
) -> Sequence[dict[str, int]]:
    """Agrupa e conta a quantidade de casamentos por mês para um determinado ano."""
    qs = (
        Wedding.objects.for_tenant(company)
        .filter(date__year=year)
        .values("date__month")
        .annotate(count=Count("id"))
        .order_by("date__month")
    )
    return [{"month": item["date__month"], "count": item["count"]} for item in qs]
