"""Serviços de escrita do domínio de Fornecedores (apps.suppliers)."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from django.db import transaction
from django.db.models import ProtectedError

from apps.core.exceptions import BusinessRuleViolation
from apps.suppliers.models import Supplier
from apps.tenants.context import get_current_tenant_id, require_current_tenant_id
from apps.tenants.shortcuts import validate_current_tenant_ownership


if TYPE_CHECKING:
    from apps.suppliers.schemas import SupplierIn, SupplierPatchIn

logger = logging.getLogger(__name__)


class SupplierService:
    """Camada de serviço para gestão de fornecedores.

    Centraliza a lógica de catálogo transversal à Company (RF09).
    Garante auditoria, validação estrita via Model e tratamento de integridade
    referencial para operações de escrita.
    """

    @staticmethod
    @transaction.atomic
    def create(payload: SupplierIn) -> Supplier:
        """Cria um novo fornecedor para o tenant ativo.

        Aplica as validações do modelo ao salvar.

        Raises:
            TenantContextMissingError: Se não houver contexto de tenant ativo.
        """
        tenant_id = require_current_tenant_id()
        logger.info("Iniciando criação de Fornecedor para company_id=%s", tenant_id)

        data = payload.model_dump(exclude_unset=True)

        supplier = Supplier(**data)

        # Validação Estrita no Model (BaseModel.full_clean no save)
        supplier.save()

        logger.info("Fornecedor criado com sucesso: uuid=%s", supplier.uuid)
        return supplier

    @staticmethod
    @transaction.atomic
    def update(instance: Supplier, payload: SupplierPatchIn) -> Supplier:
        """Atualiza os dados de um fornecedor existente.

        Valida a propriedade do tenant ativo antes de aplicar e salvar as alterações.

        Raises:
            ObjectNotFoundError: Se o fornecedor não pertencer ao tenant ativo ou
                não houver contexto de tenant ativo.
        """
        validate_current_tenant_ownership(
            instance,
            detail="Fornecedor não encontrado ou acesso negado.",
            code="supplier_not_found_or_denied",
        )
        tenant_id = get_current_tenant_id() or instance.company_id
        logger.info(
            "Atualizando Fornecedor uuid=%s por company_id=%s",
            instance.uuid,
            tenant_id,
        )

        updated_fields: set[str] = set()
        data = payload.model_dump(exclude_unset=True)

        if "is_active" in data:
            is_active = data.pop("is_active")
            if is_active:
                instance.activate()
            else:
                instance.deactivate()
            updated_fields.add("is_active")

        for field, value in data.items():
            setattr(instance, field, value)
            updated_fields.add(field)

        if updated_fields:
            updated_fields.add("updated_at")
            instance.save(update_fields=list(updated_fields))

        logger.info("Fornecedor uuid=%s atualizado com sucesso.", instance.uuid)
        return instance

    @staticmethod
    @transaction.atomic
    def delete(instance: Supplier) -> None:
        """Remove um fornecedor do banco de dados.

        Valida a propriedade do tenant ativo antes da exclusão.

        Raises:
            ObjectNotFoundError: Se o fornecedor não pertencer ao tenant ativo ou
                não houver contexto de tenant ativo.
        """
        validate_current_tenant_ownership(
            instance,
            detail="Fornecedor não encontrado ou acesso negado.",
            code="supplier_not_found_or_denied",
        )
        tenant_id = get_current_tenant_id() or instance.company_id
        logger.info(
            "Tentativa de deleção do Fornecedor uuid=%s pela company_id=%s",
            instance.uuid,
            tenant_id,
        )

        try:
            instance.delete()
        except ProtectedError as e:
            raise BusinessRuleViolation(
                detail=(
                    "Não é possível excluir um fornecedor com contratos vinculados. "
                    "Inative o fornecedor para impedir novos vínculos preservando o histórico."
                ),
                code="supplier_has_contracts",
            ) from e
        logger.warning(
            "Fornecedor uuid=%s DESTRUÍDO pela company_id=%s",
            instance.uuid,
            tenant_id,
        )
