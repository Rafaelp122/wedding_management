from __future__ import annotations

import logging
from typing import TYPE_CHECKING, cast
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.core.exceptions import (
    BusinessRuleViolation,
    DomainIntegrityError,
)
from apps.logistics.models import SupplyItem
from apps.logistics.schemas import ItemIn, ItemPatchIn
from apps.tenants.context import require_current_tenant_id
from apps.tenants.shortcuts import (
    resolve_tenant_resource,
    validate_current_tenant_ownership,
)


if TYPE_CHECKING:
    from apps.contracts.models import Contract
    from apps.weddings.models import Wedding

logger = logging.getLogger(__name__)


class ItemService:
    """
    Camada de serviço para gestão de itens de logística.
    Garante a integridade entre contratos e casamentos em operações de escrita.
    """

    @staticmethod
    def _validate_item_ownership(instance: SupplyItem) -> None:
        """Valida se o item pertence ao tenant ativo no contexto."""
        validate_current_tenant_ownership(
            instance,
            detail="Item de logística não encontrado ou acesso negado.",
            code="item_not_found_or_denied",
        )

    @staticmethod
    def _resolve_wedding(
        wedding_input: UUID | str | Wedding | None,
    ) -> Wedding | None:
        """
        Resolve um casamento garantindo o isolamento multitenant pelo contexto ativo.

        Aceita uma instância de Wedding, UUID ou string identificadora.

        Raises:
            ObjectNotFoundError: Se o casamento não for encontrado para o tenant.
        """
        if not wedding_input:
            return None

        from django.apps import apps

        wedding_model = apps.get_model("weddings", "Wedding")

        return cast(
            "Wedding | None",
            resolve_tenant_resource(
                wedding_model,
                wedding_input,
                detail="Casamento não encontrado ou acesso negado.",
                code="wedding_not_found_or_denied",
            ),
        )

    @staticmethod
    def _resolve_contract(
        contract_input: UUID | str | Contract | None,
    ) -> Contract | None:
        """
        Resolve um contrato garantindo o isolamento multitenant pelo contexto ativo.

        Aceita uma instância de Contract, UUID ou string identificadora.

        Raises:
            ObjectNotFoundError: Se o contrato não for encontrado para o tenant.
        """
        if not contract_input:
            return None

        from django.apps import apps

        contract_model = apps.get_model("contracts", "Contract")

        return cast(
            "Contract | None",
            resolve_tenant_resource(
                contract_model,
                contract_input,
                detail="Contrato inválido ou acesso negado.",
                code="contract_not_found_or_denied",
            ),
        )

    @staticmethod
    @transaction.atomic
    def create(payload: ItemIn) -> SupplyItem:
        """
        Cria um novo item de logística associado ao tenant ativo.

        Garante que o item esteja vinculado a um casamento válido e,
        se houver contrato associado, valida a correspondência do
        casamento com o do contrato.

        Raises:
            TenantContextMissingError: Se não houver contexto de tenant ativo.
            DomainIntegrityError: Se o casamento do item não coincidir
                com o casamento do contrato informado.
            BusinessRuleViolation: Se nem o casamento nem o contrato
                forem informados.
        """
        tenant_id = require_current_tenant_id()
        logger.info(f"Iniciando criação de Item para company_id={tenant_id}")

        data = payload.model_dump(exclude_unset=True)

        wedding_input = data.pop("wedding", None)

        # 2. Tratamento de contrato
        contract_input = data.pop("contract", None)
        contract = ItemService._resolve_contract(contract_input)

        wedding: Wedding | None = None
        if contract:
            wedding = contract.wedding
            if wedding_input:
                resolved_wedding = ItemService._resolve_wedding(wedding_input)
                if resolved_wedding:
                    wedding = resolved_wedding
        else:
            wedding = ItemService._resolve_wedding(wedding_input)

        # 3. Instanciação
        if wedding is None:
            raise BusinessRuleViolation(
                detail="É necessário informar um casamento ou um contrato vinculado.",
                code="item_missing_wedding",
            )

        item = SupplyItem(wedding=wedding, contract=contract, **data)
        try:
            item.save()
        except ValidationError as exc:
            if "contract" in getattr(exc, "message_dict", {}):
                raise DomainIntegrityError(
                    detail=(
                        "O wedding informado não corresponde ao wedding do contrato."
                    ),
                    code="item_contract_wedding_mismatch",
                ) from exc
            raise

        logger.info(f"Item criado com sucesso: uuid={item.uuid}")
        return item

    @staticmethod
    @transaction.atomic
    def update(instance: SupplyItem, payload: ItemPatchIn) -> SupplyItem:
        """
        Atualiza os dados de um item de logística existente.

        Valida a propriedade do tenant antes da alteração e garante
        que o contrato informado pertença ao mesmo casamento do item.

        Raises:
            DomainIntegrityError: Se o novo contrato informado não pertencer
                ao casamento do item.
            ObjectNotFoundError: Se o item não pertencer ao tenant.
        """
        ItemService._validate_item_ownership(instance)
        logger.info(
            f"Atualizando Item uuid={instance.uuid} por company_id={instance.company_id}"
        )

        updated_fields: set[str] = set()

        data = payload.model_dump(exclude_unset=True)

        if "contract" in data:
            contract_input = data.pop("contract")
            contract = ItemService._resolve_contract(contract_input)
            if contract:
                instance.assign_contract(contract)
            else:
                instance.detach_contract()
            updated_fields.add("contract")

        status_input = data.pop("acquisition_status", None)
        if status_input is not None and status_input != instance.acquisition_status:
            instance.transition_to(status_input)
            updated_fields.add("acquisition_status")

        procurement_input = data.pop("procurement_status", None)
        if (
            procurement_input is not None
            and procurement_input != instance.procurement_status
        ):
            instance.transition_procurement(procurement_input)
            updated_fields.add("procurement_status")

        for field, value in data.items():
            setattr(instance, field, value)
            updated_fields.add(field)

        if updated_fields:
            updated_fields.add("updated_at")
            try:
                instance.save(update_fields=list(updated_fields))
            except ValidationError as e:
                detail = "; ".join(e.messages) if hasattr(e, "messages") else str(e)
                raise BusinessRuleViolation(
                    detail=detail,
                    code="supply_item_validation_error",
                ) from e

        logger.info(f"Item uuid={instance.uuid} atualizado com sucesso.")
        return instance

    @staticmethod
    @transaction.atomic
    def delete(instance: SupplyItem) -> None:
        """
        Remove um item de logística do banco de dados.

        Verifica a propriedade do tenant antes de efetuar a exclusão.

        Raises:
            ObjectNotFoundError: Se o item não pertencer ao tenant.
        """
        ItemService._validate_item_ownership(instance)
        company_id = instance.company_id
        logger.info(
            f"Tentativa de deleção do Item uuid={instance.uuid} por "
            f"company_id={company_id}"
        )

        instance.delete()
        logger.warning(
            f"Item uuid={instance.uuid} DESTRUÍDO por company_id={company_id}"
        )

    @staticmethod
    @transaction.atomic
    def transition_status(instance: SupplyItem, new_status: str) -> SupplyItem:
        """
        Realiza a transição do status de aquisição de um item.

        Valida as regras de transição e a propriedade do tenant.

        Raises:
            BusinessRuleViolation: Se a transição de status for inválida
                segundo as regras de validação do modelo.
            ObjectNotFoundError: Se o item não pertencer ao tenant.
        """
        ItemService._validate_item_ownership(instance)
        logger.info(
            f"Transição de status do Item uuid={instance.uuid}: "
            f"{instance.acquisition_status} -> {new_status}"
        )

        instance.transition_to(new_status)
        try:
            instance.save(update_fields=["acquisition_status", "updated_at"])
        except ValidationError as e:
            raise BusinessRuleViolation(
                detail="; ".join(e.messages),
                code="item_invalid_status_transition",
            ) from e

        logger.info(f"Item uuid={instance.uuid} transitado para '{new_status}'.")
        return instance

    @staticmethod
    @transaction.atomic
    def start(instance: SupplyItem) -> SupplyItem:
        """Inicia a aquisição/execução do item, transitando para EM ANDAMENTO.

        Raises:
            BusinessRuleViolation: Se a transição for inválida.
            ObjectNotFoundError: Se o item não pertencer ao tenant.
        """
        ItemService._validate_item_ownership(instance)
        instance.start()
        try:
            instance.save(update_fields=["acquisition_status", "updated_at"])
        except ValidationError as e:
            raise BusinessRuleViolation(
                detail="; ".join(e.messages) if hasattr(e, "messages") else str(e),
                code="item_invalid_status_transition",
            ) from e
        return instance

    @staticmethod
    @transaction.atomic
    def complete(instance: SupplyItem) -> SupplyItem:
        """Conclui a aquisição do item, transitando para CONCLUÍDO.

        Raises:
            BusinessRuleViolation: Se a transição for inválida.
            ObjectNotFoundError: Se o item não pertencer ao tenant.
        """
        ItemService._validate_item_ownership(instance)
        instance.complete()
        try:
            instance.save(update_fields=["acquisition_status", "updated_at"])
        except ValidationError as e:
            raise BusinessRuleViolation(
                detail="; ".join(e.messages) if hasattr(e, "messages") else str(e),
                code="item_invalid_status_transition",
            ) from e
        return instance

    @staticmethod
    @transaction.atomic
    def reopen(instance: SupplyItem) -> SupplyItem:
        """Reabre um item concluído, transitando de volta para EM ANDAMENTO.

        Raises:
            BusinessRuleViolation: Se a transição for inválida.
            ObjectNotFoundError: Se o item não pertencer ao tenant.
        """
        ItemService._validate_item_ownership(instance)
        instance.reopen()
        try:
            instance.save(update_fields=["acquisition_status", "updated_at"])
        except ValidationError as e:
            raise BusinessRuleViolation(
                detail="; ".join(e.messages) if hasattr(e, "messages") else str(e),
                code="item_invalid_status_transition",
            ) from e
        return instance

    @staticmethod
    @transaction.atomic
    def revert_to_pending(instance: SupplyItem) -> SupplyItem:
        """Reverte o item em andamento de volta para PENDENTE.

        Raises:
            BusinessRuleViolation: Se a transição for inválida.
            ObjectNotFoundError: Se o item não pertencer ao tenant.
        """
        ItemService._validate_item_ownership(instance)
        instance.revert_to_pending()
        try:
            instance.save(update_fields=["acquisition_status", "updated_at"])
        except ValidationError as e:
            raise BusinessRuleViolation(
                detail="; ".join(e.messages) if hasattr(e, "messages") else str(e),
                code="item_invalid_status_transition",
            ) from e
        return instance

    @staticmethod
    @transaction.atomic
    def discard(instance: SupplyItem, reason: str) -> SupplyItem:
        """Descarta o item do escopo registrando compulsoriamente a justificativa (RF-15)."""
        ItemService._validate_item_ownership(instance)
        instance.discard(reason)
        instance.save(update_fields=["scope_status", "rejection_reason", "updated_at"])
        logger.info(f"Item uuid={instance.uuid} descartado com motivo: {reason}")
        return instance

    @staticmethod
    @transaction.atomic
    def include(instance: SupplyItem) -> SupplyItem:
        """Reintegra o item ao escopo aprovado do evento."""
        ItemService._validate_item_ownership(instance)
        instance.include()
        instance.save(update_fields=["scope_status", "rejection_reason", "updated_at"])
        logger.info(f"Item uuid={instance.uuid} reintegrado ao escopo com sucesso.")
        return instance

    @staticmethod
    @transaction.atomic
    def deliver(instance: SupplyItem) -> SupplyItem:
        """Registra a conferência física e entrega do material no local (RF-15)."""
        ItemService._validate_item_ownership(instance)
        instance.mark_as_delivered()
        instance.save(update_fields=["delivery_status", "updated_at"])
        logger.info(f"Item uuid={instance.uuid} marcado como entregue na portaria.")
        return instance

    @staticmethod
    @transaction.atomic
    def mark_returned(instance: SupplyItem) -> SupplyItem:
        """Registra a devolução física do material após o evento."""
        ItemService._validate_item_ownership(instance)
        instance.mark_as_returned()
        instance.save(update_fields=["delivery_status", "updated_at"])
        logger.info(f"Item uuid={instance.uuid} marcado como devolvido pós-evento.")
        return instance

    @staticmethod
    @transaction.atomic
    def transition_procurement(
        instance: SupplyItem, procurement_status: str
    ) -> SupplyItem:
        """Atualiza o estágio de cotação/contratação do item (A_COTAR/EM_NEGOCIACAO/CONTRATADO)."""
        ItemService._validate_item_ownership(instance)
        instance.transition_procurement(procurement_status)
        try:
            instance.save(update_fields=["procurement_status", "updated_at"])
        except ValidationError as e:
            detail = "; ".join(e.messages) if hasattr(e, "messages") else str(e)
            raise BusinessRuleViolation(
                detail=detail,
                code="supply_item_invalid_procurement_status",
            ) from e
        logger.info(
            f"Item uuid={instance.uuid} cotação atualizada para '{procurement_status}'."
        )
        return instance
