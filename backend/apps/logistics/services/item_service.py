from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, cast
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
    get_object_or_404_scoped,
    resolve_tenant_resource,
    validate_current_tenant_ownership,
)


if TYPE_CHECKING:
    from apps.contracts.models import Contract
    from apps.finances.models import Expense
    from apps.suppliers.models import Supplier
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

        from apps.weddings.interfaces import get_wedding_for_company

        return get_wedding_for_company(wedding_uuid_or_id=wedding_input)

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

        # Lazy via apps.get_model para evitar ciclo apps.contracts <-> apps.logistics no Tach.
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
    def _resolve_expense(
        expense_input: UUID | str | Expense | None,
    ) -> Expense | None:
        """Resolve uma despesa garantindo o isolamento multitenant pelo contexto ativo.

        Raises:
            ObjectNotFoundError: Se a despesa não for encontrada para o tenant.
        """
        if not expense_input:
            return None

        # Lazy via apps.get_model para evitar ciclo finances -> contracts -> logistics no Tach.
        from django.apps import apps

        expense_model = apps.get_model("finances", "Expense")

        return cast(
            "Expense | None",
            resolve_tenant_resource(
                expense_model,
                expense_input,
                detail="Despesa inválida ou acesso negado.",
                code="expense_not_found_or_denied",
            ),
        )

    @staticmethod
    def _resolve_supplier(
        supplier_input: UUID | str | Supplier | None,
    ) -> Supplier | None:
        """Resolve um fornecedor garantindo o isolamento pelo tenant ativo."""
        if not supplier_input:
            return None

        from apps.suppliers.interfaces import get_supplier_for_company

        return get_supplier_for_company(supplier_uuid_or_id=supplier_input)

    @staticmethod
    def _resolve_create_wedding(
        wedding_input: Any,
        contract: Contract | None,
        expense: Expense | None,
    ) -> Wedding:
        """Resolve o casamento na criação priorizando input explícito e vínculos."""
        wedding: Wedding | None = (
            contract.wedding if contract else (expense.wedding if expense else None)
        )
        if wedding_input:
            resolved_wedding = ItemService._resolve_wedding(wedding_input)
            if resolved_wedding:
                wedding = resolved_wedding
        if wedding is None:
            raise BusinessRuleViolation(
                detail="É necessário informar um casamento, contrato ou despesa vinculada.",
                code="item_missing_wedding",
            )
        return wedding

    @staticmethod
    def _translate_create_validation_error(exc: ValidationError) -> Exception:
        """Converte ValidationError de criação em exceção de domínio explícita."""
        msg_dict = getattr(exc, "message_dict", {})
        if "contract" in msg_dict:
            return DomainIntegrityError(
                detail="O wedding informado não corresponde ao wedding do contrato.",
                code="item_contract_wedding_mismatch",
            )
        if "expense" in msg_dict:
            return DomainIntegrityError(
                detail="; ".join(msg_dict["expense"]),
                code="item_expense_wedding_mismatch",
            )
        if "estimated_unit_price" in msg_dict:
            return BusinessRuleViolation(
                detail="; ".join(msg_dict["estimated_unit_price"]),
                code="supply_item_validation_error",
            )
        return exc

    @staticmethod
    def _apply_relation_updates(
        instance: SupplyItem,
        data: dict[str, Any],
        updated_fields: set[str],
    ) -> None:
        """Aplica atualizações de contrato, despesa e fornecedor com exclusividade mútua."""
        has_contract = "contract" in data
        has_expense = "expense" in data
        contract_input = data.pop("contract", None)
        expense_input = data.pop("expense", None)
        has_supplier = "supplier" in data
        supplier_input = data.pop("supplier", None)

        if has_contract and has_expense and contract_input and expense_input:
            raise BusinessRuleViolation(
                detail=(
                    "Um item não pode estar vinculado simultaneamente a um "
                    "contrato e a uma despesa."
                ),
                code="item_multiple_financial_parents",
            )

        # Desvincula primeiro para permitir troca atômica contrato <-> despesa no mesmo PATCH
        if has_contract and not contract_input:
            instance.detach_contract()
            updated_fields.add("contract")
        if has_expense and not expense_input:
            instance.detach_expense()
            updated_fields.add("expense")

        if has_contract and contract_input:
            contract = ItemService._resolve_contract(contract_input)
            assert contract is not None  # noqa: S101
            instance.assign_contract(contract)
            updated_fields.update({"contract", "supplier"})

        if has_expense and expense_input:
            expense = ItemService._resolve_expense(expense_input)
            assert expense is not None  # noqa: S101
            instance.assign_expense(expense)
            updated_fields.add("expense")

        if has_supplier:
            instance.supplier = (
                None
                if instance.contract_id is not None
                else ItemService._resolve_supplier(supplier_input)
            )
            updated_fields.add("supplier")

    @staticmethod
    @transaction.atomic
    def create(payload: ItemIn) -> SupplyItem:
        """
        Cria um novo item de logística associado ao tenant ativo.

        Garante que o item esteja vinculado a um casamento válido, respeite a
        exclusividade mútua entre contrato e despesa avulsa e mantenha o
        fornecedor canônico via contrato quando houver contrato vinculado.

        Raises:
            TenantContextMissingError: Se não houver contexto de tenant ativo.
            DomainIntegrityError: Se o casamento divergir do contrato ou despesa.
            BusinessRuleViolation: Se faltar casamento/vínculo ou se contrato e
                despesa forem informados simultaneamente.
        """
        tenant_id = require_current_tenant_id()
        logger.info(f"Iniciando criação de Item para company_id={tenant_id}")

        data = payload.model_dump(exclude_unset=True)

        wedding_input = data.pop("wedding", None)
        contract_input = data.pop("contract", None)
        expense_input = data.pop("expense", None)
        supplier_input = data.pop("supplier", None)

        if contract_input and expense_input:
            raise BusinessRuleViolation(
                detail=(
                    "Um item não pode estar vinculado simultaneamente a um "
                    "contrato e a uma despesa."
                ),
                code="item_multiple_financial_parents",
            )

        contract = ItemService._resolve_contract(contract_input)
        expense = ItemService._resolve_expense(expense_input)
        # Canonicidade: quando há contrato, o fornecedor oficial é contract.supplier
        supplier = (
            None
            if contract is not None
            else ItemService._resolve_supplier(supplier_input)
        )
        wedding = ItemService._resolve_create_wedding(wedding_input, contract, expense)

        item = SupplyItem(
            wedding=wedding,
            contract=contract,
            expense=expense,
            supplier=supplier,
            **data,
        )
        try:
            item.save()
        except ValidationError as exc:
            raise ItemService._translate_create_validation_error(exc) from exc

        logger.info(f"Item criado com sucesso: uuid={item.uuid}")
        return item

    @staticmethod
    @transaction.atomic
    def update(instance: SupplyItem, payload: ItemPatchIn) -> SupplyItem:
        """
        Atualiza os dados de um item de logística existente.

        Garante exclusividade mútua entre contrato e despesa avulsa, consistência
        de casamento e limpeza automática de supplier quando há contrato vinculado.

        Raises:
            DomainIntegrityError: Se contrato ou despesa pertencer a outro casamento.
            BusinessRuleViolation: Se contrato e despesa forem ambos preenchidos.
            ObjectNotFoundError: Se o item ou recursos não pertencerem ao tenant.
        """
        ItemService._validate_item_ownership(instance)
        logger.info(
            f"Atualizando Item uuid={instance.uuid} por company_id={instance.company_id}"
        )

        updated_fields: set[str] = set()
        data = payload.model_dump(exclude_unset=True)
        ItemService._apply_relation_updates(instance, data, updated_fields)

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

    @staticmethod
    @transaction.atomic
    def link_existing_to_contract(
        *,
        item_uuids: list[UUID],
        contract_uuid: UUID | str,
    ) -> list[SupplyItem]:
        """Vincula itens existentes sem contrato a um contrato do mesmo casamento.

        Raises:
            ObjectNotFoundError: Se algum item ou o contrato não pertencer ao tenant.
            DomainIntegrityError: Se algum item pertencer a outro casamento.
            BusinessRuleViolation: Se algum item já estiver vinculado a outro contrato
                ou estiver descartado do escopo.
        """
        unique_uuids = list(dict.fromkeys(item_uuids))
        if not unique_uuids:
            return []

        contract = ItemService._resolve_contract(contract_uuid)
        assert contract is not None  # noqa: S101

        linked: list[SupplyItem] = []
        for item_uuid in unique_uuids:
            item = get_object_or_404_scoped(
                SupplyItem,
                item_uuid,
                select_related=["wedding", "contract", "expense", "supplier"],
                detail="Item de logística não encontrado.",
                code="item_not_found_or_denied",
            )
            if item.scope_status == SupplyItem.ScopeStatus.DISCARDED:
                raise BusinessRuleViolation(
                    detail=f"Não é permitido vincular o item descartado '{item.name}'.",
                    code="supply_item_discarded",
                )
            if item.contract_id is not None and item.contract_id != contract.pk:
                raise BusinessRuleViolation(
                    detail=f"O item '{item.name}' já está vinculado a outro contrato.",
                    code="item_already_linked",
                )
            item.assign_contract(contract)
            item.save(update_fields=["contract", "supplier", "updated_at"])
            linked.append(item)

        logger.info(
            f"{len(linked)} item(ns) existente(s) vinculado(s) ao contrato uuid={contract.uuid}."
        )
        return linked
