"""
Serviço de domínio para orquestração de Termos Aditivos de Contratos (ContractAddendum).

Responsabilidade: Mutação atômica, validação de posse multitenant, integração síncrona
com o domínio de Finanças e despacho de eventos de domínio pós-commit (RFC-001, ADR-030, ADR-031).
"""

from __future__ import annotations

import logging
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.contracts.models import Contract, ContractAddendum
from apps.contracts.schemas.contract_addendum import (
    ContractAddendumIn,
    ContractAddendumSignIn,
)
from apps.contracts.services.contract_service import (
    ContractService,
    _schedule_storage_delete,
)
from apps.core.exceptions import (
    BusinessRuleViolation,
    DomainIntegrityError,
)
from apps.finances.interfaces import add_expense_adjustment_from_addendum
from apps.tenants.context import require_current_tenant_id
from apps.tenants.shortcuts import resolve_tenant_resource


logger = logging.getLogger(__name__)


class ContractAddendumService:
    """Camada de serviço para gestão e orquestração de Termos Aditivos."""

    @staticmethod
    @transaction.atomic
    def create(
        contract_id: UUID | str,
        payload: ContractAddendumIn,
    ) -> ContractAddendum:
        """Cria um novo termo aditivo vinculado ao contrato especificado.

        Raises:
            TenantContextMissingError: Se não houver contexto de tenant ativo.
            ObjectNotFoundError: Se o contrato não existir ou pertencer a outro tenant.
            BusinessRuleViolation: Se ocorrer falha de validação de modelo.
        """
        tenant_id = require_current_tenant_id()
        contract = resolve_tenant_resource(
            Contract,
            contract_id,
            detail="Contrato inválido ou acesso negado.",
            code="contract_not_found_or_denied",
        )

        pdf_file_key = (
            ContractService.validate_storage_key(payload.pdf_file_key)
            if payload.pdf_file_key is not None
            else None
        )

        addendum = ContractAddendum(
            wedding=contract.wedding,
            contract=contract,
            amount=payload.amount,
            justification=payload.justification,
            signed_date=payload.signed_date,
            pdf_file=pdf_file_key,
            status=ContractAddendum.StatusChoices.PENDING,
        )

        try:
            addendum.save()
        except ValidationError as e:
            detail = "; ".join(e.messages) if hasattr(e, "messages") else str(e)
            raise BusinessRuleViolation(
                detail=detail,
                code="addendum_validation_error",
            ) from e

        logger.info(
            "Termo aditivo uuid=%s criado para o contrato uuid=%s (empresa %s)",
            addendum.uuid,
            contract.uuid,
            tenant_id,
        )
        return addendum

    @staticmethod
    @transaction.atomic
    def sign(
        contract_id: UUID | str,
        addendum_id: UUID | str,
        payload: ContractAddendumSignIn | None = None,
    ) -> ContractAddendum:
        """Formaliza a assinatura de um termo aditivo e atualiza finanças.

        Funciona tanto para contratos de fornecedores quanto para contratos de assessoria.
        Enfileira tarefa reativa assíncrona pós-commit (ADR-017).

        Raises:
            TenantContextMissingError: Se não houver contexto de tenant ativo.
            ObjectNotFoundError: Se contrato ou aditivo não existir ou pertencer a outro tenant.
            DomainIntegrityError: Se o aditivo não pertencer ao contrato especificado.
            BusinessRuleViolation: Se ocorrer falha ao validar ou salvar o aditivo.
        """
        contract = resolve_tenant_resource(
            Contract,
            contract_id,
            detail="Contrato inválido ou acesso negado.",
            code="contract_not_found_or_denied",
        )

        addendum = resolve_tenant_resource(
            ContractAddendum,
            addendum_id,
            detail="Termo aditivo não encontrado ou acesso negado.",
            code="contract_addendum_not_found_or_denied",
        )

        if addendum.contract_id != contract.id:
            raise DomainIntegrityError(
                detail="O termo aditivo informado não pertence ao contrato especificado.",
                code="addendum_contract_mismatch",
            )

        signed_date = payload.signed_date if payload else None
        addendum.sign(signed_date=signed_date)

        try:
            addendum.save()
        except ValidationError as e:
            detail = "; ".join(e.messages) if hasattr(e, "messages") else str(e)
            raise BusinessRuleViolation(
                detail=detail,
                code="addendum_sign_validation_error",
            ) from e

        # 1. Integração síncrona com o domínio de Finanças (ADR-031)
        add_expense_adjustment_from_addendum(
            contract_uuid=contract.uuid,
            addendum_amount=addendum.amount,
        )

        # 2. Despacho reativo e assíncrono pós-commit (EDA / RFC-001 / ADR-017)
        from apps.contracts.tasks import on_contract_addendum_signed_task

        company_id = require_current_tenant_id()
        contract_uuid_str = str(contract.uuid)
        addendum_uuid_str = str(addendum.uuid)
        addendum_amount_str = str(addendum.amount)
        transaction.on_commit(
            lambda: on_contract_addendum_signed_task.enqueue(
                company_id,
                contract_uuid_str,
                addendum_uuid_str,
                addendum_amount_str,
            )
        )

        logger.info(
            "Termo aditivo uuid=%s assinado com sucesso para contrato uuid=%s (valor: %s)",
            addendum.uuid,
            contract.uuid,
            addendum.amount,
        )
        return addendum

    @staticmethod
    @transaction.atomic
    def cancel(
        contract_id: UUID | str,
        addendum_id: UUID | str,
    ) -> ContractAddendum:
        """Cancela um termo aditivo previamente registrado.

        Raises:
            ObjectNotFoundError: Se contrato ou aditivo não existir ou pertencer a outro tenant.
            DomainIntegrityError: Se o aditivo não pertencer ao contrato especificado.
        """
        contract = resolve_tenant_resource(
            Contract,
            contract_id,
            detail="Contrato inválido ou acesso negado.",
            code="contract_not_found_or_denied",
        )
        addendum = resolve_tenant_resource(
            ContractAddendum,
            addendum_id,
            detail="Termo aditivo não encontrado ou acesso negado.",
            code="contract_addendum_not_found_or_denied",
        )
        if addendum.contract_id != contract.id:
            raise DomainIntegrityError(
                detail="O termo aditivo informado não pertence ao contrato especificado.",
                code="addendum_contract_mismatch",
            )
        addendum.cancel()
        try:
            addendum.save()
        except ValidationError as e:
            detail = "; ".join(e.messages) if hasattr(e, "messages") else str(e)
            raise BusinessRuleViolation(
                detail=detail,
                code="addendum_cancel_validation_error",
            ) from e
        return addendum

    @staticmethod
    @transaction.atomic
    def delete(
        contract_id: UUID | str,
        addendum_id: UUID | str,
    ) -> None:
        """Exclui um termo aditivo pendente do banco de dados.

        Raises:
            ObjectNotFoundError: Se contrato ou aditivo não existir ou pertencer a outro tenant.
            DomainIntegrityError: Se o aditivo não pertencer ao contrato informado.
            BusinessRuleViolation: Se tentar excluir um aditivo já assinado.
        """
        contract = resolve_tenant_resource(
            Contract,
            contract_id,
            detail="Contrato inválido ou acesso negado.",
            code="contract_not_found_or_denied",
        )
        addendum = resolve_tenant_resource(
            ContractAddendum,
            addendum_id,
            detail="Termo aditivo não encontrado ou acesso negado.",
            code="contract_addendum_not_found_or_denied",
        )
        if addendum.contract_id != contract.id:
            raise DomainIntegrityError(
                detail="O termo aditivo informado não pertence ao contrato especificado.",
                code="addendum_contract_mismatch",
            )
        if addendum.status == ContractAddendum.StatusChoices.SIGNED:
            raise BusinessRuleViolation(
                detail="Não é possível excluir um termo aditivo já assinado.",
                code="cannot_delete_signed_addendum",
            )
        old_storage = addendum.pdf_file.storage if addendum.pdf_file else None
        old_name = addendum.pdf_file.name if addendum.pdf_file else None
        addendum.delete()
        if old_storage is not None and old_name:
            _schedule_storage_delete(old_storage, old_name)
