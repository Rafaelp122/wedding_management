"""
Seletores de leitura e agregação do Bounded Context de Contratos (apps.contracts).
"""

from __future__ import annotations

from contextlib import nullcontext
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db.models import Prefetch, Sum

from apps.contracts.managers import ContractAddendumQuerySet, ContractQuerySet
from apps.contracts.models import Contract, ContractAddendum
from apps.core.exceptions import ObjectNotFoundError
from apps.core.tenant import validate_tenant_ownership
from apps.tenants.context import (
    get_current_tenant_id,
    is_tenant_bypass_active,
    tenant_context,
)
from apps.tenants.models import Company


if TYPE_CHECKING:
    from apps.weddings.models import Wedding


def contract_queryset_for_tenant(company: Company) -> ContractQuerySet:
    """Retorna o QuerySet de contratos escopado ao tenant para prefetch seguro."""
    return Contract.objects.for_tenant(company)


def contract_list_selector(
    company: Company,
    wedding_id: UUID | str | None = None,
    status: str | None = None,
    contract_type: str | None = None,
    supplier_id: UUID | str | None = None,
    client_id: UUID | str | None = None,
    parent_id: UUID | str | None = None,
) -> ContractQuerySet:
    """Lista os contratos pertencentes ao tenant com filtros aplicados.

    Retorna o QuerySet anotado com totais e dados consolidados evitando N+1.
    """
    qs = (
        Contract.objects.for_tenant(company)
        .with_totals()
        .prefetch_related(
            Prefetch(
                "addendums",
                queryset=ContractAddendum.objects.for_tenant(company),
            )
        )
    )
    if wedding_id:
        qs = qs.for_wedding(wedding_id)
    if status:
        qs = qs.by_status(status)
    if contract_type:
        qs = qs.by_type(contract_type)
    if supplier_id:
        qs = qs.filter(supplier__uuid=supplier_id)
    if client_id:
        qs = qs.filter(client__uuid=client_id)
    if parent_id:
        return qs.none()
    return qs


def contract_get_selector(company: Company, uuid: UUID | str) -> Contract:
    """Busca um contrato específico pertencente ao tenant com totais anotados.

    Raises:
        ObjectNotFoundError: Se o contrato não for encontrado ou pertencer a outro tenant.
    """
    try:
        return (
            Contract.objects.for_tenant(company)
            .with_totals()
            .prefetch_related(
                Prefetch(
                    "addendums",
                    queryset=ContractAddendum.objects.for_tenant(company),
                )
            )
            .get(uuid=uuid)
        )
    except (Contract.DoesNotExist, ValueError, ValidationError) as e:
        raise ObjectNotFoundError(detail="Contrato não encontrado.") from e


def contract_pending_count_selector(
    company: Company,
    wedding_id: UUID | str | Wedding | None = None,
) -> int:
    """Retorna a contagem de contratos pendentes de assinatura para o tenant."""
    qs = Contract.objects.for_tenant(company).by_status(Contract.StatusChoices.PENDING)
    if wedding_id:
        qs = qs.for_wedding(wedding_id)
    return qs.count()


def contract_consolidated_total_selector(
    company: Company,
    contract: Contract,
) -> Decimal:
    """Calcula o valor efetivo do contrato (face + aditivos SIGNED).

    SSOT de valor formalizado: somente aditivos SIGNED compõem o total.
    Aditivos PENDING são expectativa futura (ver `addendums_pending_total`
    em `with_totals()`) e CANCELED nunca compõem.
    """
    validate_tenant_ownership(
        company,
        contract,
        detail="Contrato não encontrado ou acesso negado.",
        code="contract_not_found_or_denied",
    )
    addendums_sum = (
        contract.addendums.for_tenant(company)
        .filter(status=ContractAddendum.StatusChoices.SIGNED)
        .aggregate(total=Sum("amount"))["total"]
    )
    return (contract.total_amount or Decimal("0.00")) + (
        addendums_sum or Decimal("0.00")
    )


def contract_detail_aggregate_selector(
    *,
    company: Company,
    contract_uuid: UUID | str,
) -> dict[str, Any]:
    """Busca o contrato com totais anotados, seus itens associados e termos aditivos.

    Raises:
        ObjectNotFoundError: Se o contrato não for encontrado ou pertencer a outro tenant.
    """
    ctx: Any = (
        tenant_context(company)
        if get_current_tenant_id() is None and not is_tenant_bypass_active()
        else nullcontext()
    )
    try:
        with ctx:
            qs = (
                Contract.objects.for_tenant(company)
                .with_totals()
                .select_related("wedding", "supplier", "client")
                .prefetch_related(
                    Prefetch(
                        "addendums",
                        queryset=ContractAddendum.objects.for_tenant(company),
                    ),
                    "items",
                )
            )
            contract = qs.get(uuid=contract_uuid)
            items_list = list(contract.items.all())
            addendums_list = list(contract.addendums.all())
    except (Contract.DoesNotExist, ValueError, ValidationError) as e:
        raise ObjectNotFoundError(detail="Contrato não encontrado.") from e

    return {
        "contract": contract,
        "items": items_list,
        "addendums": addendums_list,
    }


def contract_addendum_list_selector(
    company: Company,
    contract_uuid: UUID | str,
) -> ContractAddendumQuerySet:
    """Lista todos os termos aditivos pertencentes a um contrato."""
    return (
        ContractAddendum.objects.for_tenant(company)
        .filter(contract__uuid=contract_uuid)
        .select_related("contract")
        .order_by("-created_at")
    )


def contract_addendum_get_selector(
    company: Company,
    contract_uuid: UUID | str,
    addendum_uuid: UUID | str,
) -> ContractAddendum:
    """Busca um termo aditivo específico validando posse e pertinência ao contrato.

    Raises:
        ObjectNotFoundError: Se o aditivo não existir ou pertencer a outro tenant/contrato.
    """
    try:
        addendum: ContractAddendum = (
            ContractAddendum.objects.for_tenant(company)
            .select_related("contract")
            .get(uuid=addendum_uuid, contract__uuid=contract_uuid)
        )
        return addendum
    except (ContractAddendum.DoesNotExist, ValueError, ValidationError) as e:
        raise ObjectNotFoundError(detail="Termo aditivo não encontrado.") from e
