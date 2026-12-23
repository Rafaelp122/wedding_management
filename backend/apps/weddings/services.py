from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import ProtectedError

from apps.clients.interfaces import (
    get_client_for_tenant,
    get_or_create_client_for_proposal,
)
from apps.contracts.interfaces import (
    get_planner_contract_for_wedding,
    is_planner_contract_signed,
    save_planner_contract_for_wedding,
    sign_planner_contract_for_wedding,
)
from apps.core.exceptions import (
    BusinessRuleViolation,
    DomainIntegrityError,
)
from apps.finances.interfaces import (
    create_expense_from_planner_contract,
    freeze_budget_baseline_for_wedding,
)
from apps.tenants.context import (
    get_current_tenant_id,
    require_current_tenant_id,
)
from apps.tenants.shortcuts import (
    get_object_or_404_scoped,
    validate_current_tenant_ownership,
)
from apps.weddings.models import Wedding, WeddingClient
from apps.weddings.schemas import (
    PlannerContractIn,
    WeddingIn,
    WeddingPatchIn,
    WeddingProposalIn,
)


logger = logging.getLogger(__name__)


class WeddingService:
    """
    Camada de serviço para gerenciar a lógica de mutação de casamentos.

    Responsável pela criação, atualização, propostas comerciais, contratos de
    honorários da assessoria e conversão de propostas para planejamento ativo.

    Regras de Negócio e SSOT:
    - BR-W01 a BR-W06 (Ciclo de Vida do Casamento):
      docs/architecture/business-rules/weddings/wedding-status-lifecycle.md
    - BR-W07 (Templates Canônicos de Cronograma):
      docs/architecture/business-rules/weddings/wedding-schedule-templates.md
    - RFC-001 (Ciclo Comercial & Domínio Weddings):
      docs/architecture/rfc/001-macro-architecture-and-domain-redesign.md
    """

    @staticmethod
    @transaction.atomic
    def create(payload: WeddingIn) -> Wedding:
        """
        Cria um novo casamento diretamente em andamento e opcionalmente aplica template.

        Raises:
            TenantContextMissingError: Se não houver contexto de tenant ativo.
            BusinessRuleViolation: Se houver erro de validação nos dados fornecidos.
        """
        tenant_id = require_current_tenant_id()
        logger.info(f"Criando casamento para company_id={tenant_id}")

        data = payload.model_dump(exclude_unset=True)
        template_name = data.get("template")

        wedding = Wedding(
            groom_name=payload.groom_name,
            bride_name=payload.bride_name,
            date=payload.date,
            location=payload.location,
            expected_guests=payload.expected_guests,
            template=template_name,
            client_name=payload.client_name,
            client_cpf=payload.client_cpf,
            client_email=payload.client_email,
            client_phone=payload.client_phone,
            client_role=payload.client_role,
            days_before_in_progress=payload.days_before_in_progress,
            status=Wedding.StatusChoices.IN_PROGRESS,
        )
        try:
            wedding.save()
        except DjangoValidationError as e:
            logger.warning(
                f"Falha de validação ao criar casamento para company_id={tenant_id}: {e}"
            )
            detail = "; ".join(e.messages) if e.messages else str(e)
            raise BusinessRuleViolation(
                detail=detail,
                code="wedding_validation_error",
            ) from e

        if template_name is not None:
            logger.info(
                f"Aplicando template '{template_name}' ao casamento uuid={wedding.uuid}"
            )
            _apply_template_events(wedding, template_name)

        # Despacho reativo e assíncrono pós-commit (RFC-001)
        from apps.weddings.tasks import on_wedding_activated_task

        wedding_uuid = str(wedding.uuid)
        transaction.on_commit(
            lambda: on_wedding_activated_task.enqueue(
                tenant_id, wedding_uuid, template_name
            )
        )

        logger.info(f"Casamento criado com sucesso: uuid={wedding.uuid}")
        return wedding

    @staticmethod
    @transaction.atomic
    def create_proposal(payload: WeddingProposalIn) -> Wedding:
        """
        Cria uma proposta comercial de casamento no status preliminar PROPOSAL.

        Permite à assessoria simular dados, orçamentos e emitir propostas antes
        da assinatura do contrato oficial de prestação de serviços.

        Raises:
            TenantContextMissingError: Se não houver contexto de tenant ativo.
            BusinessRuleViolation: Se houver erro de validação cadastral.
        """
        tenant_id = require_current_tenant_id()
        logger.info(
            f"Criando proposta comercial de casamento para company_id={tenant_id}"
        )

        wedding = Wedding(
            groom_name=payload.groom_name,
            bride_name=payload.bride_name,
            date=payload.date,
            location=payload.location,
            expected_guests=payload.expected_guests,
            template=payload.template,
            client_name=payload.client_name,
            client_cpf=payload.client_cpf,
            client_email=payload.client_email,
            client_phone=payload.client_phone,
            client_role=payload.client_role,
            days_before_in_progress=payload.days_before_in_progress,
            status=Wedding.StatusChoices.PROPOSAL,
        )
        try:
            wedding.save()
        except DjangoValidationError as e:
            logger.warning(
                f"Falha de validação ao criar proposta para company_id={tenant_id}: {e}"
            )
            detail = "; ".join(e.messages) if e.messages else str(e)
            raise BusinessRuleViolation(
                detail=detail,
                code="wedding_validation_error",
            ) from e

        if payload.client_name:
            client = get_or_create_client_for_proposal(
                name=payload.client_name,
                cpf=payload.client_cpf or "",
                email=payload.client_email or "",
                phone=payload.client_phone or "",
            )
            participant = WeddingClient(
                wedding=wedding,
                client=client,
                role=WeddingClient.RoleChoices.FINANCIAL_PAYER,
                is_primary_signatory=True,
            )
            participant.save()

        logger.info(f"Proposta de casamento criada com sucesso: uuid={wedding.uuid}")
        return wedding

    create_wedding_proposal = create_proposal

    @staticmethod
    @transaction.atomic
    def save_planner_contract(
        wedding: Wedding,
        payload: PlannerContractIn,
    ) -> tuple[Any, bool]:
        """
        Cria ou atualiza o contrato de honorários da assessoria cerimonial.

        Raises:
            ObjectNotFoundError: Se o casamento não pertencer ao tenant ativo.
            BusinessRuleViolation: Se os dados violarem as regras do contrato.
        """
        validate_current_tenant_ownership(
            wedding,
            detail="Casamento não encontrado ou acesso negado.",
            code="wedding_not_found_or_denied",
        )

        data = payload.model_dump(exclude_unset=True)
        return save_planner_contract_for_wedding(
            wedding=wedding,
            service_tier=data.get("service_tier"),
            total_amount=data.get("effective_amount"),
            installments_count=data.get("installments_count"),
            signed_date=data.get("signed_date"),
            status=data.get("status"),
        )

    @staticmethod
    @transaction.atomic
    def convert_wedding_to_planning(
        wedding_id: UUID | str,
        category_id: UUID | str | None = None,
    ) -> Wedding:
        """
        Converte uma proposta de casamento para a fase ativa de planejamento (PLANNING).

        Executa as seguintes etapas atomicamente:
        1. Valida a existência do casamento sob o tenant ativo;
        2. Valida e garante a assinatura do contrato de honorários via interface de contratos;
        3. Transiciona a máquina de estados do casamento para PLANNING;
        4. Congela a linha de base original do orçamento mestre (freeze_baseline);
        5. Invoca o módulo de Finanças para lançar a despesa de honorários e parcelas;
        6. Aplica o template de cronograma, se configurado;
        7. Enfileira a tarefa assíncrona pós-commit on_wedding_activated_task.

        Raises:
            ObjectNotFoundError: Se o casamento não existir ou pertencer a outro tenant.
            BusinessRuleViolation: Se o contrato de assessoria estiver ausente
                ou se a conversão violar regras de negócio.
        """
        wedding = get_object_or_404_scoped(
            Wedding,
            wedding_id,
            select_related=["company"],
            code="wedding_not_found_or_denied",
        )

        contract = get_planner_contract_for_wedding(wedding=wedding)
        if not contract:
            raise BusinessRuleViolation(
                detail="O casamento deve possuir um contrato de assessoria para iniciar o planejamento.",
                code="planner_contract_required",
            )

        if not is_planner_contract_signed(wedding=wedding):
            contract = sign_planner_contract_for_wedding(wedding=wedding)

        wedding.convert_to_planning()
        try:
            wedding.save(update_fields=["status", "updated_at"])
        except DjangoValidationError as e:
            detail = "; ".join(e.messages) if e.messages else str(e)
            raise BusinessRuleViolation(
                detail=detail,
                code="wedding_validation_error",
            ) from e

        # Congela a linha de base original do orçamento mestre (Pacote 3)
        freeze_budget_baseline_for_wedding(wedding=wedding)

        # Integração síncrona com o Bounded Context de Finanças (ADR-031)
        create_expense_from_planner_contract(
            wedding=wedding,
            planner_contract=contract,
            category_id=category_id,
        )

        # Aplicação de template de cronograma se configurado
        if wedding.template:
            _apply_template_events(wedding, wedding.template)

        # Despacho reativo e assíncrono pós-commit (RFC-001)
        from apps.weddings.tasks import on_wedding_activated_task

        company_id = require_current_tenant_id()
        wedding_uuid = str(wedding.uuid)
        wedding_template = wedding.template
        transaction.on_commit(
            lambda: on_wedding_activated_task.enqueue(
                company_id, wedding_uuid, wedding_template
            )
        )

        logger.info(
            f"Casamento uuid={wedding.uuid} convertido para planejamento com sucesso."
        )
        return wedding

    @staticmethod
    def _handle_status_update(instance: Wedding, status_input: str | None) -> bool:
        if status_input is None or status_input == instance.status:
            return False
        instance.transition_to(status_input)
        if instance.status == Wedding.StatusChoices.CANCELED:
            from apps.weddings.tasks import on_wedding_canceled_task

            company_id = require_current_tenant_id()
            wedding_uuid = str(instance.uuid)
            transaction.on_commit(
                lambda: on_wedding_canceled_task.enqueue(company_id, wedding_uuid)
            )
        return True

    @staticmethod
    @transaction.atomic
    def update(instance: Wedding, payload: WeddingPatchIn) -> Wedding:
        """
        Atualiza dados de um casamento existente delegando mutações ao modelo.

        Raises:
            ObjectNotFoundError: Se o casamento não pertencer ao tenant ativo.
            BusinessRuleViolation: Se a atualização violar regras de negócio.
        """
        validate_current_tenant_ownership(
            instance,
            detail="Casamento não encontrado ou acesso negado.",
            code="wedding_not_found_or_denied",
        )
        tenant_id = get_current_tenant_id() or instance.company_id
        logger.info(
            f"Atualizando casamento uuid={instance.uuid} pela company_id={tenant_id}"
        )

        data = payload.model_dump(exclude_unset=True)
        updated_fields: set[str] = set()

        if WeddingService._handle_status_update(instance, data.pop("status", None)):
            updated_fields.add("status")

        new_date = data.pop("date", None)
        if new_date is not None and new_date != instance.date:
            instance.reschedule(new_date)
            updated_fields.add("date")

        old_guests = instance.expected_guests or 0
        new_guests = data.get("expected_guests")

        detail_kwargs: dict[str, Any] = {}
        for field in (
            "groom_name",
            "bride_name",
            "location",
            "expected_guests",
            "client_name",
            "client_cpf",
            "client_email",
            "client_phone",
            "client_role",
            "days_before_in_progress",
        ):
            if field in data:
                detail_kwargs[field] = data[field]
                updated_fields.add(field)

        if detail_kwargs:
            instance.update_details(**detail_kwargs)

        if updated_fields:
            updated_fields.add("updated_at")
            try:
                instance.save(update_fields=list(updated_fields))
            except DjangoValidationError as e:
                logger.warning(
                    f"Falha de validação ao atualizar casamento uuid={instance.uuid} "
                    f"pela company_id={tenant_id}: {e}"
                )
                detail = "; ".join(e.messages) if e.messages else str(e)
                raise BusinessRuleViolation(
                    detail=detail,
                    code="wedding_validation_error",
                ) from e

        if new_guests is not None and new_guests != old_guests:
            from apps.contracts.interfaces import enqueue_guest_count_evaluation

            enqueue_guest_count_evaluation(
                company_id=require_current_tenant_id(),
                wedding_uuid=instance.uuid,
                old_count=old_guests,
                new_count=new_guests,
            )

        logger.info(f"Casamento uuid={instance.uuid} atualizado.")
        return instance

    @staticmethod
    @transaction.atomic
    def complete(instance: Wedding) -> Wedding:
        """Caso de uso: Conclui um casamento existente delegando a regra para a entidade."""
        validate_current_tenant_ownership(
            instance,
            detail="Casamento não encontrado ou acesso negado.",
            code="wedding_not_found_or_denied",
        )
        instance.complete()
        try:
            instance.save(update_fields=["status", "updated_at"])
        except DjangoValidationError as e:
            detail = "; ".join(e.messages) if e.messages else str(e)
            raise BusinessRuleViolation(
                detail=detail,
                code="wedding_validation_error",
            ) from e

        logger.info(f"Casamento uuid={instance.uuid} concluído com sucesso.")
        return instance

    @staticmethod
    @transaction.atomic
    def cancel(instance: Wedding) -> Wedding:
        """Caso de uso: Cancela um casamento existente delegando a regra para a entidade."""
        validate_current_tenant_ownership(
            instance,
            detail="Casamento não encontrado ou acesso negado.",
            code="wedding_not_found_or_denied",
        )
        instance.cancel()
        try:
            instance.save(update_fields=["status", "updated_at"])
        except DjangoValidationError as e:
            detail = "; ".join(e.messages) if e.messages else str(e)
            raise BusinessRuleViolation(
                detail=detail,
                code="wedding_validation_error",
            ) from e

        from apps.weddings.tasks import on_wedding_canceled_task

        company_id = require_current_tenant_id()
        wedding_uuid = str(instance.uuid)
        transaction.on_commit(
            lambda: on_wedding_canceled_task.enqueue(company_id, wedding_uuid)
        )

        logger.info(f"Casamento uuid={instance.uuid} cancelado com sucesso.")
        return instance

    @staticmethod
    @transaction.atomic
    def reopen(instance: Wedding) -> Wedding:
        """Reabre um casamento previamente cancelado voltando para EM ANDAMENTO."""
        validate_current_tenant_ownership(
            instance,
            detail="Casamento não encontrado ou acesso negado.",
            code="wedding_not_found_or_denied",
        )
        instance.reopen()
        try:
            instance.save(update_fields=["status", "updated_at"])
        except DjangoValidationError as e:
            detail = "; ".join(e.messages) if e.messages else str(e)
            raise BusinessRuleViolation(
                detail=detail,
                code="wedding_validation_error",
            ) from e

        logger.info(f"Casamento uuid={instance.uuid} reaberto com sucesso.")
        return instance

    @staticmethod
    @transaction.atomic
    def delete(instance: Wedding) -> None:
        """
        Deleta um casamento existente validando a propriedade de tenant.

        Raises:
            ObjectNotFoundError: Se o casamento não pertencer ao tenant ativo.
            DomainIntegrityError: Se houver violação de integridade ou se
                o casamento possuir relacionamentos protegidos.
        """
        validate_current_tenant_ownership(
            instance,
            detail="Casamento não encontrado ou acesso negado.",
            code="wedding_not_found_or_denied",
        )
        tenant_id = get_current_tenant_id() or instance.company_id
        logger.info(
            f"Tentativa de deleção do casamento uuid={instance.uuid} pela company_id={tenant_id}"
        )

        try:
            instance.delete()
            logger.warning(
                f"Casamento uuid={instance.uuid} e dependências removidos pela company_id={tenant_id}"
            )
        except ProtectedError as e:
            logger.exception(
                f"Falha de integridade: Casamento uuid={instance.uuid} protegido por contratos/despesas."
            )
            raise DomainIntegrityError(
                detail="Não é possível apagar este casamento pois existem contratos ou "
                "despesas vinculadas a ele.",
                code="wedding_protected_error",
            ) from e

    @staticmethod
    def add_participant(
        wedding_id: UUID | str,
        client_id: UUID | str,
        role: str,
        is_primary_signatory: bool = False,
        notes: str = "",
    ) -> WeddingClient:
        """Adiciona um participante ao casamento delegando para a função pública de domínio."""
        return add_wedding_participant(
            wedding_id=wedding_id,
            client_id=client_id,
            role=role,
            is_primary_signatory=is_primary_signatory,
            notes=notes,
        )

    @staticmethod
    def remove_participant(
        wedding_id: UUID | str,
        participant_id: UUID | str,
    ) -> None:
        """Remove um participante do casamento delegando para a função pública de domínio."""
        remove_wedding_participant(
            wedding_id=wedding_id,
            participant_id=participant_id,
        )


@transaction.atomic
def add_wedding_participant(
    wedding_id: UUID | str,
    client_id: UUID | str,
    role: str,
    is_primary_signatory: bool = False,
    notes: str = "",
) -> WeddingClient:
    """
    Adiciona um cliente como participante vinculado a um casamento.

    Raises:
        ObjectNotFoundError: Se o casamento ou cliente não pertencerem ao tenant ativo.
        BusinessRuleViolation: Se o participante já estiver com o mesmo papel.
    """
    wedding = get_object_or_404_scoped(Wedding, wedding_id)
    client = get_client_for_tenant(client_id=client_id)

    if WeddingClient.objects.filter(wedding=wedding, client=client, role=role).exists():
        raise BusinessRuleViolation(
            detail=f"O cliente já está cadastrado como '{role}' neste casamento.",
            code="wedding_participant_already_exists",
        )

    participant = WeddingClient(
        wedding=wedding,
        client=client,
        role=role,
        is_primary_signatory=is_primary_signatory,
        notes=notes,
    )
    try:
        participant.save()
    except DjangoValidationError as exc:
        detail = "; ".join(exc.messages) if exc.messages else str(exc)
        raise BusinessRuleViolation(
            detail=detail,
            code="wedding_participant_validation_error",
        ) from exc

    return participant


@transaction.atomic
def remove_wedding_participant(
    wedding_id: UUID | str,
    participant_id: UUID | str,
) -> None:
    """
    Remove um participante vinculado a um casamento.

    Raises:
        ObjectNotFoundError: Se o casamento ou participante não existirem no tenant ativo.
        BusinessRuleViolation: Se o participante não pertencer ao casamento informado.
    """
    wedding = get_object_or_404_scoped(Wedding, wedding_id)
    participant = get_object_or_404_scoped(WeddingClient, participant_id)

    if participant.wedding_id != wedding.id:
        raise BusinessRuleViolation(
            detail="O participante não pertence ao casamento especificado.",
            code="wedding_participant_mismatch",
        )

    participant.delete()


def create_wedding_proposal(payload: WeddingProposalIn) -> Wedding:
    """Função pública de fachada para criação de proposta de casamento."""
    return WeddingService.create_proposal(payload=payload)


def convert_wedding_to_planning(
    wedding_id: UUID | str,
    category_id: UUID | str | None = None,
) -> Wedding:
    """Função pública de fachada para ativação/conversão de casamento para planejamento."""
    return WeddingService.convert_wedding_to_planning(
        wedding_id=wedding_id, category_id=category_id
    )


@transaction.atomic
def _apply_template_events(wedding: Wedding, template_name: str) -> None:
    """
    Aplica um template de cronograma criando eventos para o casamento.
    Delega para a fachada pública de interfaces do módulo scheduler.
    """
    from apps.scheduler.interfaces import apply_wedding_schedule_template

    apply_wedding_schedule_template(
        wedding=wedding,
        template_name=template_name,
    )
