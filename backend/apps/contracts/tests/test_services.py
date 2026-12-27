"""
Testes de serviços de aplicação para ContractService e ContractAddendumService.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import Any, cast
from unittest.mock import MagicMock, patch

import pytest
from django.db import transaction
from django.test import override_settings
from django.utils import timezone

from apps.clients.tests.factories import ClientFactory as _ClientFactory
from apps.contracts.models import Contract, ContractAddendum
from apps.contracts.schemas import (
    ContractAddendumIn,
    ContractAddendumSignIn,
    ContractFullCreateIn,
    ContractIn,
    ContractPatchIn,
)
from apps.contracts.services import ContractAddendumService, ContractService
from apps.contracts.tests.factories import (
    ContractAddendumFactory as _ContractAddendumFactory,
)
from apps.contracts.tests.factories import (
    ContractFactory as _ContractFactory,
)
from apps.contracts.tests.factories import SupplierFactory as _SupplierFactory
from apps.core.exceptions import BusinessRuleViolation, ObjectNotFoundError
from apps.finances.models import Budget, BudgetCategory, Expense
from apps.finances.tests.factories import (
    BudgetCategoryFactory,
    BudgetFactory,
    ExpenseFactory,
    InstallmentFactory,
)
from apps.logistics.schemas import ItemIn
from apps.logistics.tests.factories import ItemFactory as _ItemFactory
from apps.tenants.context import tenant_context
from apps.tenants.exceptions import TenantContextMissingError
from apps.tenants.models import Company
from apps.tenants.tests.factories import CompanyFactory as _CompanyFactory
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def CompanyFactory(*args: Any, **kwargs: Any) -> Company:
    return cast(Company, _CompanyFactory(*args, **kwargs))


def ContractFactory(*args: Any, **kwargs: Any) -> Contract:
    return cast(Contract, _ContractFactory(*args, **kwargs))


def ContractAddendumFactory(*args: Any, **kwargs: Any) -> ContractAddendum:
    return cast(ContractAddendum, _ContractAddendumFactory(*args, **kwargs))


def SupplierFactory(*args: Any, **kwargs: Any) -> Any:
    return _SupplierFactory(*args, **kwargs)


def ClientFactory(*args: Any, **kwargs: Any) -> Any:
    return _ClientFactory(*args, **kwargs)


def WeddingFactory(*args: Any, **kwargs: Any) -> Any:
    return _WeddingFactory(*args, **kwargs)


def ItemFactory(*args: Any, **kwargs: Any) -> Any:
    return _ItemFactory(*args, **kwargs)


@pytest.mark.django_db
class TestContractService:
    """Testes dos métodos de escrita e orquestração de ContractService."""

    def test_create_supplier_contract(self, user: Any, tenant_ctx: Company) -> None:
        """Criação básica de contrato de fornecedor."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        supplier = SupplierFactory(company=user.company)

        payload = ContractIn(
            wedding=wedding.uuid,
            supplier=supplier.uuid,
            contract_type="SUPPLIER",
            name="Fotografia",
            total_amount=Decimal("4500.00"),
            description="Cobertura de cerimônia e festa",
        )

        contract = ContractService.create(payload=payload)

        assert contract.pk is not None
        assert contract.company == user.company
        assert contract.wedding == wedding
        assert contract.supplier == supplier
        assert contract.total_amount == Decimal("4500.00")
        assert contract.contract_type == "SUPPLIER"

    def test_create_planner_contract(self, user: Any, tenant_ctx: Company) -> None:
        """Criação de contrato de assessoria via ContractService."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        client = ClientFactory(company=user.company)

        payload = ContractIn(
            wedding=wedding.uuid,
            contract_type="PLANNER",
            service_tier="COMPLETA",
            client=client.uuid,
            name="Assessoria Master",
            total_amount=Decimal("7000.00"),
            installments_count=4,
        )

        contract = ContractService.create(payload=payload)

        assert contract.pk is not None
        assert contract.contract_type == "PLANNER"
        assert contract.service_tier == "COMPLETA"
        assert contract.supplier is None
        assert contract.client == client
        assert contract.total_amount == Decimal("7000.00")
        assert contract.installments_count == 4

    def test_create_contract_without_context_and_cross_tenant_errors(
        self, user: Any
    ) -> None:
        """Criação falha sem contexto ou para casamento de outro tenant."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        supplier = SupplierFactory(company=user.company)
        payload = ContractIn(
            wedding=wedding.uuid,
            supplier=supplier.uuid,
            contract_type="SUPPLIER",
            name="Contrato Isolado",
            total_amount=Decimal("1000.00"),
        )

        with pytest.raises(TenantContextMissingError):
            ContractService.create(payload=payload)

        other_company = CompanyFactory()
        with tenant_context(other_company):
            with pytest.raises(ObjectNotFoundError):
                ContractService.create(payload=payload)

    def test_create_full_with_items_and_expense(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """Criação atômica de contrato, itens e despesa vinculada."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        supplier = SupplierFactory(company=user.company)
        budget = cast(Budget, BudgetFactory(company=user.company, wedding=wedding))
        category = cast(
            BudgetCategory,
            BudgetCategoryFactory(company=user.company, budget=budget, wedding=wedding),
        )

        payload = ContractFullCreateIn(
            wedding=wedding.uuid,
            supplier=supplier.uuid,
            name="Locação de Mobiliário",
            total_amount=Decimal("3000.00"),
            items=[
                ItemIn(name="Mesa Redonda", quantity=20),
                ItemIn(name="Cadeira Dior", quantity=160),
            ],
            create_expense=True,
            expense_category=category.uuid,
            expense_num_installments=2,
            expense_first_due_date=dt.date.today(),
        )

        contract = ContractService.create_full_from_payload(payload=payload)

        assert contract.pk is not None
        assert contract.items.count() == 2
        assert Expense.objects.filter(contract=contract).exists()

    def test_create_full_links_existing_unlinked_items(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """Criação atômica vincula itens logísticos pré-existentes sem contrato."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        supplier = SupplierFactory(company=user.company)
        existing_a = ItemFactory(
            company=user.company, wedding=wedding, contract=None, name="Bolo"
        )
        existing_b = ItemFactory(
            company=user.company, wedding=wedding, contract=None, name="Doces"
        )

        payload = ContractFullCreateIn(
            wedding=wedding.uuid,
            supplier=supplier.uuid,
            name="Confeitaria",
            total_amount=Decimal("2500.00"),
            existing_item_uuids=[existing_a.uuid, existing_b.uuid],
            items=[ItemIn(name="Bem-casados", quantity=200)],
        )

        contract = ContractService.create_full_from_payload(payload=payload)

        existing_a.refresh_from_db()
        existing_b.refresh_from_db()
        assert existing_a.contract_id == contract.pk
        assert existing_b.contract_id == contract.pk
        assert contract.items.count() == 3

    def test_update_contract(self, user: Any, tenant_ctx: Company) -> None:
        """Atualização parcial dos campos de um contrato."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        contract = ContractFactory(company=user.company, wedding=wedding)

        patch_payload = ContractPatchIn(
            name="Novo Nome Atualizado",
            total_amount=Decimal("6000.00"),
        )
        updated = ContractService.update(instance=contract, payload=patch_payload)

        assert updated.name == "Novo Nome Atualizado"
        assert updated.total_amount == Decimal("6000.00")

    def test_update_rejects_locked_status_and_type(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """Status e tipo exigem endpoints dedicados (422 via envelope)."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        contract = ContractFactory(company=user.company, wedding=wedding)

        with pytest.raises(BusinessRuleViolation) as excinfo:
            ContractService.update(
                instance=contract,
                payload=ContractPatchIn(status="SIGNED"),
            )
        assert excinfo.value.code == "contract_locked_field_update"

        with pytest.raises(BusinessRuleViolation) as excinfo:
            ContractService.update(
                instance=contract,
                payload=ContractPatchIn(contract_type="SUPPLIER"),
            )
        assert excinfo.value.code == "contract_locked_field_update"

    def test_update_rejects_total_amount_when_signed(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """Valor de contrato assinado só muda via aditivo."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        contract = ContractFactory(company=user.company, wedding=wedding)
        contract.sign(signed_date=dt.date.today())
        contract.save()

        with pytest.raises(BusinessRuleViolation) as excinfo:
            ContractService.update(
                instance=contract,
                payload=ContractPatchIn(total_amount=Decimal("9999.00")),
            )
        assert excinfo.value.code == "contract_signed_value_locked"

    def test_sign_persists_auto_signed_date(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """Assinatura sem data preenche e persiste a data de hoje."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        contract = ContractFactory(company=user.company, wedding=wedding)

        signed = ContractService.sign(instance=contract)
        assert signed.signed_date == timezone.localdate()

        signed.refresh_from_db()
        assert signed.signed_date == timezone.localdate()
        assert signed.status == Contract.StatusChoices.SIGNED

    def test_cannot_delete_signed_contract(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """Contrato formalmente assinado não pode ser excluído."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        contract = ContractFactory(
            company=user.company,
            wedding=wedding,
            status=Contract.StatusChoices.PENDING,
        )

        # Formaliza a assinatura
        contract.sign(signed_date=dt.date.today(), pdf_file="dummy.pdf")
        contract.save()

        with pytest.raises(BusinessRuleViolation) as excinfo:
            ContractService.delete(instance=contract)
        assert "não é possível excluir" in str(excinfo.value).lower()

    def test_status_lifecycle_methods_and_cross_tenant_isolation(
        self, user: Any
    ) -> None:
        """Transições de ciclo de vida exigem posse do tenant ativo."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        contract = ContractFactory(company=user.company, wedding=wedding)
        other_company = CompanyFactory()

        with tenant_context(other_company):
            with pytest.raises(ObjectNotFoundError):
                ContractService.send_to_pending(instance=contract)
            with pytest.raises(ObjectNotFoundError):
                ContractService.cancel(instance=contract)

        with tenant_context(user.company):
            pending = ContractService.send_to_pending(instance=contract)
            assert pending.status == Contract.StatusChoices.PENDING

            draft = ContractService.revert_to_draft(instance=pending)
            assert draft.status == Contract.StatusChoices.DRAFT

            transitioned = ContractService.transition_status(
                instance=draft, target_status=Contract.StatusChoices.PENDING
            )
            assert transitioned.status == Contract.StatusChoices.PENDING

            canceled = ContractService.cancel(instance=transitioned)
            assert canceled.status == Contract.StatusChoices.CANCELED

    @override_settings(AWS_STORAGE_BUCKET_NAME="test-bucket")
    def test_generate_upload_url_builds_tenant_prefix_and_isolates(
        self, user: Any
    ) -> None:
        """Geração de URL pré-assinada usa prefixo da empresa ativa e falha fora/cross."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        other_company = CompanyFactory()
        other_wedding = cast(Wedding, WeddingFactory(company=other_company))
        mock_storage = MagicMock()
        mock_storage.generate_presigned_put_url.return_value = "https://r2.test/put"

        with pytest.raises(TenantContextMissingError):
            ContractService.generate_upload_url(
                wedding_id=wedding.uuid,
                filename="contrato.pdf",
                storage_service=mock_storage,
            )

        with tenant_context(user.company):
            result = ContractService.generate_upload_url(
                wedding_id=wedding.uuid,
                filename="contrato.pdf",
                storage_service=mock_storage,
            )
            assert result["upload_url"] == "https://r2.test/put"
            assert result["object_key"].startswith(
                f"contracts/{user.company.uuid}/{wedding.uuid}/"
            )

            with pytest.raises(ObjectNotFoundError):
                ContractService.generate_upload_url(
                    wedding_id=other_wedding.uuid,
                    filename="contrato.pdf",
                    storage_service=mock_storage,
                )


@pytest.mark.django_db
class TestContractAddendumService:
    """Testes dos métodos de ContractAddendumService."""

    def test_create_and_sign_addendum_for_supplier_contract(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """Criação e assinatura de aditivo com atualização de despesa em fornecedor."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        contract = ContractFactory(
            company=user.company,
            wedding=wedding,
            total_amount=Decimal("5000.00"),
        )

        # Cria despesa associada
        budget = cast(Budget, BudgetFactory(company=user.company, wedding=wedding))
        category = cast(
            BudgetCategory,
            BudgetCategoryFactory(company=user.company, budget=budget, wedding=wedding),
        )
        expense = cast(
            Expense,
            ExpenseFactory(
                company=user.company,
                wedding=wedding,
                category=category,
                contract=contract,
                name="Despesa Contrato Fornecedor",
                estimated_amount=Decimal("5000.00"),
                actual_amount=Decimal("5000.00"),
            ),
        )
        InstallmentFactory(
            company=user.company,
            expense=expense,
            amount=Decimal("5000.00"),
            installment_number=1,
            due_date=dt.date.today(),
        )

        payload = ContractAddendumIn(
            amount=Decimal("1500.00"),
            justification="Acréscimo de serviços",
            signed_date=dt.date.today(),
        )

        addendum = ContractAddendumService.create(
            contract_id=contract.uuid,
            payload=payload,
        )

        assert addendum.status == ContractAddendum.StatusChoices.PENDING

        signed_addendum = ContractAddendumService.sign(
            contract_id=contract.uuid,
            addendum_id=addendum.uuid,
            payload=ContractAddendumSignIn(signed_date=dt.date.today()),
        )

        assert signed_addendum.status == ContractAddendum.StatusChoices.SIGNED
        expense.refresh_from_db()
        assert expense.actual_amount == Decimal("6500.00")

    def test_create_and_sign_addendum_for_planner_contract(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """TESTE OBRIGATÓRIO: Criação e assinatura de aditivo em contrato de ASSESSORIA (PLANNER).

        Valida que o aditivo em contrato de assessoria reflete na despesa de honorários.
        """
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        planner_contract = ContractFactory(
            company=user.company,
            wedding=wedding,
            total_amount=Decimal("8000.00"),
            service_tier=Contract.ServiceTierChoices.COMPLETA,
        )

        budget = cast(Budget, BudgetFactory(company=user.company, wedding=wedding))
        category = cast(
            BudgetCategory,
            BudgetCategoryFactory(company=user.company, budget=budget, wedding=wedding),
        )
        planner_expense = cast(
            Expense,
            ExpenseFactory(
                company=user.company,
                wedding=wedding,
                category=category,
                contract=planner_contract,
                name="Honorários de Assessoria",
                estimated_amount=Decimal("8000.00"),
                actual_amount=Decimal("8000.00"),
            ),
        )
        InstallmentFactory(
            company=user.company,
            expense=planner_expense,
            amount=Decimal("8000.00"),
            installment_number=1,
            due_date=dt.date.today(),
        )

        addendum_payload = ContractAddendumIn(
            amount=Decimal("2500.00"),
            justification="Consultoria extra para escolha de vestidos e padrinhos",
        )

        addendum = ContractAddendumService.create(
            contract_id=planner_contract.uuid,
            payload=addendum_payload,
        )
        assert addendum.status == ContractAddendum.StatusChoices.PENDING

        signed_addendum = ContractAddendumService.sign(
            contract_id=planner_contract.uuid,
            addendum_id=addendum.uuid,
            payload=ContractAddendumSignIn(signed_date=dt.date.today()),
        )

        assert signed_addendum.status == ContractAddendum.StatusChoices.SIGNED
        planner_expense.refresh_from_db()
        assert planner_expense.actual_amount == Decimal("10500.00")
        assert planner_contract.effective_amount == Decimal("10500.00")

    def test_sign_addendum_captures_company_id_and_enqueues_on_commit(
        self,
        user: Any,
        monkeypatch: pytest.MonkeyPatch,
        django_capture_on_commit_callbacks: Any,
    ) -> None:
        """Assinatura de aditivo captura company_id e enfileira task pós-commit."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        contract = ContractFactory(
            company=user.company,
            wedding=wedding,
            total_amount=Decimal("5000.00"),
        )
        addendum = ContractAddendumFactory(
            company=user.company,
            wedding=wedding,
            contract=contract,
            amount=Decimal("750.00"),
        )
        mock_adjust = MagicMock()
        mock_task = MagicMock()
        monkeypatch.setattr(
            "apps.contracts.services.contract_addendum_service.add_expense_adjustment_from_addendum",
            mock_adjust,
        )
        monkeypatch.setattr(
            "apps.contracts.tasks.on_contract_addendum_signed_task",
            mock_task,
        )

        with django_capture_on_commit_callbacks(execute=True):
            with tenant_context(user.company):
                signed = ContractAddendumService.sign(
                    contract_id=contract.uuid,
                    addendum_id=addendum.uuid,
                    payload=ContractAddendumSignIn(signed_date=dt.date.today()),
                )

        assert signed.status == ContractAddendum.StatusChoices.SIGNED
        mock_adjust.assert_called_once_with(
            contract_uuid=contract.uuid,
            addendum_amount=Decimal("750.00"),
        )
        mock_task.enqueue.assert_called_once_with(
            user.company.id,
            str(contract.uuid),
            str(addendum.uuid),
            str(Decimal("750.00")),
        )

    def test_cancel_and_delete_addendum(self, user: Any, tenant_ctx: Company) -> None:
        """Cancelamento e exclusão de termo aditivo pendente."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        contract = ContractFactory(company=user.company, wedding=wedding)
        addendum = ContractAddendumFactory(
            contract=contract,
            company=user.company,
            wedding=wedding,
        )

        canceled = ContractAddendumService.cancel(
            contract_id=contract.uuid,
            addendum_id=addendum.uuid,
        )
        assert canceled.status == ContractAddendum.StatusChoices.CANCELED

        ContractAddendumService.delete(
            contract_id=contract.uuid,
            addendum_id=addendum.uuid,
        )
        assert not ContractAddendum.objects.filter(pk=addendum.pk).exists()


@pytest.mark.django_db
class TestContractStorageSecurity:
    """Testes de validação de chaves R2/S3 e remoção segura pós-commit."""

    @pytest.mark.parametrize(
        "build_bad_key",
        [
            lambda own_uuid, other_uuid: f"contracts/{other_uuid}/contrato.pdf",
            lambda own_uuid, other_uuid: f"contracts/{own_uuid}/../{other_uuid}/a.pdf",
            lambda own_uuid, other_uuid: f"/contracts/{own_uuid}/contrato.pdf",
        ],
    )
    def test_storage_key_rejects_cross_tenant_traversal_and_leading_slash(
        self,
        user: Any,
        tenant_ctx: Company,
        build_bad_key: Any,
    ) -> None:
        """Todos os pontos de entrada devem rejeitar chave fora do prefixo do tenant."""
        other_supplier = SupplierFactory()
        bad_key = build_bad_key(user.company.uuid, other_supplier.company.uuid)

        wedding = cast(Wedding, WeddingFactory(company=user.company))
        supplier = SupplierFactory(company=user.company)
        contract = ContractFactory(company=user.company, wedding=wedding)

        create_payload = ContractIn(
            wedding=wedding.uuid,
            contract_type=Contract.ContractTypeChoices.SUPPLIER,
            supplier=supplier.uuid,
            name="Contrato com Chave Inválida",
            total_amount=Decimal("2000.00"),
            pdf_file_key=bad_key,
        )
        with pytest.raises(BusinessRuleViolation) as exc_create:
            ContractService.create(payload=create_payload)
        assert exc_create.value.code == "invalid_storage_key"

        patch_payload = ContractPatchIn(pdf_file_key=bad_key)
        with pytest.raises(BusinessRuleViolation) as exc_update:
            ContractService.update(instance=contract, payload=patch_payload)
        assert exc_update.value.code == "invalid_storage_key"

        with pytest.raises(BusinessRuleViolation) as exc_upload:
            ContractService.upload_file(instance=contract, pdf_file_key=bad_key)
        assert exc_upload.value.code == "invalid_storage_key"

        with pytest.raises(BusinessRuleViolation) as exc_attach:
            ContractService.attach_file(instance=contract, file=bad_key)
        assert exc_attach.value.code == "invalid_storage_key"

        with pytest.raises(BusinessRuleViolation) as exc_sign:
            ContractService.sign(instance=contract, pdf_file_key=bad_key)
        assert exc_sign.value.code == "invalid_storage_key"

        addendum_payload = ContractAddendumIn(
            amount=Decimal("500.00"),
            justification="Teste chave inválida",
            pdf_file_key=bad_key,
        )
        with pytest.raises(BusinessRuleViolation) as exc_addendum:
            ContractAddendumService.create(
                contract_id=contract.uuid,
                payload=addendum_payload,
            )
        assert exc_addendum.value.code == "invalid_storage_key"

    def test_detach_and_delete_file_only_delete_storage_on_commit(
        self,
        user: Any,
        tenant_ctx: Company,
        django_capture_on_commit_callbacks: Any,
    ) -> None:
        """Exclusão no storage ocorre somente após commit, nunca em rollback."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        valid_key = f"contracts/{user.company.uuid}/{wedding.uuid}/doc-1.pdf"

        contract = ContractFactory(company=user.company, wedding=wedding)
        ContractService.upload_file(instance=contract, pdf_file_key=valid_key)

        # Rollback não deve disparar delete no storage
        with (
            patch.object(contract.pdf_file.storage, "delete") as mock_delete,
            django_capture_on_commit_callbacks(execute=True),
        ):
            with pytest.raises(RuntimeError, match="abort_tx"):
                with transaction.atomic():
                    ContractService.detach_file(instance=contract)
                    raise RuntimeError("abort_tx")
            mock_delete.assert_not_called()

        # Commit efetivo em detach_file deve deletar o arquivo uma única vez
        contract.refresh_from_db()
        assert contract.pdf_file.name == valid_key
        with (
            patch.object(contract.pdf_file.storage, "delete") as mock_delete,
            django_capture_on_commit_callbacks(execute=True),
        ):
            ContractService.detach_file(instance=contract)
        mock_delete.assert_called_once_with(valid_key)

        # Novo anexo + delete_file deve igualmente deletar no storage apenas no commit
        second_key = f"contracts/{user.company.uuid}/{wedding.uuid}/doc-2.pdf"
        ContractService.upload_file(instance=contract, pdf_file_key=second_key)
        contract.refresh_from_db()
        with (
            patch.object(contract.pdf_file.storage, "delete") as mock_delete,
            django_capture_on_commit_callbacks(execute=True),
        ):
            ContractService.delete_file(uuid=contract.uuid)
        mock_delete.assert_called_once_with(second_key)

    def test_storage_key_accepts_legacy_own_wedding_prefix_and_rejects_other_tenant(
        self,
        user: Any,
        tenant_ctx: Company,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """Fallback legado #497 aceita contracts/{own_wedding_uuid}/... e barra outro tenant."""
        own_wedding = cast(Wedding, WeddingFactory(company=user.company))
        other_wedding = cast(Wedding, WeddingFactory())

        legacy_key = f"contracts/{own_wedding.uuid}/legacy-id/doc.pdf"
        with caplog.at_level("WARNING"):
            assert ContractService.validate_storage_key(legacy_key) == legacy_key
        assert "Chave R2 legada aceita" in caplog.text

        other_legacy_key = f"contracts/{other_wedding.uuid}/legacy-id/doc.pdf"
        with pytest.raises(BusinessRuleViolation) as exc_info:
            ContractService.validate_storage_key(other_legacy_key)
        assert exc_info.value.code == "invalid_storage_key"

    def test_on_commit_storage_delete_failure_is_captured_without_raising(
        self,
        user: Any,
        tenant_ctx: Company,
        django_capture_on_commit_callbacks: Any,
    ) -> None:
        """Falha transitória do storage pós-commit deve ser logada sem quebrar o commit."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        valid_key = f"contracts/{user.company.uuid}/{wedding.uuid}/doc-err.pdf"
        contract = ContractFactory(company=user.company, wedding=wedding)
        ContractService.upload_file(instance=contract, pdf_file_key=valid_key)
        contract.refresh_from_db()

        with (
            patch.object(
                contract.pdf_file.storage,
                "delete",
                side_effect=RuntimeError("R2 unavailable"),
            ) as mock_delete,
            patch(
                "apps.contracts.services.contract_service.sentry_sdk.capture_exception"
            ) as mock_sentry,
            django_capture_on_commit_callbacks(execute=True),
        ):
            ContractService.detach_file(instance=contract)

        mock_delete.assert_called_once_with(valid_key)
        mock_sentry.assert_called_once()
        contract.refresh_from_db()
        assert not contract.pdf_file
