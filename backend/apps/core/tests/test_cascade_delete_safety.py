"""
Testes de segurança na deleção em cascata (Cascade Delete Safety).

Valida que a exclusão dos objetos principais (Wedding, Company, Expense,
Contract e Supplier) respeita as restrições PROTECT e propaga corretamente via
CASCADE para os 14 TenantModels sob TENANCY_FAIL_CLOSED=True sem contexto ativo,
garantindo 0 registros órfãos via `.unscoped`.
"""

from decimal import Decimal
from typing import Any, cast

import pytest
from django.db.models import ProtectedError
from django.test import override_settings

from apps.clients.models import Client
from apps.clients.tests.factories import ClientFactory
from apps.contracts.models import Contract, ContractAddendum
from apps.contracts.tests.factories import (
    ContractAddendumFactory,
    SupplierContractFactory,
    SupplierFactory,
)
from apps.finances.models import Budget, BudgetCategory, Expense, Installment
from apps.finances.tests.factories import (
    BudgetCategoryFactory,
    BudgetFactory,
    ExpenseFactory,
    InstallmentFactory,
)
from apps.logistics.models import SupplyItem
from apps.logistics.tests.factories import ContractFactory, ItemFactory
from apps.notifications.models import Notification
from apps.notifications.tests.factories import NotificationFactory
from apps.scheduler.models import ChecklistItem, Event
from apps.scheduler.tests.factories import EventFactory, TaskFactory
from apps.suppliers.models import Supplier
from apps.tenants.context import get_current_tenant_id, is_tenant_bypass_active
from apps.tenants.models import Company
from apps.tenants.tests.factories import CompanyFactory
from apps.users.models import User
from apps.users.tests.factories import UserFactory
from apps.weddings.models import Wedding, WeddingClient
from apps.weddings.tests.factories import WeddingClientFactory, WeddingFactory


def _create_full_tenant_graph(company: Company) -> dict[type[Any], Any]:
    """Cria instâncias de todos os 14 TenantModels para uma empresa via factories."""
    user = cast(User, UserFactory(company=company))
    client = cast(Client, ClientFactory(company=company))
    wedding = cast(Wedding, WeddingFactory(company=company))
    wedding_client = cast(
        WeddingClient,
        WeddingClientFactory(company=company, wedding=wedding, client=client),
    )
    supplier = cast(Supplier, SupplierFactory(company=company))
    contract = cast(
        Contract,
        SupplierContractFactory(
            company=company,
            wedding=wedding,
            supplier=supplier,
            client=client,
            total_amount=Decimal("5000.00"),
        ),
    )
    addendum = cast(
        ContractAddendum,
        ContractAddendumFactory(
            company=company,
            wedding=wedding,
            contract=contract,
            amount=Decimal("1500.00"),
            status=ContractAddendum.StatusChoices.PENDING,
        ),
    )
    budget = cast(Budget, BudgetFactory(company=company, wedding=wedding))
    category = cast(
        BudgetCategory,
        BudgetCategoryFactory(company=company, wedding=wedding, budget=budget),
    )
    expense = cast(
        Expense,
        ExpenseFactory(
            company=company,
            wedding=wedding,
            category=category,
            contract=contract,
            actual_amount=Decimal("5000.00"),
            estimated_amount=Decimal("5000.00"),
        ),
    )
    installment = cast(
        Installment,
        InstallmentFactory(
            company=company,
            wedding=wedding,
            expense=expense,
            amount=Decimal("5000.00"),
        ),
    )
    supply_item = cast(
        SupplyItem,
        ItemFactory(company=company, wedding=wedding, contract=contract),
    )
    event = cast(
        Event,
        EventFactory(
            company=company,
            wedding=wedding,
            source_installment=installment,
        ),
    )
    checklist_item = cast(
        ChecklistItem,
        TaskFactory(company=company, wedding=wedding),
    )
    notification = cast(
        Notification,
        NotificationFactory(company=company, user=user, wedding_id=wedding.uuid),
    )

    return {
        Client: client,
        Wedding: wedding,
        WeddingClient: wedding_client,
        Budget: budget,
        BudgetCategory: category,
        Expense: expense,
        Installment: installment,
        Supplier: supplier,
        Contract: contract,
        ContractAddendum: addendum,
        SupplyItem: supply_item,
        Event: event,
        ChecklistItem: checklist_item,
        Notification: notification,
    }


@pytest.mark.django_db
class TestCascadeDeleteSafety:
    """
    Suíte de testes para deleção em cascata e verificação de integridade.
    """

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_wedding_cascade_deletes_cascade_entities(self) -> None:
        """
        Valida que wedding.delete() respeita PROTECT (Contract e Expense.category) e
        propaga CASCADE para os dependentes sob TENANCY_FAIL_CLOSED=True sem contexto.
        """
        assert get_current_tenant_id() is None
        assert is_tenant_bypass_active() is False

        company_a = cast(Company, CompanyFactory())
        company_b = cast(Company, CompanyFactory())

        records_a = _create_full_tenant_graph(company_a)
        records_b = _create_full_tenant_graph(company_b)

        wedding_a = cast(Wedding, records_a[Wedding])
        contract_a = cast(Contract, records_a[Contract])
        addendum_a = cast(ContractAddendum, records_a[ContractAddendum])
        expense_a = cast(Expense, records_a[Expense])
        installment_a = cast(Installment, records_a[Installment])
        event_a = cast(Event, records_a[Event])
        supply_item_a = cast(SupplyItem, records_a[SupplyItem])

        # Contract.wedding e Expense.category usam on_delete=PROTECT
        with pytest.raises(ProtectedError):
            wedding_a.delete()

        # Excluir Contract cascateia ContractAddendum e desvincula SupplyItem/Expense
        contract_a.delete()
        assert not Contract.unscoped.filter(pk=contract_a.pk).exists()
        assert not ContractAddendum.unscoped.filter(pk=addendum_a.pk).exists()

        supply_item_a.refresh_from_db()
        expense_a.refresh_from_db()
        assert supply_item_a.contract_id is None
        assert expense_a.contract_id is None

        # Expense.category ainda protege BudgetCategory durante wedding.delete()
        with pytest.raises(ProtectedError):
            wedding_a.delete()

        # Excluir Expense cascateia Installment e desvincula Event.source_installment
        expense_a.delete()
        assert not Expense.unscoped.filter(pk=expense_a.pk).exists()
        assert not Installment.unscoped.filter(pk=installment_a.pk).exists()
        event_a.refresh_from_db()
        assert event_a.source_installment_id is None

        # Agora wedding.delete() cascateia os dependentes restantes sem órfãos
        wedding_a.delete()

        wedding_cascaded_models: list[type[Any]] = [
            Wedding,
            WeddingClient,
            Budget,
            BudgetCategory,
            Event,
            ChecklistItem,
            SupplyItem,
        ]
        for model_cls in wedding_cascaded_models:
            obj_a = records_a[model_cls]
            obj_b = records_b[model_cls]
            assert not model_cls.unscoped.filter(pk=obj_a.pk).exists(), (
                f"{model_cls.__name__} órfão após wedding.delete()."
            )
            assert model_cls.unscoped.filter(pk=obj_b.pk).exists(), (
                f"{model_cls.__name__} de outro tenant foi afetado indevidamente."
            )

        # Client e Supplier pertencem à Company, não ao Wedding, e permanecem intactos
        assert Client.unscoped.filter(pk=records_a[Client].pk).exists()
        assert Supplier.unscoped.filter(pk=records_a[Supplier].pk).exists()

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_expense_and_contract_cascade_deletes_dependents(self) -> None:
        """
        Valida que a deleção de Expense remove Installment em cascata e a deleção
        de Contract cascateia ContractAddendum e desvincula SupplyItem (SET_NULL).
        """
        company = cast(Company, CompanyFactory())
        wedding = cast(Wedding, WeddingFactory(company=company))
        budget = cast(Budget, BudgetFactory(wedding=wedding))
        category = cast(BudgetCategory, BudgetCategoryFactory(budget=budget))

        expense = cast(Expense, ExpenseFactory(category=category, wedding=wedding))
        installment = cast(
            Installment, InstallmentFactory(expense=expense, company=company)
        )

        supplier = cast(Supplier, SupplierFactory(company=company))
        contract = cast(Contract, ContractFactory(wedding=wedding, supplier=supplier))
        addendum = cast(
            ContractAddendum,
            ContractAddendumFactory(
                company=company, wedding=wedding, contract=contract
            ),
        )
        item = cast(SupplyItem, ItemFactory(contract=contract, wedding=wedding))

        installment_id = installment.id
        addendum_id = addendum.id

        expense.delete()
        contract.delete()

        item.refresh_from_db()

        assert not Installment.unscoped.filter(id=installment_id).exists()
        assert not ContractAddendum.unscoped.filter(id=addendum_id).exists()
        assert item.contract_id is None

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_company_cascade_delete_removes_all_tenant_data(self) -> None:
        """
        Valida que company.delete() (após liberar PROTECTs de domínio) remove
        todos os 14 TenantModels da empresa sem órfãos via `.unscoped` sob fail-closed.
        """
        assert get_current_tenant_id() is None
        assert is_tenant_bypass_active() is False

        company_a = cast(Company, CompanyFactory())
        company_b = cast(Company, CompanyFactory())

        records_a = _create_full_tenant_graph(company_a)
        records_b = _create_full_tenant_graph(company_b)

        company_a_id = company_a.id
        company_b_id = company_b.id

        with pytest.raises(ProtectedError):
            company_a.delete()

        # Libera vínculos protegidos (User.company, Contract.wedding,
        # Expense.category e WeddingClient.client) preservando os demais modelos
        # para serem removidos diretamente via CASCADE de Company.
        User.objects.filter(company=company_a).delete()
        Contract.unscoped.filter(pk=records_a[Contract].pk).delete()
        Expense.unscoped.filter(pk=records_a[Expense].pk).delete()
        WeddingClient.unscoped.filter(pk=records_a[WeddingClient].pk).delete()

        company_a.delete()

        assert not Company.objects.filter(id=company_a_id).exists()
        assert Company.objects.filter(id=company_b_id).exists()

        assert len(records_a) == 14
        for model_cls, obj_a in records_a.items():
            assert not model_cls.unscoped.filter(pk=obj_a.pk).exists(), (
                f"{model_cls.__name__} órfão após company.delete()."
            )
            assert model_cls.unscoped.filter(company_id=company_a_id).count() == 0, (
                f"Registros de {model_cls.__name__} restantes para company_a."
            )
            obj_b = records_b[model_cls]
            assert model_cls.unscoped.filter(pk=obj_b.pk).exists(), (
                f"{model_cls.__name__} de company_b foi removido indevidamente."
            )
