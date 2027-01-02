import json
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, cast

import pytest

from apps.contracts.models import Contract
from apps.contracts.schemas import ContractIn
from apps.contracts.services.contract_service import ContractService
from apps.contracts.tests.factories import (
    SupplierFactory as _SupplierFactory,
)
from apps.finances.models import Expense
from apps.finances.services.budget_service import BudgetService
from apps.finances.tests.factories import (
    BudgetCategoryFactory,
    BudgetFactory,
)
from apps.finances.tests.factories import ExpenseFactory as _ExpenseFactory
from apps.logistics.models import Item
from apps.logistics.schemas import ItemIn
from apps.logistics.services.item_service import ItemService
from apps.logistics.tests.factories import (
    ContractFactory as _ContractFactory,
)
from apps.logistics.tests.factories import (
    ItemFactory as _ItemFactory,
)
from apps.suppliers.models import Supplier
from apps.suppliers.schemas import SupplierIn
from apps.suppliers.services import SupplierService
from apps.tenants.context import tenant_context
from apps.users.models import User
from apps.users.tests.factories import UserFactory as _UserFactory
from apps.weddings.models import Wedding
from apps.weddings.schemas import WeddingIn
from apps.weddings.services import WeddingService
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def ContractFactory(*args: Any, **kwargs: Any) -> Contract:
    return cast(Contract, _ContractFactory(*args, **kwargs))


def ExpenseFactory(*args: Any, **kwargs: Any) -> Expense:
    return cast(Expense, _ExpenseFactory(*args, **kwargs))


def ItemFactory(*args: Any, **kwargs: Any) -> Item:
    return cast(Item, _ItemFactory(*args, **kwargs))


def SupplierFactory(*args: Any, **kwargs: Any) -> Supplier:
    return cast(Supplier, _SupplierFactory(*args, **kwargs))


def UserFactory(*args: Any, **kwargs: Any) -> User:
    return cast(User, _UserFactory(*args, **kwargs))


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


@pytest.fixture
def seed_data(user: User, django_user_model: Any) -> dict[str, Any]:
    wedding_date = date.today() + timedelta(days=30)
    # Planner alvo
    with tenant_context(user.company):
        my_wedding = WeddingService.create(
            WeddingIn(
                bride_name="Minha",
                groom_name="Noz",
                location="Local",
                date=wedding_date,
                template=None,
                expected_guests=None,
            ),
        )
        my_supplier = SupplierService.create(
            SupplierIn(
                name="Fornecedor Meu",
                cnpj="00.000.000/0001-91",
                phone="0",
                email="a@email.com",
                state="",
                website="",
            ),
        )
        my_contract = ContractService.create(
            ContractIn(
                wedding=my_wedding.uuid,
                supplier=my_supplier.uuid,
                name="Contrato Teste",
                total_amount=Decimal("100.00"),
                status="DRAFT",
            ),
        )
        BudgetService.get_or_create_for_wedding(my_wedding.uuid)
        my_item = ItemService.create(
            ItemIn(
                wedding=my_wedding.uuid,
                contract=my_contract.uuid,
                name="Item Meu",
                quantity=1,
            ),
        )

    # Planner alheio
    other_user = UserFactory(email="a@a.com")
    other_user.set_password("123")
    other_user.save()
    with tenant_context(other_user.company):
        other_wedding = WeddingService.create(
            WeddingIn(
                bride_name="Outra",
                groom_name="Noz",
                location="Local",
                date=wedding_date,
                template=None,
                expected_guests=None,
            ),
        )
        other_supplier = SupplierService.create(
            SupplierIn(
                name="Outro",
                cnpj="11.222.333/0001-81",
                phone="1",
                email="b@email.com",
                state="",
                website="",
            ),
        )
        other_contract = ContractService.create(
            ContractIn(
                wedding=other_wedding.uuid,
                supplier=other_supplier.uuid,
                name="Contrato Teste 2",
                total_amount=Decimal("100.00"),
                status="DRAFT",
            ),
        )
        ItemService.create(
            ItemIn(
                wedding=other_wedding.uuid,
                contract=other_contract.uuid,
                name="Item Outro",
                quantity=1,
            ),
        )
        ItemService.create(
            ItemIn(
                wedding=other_wedding.uuid,
                contract=other_contract.uuid,
                name="Item Alheio",
                quantity=1,
            ),
        )

    return {
        "my_supplier": my_supplier,
        "my_contract": my_contract,
        "my_item": my_item,
    }


@pytest.mark.django_db
class TestLogisticsNinjaAPI:
    def test_list_suppliers_isolation(
        self, auth_client: Any, seed_data: dict[str, Any]
    ) -> None:
        response = auth_client.get("/api/v1/suppliers/")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 1
        assert data["items"][0]["name"] == "Fornecedor Meu"

    def test_list_contracts_isolation(
        self, auth_client: Any, seed_data: dict[str, Any]
    ) -> None:
        response = auth_client.get("/api/v1/contracts/")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 1
        assert data["items"][0]["status"] == "DRAFT"

    def test_list_contracts_search_filter(
        self, auth_client: Any, seed_data: dict[str, Any]
    ) -> None:
        """GET /api/v1/contracts/?search=X filtra por termo textual."""
        response = auth_client.get(
            f"/api/v1/contracts/?search={seed_data['my_contract'].name}"
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) >= 1
        assert any(
            item["uuid"] == str(seed_data["my_contract"].uuid) for item in data["items"]
        )

    def test_list_items_isolation(
        self, auth_client: Any, seed_data: dict[str, Any]
    ) -> None:
        response = auth_client.get("/api/v1/logistics/items/")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 1
        assert data["items"][0]["name"] == "Item Meu"

    def test_create_supplier_success(self, auth_client: Any) -> None:
        payload = {
            "name": "Banda Ninja",
            "cnpj": "11.222.333/0001-81",
            "phone": "11999999999",
            "email": "banda@ninja.com",
            "is_active": True,
            "address": "Rua da Música, 456",
            "city": "Rio de Janeiro",
            "state": "RJ",
            "website": "https://bandaninja.com.br",
            "notes": "Banda de casamento",
        }
        response = auth_client.post(
            "/api/v1/suppliers/",
            data=payload,
            content_type="application/json",
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Banda Ninja"
        assert "uuid" in data
        assert data["address"] == "Rua da Música, 456"
        assert data["city"] == "Rio de Janeiro"
        assert data["state"] == "RJ"
        assert data["website"] == "https://bandaninja.com.br"
        assert data["notes"] == "Banda de casamento"

    def test_create_supplier_invalid_cnpj_returns_422(self, auth_client: Any) -> None:
        payload = {
            "name": "CNPJ Inválido",
            "cnpj": "123",
            "phone": "11999999999",
            "email": "invalido@email.com",
        }
        response = auth_client.post(
            "/api/v1/suppliers/",
            data=payload,
            content_type="application/json",
        )
        assert response.status_code == 422

    def test_create_supplier_invalid_cnpj_shows_friendly_message(
        self, auth_client: Any
    ) -> None:
        """CNPJ inválido deve retornar 422 com mensagem amigável, não regex cru."""
        payload = {
            "name": "CNPJ Inválido",
            "cnpj": "00.000.000/0000-0X",  # tamanho correto, formato inválido
            "phone": "11999999999",
            "email": "invalido@email.com",
        }
        response = auth_client.post(
            "/api/v1/suppliers/",
            data=payload,
            content_type="application/json",
        )
        assert response.status_code == 422
        body = response.json()
        detail = str(body.get("detail", ""))
        assert "formato" in detail.lower() or "XX.XXX" in detail

    def test_list_suppliers_filter_by_search(
        self, auth_client: Any, user: User
    ) -> None:
        with tenant_context(user.company):
            SupplierService.create(
                SupplierIn(
                    name="Buffet Estrela",
                    cnpj="00.000.000/0001-91",
                    phone="1",
                    email="buffet@email.com",
                    state="",
                    website="",
                ),
            )
            SupplierService.create(
                SupplierIn(
                    name="Fotógrafo Sol",
                    cnpj="00.000.000/0001-91",
                    phone="2",
                    email="foto@email.com",
                    state="",
                    website="",
                ),
            )
            SupplierService.create(
                SupplierIn(
                    name="Outro",
                    cnpj="00.000.000/0001-91",
                    phone="3",
                    email="outro@email.com",
                    state="",
                    website="",
                ),
            )

        response = auth_client.get("/api/v1/suppliers/?search=estrela")
        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 1
        assert len(data["items"]) == 1
        assert data["items"][0]["name"] == "Buffet Estrela"

    def test_list_suppliers_filter_by_is_active(
        self, auth_client: Any, user: User
    ) -> None:
        with tenant_context(user.company):
            SupplierService.create(
                SupplierIn(
                    name="Ativo",
                    cnpj="00.000.000/0001-91",
                    phone="1",
                    email="a@email.com",
                    state="",
                    website="",
                    is_active=True,
                ),
            )
            SupplierService.create(
                SupplierIn(
                    name="Inativo",
                    cnpj="00.000.000/0001-91",
                    phone="2",
                    email="b@email.com",
                    state="",
                    website="",
                    is_active=False,
                ),
            )

        response = auth_client.get("/api/v1/suppliers/?is_active=false")
        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 1
        assert data["items"][0]["name"] == "Inativo"

    def test_list_suppliers_filter_by_search_and_status(
        self, auth_client: Any, user: User
    ) -> None:
        with tenant_context(user.company):
            SupplierService.create(
                SupplierIn(
                    name="A Buffet",
                    cnpj="00.000.000/0001-91",
                    phone="1",
                    email="a@email.com",
                    state="",
                    website="",
                    is_active=True,
                ),
            )
            SupplierService.create(
                SupplierIn(
                    name="B Buffet",
                    cnpj="00.000.000/0001-91",
                    phone="2",
                    email="b@email.com",
                    state="",
                    website="",
                    is_active=False,
                ),
            )

        response = auth_client.get("/api/v1/suppliers/?search=buffet&is_active=true")
        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 1
        assert data["items"][0]["name"] == "A Buffet"

    def test_update_contract_success(
        self, auth_client: Any, seed_data: dict[str, Any]
    ) -> None:
        """Testa atualização de contrato com PATCH."""
        contract = seed_data["my_contract"]
        payload = {"name": "Contrato Atualizado"}
        response = auth_client.patch(
            f"/api/v1/contracts/{contract.uuid}/",
            data=payload,
            content_type="application/json",
        )
        assert response.status_code == 200
        assert response.json()["name"] == "Contrato Atualizado"

    def test_update_contract_wedding_field_is_ignored(
        self, auth_client: Any, seed_data: dict[str, Any], user: User
    ) -> None:
        """
        Testa que enviar o campo wedding no PATCH do contrato é ignorado (200)
        e não altera o casamento.
        """
        contract = seed_data["my_contract"]
        other_wedding = WeddingFactory(company=user.company)
        payload = {"name": "Novo Nome", "wedding": str(other_wedding.uuid)}
        response = auth_client.patch(
            f"/api/v1/contracts/{contract.uuid}/",
            data=payload,
            content_type="application/json",
        )
        assert response.status_code == 200
        contract.refresh_from_db()
        assert contract.name == "Novo Nome"
        assert contract.wedding.uuid == seed_data["my_contract"].wedding.uuid

    def test_delete_contract_success(
        self, auth_client: Any, seed_data: dict[str, Any]
    ) -> None:
        """Testa exclusão de contrato com DELETE."""
        contract = seed_data["my_contract"]
        response = auth_client.delete(f"/api/v1/contracts/{contract.uuid}/")
        assert response.status_code == 204

    def test_update_item_success(
        self, auth_client: Any, seed_data: dict[str, Any]
    ) -> None:
        """Testa atualização de item com PATCH."""
        item = seed_data["my_item"]
        payload = {"name": "Item Atualizado"}
        response = auth_client.patch(
            f"/api/v1/logistics/items/{item.uuid}/",
            data=payload,
            content_type="application/json",
        )
        assert response.status_code == 200
        assert response.json()["name"] == "Item Atualizado"

    def test_update_item_wedding_field_is_ignored(
        self, auth_client: Any, seed_data: dict[str, Any], user: User
    ) -> None:
        """
        Testa que enviar o campo wedding no PATCH do item é ignorado (200)
        e não altera o casamento.
        """
        item = seed_data["my_item"]
        other_wedding = WeddingFactory(company=user.company)
        payload = {"name": "Novo Nome", "wedding": str(other_wedding.uuid)}
        response = auth_client.patch(
            f"/api/v1/logistics/items/{item.uuid}/",
            data=payload,
            content_type="application/json",
        )
        assert response.status_code == 200
        item.refresh_from_db()
        assert item.name == "Novo Nome"
        assert item.wedding.uuid == seed_data["my_item"].wedding.uuid

    def test_delete_item_success(
        self, auth_client: Any, seed_data: dict[str, Any]
    ) -> None:
        """Testa exclusão de item com DELETE."""
        item = seed_data["my_item"]
        response = auth_client.delete(f"/api/v1/logistics/items/{item.uuid}/")
        assert response.status_code == 204

    def test_update_supplier_success(
        self, auth_client: Any, seed_data: dict[str, Any]
    ) -> None:
        """Testa atualização de fornecedor com PATCH."""
        supplier = seed_data["my_supplier"]
        payload = {"name": "Fornecedor Atualizado"}
        response = auth_client.patch(
            f"/api/v1/suppliers/{supplier.uuid}/",
            data=payload,
            content_type="application/json",
        )
        assert response.status_code == 200
        assert response.json()["name"] == "Fornecedor Atualizado"

    def test_delete_supplier_success(
        self, auth_client: Any, seed_data: dict[str, Any]
    ) -> None:
        """Exclusão falha (422) se há contrato vinculado; sucede (204) sem vínculos."""
        linked_supplier = seed_data["my_supplier"]
        res_blocked = auth_client.delete(f"/api/v1/suppliers/{linked_supplier.uuid}/")
        assert res_blocked.status_code == 422
        assert res_blocked.json()["code"] == "supplier_has_contracts"

        free_supplier = SupplierFactory(company=linked_supplier.company)
        response = auth_client.delete(f"/api/v1/suppliers/{free_supplier.uuid}/")
        assert response.status_code == 204

    def test_retrieve_contract(
        self, auth_client: Any, seed_data: dict[str, Any]
    ) -> None:
        response = auth_client.get(
            f"/api/v1/contracts/{seed_data['my_contract'].uuid}/"
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Contrato Teste"
        assert data["allowed_transitions"] == ["PENDING", "CANCELED"]
        assert "addendums_total_amount" in data
        assert "total_amount_with_addendums" in data

    def test_retrieve_contract_with_addendums_consolidated_totals(
        self, auth_client: Any, seed_data: dict[str, Any]
    ) -> None:
        """Consolidado SIGNED-only via aggregate da API."""
        parent = seed_data["my_contract"]
        addendum_payload = {
            "amount": "2500.00",
            "justification": "Aditivo 1",
        }
        res_create = auth_client.post(
            f"/api/v1/contracts/{parent.uuid}/addendums/",
            data=addendum_payload,
            content_type="application/json",
        )
        assert res_create.status_code == 201

        response = auth_client.get(f"/api/v1/contracts/{parent.uuid}/")
        assert response.status_code == 200
        data = response.json()
        assert data["addendums_count"] == 1
        assert Decimal(str(data["addendums_total"])) == Decimal("0.00")

        addendum_uuid = res_create.json()["uuid"]
        res_sign = auth_client.post(
            f"/api/v1/contracts/{parent.uuid}/addendums/{addendum_uuid}/sign/",
            data=json.dumps({"signed_date": str(date.today())}),
            content_type="application/json",
        )
        assert res_sign.status_code == 200

        response = auth_client.get(f"/api/v1/contracts/{parent.uuid}/")
        assert response.status_code == 200
        data = response.json()
        assert Decimal(str(data["addendums_total"])) == Decimal("2500.00")
        assert Decimal(str(data["effective_amount"])) == Decimal(
            str(parent.total_amount)
        ) + Decimal("2500.00")

    def test_retrieve_contract_details_aggregate_success(
        self, auth_client: Any, seed_data: dict[str, Any]
    ) -> None:
        """
        GET /contracts/{uuid}/details/ retorna agregado de contrato, itens e aditivos.
        """
        parent = seed_data["my_contract"]
        addendum_payload = {
            "amount": "1200.00",
            "justification": "Aditivo Detalhes",
        }
        res_addendum = auth_client.post(
            f"/api/v1/contracts/{parent.uuid}/addendums/",
            data=addendum_payload,
            content_type="application/json",
        )
        assert res_addendum.status_code == 201

        response = auth_client.get(f"/api/v1/contracts/{parent.uuid}/details/")
        assert response.status_code == 200
        data = response.json()
        assert "contract" in data
        assert "items" in data
        assert "addendums" in data
        assert data["contract"]["uuid"] == str(parent.uuid)
        assert data["contract"]["allowed_transitions"] == ["PENDING", "CANCELED"]
        assert len(data["items"]) >= 1
        assert data["items"][0]["uuid"] == str(seed_data["my_item"].uuid)
        assert len(data["addendums"]) == 1
        assert data["addendums"][0]["justification"] == "Aditivo Detalhes"

    def test_retrieve_contract_details_cross_tenant_returns_404(
        self, auth_client: Any, seed_data: dict[str, Any]
    ) -> None:
        """GET /contracts/{uuid}/details/ de outro tenant retorna 404."""
        other_user = UserFactory()
        other_wedding = WeddingFactory(user_context=other_user)
        other_supplier = SupplierFactory(company=other_user.company)
        other_contract = ContractFactory(
            wedding=other_wedding,
            supplier=other_supplier,
            company=other_user.company,
        )

        response = auth_client.get(f"/api/v1/contracts/{other_contract.uuid}/details/")
        assert response.status_code == 404

    def test_create_contract_via_api(
        self, auth_client: Any, seed_data: dict[str, Any]
    ) -> None:
        payload = {
            "wedding": str(seed_data["my_contract"].wedding.uuid),
            "supplier": str(seed_data["my_supplier"].uuid),
            "name": "Contrato API",
            "total_amount": "500.00",
            "status": "DRAFT",
        }
        response = auth_client.post(
            "/api/v1/contracts/",
            data=payload,
            content_type="application/json",
        )
        assert response.status_code == 201
        assert response.json()["name"] == "Contrato API"

    def test_upload_contract_file(
        self, auth_client: Any, seed_data: dict[str, Any]
    ) -> None:
        company_uuid = seed_data["my_contract"].company.uuid
        response = auth_client.post(
            f"/api/v1/contracts/{seed_data['my_contract'].uuid}/upload/",
            data=json.dumps({"pdf_file_key": f"contracts/{company_uuid}/test.pdf"}),
            content_type="application/json",
        )
        assert response.status_code == 200

    def test_delete_contract_file(
        self, auth_client: Any, seed_data: dict[str, Any]
    ) -> None:
        company_uuid = seed_data["my_contract"].company.uuid
        auth_client.post(
            f"/api/v1/contracts/{seed_data['my_contract'].uuid}/upload/",
            data=json.dumps({"pdf_file_key": f"contracts/{company_uuid}/test.pdf"}),
            content_type="application/json",
        )
        response = auth_client.post(
            f"/api/v1/contracts/{seed_data['my_contract'].uuid}/detach-file/",
        )
        assert response.status_code == 200
        assert response.json()["has_file"] is False

    def test_transition_contract_status(
        self, auth_client: Any, seed_data: dict[str, Any]
    ) -> None:
        """DRAFT → PENDING (transição válida)."""
        response = auth_client.post(
            f"/api/v1/contracts/{seed_data['my_contract'].uuid}/transition/",
            data={"status": "PENDING"},
            content_type="application/json",
        )
        assert response.status_code == 200
        assert response.json()["status"] == "PENDING"

    def test_retrieve_item(self, auth_client: Any, seed_data: dict[str, Any]) -> None:
        response = auth_client.get(
            f"/api/v1/logistics/items/{seed_data['my_item'].uuid}/"
        )
        assert response.status_code == 200
        assert response.json()["name"] == "Item Meu"

    def test_create_item_via_api(
        self, auth_client: Any, seed_data: dict[str, Any]
    ) -> None:
        payload = {
            "wedding": str(seed_data["my_contract"].wedding.uuid),
            "contract": str(seed_data["my_contract"].uuid),
            "name": "Item API",
            "quantity": 3,
        }
        response = auth_client.post(
            "/api/v1/logistics/items/",
            data=payload,
            content_type="application/json",
        )
        assert response.status_code == 201
        assert response.json()["name"] == "Item API"

    def test_transition_item_status(
        self, auth_client: Any, seed_data: dict[str, Any]
    ) -> None:
        """PENDING → IN_PROGRESS → DONE."""
        # Primeiro PENDING → IN_PROGRESS
        auth_client.post(
            f"/api/v1/logistics/items/{seed_data['my_item'].uuid}/transition-status/",
            data={"acquisition_status": "IN_PROGRESS"},
            content_type="application/json",
        )
        # Depois IN_PROGRESS → DONE
        response = auth_client.post(
            f"/api/v1/logistics/items/{seed_data['my_item'].uuid}/transition-status/",
            data={"acquisition_status": "DONE"},
            content_type="application/json",
        )
        assert response.status_code == 200
        assert response.json()["acquisition_status"] == "DONE"

    def test_retrieve_supplier(
        self, auth_client: Any, seed_data: dict[str, Any]
    ) -> None:
        response = auth_client.get(
            f"/api/v1/suppliers/{seed_data['my_supplier'].uuid}/"
        )
        assert response.status_code == 200
        assert response.json()["name"] == "Fornecedor Meu"


class DummyStorageService:
    def generate_presigned_put_url(
        self, bucket: str, object_key: str, content_type: str, expires_in: int = 900
    ) -> str:
        return f"https://r2.com/{bucket}/{object_key}"

    def upload_bytes(
        self, bucket: str, object_key: str, data: bytes, content_type: str
    ) -> str:
        return object_key

    def generate_presigned_get_url(
        self, bucket: str, object_key: str, expires_in: int = 3600
    ) -> str:
        return f"https://r2.com/{bucket}/{object_key}"


@pytest.mark.django_db
class TestContractCreateFullAPI:
    """Testes HTTP do endpoint contracts/full/ (criação atômica)."""

    def _wedding_supplier(self, user: User) -> tuple[Any, Supplier]:
        wedding = WeddingFactory(company=user.company)
        supplier = SupplierFactory(company=user.company)
        return wedding, supplier

    def _category(self, user: User) -> tuple[Any, Any]:
        wedding = WeddingFactory(company=user.company)
        budget = BudgetFactory(wedding=wedding)
        category = BudgetCategoryFactory(budget=budget)
        return wedding, category

    def test_create_full_contract_only(self, auth_client: Any, user: User) -> None:
        """POST /full/ apenas com dados do contrato retorna 201."""
        wedding, supplier = self._wedding_supplier(user)
        response = auth_client.post(
            "/api/v1/contracts/full/",
            data=json.dumps(
                {
                    "wedding": str(wedding.uuid),
                    "supplier": str(supplier.uuid),
                    "name": "Contrato Full",
                    "total_amount": "5000.00",
                }
            ),
            content_type="application/json",
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Contrato Full"
        assert "uuid" in data

    def test_create_full_with_items(self, auth_client: Any, user: User) -> None:
        """POST /full/ com items_data em JSON string retorna 201."""
        wedding, supplier = self._wedding_supplier(user)
        response = auth_client.post(
            "/api/v1/contracts/full/",
            data=json.dumps(
                {
                    "wedding": str(wedding.uuid),
                    "supplier": str(supplier.uuid),
                    "name": "Contrato com Itens",
                    "total_amount": "3000.00",
                    "items_data": (
                        '[{"name":"Item A","quantity":2,'
                        '"acquisition_status":"PENDING"}]'
                    ),
                }
            ),
            content_type="application/json",
        )
        assert response.status_code == 201
        assert response.json()["name"] == "Contrato com Itens"

    def test_create_full_with_typed_items_array(
        self, auth_client: Any, user: User
    ) -> None:
        """POST /full/ com array tipado de items retorna 201 e persiste itens."""
        wedding, supplier = self._wedding_supplier(user)
        response = auth_client.post(
            "/api/v1/contracts/full/",
            data=json.dumps(
                {
                    "wedding": str(wedding.uuid),
                    "supplier": str(supplier.uuid),
                    "name": "Contrato Itens Tipados",
                    "total_amount": "4500.00",
                    "items": [
                        {"name": "Mesa Rústica", "quantity": 10},
                        {"name": "Cadeira Medalhão", "quantity": 100},
                    ],
                }
            ),
            content_type="application/json",
        )
        assert response.status_code == 201
        data = response.json()
        contract_uuid = data["uuid"]
        with tenant_context(user.company):
            assert Item.objects.filter(contract__uuid=contract_uuid).count() == 2

    def test_create_full_with_file(self, auth_client: Any, user: User) -> None:
        """POST /full/ com pdf_file_key retorna 201."""
        wedding, supplier = self._wedding_supplier(user)
        response = auth_client.post(
            "/api/v1/contracts/full/",
            data=json.dumps(
                {
                    "wedding": str(wedding.uuid),
                    "supplier": str(supplier.uuid),
                    "name": "Contrato com PDF",
                    "total_amount": "7000.00",
                    "pdf_file_key": f"contracts/{user.company.uuid}/contrato.pdf",
                }
            ),
            content_type="application/json",
        )
        assert response.status_code == 201
        data = response.json()
        assert data["has_file"] is True
        assert data["file_name"] == "contrato.pdf"

    def test_create_full_with_expense(self, auth_client: Any, user: User) -> None:
        """POST /full/ com create_expense=True cria despesa vinculada."""
        wedding, category = self._category(user)
        supplier = SupplierFactory(company=user.company)
        response = auth_client.post(
            "/api/v1/contracts/full/",
            data=json.dumps(
                {
                    "wedding": str(wedding.uuid),
                    "supplier": str(supplier.uuid),
                    "name": "Contrato com Despesa",
                    "total_amount": "5000.00",
                    "create_expense": True,
                    "expense_category": str(category.uuid),
                    "expense_num_installments": 2,
                    "expense_first_due_date": (
                        date.today() + timedelta(days=30)
                    ).isoformat(),
                }
            ),
            content_type="application/json",
        )
        assert response.status_code == 201
        data = response.json()
        assert data["expense_uuid"] is not None

    def test_create_full_with_all(self, auth_client: Any, user: User) -> None:
        """POST /full/ com file + items + expense — cenário completo."""
        wedding, category = self._category(user)
        supplier = SupplierFactory(company=user.company)
        response = auth_client.post(
            "/api/v1/contracts/full/",
            data=json.dumps(
                {
                    "wedding": str(wedding.uuid),
                    "supplier": str(supplier.uuid),
                    "name": "Contrato Completo",
                    "total_amount": "10000.00",
                    "description": "Teste full",
                    "status": "DRAFT",
                    "items_data": (
                        '[{"name":"Item 1","quantity":10,'
                        '"acquisition_status":"PENDING"}]'
                    ),
                    "create_expense": True,
                    "expense_category": str(category.uuid),
                    "expense_num_installments": 3,
                    "expense_first_due_date": (
                        date.today() + timedelta(days=30)
                    ).isoformat(),
                    "pdf_file_key": f"contracts/{user.company.uuid}/contrato.pdf",
                }
            ),
            content_type="application/json",
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Contrato Completo"

    def test_create_full_invalid_items_json(self, auth_client: Any, user: User) -> None:
        """POST /full/ com items_data inválido retorna 422."""
        wedding, supplier = self._wedding_supplier(user)
        response = auth_client.post(
            "/api/v1/contracts/full/",
            data=json.dumps(
                {
                    "wedding": str(wedding.uuid),
                    "supplier": str(supplier.uuid),
                    "name": "Contrato",
                    "total_amount": "5000.00",
                    "items_data": "{invalid json",
                }
            ),
            content_type="application/json",
        )
        assert response.status_code == 422
        body = response.json()
        detail = str(body.get("detail", ""))
        assert "json" in detail.lower()

    def test_create_full_non_list_items_json(self, auth_client: Any, user: Any) -> None:
        """POST /full/ com items_data não-lista retorna 422."""
        wedding, supplier = self._wedding_supplier(user)
        response = auth_client.post(
            "/api/v1/contracts/full/",
            data=json.dumps(
                {
                    "wedding": str(wedding.uuid),
                    "supplier": str(supplier.uuid),
                    "name": "Contrato",
                    "total_amount": "5000.00",
                    "items_data": '{"name":"Item solto"}',
                }
            ),
            content_type="application/json",
        )
        assert response.status_code == 422
        body = response.json()
        assert "items_data" in str(body).lower()

    def test_create_full_expense_without_category(
        self, auth_client: Any, user: User
    ) -> None:
        """POST /full/ com create_expense=True sem categoria retorna 422."""
        wedding = WeddingFactory(company=user.company)
        supplier = SupplierFactory(company=user.company)
        response = auth_client.post(
            "/api/v1/contracts/full/",
            data=json.dumps(
                {
                    "wedding": str(wedding.uuid),
                    "supplier": str(supplier.uuid),
                    "name": "Contrato",
                    "total_amount": "5000.00",
                    "create_expense": True,
                }
            ),
            content_type="application/json",
        )
        assert response.status_code == 422

    def test_create_full_multitenancy(self, auth_client: Any, user: User) -> None:
        """Usuário não pode criar contrato com wedding de outro tenant."""
        other_user = UserFactory()
        other_wedding = WeddingFactory(company=other_user.company)
        supplier = SupplierFactory(company=user.company)
        response = auth_client.post(
            "/api/v1/contracts/full/",
            data=json.dumps(
                {
                    "wedding": str(other_wedding.uuid),
                    "supplier": str(supplier.uuid),
                    "name": "Cross Tenant",
                    "total_amount": "1000.00",
                }
            ),
            content_type="application/json",
        )
        assert response.status_code == 404

    def test_generate_upload_url_api_success(
        self, auth_client: Any, user: User, settings: Any
    ) -> None:
        settings.AWS_STORAGE_BUCKET_NAME = "test-bucket"
        wedding = WeddingFactory(company=user.company)

        from apps.contracts.services.contract_service import ContractService

        original_storage = ContractService._storage_service
        dummy_storage = DummyStorageService()
        ContractService.set_storage_service(dummy_storage)

        try:
            response = auth_client.post(
                "/api/v1/contracts/upload-url/",
                data=json.dumps(
                    {
                        "filename": "contrato.pdf",
                        "wedding_id": str(wedding.uuid),
                    }
                ),
                content_type="application/json",
            )
            assert response.status_code == 200
            data = response.json()
            assert "upload_url" in data
            assert "object_key" in data
            assert data["object_key"].startswith(
                f"contracts/{user.company.uuid}/{wedding.uuid}/"
            )
            assert (
                data["upload_url"] == f"https://r2.com/test-bucket/{data['object_key']}"
            )
        finally:
            ContractService.set_storage_service(cast(Any, original_storage))


@pytest.mark.django_db
class TestLogisticsAPIAuth:
    def test_contracts_requires_auth(self, client: Any) -> None:
        """Verifica que listar contratos sem autenticação retorna 401."""
        response = client.get("/api/v1/contracts/")
        assert response.status_code == 401

    def test_items_requires_auth(self, client: Any) -> None:
        """Verifica que listar itens sem autenticação retorna 401."""
        response = client.get("/api/v1/logistics/items/")
        assert response.status_code == 401

    def test_suppliers_requires_auth(self, client: Any) -> None:
        """Verifica que listar fornecedores sem autenticação retorna 401."""
        response = client.get("/api/v1/suppliers/")
        assert response.status_code == 401


@pytest.mark.django_db
class TestContractSemanticEndpoints:
    """Testes dos endpoints semânticos de ciclo de vida de contratos."""

    def test_send_to_pending_endpoint(self, auth_client: Any, user: User) -> None:
        wedding = WeddingFactory(company=user.company)
        contract = ContractFactory(wedding=wedding, status="DRAFT")
        response = auth_client.post(
            f"/api/v1/contracts/{contract.uuid}/send-to-pending/"
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "PENDING"

    def test_sign_endpoint(self, auth_client: Any, user: User) -> None:
        wedding = WeddingFactory(company=user.company)
        contract = ContractFactory(
            wedding=wedding,
            status="PENDING",
            total_amount=Decimal("1500.00"),
        )
        response = auth_client.post(
            f"/api/v1/contracts/{contract.uuid}/sign/",
            data=json.dumps(
                {
                    "signed_date": "2026-09-17",
                    "pdf_file_key": f"contracts/{user.company.uuid}/test.pdf",
                }
            ),
            content_type="application/json",
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "SIGNED"
        assert data["signed_date"] == "2026-09-17"
        assert data["has_file"] is True

    def test_cancel_endpoint(self, auth_client: Any, user: User) -> None:
        wedding = WeddingFactory(company=user.company)
        contract = ContractFactory(wedding=wedding, status="DRAFT")
        response = auth_client.post(f"/api/v1/contracts/{contract.uuid}/cancel/")
        assert response.status_code == 200
        assert response.json()["status"] == "CANCELED"

    def test_revert_to_draft_endpoint(self, auth_client: Any, user: User) -> None:
        wedding = WeddingFactory(company=user.company)
        contract = ContractFactory(wedding=wedding, status="CANCELED")
        response = auth_client.post(
            f"/api/v1/contracts/{contract.uuid}/revert-to-draft/"
        )
        assert response.status_code == 200
        assert response.json()["status"] == "DRAFT"

    def test_contract_semantic_endpoint_multitenancy(
        self, auth_client: Any, user: User
    ) -> None:
        other_user = UserFactory()
        other_wedding = WeddingFactory(company=other_user.company)
        other_contract = ContractFactory(wedding=other_wedding, status="DRAFT")
        response = auth_client.post(
            f"/api/v1/contracts/{other_contract.uuid}/send-to-pending/"
        )
        assert response.status_code == 404


@pytest.mark.django_db
class TestItemSemanticEndpoints:
    """Testes dos endpoints semânticos de ciclo de vida de itens."""

    def test_start_endpoint(self, auth_client: Any, user: User) -> None:
        wedding = WeddingFactory(company=user.company)
        item = ItemFactory(wedding=wedding, acquisition_status="PENDING")
        response = auth_client.post(f"/api/v1/logistics/items/{item.uuid}/start/")
        assert response.status_code == 200
        assert response.json()["acquisition_status"] == "IN_PROGRESS"

    def test_complete_endpoint(self, auth_client: Any, user: User) -> None:
        wedding = WeddingFactory(company=user.company)
        item = ItemFactory(wedding=wedding, acquisition_status="IN_PROGRESS")
        response = auth_client.post(f"/api/v1/logistics/items/{item.uuid}/complete/")
        assert response.status_code == 200
        assert response.json()["acquisition_status"] == "DONE"

    def test_reopen_endpoint(self, auth_client: Any, user: User) -> None:
        wedding = WeddingFactory(company=user.company)
        item = ItemFactory(wedding=wedding, acquisition_status="DONE")
        response = auth_client.post(f"/api/v1/logistics/items/{item.uuid}/reopen/")
        assert response.status_code == 200
        assert response.json()["acquisition_status"] == "IN_PROGRESS"

    def test_revert_to_pending_endpoint(self, auth_client: Any, user: User) -> None:
        wedding = WeddingFactory(company=user.company)
        item = ItemFactory(wedding=wedding, acquisition_status="IN_PROGRESS")
        response = auth_client.post(
            f"/api/v1/logistics/items/{item.uuid}/revert-to-pending/"
        )
        assert response.status_code == 200
        assert response.json()["acquisition_status"] == "PENDING"

    def test_item_semantic_endpoint_multitenancy(
        self, auth_client: Any, user: User
    ) -> None:
        other_user = UserFactory()
        other_wedding = WeddingFactory(company=other_user.company)
        other_item = ItemFactory(wedding=other_wedding, acquisition_status="PENDING")
        assert (
            auth_client.get(f"/api/v1/logistics/items/{other_item.uuid}/").status_code
            == 404
        )
        assert (
            auth_client.patch(
                f"/api/v1/logistics/items/{other_item.uuid}/",
                data=json.dumps({"name": "Hack"}),
                content_type="application/json",
            ).status_code
            == 404
        )
        assert (
            auth_client.delete(
                f"/api/v1/logistics/items/{other_item.uuid}/"
            ).status_code
            == 404
        )
        response = auth_client.post(f"/api/v1/logistics/items/{other_item.uuid}/start/")
        assert response.status_code == 404


@pytest.mark.django_db
class TestLogisticsItemsAPI:
    """Testes HTTP isolados para os endpoints de itens logísticos (/api/v1/logistics/items/)."""

    def test_list_items_isolation_and_wedding_filter(
        self, auth_client: Any, user: User
    ) -> None:
        wedding_a = WeddingFactory(company=user.company)
        wedding_b = WeddingFactory(company=user.company)
        ItemFactory(wedding=wedding_a, name="Item A")
        ItemFactory(wedding=wedding_b, name="Item B")

        other_user = UserFactory()
        other_wedding = WeddingFactory(company=other_user.company)
        ItemFactory(wedding=other_wedding, name="Item Alheio")

        res_all = auth_client.get("/api/v1/logistics/items/")
        assert res_all.status_code == 200
        names_all = {item["name"] for item in res_all.json()["items"]}
        assert names_all == {"Item A", "Item B"}

        res_filtered = auth_client.get(
            f"/api/v1/logistics/items/?wedding_id={wedding_a.uuid}"
        )
        assert res_filtered.status_code == 200
        items_filtered = res_filtered.json()["items"]
        assert len(items_filtered) == 1
        assert items_filtered[0]["name"] == "Item A"

    def test_list_items_unlinked_only_filter(
        self, auth_client: Any, user: User
    ) -> None:
        """unlinked_only=true retorna apenas itens sem contrato do casamento."""
        wedding = WeddingFactory(company=user.company)
        contract = ContractFactory(wedding=wedding)
        ItemFactory(wedding=wedding, contract=contract, name="Item Vinculado")
        ItemFactory(wedding=wedding, contract=None, name="Item Solto")

        res = auth_client.get(
            f"/api/v1/logistics/items/?wedding_id={wedding.uuid}&unlinked_only=true"
        )
        assert res.status_code == 200
        items = res.json()["items"]
        assert [item["name"] for item in items] == ["Item Solto"]

    def test_list_items_expense_filter_and_estimated_total(
        self, auth_client: Any, user: User
    ) -> None:
        """expense_id filtra itens avulsos e serializa estimated_total e supplier_name."""
        wedding = WeddingFactory(company=user.company)
        budget = BudgetFactory(wedding=wedding, company=user.company)
        category = BudgetCategoryFactory(
            wedding=wedding, budget=budget, company=user.company
        )
        expense = ExpenseFactory(
            wedding=wedding,
            category=category,
            company=user.company,
            contract=None,
            name="Compra Velas",
        )
        supplier = SupplierFactory(company=user.company, name="Loja Luz")
        ItemFactory(
            wedding=wedding,
            contract=None,
            expense=expense,
            supplier=supplier,
            name="Vela LED",
            quantity=10,
            estimated_unit_price=Decimal("12.50"),
        )
        ItemFactory(wedding=wedding, contract=None, expense=None, name="Outro")

        res = auth_client.get(
            f"/api/v1/logistics/items/?wedding_id={wedding.uuid}&expense_id={expense.uuid}"
        )
        assert res.status_code == 200
        items = res.json()["items"]
        assert len(items) == 1
        assert items[0]["name"] == "Vela LED"
        assert items[0]["expense_name"] == "Compra Velas"
        assert items[0]["supplier_name"] == "Loja Luz"
        assert items[0]["estimated_total"] == "125.00"

    def test_crud_and_transition_items(self, auth_client: Any, user: User) -> None:
        wedding = WeddingFactory(company=user.company)
        contract = ContractFactory(wedding=wedding)

        res_create = auth_client.post(
            "/api/v1/logistics/items/",
            data=json.dumps(
                {
                    "wedding": str(wedding.uuid),
                    "contract": str(contract.uuid),
                    "name": "Arranjo Floral",
                    "quantity": 4,
                }
            ),
            content_type="application/json",
        )
        assert res_create.status_code == 201
        item_uuid = res_create.json()["uuid"]

        res_get = auth_client.get(f"/api/v1/logistics/items/{item_uuid}/")
        assert res_get.status_code == 200
        assert res_get.json()["name"] == "Arranjo Floral"

        res_patch = auth_client.patch(
            f"/api/v1/logistics/items/{item_uuid}/",
            data=json.dumps({"name": "Arranjo Premium"}),
            content_type="application/json",
        )
        assert res_patch.status_code == 200
        assert res_patch.json()["name"] == "Arranjo Premium"

        res_transition = auth_client.post(
            f"/api/v1/logistics/items/{item_uuid}/transition-status/",
            data=json.dumps({"acquisition_status": "IN_PROGRESS"}),
            content_type="application/json",
        )
        assert res_transition.status_code == 200
        assert res_transition.json()["acquisition_status"] == "IN_PROGRESS"

        res_delete = auth_client.delete(f"/api/v1/logistics/items/{item_uuid}/")
        assert res_delete.status_code == 204
        assert (
            auth_client.get(f"/api/v1/logistics/items/{item_uuid}/").status_code == 404
        )

    def test_discard_include_deliver_and_return(
        self, auth_client: Any, user: User
    ) -> None:
        wedding = WeddingFactory(company=user.company)
        item = ItemFactory(wedding=wedding)

        res_discard = auth_client.post(
            f"/api/v1/logistics/items/{item.uuid}/discard/",
            data=json.dumps({"rejection_reason": "Substituído por fornecedor"}),
            content_type="application/json",
        )
        assert res_discard.status_code == 200
        assert res_discard.json()["scope_status"] == "DISCARDED"

        res_include = auth_client.post(f"/api/v1/logistics/items/{item.uuid}/include/")
        assert res_include.status_code == 200
        assert res_include.json()["scope_status"] == "INCLUDED"

        res_deliver = auth_client.post(f"/api/v1/logistics/items/{item.uuid}/deliver/")
        assert res_deliver.status_code == 200
        assert res_deliver.json()["delivery_status"] == "DELIVERED"

        res_return = auth_client.post(f"/api/v1/logistics/items/{item.uuid}/return/")
        assert res_return.status_code == 200
        assert res_return.json()["delivery_status"] == "RETURNED"

    def test_items_scope_and_delivery_cross_tenant_404(self, auth_client: Any) -> None:
        other_user = UserFactory()
        other_wedding = WeddingFactory(company=other_user.company)
        other_item = ItemFactory(wedding=other_wedding)

        assert (
            auth_client.post(
                f"/api/v1/logistics/items/{other_item.uuid}/discard/",
                data=json.dumps({"rejection_reason": "Hack"}),
                content_type="application/json",
            ).status_code
            == 404
        )
        assert (
            auth_client.post(
                f"/api/v1/logistics/items/{other_item.uuid}/include/"
            ).status_code
            == 404
        )
        assert (
            auth_client.post(
                f"/api/v1/logistics/items/{other_item.uuid}/deliver/"
            ).status_code
            == 404
        )
        assert (
            auth_client.post(
                f"/api/v1/logistics/items/{other_item.uuid}/return/"
            ).status_code
            == 404
        )

    def test_items_summary_procurement_and_discard_guards(
        self, auth_client: Any, user: Any
    ) -> None:
        """Valida summary, filtro/transição de cotação, busca em descrição e bloqueios."""
        from apps.logistics.interfaces import create_item_for_contract

        wedding = WeddingFactory(company=user.company)
        contract = ContractFactory(
            company=user.company, wedding=wedding, name="Buffet Real"
        )
        item = ItemFactory(
            company=user.company,
            wedding=wedding,
            contract=contract,
            name="Mesa Imperial",
            description="Madeira maciça 12 lugares",
            procurement_status="A_COTAR",
        )

        # Busca pela descrição e campos resolvidos
        res_search = auth_client.get(
            f"/api/v1/logistics/items/?wedding_id={wedding.uuid}&search=maciça"
        )
        assert res_search.status_code == 200
        rows = res_search.json()["items"]
        assert len(rows) == 1
        assert rows[0]["contract_name"] == "Buffet Real"
        assert contract.supplier is not None
        assert rows[0]["supplier_name"] == contract.supplier.name

        # Devolver item ainda PENDING deve ser bloqueado
        res_ret_pending = auth_client.post(
            f"/api/v1/logistics/items/{item.uuid}/return/"
        )
        assert res_ret_pending.status_code == 422

        # Transição de cotação e filtro
        res_proc = auth_client.post(
            f"/api/v1/logistics/items/{item.uuid}/transition-procurement/",
            data=json.dumps({"procurement_status": "EM_NEGOCIACAO"}),
            content_type="application/json",
        )
        assert res_proc.status_code == 200
        assert res_proc.json()["procurement_status"] == "EM_NEGOCIACAO"

        res_filter = auth_client.get(
            f"/api/v1/logistics/items/?wedding_id={wedding.uuid}&procurement_status=EM_NEGOCIACAO"
        )
        assert res_filter.status_code == 200
        assert res_filter.json()["count"] == 1

        # Summary agregado
        res_sum = auth_client.get(
            f"/api/v1/logistics/items/summary/?wedding_id={wedding.uuid}"
        )
        assert res_sum.status_code == 200
        summary = res_sum.json()
        assert summary["total"] == 1
        assert summary["procurement_em_negociacao"] == 1
        assert summary["scope_included"] == 1

        # Descartado bloqueia entrega, aquisição e cotação
        res_discard = auth_client.post(
            f"/api/v1/logistics/items/{item.uuid}/discard/",
            data=json.dumps({"rejection_reason": "Fora do orçamento"}),
            content_type="application/json",
        )
        assert res_discard.status_code == 200
        assert (
            auth_client.post(
                f"/api/v1/logistics/items/{item.uuid}/deliver/"
            ).status_code
            == 422
        )
        assert (
            auth_client.post(f"/api/v1/logistics/items/{item.uuid}/start/").status_code
            == 422
        )
        assert (
            auth_client.post(
                f"/api/v1/logistics/items/{item.uuid}/transition-procurement/",
                data=json.dumps({"procurement_status": "CONTRATADO"}),
                content_type="application/json",
            ).status_code
            == 422
        )

        # Interface create_item_for_contract preserva status explícitos
        from apps.tenants.context import tenant_context

        with tenant_context(user.company):
            created = create_item_for_contract(
                payload={
                    "name": "Velas LED",
                    "quantity": 10,
                    "scope_status": "DESIRED",
                    "procurement_status": "A_COTAR",
                    "acquisition_status": "IN_PROGRESS",
                },
                contract_uuid=contract.uuid,
                wedding_uuid=wedding.uuid,
            )
        assert created.scope_status == "DESIRED"
        assert created.procurement_status == "A_COTAR"
        assert created.acquisition_status == "IN_PROGRESS"
