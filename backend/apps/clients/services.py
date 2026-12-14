"""
Serviços de mutação para o domínio de clientes (CQRS).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import ProtectedError

from apps.clients.models import Client
from apps.core.exceptions import BusinessRuleViolation, DomainIntegrityError
from apps.tenants.context import get_current_tenant_id, require_current_tenant_id
from apps.tenants.shortcuts import validate_current_tenant_ownership


if TYPE_CHECKING:
    from apps.clients.schemas import ClientIn, ClientPatchIn

logger = logging.getLogger(__name__)


class ClientService:
    """
    Serviço que encapsula as mutações do ciclo de vida de clientes.
    """

    @staticmethod
    @transaction.atomic
    def create(payload: ClientIn) -> Client:
        """
        Cria e persiste um novo cliente associado ao tenant ativo.

        Raises:
            TenantContextMissingError: Se não houver tenant ativo no contexto.
            BusinessRuleViolation: Se houver violação de validação nos dados do cliente.
        """
        tenant_id = require_current_tenant_id()
        logger.info("Criando cliente para company_id=%s", tenant_id)
        client = Client(
            name=payload.name,
            cpf=payload.cpf,
            email=payload.email,
            phone=payload.phone,
            notes=payload.notes,
        )
        try:
            client.save()
        except DjangoValidationError as exc:
            logger.warning(
                "Erro de validação ao criar cliente para company_id=%s: %s",
                tenant_id,
                exc,
            )
            detail = "; ".join(exc.messages) if exc.messages else str(exc)
            raise BusinessRuleViolation(
                detail=detail,
                code="client_validation_error",
            ) from exc

        return client

    @staticmethod
    @transaction.atomic
    def update(instance: Client, payload: ClientPatchIn) -> Client:
        """
        Atualiza os dados cadastrais de um cliente existente do tenant ativo.

        Raises:
            ObjectNotFoundError: Se o cliente não pertencer ao tenant ativo ou
                não houver contexto de tenant ativo.
            BusinessRuleViolation: Se os dados informados violarem regras de validação.
        """
        validate_current_tenant_ownership(instance)

        instance.update_contact_info(
            name=payload.name,
            cpf=payload.cpf,
            email=payload.email,
            phone=payload.phone,
            notes=payload.notes,
        )
        try:
            instance.save()
        except DjangoValidationError as exc:
            logger.warning(
                f"Erro de validação ao atualizar cliente uuid={instance.uuid}: {exc}"
            )
            detail = "; ".join(exc.messages) if exc.messages else str(exc)
            raise BusinessRuleViolation(
                detail=detail,
                code="client_validation_error",
            ) from exc

        return instance

    @staticmethod
    @transaction.atomic
    def delete(instance: Client) -> None:
        """
        Remove com segurança um cliente pertencente ao tenant ativo.

        Raises:
            ObjectNotFoundError: Se o cliente não pertencer ao tenant ativo ou
                não houver contexto de tenant ativo.
            DomainIntegrityError: Se o cliente estiver protegido por vínculos ativos
                (como participações em casamentos).
        """
        validate_current_tenant_ownership(instance)
        tenant_id = get_current_tenant_id() or instance.company_id

        try:
            instance.delete()
            logger.info(
                "Cliente uuid=%s removido com sucesso pela company_id=%s",
                instance.uuid,
                tenant_id,
            )
        except ProtectedError as exc:
            logger.exception(
                "Falha de integridade: Cliente uuid=%s protegido por vínculos.",
                instance.uuid,
            )
            raise DomainIntegrityError(
                detail="Não é possível excluir este cliente pois ele está vinculado "
                "como participante em casamentos.",
                code="client_protected_error",
            ) from exc
