"""
Camada de serviço para orquestração e mutação de Contratos (ContractService).

Responsabilidade: Mutação atômica, validação de posse multitenant, integração com
Storage (R2/S3), orquestração de despesas vinculadas e itens contratuais (ADR-030 / ADR-031).
"""

from __future__ import annotations

import json
import logging
import re
import uuid
from datetime import date
from pathlib import Path
from typing import Any, cast
from uuid import UUID

import sentry_sdk
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import ProtectedError

from apps.clients.interfaces import get_client_for_tenant
from apps.contracts.interfaces import get_supplier_for_company
from apps.contracts.models import Contract
from apps.contracts.schemas import (
    ContractFullCreateIn,
    ContractIn,
    ContractPatchIn,
)
from apps.contracts.selectors.contract_selectors import contract_get_selector
from apps.core.exceptions import (
    BusinessRuleViolation,
)
from apps.core.services.storage import (
    StorageService,
    get_storage_service,
)
from apps.finances.interfaces import ExpenseIn, create_expense_from_contract
from apps.logistics.interfaces import (
    create_item_for_contract,
    link_existing_items_to_contract,
)
from apps.logistics.schemas import ItemIn
from apps.tenants.context import require_current_company, require_current_tenant_id
from apps.tenants.shortcuts import (
    get_object_or_404_scoped,
    resolve_tenant_resource,
    validate_current_tenant_ownership,
)
from apps.weddings.models import Wedding


logger = logging.getLogger(__name__)
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]")


def _sanitize_filename(filename: str) -> str:
    """Normaliza o nome do arquivo removendo diretórios e caracteres inseguros."""
    base = Path(str(filename).replace("\\", "/")).name
    sanitized = _SAFE_FILENAME_RE.sub("_", base).strip(".")
    if not sanitized or sanitized in {".", ".."}:
        raise BusinessRuleViolation(
            detail="Nome de arquivo inválido.",
            code="invalid_filename",
        )
    return sanitized


def _schedule_storage_delete(storage: Any, file_name: str) -> None:
    """Agenda remoção de arquivo no storage pós-commit sem propagar falha de I/O."""

    def _delete_detached_file() -> None:
        try:
            storage.delete(file_name)
        except Exception as exc:
            logger.exception(
                "Falha ao remover arquivo órfão '%s' do storage pós-commit.",
                file_name,
            )
            sentry_sdk.capture_exception(exc)

    transaction.on_commit(_delete_detached_file)


class ContractService:
    """Camada de serviço para gestão e ciclo de vida de contratos unificados."""

    _storage_service: StorageService | None = None

    @staticmethod
    def validate_storage_key(pdf_file_key: str) -> str:
        """Valida se a chave de storage pertence ao prefixo seguro do tenant ativo.

        Raises:
            TenantContextMissingError: Se não houver contexto de tenant ativo.
            BusinessRuleViolation: Se a chave estiver fora do prefixo do tenant
                ou contiver segmentos inválidos.
        """
        company = require_current_company()
        key = pdf_file_key.strip()
        expected_prefix = f"contracts/{company.uuid}/"
        parts = key.split("/") if key else []
        if (
            not key
            or "\x00" in key
            or "\\" in key
            or key.startswith("/")
            or len(parts) < 3
            or parts[0] != "contracts"
            or any(part in {"", ".", ".."} for part in parts)
        ):
            raise BusinessRuleViolation(
                detail="Chave de arquivo inválida para esta organização.",
                code="invalid_storage_key",
            )

        if key.startswith(expected_prefix):
            return key

        # TODO(#497): Remover fallback de chaves R2 legadas
        # (contracts/{wedding.uuid}/...) após migração dos anexos antigos.
        try:
            legacy_wedding_uuid = UUID(parts[1])
        except ValueError:
            legacy_wedding_uuid = None

        if (
            legacy_wedding_uuid is not None
            and Wedding.objects.filter(uuid=legacy_wedding_uuid).exists()
        ):
            logger.warning(
                "Chave R2 legada aceita para company_id=%s wedding_uuid=%s "
                "(remover conforme #497).",
                company.id,
                legacy_wedding_uuid,
            )
            return key

        raise BusinessRuleViolation(
            detail="Chave de arquivo inválida para esta organização.",
            code="invalid_storage_key",
        )

    @classmethod
    def get_storage_client(cls) -> StorageService:
        """Retorna o cliente de storage ativo."""
        if cls._storage_service is None:
            cls._storage_service = get_storage_service()
        return cls._storage_service

    @classmethod
    def set_storage_service(cls, storage_service: StorageService) -> None:
        """Injeta uma instância customizada de StorageService."""
        cls._storage_service = storage_service

    @staticmethod
    @transaction.atomic
    def create_full_from_payload(
        payload: ContractFullCreateIn,
    ) -> Contract:
        """Cria um contrato completo a partir do payload HTTP validado."""
        contract_data = ContractIn(
            wedding=payload.wedding,
            contract_type=getattr(payload, "contract_type", "SUPPLIER"),
            service_tier=getattr(payload, "service_tier", None),
            supplier=getattr(payload, "supplier", None),
            client=getattr(payload, "client", None),
            name=payload.name,
            total_amount=payload.total_amount,
            installments_count=getattr(payload, "installments_count", 1),
            status=payload.status,
            description=payload.description,
            expiration_date=getattr(payload, "expiration_date", None),
            alert_days_before=getattr(payload, "alert_days_before", 30),
            signed_date=getattr(payload, "signed_date", None),
        )

        items_data = ContractService._resolve_full_items_data(payload)
        expense_data = ContractService._build_full_expense_payload(payload)

        return ContractService.create_full(
            contract_data=contract_data,
            items_data=items_data,
            existing_item_uuids=getattr(payload, "existing_item_uuids", None),
            expense_data=expense_data,
            pdf_file_key=payload.pdf_file_key,
        )

    @staticmethod
    def _resolve_full_items_data(
        payload: Any,
    ) -> list[Any] | None:
        """Resolve a lista de itens a partir dos atributos do payload."""
        if getattr(payload, "items", None):
            return cast("list[Any]", payload.items)

        items_data_str = getattr(payload, "items_data", None)
        if items_data_str:
            try:
                parsed_items = json.loads(items_data_str)
            except json.JSONDecodeError as e:
                raise BusinessRuleViolation(
                    detail="items_data deve ser um JSON válido.",
                    code="invalid_items_data",
                ) from e

            if not isinstance(parsed_items, list) or not all(
                isinstance(item, dict) for item in parsed_items
            ):
                raise BusinessRuleViolation(
                    detail="items_data deve ser uma lista de objetos JSON.",
                    code="invalid_items_data",
                )

            try:
                return [ItemIn.model_validate(item) for item in parsed_items]
            except Exception as e:
                raise BusinessRuleViolation(
                    detail="items_data contém item inválido.",
                    code="invalid_items_data",
                ) from e

        return None

    _build_full_items_payload = _resolve_full_items_data

    @staticmethod
    def _build_full_expense_payload(
        payload: ContractFullCreateIn,
    ) -> ExpenseIn | None:
        """Monta o payload financeiro opcional para criação de despesa vinculada."""
        if not payload.create_expense:
            return None

        return ExpenseIn(
            category=payload.expense_category,  # type: ignore[arg-type]
            name=payload.name,
            description=payload.description,
            estimated_amount=payload.total_amount,
            actual_amount=payload.total_amount,
            num_installments=payload.expense_num_installments,
            first_due_date=payload.expense_first_due_date,
        )

    @staticmethod
    def _resolve_active_supplier(
        supplier_input: Any,
        *,
        current_supplier_id: int | None = None,
    ) -> Any | None:
        """Resolve o fornecedor do tenant e bloqueia vínculos novos com inativos."""
        if not supplier_input:
            return None
        supplier = get_supplier_for_company(supplier_uuid_or_id=supplier_input)
        if supplier.pk != current_supplier_id and not supplier.is_active:
            raise BusinessRuleViolation(
                detail=("Não é possível vincular um fornecedor inativo a um contrato."),
                code="supplier_inactive",
            )
        return supplier

    @staticmethod
    @transaction.atomic
    def create(payload: ContractIn) -> Contract:
        """Cria um contrato no banco de dados validando isolamento multitenant.

        Raises:
            TenantContextMissingError: Se não houver contexto de tenant ativo.
            ObjectNotFoundError: Se wedding, supplier ou client não pertencerem ao tenant.
            BusinessRuleViolation: Se ocorrer erro de validação de modelo.
        """
        tenant_id = require_current_tenant_id()
        logger.info("Iniciando criação de Contrato para company_id=%s", tenant_id)

        data = payload.model_dump(exclude_unset=True)

        wedding_input = data.pop("wedding", None)
        supplier_input = data.pop("supplier", None)
        client_input = data.pop("client", None)
        pdf_file_key = data.pop("pdf_file_key", None)

        wedding = resolve_tenant_resource(
            Wedding,
            wedding_input,
            detail="Casamento não encontrado ou acesso negado.",
            code="wedding_not_found_or_denied",
        )

        supplier = ContractService._resolve_active_supplier(supplier_input)

        client: Any | None = None
        if client_input:
            client = get_client_for_tenant(client_id=client_input)

        if isinstance(pdf_file_key, str):
            pdf_file_key = ContractService.validate_storage_key(pdf_file_key)

        contract = Contract(
            wedding=wedding,
            supplier=supplier,
            client=client,
            pdf_file=pdf_file_key,
            **data,
        )

        try:
            contract.save()
        except ValidationError as e:
            msg = "; ".join(e.messages) if hasattr(e, "messages") else str(e)
            raise BusinessRuleViolation(
                detail=msg,
                code="contract_creation_validation_error",
            ) from e

        logger.info("Contrato criado com sucesso: uuid=%s", contract.uuid)
        return contract

    @staticmethod
    @transaction.atomic
    def create_full(
        *,
        contract_data: ContractIn,
        items_data: list[Any] | None = None,
        existing_item_uuids: list[UUID] | None = None,
        expense_data: ExpenseIn | None = None,
        pdf_file_key: str | None = None,
    ) -> Contract:
        """Orquestra a criação completa de um contrato com itens e despesa opcional."""
        contract = ContractService.create(payload=contract_data)

        if pdf_file_key:
            validated_key = ContractService.validate_storage_key(pdf_file_key)
            contract.attach_file(validated_key)
            contract.save(update_fields=["pdf_file", "updated_at"])

        if items_data:
            for item in items_data:
                create_item_for_contract(
                    payload=item,
                    contract_uuid=contract.uuid,
                    wedding_uuid=contract.wedding.uuid,
                )

        if existing_item_uuids:
            link_existing_items_to_contract(
                item_uuids=existing_item_uuids,
                contract_uuid=contract.uuid,
            )

        if expense_data:
            create_expense_from_contract(
                payload=expense_data,
                contract_uuid=contract.uuid,
            )

        return contract

    @staticmethod
    @transaction.atomic
    def update(
        instance: Contract,
        payload: ContractPatchIn,
    ) -> Contract:
        """Atualiza parcialmente um contrato validando regras de domínio.

        Raises:
            ObjectNotFoundError: Se o contrato não pertencer ao tenant ativo.
            BusinessRuleViolation: Se ocorrer violação de regras de validação.
        """
        validate_current_tenant_ownership(
            instance,
            detail="Contrato não encontrado ou acesso negado.",
            code="contract_not_found_or_denied",
        )

        data = payload.model_dump(exclude_unset=True)
        updated_fields: set[str] = set()

        if "status" in data or "contract_type" in data:
            raise BusinessRuleViolation(
                detail="Status e tipo de contrato não podem ser alterados por atualização parcial. Use os endpoints dedicados de assinatura/transição.",
                code="contract_locked_field_update",
            )
        if instance.status == Contract.StatusChoices.SIGNED and "total_amount" in data:
            raise BusinessRuleViolation(
                detail="O valor de um contrato assinado só pode ser alterado via termo aditivo.",
                code="contract_signed_value_locked",
            )

        if "supplier" in data:
            instance.supplier = ContractService._resolve_active_supplier(
                data.pop("supplier"),
                current_supplier_id=instance.supplier_id,
            )
            updated_fields.add("supplier")

        if "client" in data:
            cli_val = data.pop("client")
            instance.client = (
                get_client_for_tenant(client_id=cli_val) if cli_val else None
            )
            updated_fields.add("client")

        pdf_key = data.pop("pdf_file_key", None)
        if pdf_key is not None:
            validated_key = ContractService.validate_storage_key(pdf_key)
            instance.attach_file(validated_key)
            updated_fields.add("pdf_file")

        for field, value in data.items():
            if field == "pdf_file" and value is None:
                continue
            setattr(instance, field, value)
            updated_fields.add(field)

        if updated_fields:
            updated_fields.add("updated_at")
            try:
                instance.save(update_fields=list(updated_fields))
            except ValidationError as e:
                msg = "; ".join(e.messages) if hasattr(e, "messages") else str(e)
                raise BusinessRuleViolation(
                    detail=msg,
                    code="contract_update_validation_error",
                ) from e

        return instance

    @staticmethod
    @transaction.atomic
    def delete(instance: Contract) -> None:
        """Exclui um contrato do banco de dados garantindo a integridade.

        Raises:
            ObjectNotFoundError: Se o contrato não pertencer ao tenant ativo.
            BusinessRuleViolation: Se o contrato estiver assinado ou houver vínculo protegido.
        """
        validate_current_tenant_ownership(
            instance,
            detail="Contrato não encontrado ou acesso negado.",
            code="contract_not_found_or_denied",
        )

        if instance.status == Contract.StatusChoices.SIGNED:
            raise BusinessRuleViolation(
                detail="Não é possível excluir um contrato formalmente assinado.",
                code="cannot_delete_signed_contract",
            )

        old_storage = instance.pdf_file.storage if instance.pdf_file else None
        old_name = instance.pdf_file.name if instance.pdf_file else None

        try:
            instance.delete()
        except ProtectedError as e:
            raise BusinessRuleViolation(
                detail="Não é possível excluir contrato com despesas ou itens vinculados.",
                code="contract_has_protected_dependencies",
            ) from e

        if old_storage is not None and old_name:
            _schedule_storage_delete(old_storage, old_name)

    @staticmethod
    @transaction.atomic
    def sign(
        instance: Contract,
        signed_date: date | None = None,
        pdf_file: Any = None,
        *,
        pdf_file_key: str | None = None,
    ) -> Contract:
        """Formaliza a assinatura do contrato."""
        validate_current_tenant_ownership(
            instance,
            detail="Contrato não encontrado ou acesso negado.",
            code="contract_not_found_or_denied",
        )

        effective_file = pdf_file if pdf_file is not None else pdf_file_key
        if isinstance(effective_file, str):
            effective_file = ContractService.validate_storage_key(effective_file)
        instance.sign(signed_date=signed_date, pdf_file=effective_file)

        updated_fields = {"status", "signed_date", "updated_at"}
        if instance.pdf_file:
            updated_fields.add("pdf_file")

        try:
            instance.save(update_fields=list(updated_fields))
        except ValidationError as e:
            msg = "; ".join(e.messages) if hasattr(e, "messages") else str(e)
            raise BusinessRuleViolation(
                detail=msg,
                code="contract_invalid_status_transition",
            ) from e

        return instance

    @staticmethod
    @transaction.atomic
    def transition_status(
        instance: Contract,
        target_status: str | Contract.StatusChoices | None = None,
        *,
        new_status: str | Contract.StatusChoices | None = None,
    ) -> Contract:
        """Transita o status do contrato pelo autômato de estados.

        Raises:
            ObjectNotFoundError: Se o contrato não pertencer ao tenant ativo.
            BusinessRuleViolation: Se a transição for inválida ou o status não for informado.
        """
        validate_current_tenant_ownership(
            instance,
            detail="Contrato não encontrado ou acesso negado.",
            code="contract_not_found_or_denied",
        )

        status_to_apply = target_status or new_status
        if not status_to_apply:
            raise BusinessRuleViolation(
                detail="Status de destino obrigatório.",
                code="missing_status",
            )

        instance.transition_to(status_to_apply)

        try:
            instance.save(update_fields=["status", "updated_at"])
        except ValidationError as e:
            msg = "; ".join(e.messages) if hasattr(e, "messages") else str(e)
            raise BusinessRuleViolation(
                detail=msg,
                code="contract_invalid_status_transition",
            ) from e

        return instance

    @staticmethod
    @transaction.atomic
    def send_to_pending(instance: Contract) -> Contract:
        """Transita o contrato para pendente de assinaturas externas.

        Raises:
            ObjectNotFoundError: Se o contrato não pertencer ao tenant ativo.
            BusinessRuleViolation: Se a transição de status for inválida.
        """
        validate_current_tenant_ownership(
            instance,
            detail="Contrato não encontrado ou acesso negado.",
            code="contract_not_found_or_denied",
        )
        instance.send_to_pending()
        try:
            instance.save(update_fields=["status", "updated_at"])
        except ValidationError as e:
            raise BusinessRuleViolation(
                detail="; ".join(e.messages) if hasattr(e, "messages") else str(e),
                code="contract_invalid_status_transition",
            ) from e
        return instance

    @staticmethod
    @transaction.atomic
    def cancel(instance: Contract) -> Contract:
        """Cancela o contrato formalizado ou em negociação.

        Raises:
            ObjectNotFoundError: Se o contrato não pertencer ao tenant ativo.
            BusinessRuleViolation: Se a transição de status for inválida.
        """
        validate_current_tenant_ownership(
            instance,
            detail="Contrato não encontrado ou acesso negado.",
            code="contract_not_found_or_denied",
        )
        instance.cancel()
        try:
            instance.save(update_fields=["status", "updated_at"])
        except ValidationError as e:
            raise BusinessRuleViolation(
                detail="; ".join(e.messages) if hasattr(e, "messages") else str(e),
                code="contract_invalid_status_transition",
            ) from e
        return instance

    @staticmethod
    @transaction.atomic
    def revert_to_draft(instance: Contract) -> Contract:
        """Reverte o contrato para minuta.

        Raises:
            ObjectNotFoundError: Se o contrato não pertencer ao tenant ativo.
            BusinessRuleViolation: Se a transição de status for inválida.
        """
        validate_current_tenant_ownership(
            instance,
            detail="Contrato não encontrado ou acesso negado.",
            code="contract_not_found_or_denied",
        )
        instance.revert_to_draft()
        try:
            instance.save(update_fields=["status", "updated_at"])
        except ValidationError as e:
            raise BusinessRuleViolation(
                detail="; ".join(e.messages) if hasattr(e, "messages") else str(e),
                code="contract_invalid_status_transition",
            ) from e
        return instance

    @staticmethod
    @transaction.atomic
    def attach_file(
        instance: Contract,
        file: Any,
    ) -> Contract:
        """Anexa um arquivo ao contrato."""
        validate_current_tenant_ownership(
            instance,
            detail="Contrato não encontrado ou acesso negado.",
            code="contract_not_found_or_denied",
        )
        if isinstance(file, str):
            file = ContractService.validate_storage_key(file)
        instance.attach_file(file)
        instance.save(update_fields=["pdf_file", "updated_at"])
        return instance

    @staticmethod
    @transaction.atomic
    def detach_file(
        instance: Contract,
    ) -> Contract:
        """Desanexa o arquivo do contrato caso não esteja assinado."""
        validate_current_tenant_ownership(
            instance,
            detail="Contrato não encontrado ou acesso negado.",
            code="contract_not_found_or_denied",
        )
        old_storage = instance.pdf_file.storage if instance.pdf_file else None
        old_name = instance.pdf_file.name if instance.pdf_file else None
        instance.detach_file()
        instance.save(update_fields=["pdf_file", "updated_at"])
        if old_storage is not None and old_name:
            _schedule_storage_delete(old_storage, old_name)
        return instance

    @staticmethod
    def generate_upload_url(
        wedding_id: Any = None,
        filename: Any = None,
        storage_service: StorageService | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Gera URL pré-assinada para upload de arquivo de contrato no Storage."""
        company = require_current_company()
        raw_wedding_id = kwargs.get("wedding_id", wedding_id)
        raw_filename = kwargs.get("filename", filename)
        storage_svc = kwargs.get("storage_service", storage_service)

        if (
            isinstance(raw_wedding_id, str)
            and "." in raw_wedding_id
            and (
                isinstance(raw_filename, UUID)
                or (
                    isinstance(raw_filename, str)
                    and ("-" in raw_filename or raw_filename.isdigit())
                )
            )
        ):
            actual_wedding_id = raw_filename
            actual_filename = raw_wedding_id
        else:
            actual_wedding_id = raw_wedding_id
            actual_filename = raw_filename

        wedding = get_object_or_404_scoped(
            Wedding,
            actual_wedding_id,
            code="wedding_not_found_or_denied",
        )

        safe_filename = _sanitize_filename(actual_filename or "")
        ext = safe_filename.split(".")[-1].lower() if "." in safe_filename else ""
        allowed_extensions = {"pdf", "png", "jpg", "jpeg"}
        if ext not in allowed_extensions:
            raise BusinessRuleViolation(
                detail="Tipo de arquivo não suportado. Use PDF, PNG ou JPEG.",
                code="unsupported_file_type",
            )
        content_type = (
            f"image/{ext if ext != 'jpg' else 'jpeg'}"
            if ext in {"png", "jpg", "jpeg"}
            else "application/pdf"
        )

        unique_id = uuid.uuid4()
        object_key = (
            f"contracts/{company.uuid}/{wedding.uuid}/{unique_id}/{safe_filename}"
        )

        r2_bucket = getattr(settings, "AWS_STORAGE_BUCKET_NAME", None) or getattr(
            settings, "R2_BUCKET", None
        )
        if not r2_bucket:
            logger.error("Configuração de storage R2/S3 incompleta no servidor.")
            raise BusinessRuleViolation(
                detail="Configuração de storage R2/S3 incompleta no servidor.",
                code="storage_configuration_incomplete",
            )

        storage = storage_svc or ContractService.get_storage_client()
        upload_url = storage.generate_presigned_put_url(
            bucket=r2_bucket,
            object_key=object_key,
            content_type=content_type,
            expires_in=900,
        )
        return {"upload_url": upload_url, "object_key": object_key}

    @staticmethod
    def generate_download_url(
        instance: Contract,
        *,
        storage_service: StorageService | None = None,
    ) -> dict[str, str]:
        """Gera URL pré-assinada (GET) para leitura segura do anexo do contrato.

        Raises:
            ObjectNotFoundError: Se o contrato não pertencer ao tenant ativo.
            BusinessRuleViolation: Se não houver arquivo anexado ou storage incompleto.
        """
        validate_current_tenant_ownership(
            instance,
            detail="Contrato não encontrado ou acesso negado.",
            code="contract_not_found_or_denied",
        )
        if not instance.pdf_file or not instance.pdf_file.name:
            raise BusinessRuleViolation(
                detail="Este contrato não possui documento anexado.",
                code="contract_file_not_found",
            )

        r2_bucket = getattr(settings, "AWS_STORAGE_BUCKET_NAME", None) or getattr(
            settings, "R2_BUCKET", None
        )
        if not r2_bucket:
            logger.error("Configuração de storage R2/S3 incompleta no servidor.")
            raise BusinessRuleViolation(
                detail="Configuração de storage R2/S3 incompleta no servidor.",
                code="storage_configuration_incomplete",
            )

        storage = storage_service or ContractService.get_storage_client()
        download_url = storage.generate_presigned_get_url(
            bucket=r2_bucket,
            object_key=instance.pdf_file.name,
            expires_in=900,
        )
        return {
            "download_url": download_url,
            "file_name": instance.file_name or "",
        }

    @staticmethod
    @transaction.atomic
    def upload_file(
        instance: Contract | UUID | str | None = None,
        pdf_file_key: str = "",
        *,
        uuid: UUID | str | None = None,
    ) -> Contract:
        """Associa a chave do arquivo no storage ao contrato."""
        target: Contract
        target_uuid = uuid
        if isinstance(instance, (str, UUID)):
            target_uuid = instance
            instance = None

        if instance is not None:
            validate_current_tenant_ownership(
                instance,
                detail="Contrato não encontrado ou acesso negado.",
                code="contract_not_found_or_denied",
            )
            target = instance
        elif target_uuid is not None:
            target = contract_get_selector(target_uuid)
        else:
            raise BusinessRuleViolation(
                detail="Contrato não informado para upload.",
                code="missing_contract",
            )

        validated_key = ContractService.validate_storage_key(pdf_file_key)
        target.pdf_file = validated_key
        target.save(update_fields=["pdf_file", "updated_at"])
        return target

    @staticmethod
    @transaction.atomic
    def delete_file(uuid: UUID | str) -> None:
        """Remove a associação de arquivo físico do contrato."""
        logger.info("Removendo arquivo do contrato uuid=%s", uuid)
        contract = contract_get_selector(uuid)
        old_storage = contract.pdf_file.storage if contract.pdf_file else None
        old_name = contract.pdf_file.name if contract.pdf_file else None
        contract.detach_file()
        contract.save(update_fields=["pdf_file", "updated_at"])
        if old_storage is not None and old_name:
            _schedule_storage_delete(old_storage, old_name)
        logger.info("Arquivo removido do contrato uuid=%s", uuid)
