"""
Seletores de leitura e agregação do Bounded Context de Contratos (apps.contracts).
"""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db.models import Prefetch, Sum

from apps.contracts.managers import ContractAddendumQuerySet, ContractQuerySet
from apps.contracts.models import Contract, ContractAddendum
from apps.core.exceptions import ObjectNotFoundError
from apps.tenants.context import (
    get_current_tenant_id,
    is_tenant_bypass_active,
)
from apps.tenants.shortcuts import validate_current_tenant_ownership


if TYPE_CHECKING:
    from apps.weddings.models import Wedding


def contract_queryset_for_tenant() -> ContractQuerySet:
    """Retorna o QuerySet de contratos escopado ao tenant ativo para prefetch seguro."""
    return Contract.objects.all()


def contract_list_selector(
    wedding_id: UUID | str | None = None,
    status: str | None = None,
    contract_type: str | None = None,
    supplier_id: UUID | str | None = None,
    client_id: UUID | str | None = None,
    parent_id: UUID | str | None = None,
) -> ContractQuerySet:
    """Lista os contratos pertencentes ao tenant ativo com filtros aplicados.

    Retorna o QuerySet anotado com totais e dados consolidados evitando N+1.
    """
    if get_current_tenant_id() is None and not is_tenant_bypass_active():
        return Contract.objects.none()
    qs = Contract.objects.with_totals().prefetch_related(
        Prefetch(
            "addendums",
            queryset=ContractAddendum.objects.all(),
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


def contract_get_selector(uuid: UUID | str) -> Contract:
    """Busca um contrato específico pertencente ao tenant ativo com totais anotados.

    Raises:
        ObjectNotFoundError: Se o contrato não for encontrado, pertencer a outro tenant
            ou não houver contexto de tenant ativo.
    """
    if get_current_tenant_id() is None and not is_tenant_bypass_active():
        raise ObjectNotFoundError(detail="Contrato não encontrado.")
    try:
        return (
            Contract.objects.with_totals()
            .prefetch_related(
                Prefetch(
                    "addendums",
                    queryset=ContractAddendum.objects.all(),
                )
            )
            .get(uuid=uuid)
        )
    except (Contract.DoesNotExist, ValueError, ValidationError) as e:
        raise ObjectNotFoundError(detail="Contrato não encontrado.") from e


def contract_pending_count_selector(
    wedding_id: UUID | str | Wedding | None = None,
) -> int:
    """Retorna a contagem de contratos pendentes de assinatura para o tenant ativo."""
    if get_current_tenant_id() is None and not is_tenant_bypass_active():
        return 0
    qs = Contract.objects.by_status(Contract.StatusChoices.PENDING)
    if wedding_id:
        qs = qs.for_wedding(wedding_id)
    return qs.count()


def contract_consolidated_total_selector(
    contract: Contract,
) -> Decimal:
    """Calcula o valor efetivo do contrato (face + aditivos SIGNED).

    SSOT de valor formalizado: somente aditivos SIGNED compõem o total.
    Aditivos PENDING são expectativa futura (ver `addendums_pending_total`
    em `with_totals()`) e CANCELED nunca compõem.
    """
    validate_current_tenant_ownership(
        contract,
        detail="Contrato não encontrado ou acesso negado.",
        code="contract_not_found_or_denied",
    )
    addendums_sum = contract.addendums.filter(
        status=ContractAddendum.StatusChoices.SIGNED
    ).aggregate(total=Sum("amount"))["total"]
    return (contract.total_amount or Decimal("0.00")) + (
        addendums_sum or Decimal("0.00")
    )


def contract_detail_aggregate_selector(
    *,
    contract_uuid: UUID | str,
) -> dict[str, Any]:
    """Busca o contrato com totais anotados, seus itens associados e termos aditivos.

    Raises:
        ObjectNotFoundError: Se o contrato não for encontrado, pertencer a outro tenant
            ou não houver contexto de tenant ativo.
    """
    if get_current_tenant_id() is None and not is_tenant_bypass_active():
        raise ObjectNotFoundError(detail="Contrato não encontrado.")
    try:
        qs = (
            Contract.objects.with_totals()
            .select_related("wedding", "supplier", "client")
            .prefetch_related(
                Prefetch(
                    "addendums",
                    queryset=ContractAddendum.objects.all(),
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
    contract_uuid: UUID | str,
) -> ContractAddendumQuerySet:
    """Lista todos os termos aditivos pertencentes a um contrato."""
    if get_current_tenant_id() is None and not is_tenant_bypass_active():
        return ContractAddendum.objects.none()
    return (
        ContractAddendum.objects.filter(contract__uuid=contract_uuid)
        .select_related("contract")
        .order_by("-created_at")
    )


def contract_addendum_get_selector(
    contract_uuid: UUID | str,
    addendum_uuid: UUID | str,
) -> ContractAddendum:
    """Busca um termo aditivo específico validando posse e pertinência ao contrato.

    Raises:
        ObjectNotFoundError: Se o aditivo não existir, pertencer a outro tenant/contrato
            ou não houver contexto de tenant ativo.
    """
    if get_current_tenant_id() is None and not is_tenant_bypass_active():
        raise ObjectNotFoundError(detail="Termo aditivo não encontrado.")
    try:
        addendum: ContractAddendum = ContractAddendum.objects.select_related(
            "contract"
        ).get(uuid=addendum_uuid, contract__uuid=contract_uuid)
        return addendum
    except (ContractAddendum.DoesNotExist, ValueError, ValidationError) as e:
        raise ObjectNotFoundError(detail="Termo aditivo não encontrado.") from e
