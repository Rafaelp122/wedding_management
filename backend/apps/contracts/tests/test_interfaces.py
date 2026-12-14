from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, cast
from unittest.mock import MagicMock

import pytest
from django.db import transaction

from apps.contracts.interfaces import (
    enqueue_guest_count_evaluation,
    get_contract_for_company,
    get_planner_contract_for_wedding,
    is_planner_contract_signed,
    list_contracts_for_wedding,
    save_planner_contract_for_wedding,
    sign_planner_contract_for_wedding,
)
from apps.contracts.models import Contract
from apps.contracts.tests.factories import (
    PlannerContractFactory as _PlannerContractFactory,
)
from apps.contracts.tests.factories import (
    SupplierContractFactory as _SupplierContractFactory,
)
from apps.core.exceptions import BusinessRuleViolation, ObjectNotFoundError
from apps.tenants.context import tenant_context
from apps.tenants.exceptions import TenantContextMissingError
from apps.tenants.models import Company
from apps.tenants.tests.factories import CompanyFactory as _CompanyFactory
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def CompanyFactory(*args: Any, **kwargs: Any) -> Company:
    return cast(Company, _CompanyFactory(*args, **kwargs))


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


def PlannerContractFactory(*args: Any, **kwargs: Any) -> Contract:
    return cast(Contract, _PlannerContractFactory(*args, **kwargs))


def SupplierContractFactory(*args: Any, **kwargs: Any) -> Contract:
    return cast(Contract, _SupplierContractFactory(*args, **kwargs))


@pytest.mark.django_db
class TestContractInterfaces:
    """Testes unitários para as interfaces públicas de Contratos."""

    def test_get_contract_for_company_success_and_isolation(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        wedding = WeddingFactory(company=user.company)
        contract = SupplierContractFactory(wedding=wedding, company=user.company)
        other_company = CompanyFactory()
        other_wedding = WeddingFactory(company=other_company)
        other_contract = SupplierContractFactory(
            wedding=other_wedding, company=other_company
        )

        retrieved = get_contract_for_company(
            contract_uuid_or_id=contract.uuid,
            select_related=["wedding"],
        )
        assert retrieved.pk == contract.pk

        with pytest.raises(ObjectNotFoundError):
            get_contract_for_company(contract_uuid_or_id=other_contract.uuid)

    def test_get_contract_for_company_without_context_raises_404(
        self, user: Any
    ) -> None:
        wedding = WeddingFactory(company=user.company)
        contract = SupplierContractFactory(wedding=wedding, company=user.company)

        with pytest.raises(ObjectNotFoundError):
            get_contract_for_company(contract_uuid_or_id=contract.uuid)

    def test_list_contracts_for_wedding_scoped_and_filtered(self, user: Any) -> None:
        wedding = WeddingFactory(company=user.company)
        planner = PlannerContractFactory(
            wedding=wedding, company=user.company, name="Assessoria"
        )
        supplier = SupplierContractFactory(
            wedding=wedding, company=user.company, name="Buffet"
        )
        other_company = CompanyFactory()
        other_wedding = WeddingFactory(company=other_company)
        SupplierContractFactory(wedding=other_wedding, company=other_company)

        # Fora de contexto falha fechado com lista vazia
        assert list_contracts_for_wedding(wedding_uuid=wedding.uuid) == []

        with tenant_context(user.company):
            all_contracts = list_contracts_for_wedding(wedding_uuid=wedding.uuid)
            assert [c.pk for c in all_contracts] == [planner.pk, supplier.pk]

            only_supplier = list_contracts_for_wedding(
                wedding_uuid=wedding.uuid,
                contract_type=Contract.ContractTypeChoices.SUPPLIER,
            )
            assert [c.pk for c in only_supplier] == [supplier.pk]

            assert list_contracts_for_wedding(wedding_uuid=other_wedding.uuid) == []

    def test_get_planner_contract_for_wedding(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        wedding = WeddingFactory(company=user.company)
        assert get_planner_contract_for_wedding(wedding=wedding) is None

        contract = PlannerContractFactory(wedding=wedding, company=user.company)
        retrieved = get_planner_contract_for_wedding(wedding=wedding)
        assert retrieved is not None
        assert retrieved.uuid == contract.uuid

        other_company = CompanyFactory()
        with tenant_context(other_company):
            assert get_planner_contract_for_wedding(wedding=wedding) is None

    def test_save_planner_contract_for_wedding_create_and_update(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        wedding = WeddingFactory(company=user.company)

        # 1. Criação
        contract, created = save_planner_contract_for_wedding(
            wedding=wedding,
            service_tier="COMPLETA",
            total_amount=Decimal("7500.00"),
            installments_count=3,
        )
        assert created is True
        assert contract.company == user.company
        assert contract.service_tier == "COMPLETA"
        assert contract.total_amount == Decimal("7500.00")
        assert contract.installments_count == 3
        assert contract.status == Contract.StatusChoices.DRAFT

        # 2. Atualização
        updated_contract, created = save_planner_contract_for_wedding(
            wedding=wedding,
            service_tier="PARCIAL",
            total_amount=Decimal("5000.00"),
        )
        assert created is False
        assert updated_contract.pk == contract.pk
        assert updated_contract.service_tier == "PARCIAL"
        assert updated_contract.total_amount == Decimal("5000.00")

    def test_save_planner_contract_cross_tenant_and_no_context_errors(
        self, user: Any
    ) -> None:
        wedding = WeddingFactory(company=user.company)

        with pytest.raises(TenantContextMissingError):
            save_planner_contract_for_wedding(wedding=wedding)

        other_company = CompanyFactory()
        with tenant_context(other_company):
            with pytest.raises(ObjectNotFoundError):
                save_planner_contract_for_wedding(wedding=wedding)

    def test_is_and_sign_planner_contract_for_wedding(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        wedding = WeddingFactory(company=user.company)
        PlannerContractFactory(
            wedding=wedding,
            company=user.company,
            status=Contract.StatusChoices.DRAFT,
            signed_date=None,
        )

        assert is_planner_contract_signed(wedding=wedding) is False

        signed = sign_planner_contract_for_wedding(
            wedding=wedding,
            signed_date=date(2026, 10, 1),
        )
        assert signed.status == Contract.StatusChoices.SIGNED
        assert signed.signed_date == date(2026, 10, 1)
        assert is_planner_contract_signed(wedding=wedding) is True

    def test_sign_planner_contract_not_found_raises(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        wedding = WeddingFactory(company=user.company)
        with pytest.raises(BusinessRuleViolation, match="contrato de assessoria"):
            sign_planner_contract_for_wedding(wedding=wedding)

    def test_enqueue_guest_count_evaluation_enqueues_on_commit(
        self,
        user: Any,
        monkeypatch: pytest.MonkeyPatch,
        django_capture_on_commit_callbacks: Any,
    ) -> None:
        wedding = WeddingFactory(company=user.company)
        mock_task = MagicMock()
        monkeypatch.setattr(
            "apps.contracts.tasks.evaluate_guest_count_impact_task",
            mock_task,
        )

        with django_capture_on_commit_callbacks(execute=True):
            with transaction.atomic():
                enqueue_guest_count_evaluation(
                    company_id=user.company.id,
                    wedding_uuid=wedding.uuid,
                    old_count=100,
                    new_count=150,
                )

        mock_task.enqueue.assert_called_once_with(
            user.company.id,
            str(wedding.uuid),
            100,
            150,
        )
