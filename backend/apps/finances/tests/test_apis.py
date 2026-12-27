from datetime import date, timedelta
from decimal import Decimal
from typing import Any, cast
from uuid import uuid4

import pytest
from django.utils import timezone

from apps.contracts.models import Contract
from apps.contracts.tests.factories import SupplierFactory as _SupplierFactory
from apps.finances.schemas import ExpenseIn
from apps.finances.services.budget_service import BudgetService
from apps.finances.services.expense_service import ExpenseService
from apps.logistics.tests.factories import ContractFactory as _ContractFactory
from apps.suppliers.models import Supplier
from apps.tenants.context import tenant_context
from apps.users.models import User
from apps.users.tests.factories import UserFactory as _UserFactory
from apps.weddings.schemas import WeddingIn
from apps.weddings.services import WeddingService


def ContractFactory(*args: Any, **kwargs: Any) -> Contract:
    return cast(Contract, _ContractFactory(*args, **kwargs))


def SupplierFactory(*args: Any, **kwargs: Any) -> Supplier:
    return cast(Supplier, _SupplierFactory(*args, **kwargs))


def UserFactory(*args: Any, **kwargs: Any) -> User:
    return cast(User, _UserFactory(*args, **kwargs))


@pytest.fixture
def seed_data(user: Any, django_user_model: Any) -> dict[str, Any]:
    wedding_date = date.today() + timedelta(days=30)
    # Planner alvo
    with tenant_context(user.company):
        my_wedding = WeddingService.create(
            WeddingIn(
                bride_name="Minha",
                groom_name="Noz",
                location="A",
                date=wedding_date,
                template="civil_buffet_3m",
                expected_guests=100,
            ),
        )
        my_budget = BudgetService.get_or_create_for_wedding(my_wedding.uuid)
        my_category = my_budget.categories.first()
        assert my_category is not None
        my_expense = ExpenseService.create(
            ExpenseIn(
                category=my_category.uuid,
                name="Despesa A",
                estimated_amount=Decimal("100.00"),
                actual_amount=Decimal("100.00"),
                num_installments=None,
            ),
        )

    # Planner alheio
    other_user = UserFactory(email="b@b.com")
    other_user.set_password("123")
    other_user.save()

    with tenant_context(other_user.company):
        other_wedding = WeddingService.create(
            WeddingIn(
                bride_name="Alheia",
                groom_name="Alheio",
                location="B",
                date=wedding_date,
                template="civil_buffet_3m",
                expected_guests=100,
            ),
        )
        other_budget = BudgetService.get_or_create_for_wedding(other_wedding.uuid)
        other_category = other_budget.categories.first()
        assert other_category is not None
        other_expense = ExpenseService.create(
            ExpenseIn(
                category=other_category.uuid,
                name="Despesa B",
                estimated_amount=Decimal("200.00"),
                actual_amount=Decimal("200.00"),
                num_installments=None,
            ),
        )

    return {
        "my_budget": my_budget,
        "my_category": my_category,
        "my_expense": my_expense,
        "other_expense": other_expense,
    }


@pytest.mark.django_db
class TestFinancesNinjaAPI:
    def test_list_budgets_isolation(self, auth_client: Any, seed_data: Any) -> None:
        response = auth_client.get("/api/v1/finances/budgets/")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 1
        assert data["items"][0]["uuid"] == str(seed_data["my_budget"].uuid)
        assert data["items"][0]["total_estimated"] == "0.00"

    def test_list_categories_isolation(self, auth_client: Any, seed_data: Any) -> None:
        response = auth_client.get("/api/v1/finances/categories/")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 6

    def test_list_expenses_isolation(self, auth_client: Any, seed_data: Any) -> None:
        response = auth_client.get("/api/v1/finances/expenses/")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 1
        assert data["items"][0]["name"] == "Despesa A"

    def test_list_installments_isolation(
        self, auth_client: Any, seed_data: Any
    ) -> None:
        response = auth_client.get("/api/v1/finances/installments/")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 1  # 1 parcela auto-gerada (min 1)

    def test_update_expense_returns_422_on_business_rule_violation(
        self, auth_client: Any, seed_data: Any
    ) -> None:
        expense_uuid = seed_data["my_expense"].uuid

        response = auth_client.patch(
            f"/api/v1/finances/expenses/{expense_uuid}/",
            data={"name": ""},
            content_type="application/json",
        )

        assert response.status_code == 422

    def test_update_budget_success(self, auth_client: Any, seed_data: Any) -> None:
        """PATCH orçamento — altera total_estimated com sucesso."""
        response = auth_client.patch(
            f"/api/v1/finances/budgets/{seed_data['my_budget'].uuid}/",
            data={"total_estimated": "50000.00"},
            content_type="application/json",
        )
        assert response.status_code == 200
        assert response.json()["total_estimated"] == "50000.00"

    def test_create_category_success(self, auth_client: Any, seed_data: Any) -> None:
        """POST categoria — cria nova categoria no orçamento."""
        # Aumenta teto do orçamento primeiro (está em 0.00)
        auth_client.patch(
            f"/api/v1/finances/budgets/{seed_data['my_budget'].uuid}/",
            data={"total_estimated": "10000.00"},
            content_type="application/json",
        )
        payload = {
            "name": "Buffet Extra",
            "description": "",
            "budget": str(seed_data["my_budget"].uuid),
            "allocated_budget": "5000.00",
        }
        response = auth_client.post(
            "/api/v1/finances/categories/",
            data=payload,
            content_type="application/json",
        )
        assert response.status_code == 201, response.json()
        assert response.json()["name"] == "Buffet Extra"

    def test_update_category_success(self, auth_client: Any, seed_data: Any) -> None:
        """PATCH categoria — altera nome com sucesso."""
        response = auth_client.patch(
            f"/api/v1/finances/categories/{seed_data['my_category'].uuid}/",
            data={"name": "Buffet Premium"},
            content_type="application/json",
        )
        assert response.status_code == 200
        assert response.json()["name"] == "Buffet Premium"

    def test_delete_category_success(self, auth_client: Any, seed_data: Any) -> None:
        """DELETE categoria — remove categoria recém-criada (sem despesas)."""
        # Aumenta teto do orçamento primeiro
        auth_client.patch(
            f"/api/v1/finances/budgets/{seed_data['my_budget'].uuid}/",
            data={"total_estimated": "10000.00"},
            content_type="application/json",
        )
        payload = {
            "name": "Para Deletar",
            "description": "",
            "budget": str(seed_data["my_budget"].uuid),
            "allocated_budget": "1000.00",
        }
        create_resp = auth_client.post(
            "/api/v1/finances/categories/",
            data=payload,
            content_type="application/json",
        )
        new_uuid = create_resp.json()["uuid"]

        response = auth_client.delete(f"/api/v1/finances/categories/{new_uuid}/")
        assert response.status_code == 204

    def test_update_expense_success(self, auth_client: Any, seed_data: Any) -> None:
        """PATCH despesa — altera nome com sucesso."""
        response = auth_client.patch(
            f"/api/v1/finances/expenses/{seed_data['my_expense'].uuid}/",
            data={"name": "Despesa Atualizada"},
            content_type="application/json",
        )
        assert response.status_code == 200
        assert response.json()["name"] == "Despesa Atualizada"

    def test_create_expense_success(self, auth_client: Any, seed_data: Any) -> None:
        """POST despesa — cria com sucesso."""
        response = auth_client.patch(
            f"/api/v1/finances/budgets/{seed_data['my_budget'].uuid}/",
            data={"total_estimated": "10000.00"},
            content_type="application/json",
        )
        assert response.status_code == 200
        payload = {
            "category": str(seed_data["my_category"].uuid),
            "name": "Nova Despesa",
            "description": "Descricao da despesa",
            "estimated_amount": "500.00",
            "actual_amount": "500.00",
        }
        response = auth_client.post(
            "/api/v1/finances/expenses/",
            data=payload,
            content_type="application/json",
        )
        assert response.status_code == 201
        assert response.json()["name"] == "Nova Despesa"

    def test_delete_expense_success(self, auth_client: Any, seed_data: Any) -> None:
        """DELETE despesa — remove com sucesso."""
        response = auth_client.delete(
            f"/api/v1/finances/expenses/{seed_data['my_expense'].uuid}/",
        )
        assert response.status_code == 204

    def test_mark_installment_as_paid_success(
        self, auth_client: Any, seed_data: Any
    ) -> None:
        """POST marcar parcela como paga — status PAID."""
        with tenant_context(seed_data["my_expense"].company):
            installment = seed_data["my_expense"].installments.first()
        response = auth_client.post(
            f"/api/v1/finances/installments/{installment.uuid}/mark-as-paid/",
        )
        assert response.status_code == 200
        assert response.json()["status"] == "PAID"

    def test_unmark_installment_as_paid_success(
        self, auth_client: Any, seed_data: Any
    ) -> None:
        """POST desmarcar parcela como paga — status PENDING."""
        with tenant_context(seed_data["my_expense"].company):
            installment = seed_data["my_expense"].installments.first()

        # Marca como paga primeiro
        auth_client.post(
            f"/api/v1/finances/installments/{installment.uuid}/mark-as-paid/",
        )

        # Desmarca
        response = auth_client.post(
            f"/api/v1/finances/installments/{installment.uuid}/unmark-as-paid/",
        )
        assert response.status_code == 200

    def test_adjust_installment_success(self, auth_client: Any, seed_data: Any) -> None:
        """PATCH ajustar parcela — altera valor com sucesso."""
        # Atualiza expense para 200 primeiro (Tolerância Zero exige soma = valor)
        auth_client.patch(
            f"/api/v1/finances/expenses/{seed_data['my_expense'].uuid}/",
            data={"actual_amount": "200.00"},
            content_type="application/json",
        )
        with tenant_context(seed_data["my_expense"].company):
            installment = seed_data["my_expense"].installments.first()
        response = auth_client.patch(
            f"/api/v1/finances/installments/{installment.uuid}/adjust/",
            data={"amount": "200.00"},
            content_type="application/json",
        )
        assert response.status_code == 200
        assert response.json()["amount"] == "200.00"

    def test_get_budget_for_wedding(self, auth_client: Any, seed_data: Any) -> None:
        """GET orçamento por wedding_uuid — lazy-create."""
        wedding_uuid = seed_data["my_budget"].wedding.uuid
        response = auth_client.get(
            f"/api/v1/finances/budgets/for-wedding/{wedding_uuid}/"
        )
        assert response.status_code == 200
        assert "total_estimated" in response.json()

    def test_get_expense(self, auth_client: Any, seed_data: Any) -> None:
        """GET despesa por UUID."""
        response = auth_client.get(
            f"/api/v1/finances/expenses/{seed_data['my_expense'].uuid}/"
        )
        assert response.status_code == 200
        assert response.json()["name"] == "Despesa A"

    def test_get_installment(self, auth_client: Any, seed_data: Any) -> None:
        """GET parcela por UUID."""
        with tenant_context(seed_data["my_expense"].company):
            installment = seed_data["my_expense"].installments.first()
        response = auth_client.get(f"/api/v1/finances/installments/{installment.uuid}/")
        assert response.status_code == 200
        assert "amount" in response.json()

    def test_from_document(self, auth_client: Any, seed_data: Any) -> None:
        """POST from-document — sugere payload de despesa a partir de contrato."""
        wedding = seed_data["my_budget"].wedding
        supplier = SupplierFactory(company=wedding.company)
        contract = ContractFactory(wedding=wedding, supplier=supplier)

        response = auth_client.post(
            f"/api/v1/finances/expenses/from-document/{contract.uuid}/"
        )
        assert response.status_code == 200
        data = response.json()
        assert "description" in data

    def test_mark_as_paid_already_paid_returns_422(
        self, auth_client: Any, seed_data: Any
    ) -> None:
        """Marcar parcela já paga deve retornar 422."""
        with tenant_context(seed_data["my_expense"].company):
            installment = seed_data["my_expense"].installments.first()
        auth_client.post(
            f"/api/v1/finances/installments/{installment.uuid}/mark-as-paid/",
        )
        response = auth_client.post(
            f"/api/v1/finances/installments/{installment.uuid}/mark-as-paid/",
        )
        assert response.status_code == 422

    def test_unmark_as_paid_not_paid_returns_422(
        self, auth_client: Any, seed_data: Any
    ) -> None:
        """Desmarcar parcela não paga deve retornar 422."""
        with tenant_context(seed_data["my_expense"].company):
            installment = seed_data["my_expense"].installments.first()
        response = auth_client.post(
            f"/api/v1/finances/installments/{installment.uuid}/unmark-as-paid/",
        )
        assert response.status_code == 422

    def test_adjust_paid_installment_returns_422(
        self, auth_client: Any, seed_data: Any
    ) -> None:
        """Ajustar parcela já paga deve retornar 422 (BR-F06)."""
        with tenant_context(seed_data["my_expense"].company):
            installment = seed_data["my_expense"].installments.first()
        auth_client.post(
            f"/api/v1/finances/installments/{installment.uuid}/mark-as-paid/",
        )
        response = auth_client.patch(
            f"/api/v1/finances/installments/{installment.uuid}/adjust/",
            data={"amount": "100.00"},
            content_type="application/json",
        )
        assert response.status_code == 422

    def test_delete_category_with_expenses_returns_409(
        self, auth_client: Any, seed_data: Any
    ) -> None:
        """Deletar categoria com despesas ativas deve retornar 409."""
        response = auth_client.delete(
            f"/api/v1/finances/categories/{seed_data['my_category'].uuid}/",
        )
        assert response.status_code == 409

    def test_renegotiate_expense_installments_success(
        self, auth_client: Any, seed_data: Any
    ) -> None:
        """Renegociar parcelas de despesa redistribui parcelas e retorna 200."""
        expense = seed_data["my_expense"]
        first_due = (timezone.localdate() + timedelta(days=30)).isoformat()
        response = auth_client.post(
            f"/api/v1/finances/expenses/{expense.uuid}/renegotiate/",
            data={"num_installments": 3, "first_due_date": first_due},
            content_type="application/json",
        )
        assert response.status_code == 200
        data = response.json()
        assert data["installments_count"] == 3
        expense.refresh_from_db()
        with tenant_context(expense.company):
            assert expense.installments.count() == 3

    def test_renegotiate_expense_with_paid_installment_returns_422(
        self, auth_client: Any, seed_data: Any
    ) -> None:
        """Renegociar despesa com parcelas pagas retorna 422 (BR-F04)."""
        expense = seed_data["my_expense"]
        with tenant_context(expense.company):
            first_inst = expense.installments.first()
        assert first_inst is not None
        auth_client.post(
            f"/api/v1/finances/installments/{first_inst.uuid}/mark-as-paid/",
        )
        response = auth_client.post(
            f"/api/v1/finances/expenses/{expense.uuid}/renegotiate/",
            data={"num_installments": 4},
            content_type="application/json",
        )
        assert response.status_code == 422

    def test_renegotiate_other_tenant_expense_returns_404(
        self, auth_client: Any, seed_data: Any
    ) -> None:
        """Tentativa de renegociar despesa de outro tenant deve retornar 404."""
        other_expense = seed_data["other_expense"]
        response = auth_client.post(
            f"/api/v1/finances/expenses/{other_expense.uuid}/renegotiate/",
            data={"num_installments": 2},
            content_type="application/json",
        )
        assert response.status_code == 404

    def test_list_installments_exclude_paid(
        self, auth_client: Any, seed_data: Any
    ) -> None:
        """GET /installments/?exclude_paid=true deve omitir parcelas com status PAID."""
        expense = seed_data["my_expense"]
        # Criamos despesa com 2 parcelas
        auth_client.post(
            f"/api/v1/finances/expenses/{expense.uuid}/renegotiate/",
            data={"num_installments": 2},
            content_type="application/json",
        )
        with tenant_context(expense.company):
            first_inst = expense.installments.order_by("installment_number").first()
        assert first_inst is not None
        auth_client.post(
            f"/api/v1/finances/installments/{first_inst.uuid}/mark-as-paid/",
        )

        # Sem exclude_paid: retorna ambas
        res_all = auth_client.get(
            f"/api/v1/finances/installments/?expense_id={expense.uuid}",
        )
        assert res_all.status_code == 200
        assert len(res_all.json()["items"]) == 2

        # Com exclude_paid=true: retorna apenas a pendente
        res_unpaid = auth_client.get(
            f"/api/v1/finances/installments/?expense_id={expense.uuid}&exclude_paid=true",
        )
        assert res_unpaid.status_code == 200
        items = res_unpaid.json()["items"]
        assert len(items) == 1
        assert items[0]["status"] != "PAID"

    def test_contracts_lookup_success(
        self, auth_client: Any, user: Any, seed_data: Any
    ) -> None:
        """
        Verifica a listagem de contratos vinculados ao casamento
        ordenados por nome.
        """
        wedding = seed_data["my_budget"].wedding
        c1 = ContractFactory(
            wedding=wedding,
            company=user.company,
            name="Z Buffet",
            total_amount=Decimal("12000.00"),
        )
        c2 = ContractFactory(
            wedding=wedding,
            company=user.company,
            name="A Decoração",
            total_amount=Decimal("8000.00"),
        )

        response = auth_client.get(
            f"/api/v1/finances/expenses/contracts-lookup/?wedding_id={wedding.uuid}"
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["count"] == 2
        data = payload["items"]
        assert len(data) == 2
        # Ordenado por nome ("A Decoração" antes de "Z Buffet")
        assert data[0]["uuid"] == str(c2.uuid)
        assert data[0]["name"] == "A Decoração"
        assert Decimal(data[0]["total_amount"]) == Decimal("8000.00")
        assert data[1]["uuid"] == str(c1.uuid)
        assert data[1]["name"] == "Z Buffet"

    def test_contracts_lookup_multitenancy_and_wedding_isolation(
        self, auth_client: Any, user: Any, seed_data: Any
    ) -> None:
        """Contratos de outro tenant ou casamento não devem vazar no lookup."""
        other_user = UserFactory()
        with tenant_context(other_user.company):
            other_wedding = WeddingService.create(
                WeddingIn(
                    bride_name="Noiva 2",
                    groom_name="Noivo 2",
                    location="Local",
                    date=date.today() + timedelta(days=60),
                    template="civil_buffet_3m",
                    expected_guests=50,
                ),
            )
        ContractFactory(
            wedding=other_wedding,
            company=other_user.company,
            name="Outro Contrato",
        )

        response = auth_client.get(
            f"/api/v1/finances/expenses/contracts-lookup/?wedding_id={other_wedding.uuid}"
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["count"] == 0
        assert payload["items"] == []

    def test_contracts_lookup_missing_wedding_id(self, auth_client: Any) -> None:
        """Sem wedding_id, endpoint deve responder 422 Unprocessable Entity."""
        response = auth_client.get("/api/v1/finances/expenses/contracts-lookup/")
        assert response.status_code == 422


@pytest.mark.django_db
class TestFinancesAPIErrorHandling:
    def test_get_budget_not_found(self, auth_client: Any) -> None:
        response = auth_client.get(f"/api/v1/finances/budgets/{uuid4()}/")
        assert response.status_code == 404

    def test_get_category_not_found(self, auth_client: Any) -> None:
        response = auth_client.get(f"/api/v1/finances/categories/{uuid4()}/")
        assert response.status_code == 404

    def test_get_expense_not_found(self, auth_client: Any) -> None:
        response = auth_client.get(f"/api/v1/finances/expenses/{uuid4()}/")
        assert response.status_code == 404


@pytest.mark.django_db
class TestFinancesSummaryAndFiltersAPI:
    def test_finances_summary_and_filters(
        self, auth_client: Any, user: Any, seed_data: Any
    ) -> None:
        """Valida endpoint consolidado /finances/summary/, filtros e campos novos."""
        from apps.finances.models import Installment
        from apps.finances.tests.factories import ExpenseFactory, InstallmentFactory

        budget = seed_data["my_budget"]
        wedding = budget.wedding
        category = seed_data["my_category"]
        expense = ExpenseFactory(
            wedding=wedding,
            company=user.company,
            category=category,
            name="Buffet Premium",
            estimated_amount=Decimal("1000.00"),
            actual_amount=Decimal("1000.00"),
        )
        InstallmentFactory(
            wedding=wedding,
            company=user.company,
            expense=expense,
            installment_number=1,
            amount=Decimal("500.00"),
            due_date=date.today() - timedelta(days=5),
            status=Installment.StatusChoices.PENDING,
        )
        InstallmentFactory(
            wedding=wedding,
            company=user.company,
            expense=expense,
            installment_number=2,
            amount=Decimal("500.00"),
            due_date=date.today() + timedelta(days=3),
            status=Installment.StatusChoices.PENDING,
        )

        # Summary escopado por casamento
        res_summary = auth_client.get(
            f"/api/v1/finances/summary/?wedding_id={wedding.uuid}"
        )
        assert res_summary.status_code == 200
        summary = res_summary.json()
        assert Decimal(summary["total_overdue"]) == Decimal("500.00")
        assert summary["overdue_count"] == 1
        assert summary["upcoming_7d_count"] >= 1
        assert Decimal(summary["upcoming_7d_amount"]) >= Decimal("500.00")
        assert summary["expenses_count"] == 2
        assert summary["categories_count"] >= 1

        # Filtros de despesas e campos enriquecidos
        res_exp = auth_client.get(
            f"/api/v1/finances/expenses/?wedding_id={wedding.uuid}"
            f"&category_id={category.uuid}&status=OVERDUE&search=Buffet"
            "&has_contract=false&ordering=next_due_date"
        )
        assert res_exp.status_code == 200
        items = res_exp.json()["items"]
        assert len(items) == 1
        assert items[0]["status"] == "OVERDUE"
        assert items[0]["overdue_installments_count"] == 1
        assert items[0]["next_due_date"] is not None
        assert items[0]["first_due_date"] is not None
        assert items[0]["created_at"] is not None

        # Filtros de parcelas e campos enriquecidos
        res_inst = auth_client.get(
            f"/api/v1/finances/installments/?wedding_id={wedding.uuid}"
            f"&category_id={category.uuid}&overdue_only=true&ordering=-amount"
        )
        assert res_inst.status_code == 200
        inst_items = res_inst.json()["items"]
        assert len(inst_items) == 1
        assert inst_items[0]["expense_name"] == expense.name
        assert inst_items[0]["category_name"] == category.name
        assert inst_items[0]["category_uuid"] == str(category.uuid)

        # Filtros novos em budgets e categories
        res_budgets = auth_client.get(
            f"/api/v1/finances/budgets/?wedding_id={wedding.uuid}"
        )
        assert res_budgets.status_code == 200
        assert res_budgets.json()["count"] == 1

        res_cats = auth_client.get(
            f"/api/v1/finances/categories/?budget_id={budget.uuid}"
        )
        assert res_cats.status_code == 200
        assert res_cats.json()["count"] >= 1

    def test_num_installments_max_24_rejected(
        self, auth_client: Any, seed_data: Any
    ) -> None:
        """RF-09: mais de 24 parcelas deve retornar HTTP 422."""
        category = seed_data["my_category"]
        expense = seed_data["my_expense"]

        res_create = auth_client.post(
            "/api/v1/finances/expenses/",
            data={
                "category": str(category.uuid),
                "name": "Excesso Parcelas",
                "estimated_amount": "1000.00",
                "actual_amount": "1000.00",
                "num_installments": 25,
                "first_due_date": (date.today() + timedelta(days=5)).isoformat(),
            },
            content_type="application/json",
        )
        assert res_create.status_code == 422

        res_reneg = auth_client.post(
            f"/api/v1/finances/expenses/{expense.uuid}/renegotiate/",
            data={"num_installments": 25},
            content_type="application/json",
        )
        assert res_reneg.status_code == 422
