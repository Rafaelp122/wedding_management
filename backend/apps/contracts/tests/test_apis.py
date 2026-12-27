"""
Testes de rotas da API Ninja para Contratos e Termos Aditivos (/contracts/).
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import Any, cast

import pytest
from django.test import Client

from apps.clients.tests.factories import ClientFactory as _ClientFactory
from apps.contracts.models import Contract, ContractAddendum
from apps.contracts.tests.factories import (
    ContractAddendumFactory as _ContractAddendumFactory,
)
from apps.contracts.tests.factories import (
    ContractFactory as _ContractFactory,
)
from apps.contracts.tests.factories import SupplierFactory as _SupplierFactory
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


@pytest.mark.django_db
class TestContractsAPI:
    """Testes de integração dos endpoints HTTP de Contratos."""

    def test_list_contracts_api(self, auth_client: Client, user: Any) -> None:
        """GET /api/v1/contracts/ lista os contratos do tenant autenticado."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        ContractFactory(company=user.company, wedding=wedding)
        ContractFactory(company=user.company, wedding=wedding)

        response = auth_client.get("/api/v1/contracts/")
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert len(data["items"]) >= 2

    def test_create_contract_api_supplier_and_planner(
        self, auth_client: Client, user: Any
    ) -> None:
        """POST /api/v1/contracts/ cria contratos de fornecedor e de assessoria."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        supplier = SupplierFactory(company=user.company)
        client = ClientFactory(company=user.company)

        # 1. Contrato de fornecedor
        supplier_payload = {
            "wedding": str(wedding.uuid),
            "supplier": str(supplier.uuid),
            "contract_type": "SUPPLIER",
            "name": "Bolo e Doces",
            "total_amount": "3200.00",
            "status": "DRAFT",
        }
        res_supplier = auth_client.post(
            "/api/v1/contracts/",
            data=supplier_payload,
            content_type="application/json",
        )
        assert res_supplier.status_code == 201
        data_sup = res_supplier.json()
        assert data_sup["contract_type"] == "SUPPLIER"
        assert data_sup["total_amount"] == "3200.00"

        # 2. Contrato de assessoria
        planner_payload = {
            "wedding": str(wedding.uuid),
            "client": str(client.uuid),
            "contract_type": "PLANNER",
            "service_tier": "COMPLETA",
            "name": "Assessoria Completa dos Sonhos",
            "total_amount": "8000.00",
            "installments_count": 5,
            "status": "DRAFT",
        }
        res_planner = auth_client.post(
            "/api/v1/contracts/",
            data=planner_payload,
            content_type="application/json",
        )
        assert res_planner.status_code == 201
        data_plan = res_planner.json()
        assert data_plan["contract_type"] == "PLANNER"
        assert data_plan["service_tier"] == "COMPLETA"
        assert data_plan["total_amount"] == "8000.00"

    def test_retrieve_contract_and_details_api(
        self, auth_client: Client, user: Any
    ) -> None:
        """GET /api/v1/contracts/{uuid}/ e /details/ retornam os dados consolidados."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        contract = ContractFactory(company=user.company, wedding=wedding)

        res_single = auth_client.get(f"/api/v1/contracts/{contract.uuid}/")
        assert res_single.status_code == 200
        assert res_single.json()["uuid"] == str(contract.uuid)

        res_details = auth_client.get(f"/api/v1/contracts/{contract.uuid}/details/")
        assert res_details.status_code == 200
        assert "contract" in res_details.json()
        assert "items" in res_details.json()
        assert "addendums" in res_details.json()

    def test_update_and_sign_contract_api(self, auth_client: Client, user: Any) -> None:
        """PATCH e POST sign atualizam e formalizam contrato."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        contract = ContractFactory(company=user.company, wedding=wedding)

        patch_res = auth_client.patch(
            f"/api/v1/contracts/{contract.uuid}/",
            data={"total_amount": "9500.00"},
            content_type="application/json",
        )
        assert patch_res.status_code == 200
        assert patch_res.json()["total_amount"] == "9500.00"

        sign_res = auth_client.post(
            f"/api/v1/contracts/{contract.uuid}/sign/",
            data={"signed_date": str(dt.date.today())},
            content_type="application/json",
        )
        assert sign_res.status_code == 200
        assert sign_res.json()["status"] == "SIGNED"

    def test_contract_addendums_crud_api(self, auth_client: Client, user: Any) -> None:
        """Rotas de aditivos: criação, listagem, assinatura e cancelamento."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        contract = ContractFactory(company=user.company, wedding=wedding)

        # 1. Criação de aditivo
        addendum_payload = {
            "amount": "1800.00",
            "justification": "Inclusão de iluminação cênica",
        }
        res_create = auth_client.post(
            f"/api/v1/contracts/{contract.uuid}/addendums/",
            data=addendum_payload,
            content_type="application/json",
        )
        assert res_create.status_code == 201
        addendum_data = res_create.json()
        addendum_uuid = addendum_data["uuid"]
        assert addendum_data["amount"] == "1800.00"
        assert addendum_data["status"] == "PENDING"

        # 2. Listagem paginada de aditivos
        res_list = auth_client.get(f"/api/v1/contracts/{contract.uuid}/addendums/")
        assert res_list.status_code == 200
        assert len(res_list.json()["items"]) == 1
        assert res_list.json()["count"] == 1

        # 3. Assinatura de aditivo
        res_sign = auth_client.post(
            f"/api/v1/contracts/{contract.uuid}/addendums/{addendum_uuid}/sign/",
            data={"signed_date": str(dt.date.today())},
            content_type="application/json",
        )
        assert res_sign.status_code == 200
        assert res_sign.json()["status"] == "SIGNED"

        # 4. Cancelamento de aditivo SIGNED é bloqueado (imutável)
        res_cancel = auth_client.post(
            f"/api/v1/contracts/{contract.uuid}/addendums/{addendum_uuid}/cancel/",
        )
        assert res_cancel.status_code == 422

        # 5. Aditivo PENDING pode ser cancelado normalmente
        res_pending = auth_client.post(
            f"/api/v1/contracts/{contract.uuid}/addendums/",
            data={"amount": "300.00", "justification": "Ajuste cancelável"},
            content_type="application/json",
        )
        assert res_pending.status_code == 201
        pending_uuid = res_pending.json()["uuid"]
        res_cancel_pending = auth_client.post(
            f"/api/v1/contracts/{contract.uuid}/addendums/{pending_uuid}/cancel/",
        )
        assert res_cancel_pending.status_code == 200
        assert res_cancel_pending.json()["status"] == "CANCELED"

    def test_contract_lifecycle_endpoints_and_cross_tenant_404(
        self, auth_client: Client, user: Any
    ) -> None:
        """Endpoints de ciclo de vida funcionam no tenant ativo e isolam outros tenants."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        contract = ContractFactory(company=user.company, wedding=wedding)

        res_pending = auth_client.post(
            f"/api/v1/contracts/{contract.uuid}/send-to-pending/"
        )
        assert res_pending.status_code == 200
        assert res_pending.json()["status"] == "PENDING"

        res_draft = auth_client.post(
            f"/api/v1/contracts/{contract.uuid}/revert-to-draft/"
        )
        assert res_draft.status_code == 200
        assert res_draft.json()["status"] == "DRAFT"

        res_cancel = auth_client.post(f"/api/v1/contracts/{contract.uuid}/cancel/")
        assert res_cancel.status_code == 200
        assert res_cancel.json()["status"] == "CANCELED"

        res_delete = auth_client.delete(f"/api/v1/contracts/{contract.uuid}/")
        assert res_delete.status_code == 204

        other_company = CompanyFactory()
        other_wedding = cast(Wedding, WeddingFactory(company=other_company))
        other_contract = ContractFactory(company=other_company, wedding=other_wedding)

        assert (
            auth_client.get(f"/api/v1/contracts/{other_contract.uuid}/").status_code
            == 404
        )
        assert (
            auth_client.get(
                f"/api/v1/contracts/{other_contract.uuid}/details/"
            ).status_code
            == 404
        )
        assert (
            auth_client.delete(f"/api/v1/contracts/{other_contract.uuid}/").status_code
            == 404
        )

    def test_contracts_summary_search_and_progress_fields(
        self, auth_client: Client, user: Any
    ) -> None:
        """GET /contracts/summary/ e campos anotados wedding_name/total_paid/progress_percent."""
        from apps.finances.tests.factories import (
            BudgetCategoryFactory,
            BudgetFactory,
            ExpenseFactory,
            InstallmentFactory,
        )

        wedding = cast(
            Wedding,
            WeddingFactory(company=user.company, groom_name="Lucas", bride_name="Ana"),
        )
        supplier = SupplierFactory(company=user.company)
        contract_signed = ContractFactory(
            company=user.company,
            wedding=wedding,
            contract_type=Contract.ContractTypeChoices.SUPPLIER,
            supplier=supplier,
            service_tier=None,
            name="Buffet Premium",
            status=Contract.StatusChoices.SIGNED,
            signed_date=dt.date.today(),
            pdf_file="contracts/test/buffet.pdf",
            expiration_date=dt.date.today() + dt.timedelta(days=10),
            total_amount=Decimal("2000.00"),
        )
        ContractAddendumFactory(
            company=user.company,
            wedding=wedding,
            contract=contract_signed,
            amount=Decimal("500.00"),
            status=ContractAddendum.StatusChoices.PENDING,
        )
        budget = BudgetFactory(company=user.company, wedding=wedding)
        category = BudgetCategoryFactory(
            company=user.company, budget=budget, wedding=wedding
        )
        expense: Any = ExpenseFactory(
            company=user.company,
            wedding=wedding,
            category=category,
            contract=contract_signed,
            estimated_amount=Decimal("2000.00"),
            actual_amount=Decimal("2000.00"),
        )
        InstallmentFactory(
            company=user.company,
            wedding=wedding,
            expense=expense,
            amount=Decimal("1000.00"),
            status="PAID",
            paid_date=dt.date.today(),
        )
        ContractFactory(
            company=user.company,
            wedding=wedding,
            contract_type=Contract.ContractTypeChoices.PLANNER,
            supplier=None,
            service_tier=Contract.ServiceTierChoices.COMPLETA,
            name="Assessoria Completa",
            status=Contract.StatusChoices.PENDING,
            total_amount=Decimal("3000.00"),
        )

        res_summary = auth_client.get(
            f"/api/v1/contracts/summary/?wedding_id={wedding.uuid}"
        )
        assert res_summary.status_code == 200
        summary = res_summary.json()
        assert summary["total"] == 2
        assert summary["signed"] == 1
        assert summary["pending"] == 1
        assert summary["supplier_count"] == 1
        assert summary["planner_count"] == 1
        assert summary["expiring_soon"] == 1
        assert Decimal(summary["effective_total"]) == Decimal("5000.00")
        assert Decimal(summary["pending_addendums_total"]) == Decimal("500.00")

        res_search = auth_client.get("/api/v1/contracts/?search=Lucas")
        assert res_search.status_code == 200
        items = res_search.json()["items"]
        assert len(items) == 2

        buffet = next(i for i in items if i["uuid"] == str(contract_signed.uuid))
        assert buffet["wedding_name"] == "Lucas & Ana"
        assert buffet["expense_uuid"] == str(expense.uuid)
        assert Decimal(buffet["total_paid"]) == Decimal("1000.00")
        assert buffet["progress_percent"] == 50
        assert Decimal(buffet["addendums_pending_total"]) == Decimal("500.00")
