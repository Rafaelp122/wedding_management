import logging
from datetime import date
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction

from apps.contracts.interfaces import get_contract_for_company
from apps.core.exceptions import (
    BusinessRuleViolation,
    DomainIntegrityError,
)
from apps.finances.models import BudgetCategory, Expense, Installment
from apps.finances.schemas import ExpenseIn, ExpensePatchIn
from apps.finances.services.installment_service import InstallmentService
from apps.scheduler.interfaces import delete_payment_events_for_expense
from apps.suppliers.interfaces import get_supplier_for_company
from apps.tenants.context import get_current_tenant_id, require_current_tenant_id
from apps.tenants.shortcuts import (
    resolve_tenant_resource,
    validate_current_tenant_ownership,
)


logger = logging.getLogger(__name__)


class ExpenseService:
    """Camada de serviço para mutações e orquestração de Despesas.

    Garante que gastos reais respeitem o contexto do casamento, os contratos
    e assegura a rastreabilidade estrita da operação.
    """

    @staticmethod
    def _validate_contract_wedding(category: BudgetCategory, contract: Any) -> None:
        """Valida a fronteira cross-wedding entre categoria e contrato.

        Raises:
            DomainIntegrityError: Se o contrato pertencer a outro casamento.
        """
        if contract and contract.wedding_id != category.wedding_id:
            raise DomainIntegrityError(
                detail=(
                    "O contrato vinculado deve pertencer ao mesmo casamento da "
                    "categoria de orçamento."
                ),
                code="expense_contract_wedding_mismatch",
            )

    @staticmethod
    def from_document(contract_uuid: UUID | str) -> dict[str, Any]:
        """Prepara dados para criar despesa a partir de um contrato.

        Garante o preenchimento de campos obrigatórios com base nos valores
        do contrato.

        Raises:
            ObjectNotFoundError: Se o contrato não for encontrado.
        """
        contract = get_contract_for_company(
            contract_uuid_or_id=contract_uuid,
            select_related=["supplier"],
        )

        expected_amount = getattr(contract, "effective_amount", contract.total_amount)
        return {
            "name": (
                contract.name
                or contract.description
                or (
                    f"Despesa - {contract.supplier.name}"
                    if contract.supplier
                    else "Despesa de Contrato"
                )
            ),
            "description": contract.description or "",
            "contract": str(contract.uuid),
            "actual_amount": expected_amount,
            "category_uuid": None,
            "num_installments": None,
            "first_due_date": None,
        }

    @staticmethod
    @transaction.atomic
    def create(payload: ExpenseIn) -> Expense:
        """Cria uma nova despesa e gera suas parcelas correspondentes.

        Valida se o valor total da despesa é idêntico ao total do contrato
        associado (Regra BR-F02) e auto-gera pelo menos 1 parcela de pagamento.

        Regra de Negócio:
            BR-F02:
            docs/architecture/business-rules/finances/financial-integrity-rules.md
        Decisão Arquitetural:
            ADR-006 (docs/architecture/adr/006-service-layer.md)
            ADR-030 (docs/architecture/adr/030-rich-domain-model-service-layer.md)

        Raises:
            TenantContextMissingError: Se não houver contexto de tenant ativo.
            BusinessRuleViolation: Se infringir a regra BR-F02 ou as parcelas
                forem inválidas.
        """
        tenant_id = require_current_tenant_id()
        logger.info(f"Iniciando criação de Despesa para company_id={tenant_id}")

        data = payload.model_dump(exclude_unset=True)

        category_input = data.pop("category", None)

        category = resolve_tenant_resource(
            BudgetCategory,
            category_input,
            detail="Categoria de orçamento não encontrada ou acesso negado.",
            code="budget_category_not_found_or_denied",
        )

        # 2. Resolução de Contrato e Fornecedor (Opcionais)
        contract = None
        contract_input = data.pop("contract", None)
        supplier_input = data.pop("supplier", None)

        if contract_input:
            contract = get_contract_for_company(
                contract_uuid_or_id=contract_input,
            )

        ExpenseService._validate_contract_wedding(category, contract)

        # Canonicidade: quando há contrato, o fornecedor oficial é contract.supplier
        supplier = (
            None
            if contract is not None or not supplier_input
            else get_supplier_for_company(supplier_uuid_or_id=supplier_input)
        )

        num_installments = data.pop("num_installments", None)
        if num_installments is None:
            num_installments = 1
        first_due_date = data.pop("first_due_date", None) or date.today()

        if num_installments < 1:
            raise BusinessRuleViolation(
                detail="O número de parcelas deve ser pelo menos 1.",
                code="invalid_installment_number",
            )

        # BR-F02: despesa vinculada a contrato deve refletir o valor efetivo (com aditivos)
        actual_amount = data.get("actual_amount")
        if contract and actual_amount is not None:
            expected_amount = getattr(
                contract, "effective_amount", contract.total_amount
            )
            if actual_amount != expected_amount:
                raise BusinessRuleViolation(
                    detail=(
                        f"BR-F02: O valor da despesa (R${actual_amount}) "
                        f"deve ser igual ao valor do contrato "
                        f"(R${expected_amount})."
                    ),
                    code="br_f02_violation",
                )

        # 3. Instanciação (company_id preenchido automaticamente pelo TenantModel)
        expense = Expense(
            wedding=category.wedding,
            category=category,
            contract=contract,
            supplier=supplier,
            **data,
        )

        # 4. Validação Estrita no Model
        try:
            expense.save()
        except DjangoValidationError as e:
            logger.warning(
                f"Falha de validação ao criar despesa para company_id={tenant_id}: {e}"
            )
            detail = "; ".join(e.messages) if e.messages else str(e)
            raise BusinessRuleViolation(
                detail=detail,
                code="expense_validation_error",
            ) from e

        # 5. Geração automática de parcelas (mínimo 1)
        InstallmentService.auto_generate_installments(
            expense=expense,
            num_installments=num_installments,
            first_due_date=first_due_date,
        )

        logger.info(f"Despesa criada com sucesso: uuid={expense.uuid}")
        return expense

    @staticmethod
    def _validate_br_f02(instance: Expense, data: dict[str, Any]) -> None:
        """Valida a conformidade com a regra de negócio BR-F02.

        Garante que o valor da despesa vinculada a um contrato seja exatamente
        igual ao total do contrato.

        Raises:
            BusinessRuleViolation: Se o valor da despesa diferir do valor do contrato.
        """
        effective_contract = instance.contract
        effective_amount = data.get("actual_amount", instance.actual_amount)
        if effective_contract:
            expected_amount = getattr(
                effective_contract, "effective_amount", effective_contract.total_amount
            )
            if effective_amount != expected_amount:
                raise BusinessRuleViolation(
                    detail=(
                        f"BR-F02: O valor da despesa (R${effective_amount}) "
                        f"deve ser igual ao valor do contrato "
                        f"(R${expected_amount})."
                    ),
                    code="br_f02_violation",
                )

    @staticmethod
    def _resolve_contract(instance: Expense, contract_input: Any) -> None:
        """Resolve e vincula um contrato a uma despesa no update.

        Raises:
            ObjectNotFoundError: Se o contrato especificado não for encontrado.
        """
        resolved_contract = None
        if contract_input:
            resolved_contract = get_contract_for_company(
                contract_uuid_or_id=contract_input,
            )

        if (
            resolved_contract is not None
            and resolved_contract.wedding_id != instance.wedding_id
        ):
            raise DomainIntegrityError(
                detail=(
                    "O contrato vinculado deve pertencer ao mesmo casamento da despesa."
                ),
                code="expense_contract_wedding_mismatch",
            )

        instance.contract = resolved_contract

    @staticmethod
    def _apply_contract_and_supplier_updates(
        instance: Expense, data: dict[str, Any], updated_fields: set[str]
    ) -> bool:
        """Atualiza contrato e fornecedor mantendo canonicidade via contrato."""
        contract_changed = "contract" in data
        if contract_changed:
            ExpenseService._resolve_contract(instance, data.pop("contract"))
            updated_fields.add("contract")
            if instance.contract_id is not None:
                instance.supplier = None
                updated_fields.add("supplier")

        if "supplier" in data:
            supplier_input = data.pop("supplier")
            if instance.contract_id is not None:
                instance.supplier = None
            elif supplier_input:
                instance.supplier = get_supplier_for_company(
                    supplier_uuid_or_id=supplier_input
                )
            else:
                instance.supplier = None
            updated_fields.add("supplier")
        return contract_changed

    @staticmethod
    @transaction.atomic
    def update(instance: Expense, payload: ExpensePatchIn) -> Expense:
        """Atualiza os dados de uma despesa existente.

        Trata a re-distribuição de parcelas caso o valor total ou a quantidade de
        parcelas sejam alterados, validando a regra BR-F02 quando aplicável.

        Raises:
            BusinessRuleViolation: Se a alteração de valor for bloqueada por parcelas
                já pagas ou se violar a consistência do model.
        """
        validate_current_tenant_ownership(
            instance,
            detail="Despesa não encontrada ou acesso negado.",
            code="expense_not_found_or_denied",
        )
        tenant_id = get_current_tenant_id() or instance.company_id
        logger.info(
            f"Atualizando Despesa uuid={instance.uuid} por company_id={tenant_id}"
        )

        updated_fields: set[str] = set()
        data = payload.model_dump(exclude_unset=True)

        contract_changed = ExpenseService._apply_contract_and_supplier_updates(
            instance, data, updated_fields
        )

        amount_changed = (
            "actual_amount" in data and data["actual_amount"] != instance.actual_amount
        )

        # BR-F02: validar somente se contract ou actual_amount estão sendo alterados
        if contract_changed or amount_changed:
            ExpenseService._validate_br_f02(instance, data)

        # Atualização dinâmica dos campos
        for field, value in data.items():
            if field == "description" and value is None:
                value = ""
            setattr(instance, field, value)
            updated_fields.add(field)

        if amount_changed:
            # Auto-redistribute: ajusta o valor das parcelas existentes
            # para o novo valor total (BR-F01)
            if instance.has_paid_installments:
                raise BusinessRuleViolation(
                    detail=(
                        "Não é possível alterar o valor total pois existem "
                        "parcelas marcadas como pagas. Crie uma nova despesa."
                    ),
                    code="amount_change_blocked_by_paid",
                )
            InstallmentService.redistribute(
                expense=instance,
                num_installments=Installment.objects.filter(expense=instance).count(),
                first_due_date=(instance.first_due_date or date.today()),
            )

        if updated_fields:
            updated_fields.add("updated_at")
            try:
                instance.save(update_fields=list(updated_fields))
            except DjangoValidationError as e:
                logger.warning(
                    f"Falha de validação ao atualizar despesa uuid={instance.uuid} "
                    f"por company_id={tenant_id}: {e}"
                )
                detail = "; ".join(e.messages) if e.messages else str(e)
                raise BusinessRuleViolation(
                    detail=detail,
                    code="expense_validation_error",
                ) from e

        logger.info(f"Despesa uuid={instance.uuid} atualizado com sucesso.")
        return instance

    @staticmethod
    @transaction.atomic
    def delete(instance: Expense) -> None:
        """Exclui uma despesa existente.

        Previamente valida a propriedade pelo tenant ativo. Exclui a despesa e
        remove todas as parcelas vinculadas em cascata.
        """
        validate_current_tenant_ownership(
            instance,
            detail="Despesa não encontrada ou acesso negado.",
            code="expense_not_found_or_denied",
        )
        tenant_id = get_current_tenant_id() or instance.company_id
        logger.info(
            f"Tentativa de deleção da Despesa uuid={instance.uuid} "
            f"por company_id={tenant_id}"
        )

        delete_payment_events_for_expense(expense=instance)
        instance.delete()
        logger.warning(
            f"Despesa uuid={instance.uuid} DESTRUÍDA por company_id={tenant_id}"
        )

    @staticmethod
    @transaction.atomic
    def renegotiate_installments(
        expense: Expense,
        num_installments: int,
        first_due_date: date | None = None,
    ) -> Expense:
        """Renegocia e redistribui as parcelas de uma despesa.

        Remove as parcelas anteriores e gera um novo cronograma com a quantidade
        de parcelas informada e data de primeiro vencimento.

        Raises:
            BusinessRuleViolation: Se o número de parcelas for menor que 1 ou
                se houver parcelas já pagas.
        """
        validate_current_tenant_ownership(
            expense,
            detail="Despesa não encontrada ou acesso negado.",
            code="expense_not_found_or_denied",
        )

        if num_installments < 1:
            raise BusinessRuleViolation(
                detail="O número de parcelas deve ser pelo menos 1.",
                code="invalid_installment_number",
            )

        first_due = first_due_date or expense.first_due_date or date.today()

        InstallmentService.redistribute(
            expense=expense,
            num_installments=num_installments,
            first_due_date=first_due,
        )
        return expense
