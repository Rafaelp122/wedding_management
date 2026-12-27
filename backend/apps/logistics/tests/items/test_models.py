from decimal import Decimal
from typing import Any, cast

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from apps.contracts.models import Contract
from apps.contracts.tests.factories import SupplierFactory as _SupplierFactory
from apps.core.exceptions import BusinessRuleViolation, DomainIntegrityError
from apps.finances.models import Expense
from apps.finances.tests.factories import (
    BudgetCategoryFactory,
    BudgetFactory,
)
from apps.finances.tests.factories import ExpenseFactory as _ExpenseFactory
from apps.logistics.models import Item
from apps.logistics.tests.factories import ContractFactory as _ContractFactory
from apps.logistics.tests.factories import ItemFactory as _ItemFactory
from apps.suppliers.models import Supplier
from apps.tenants.context import tenant_context
from apps.users.models import User
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def ContractFactory(*args: Any, **kwargs: Any) -> Contract:
    return cast(Contract, _ContractFactory(*args, **kwargs))


def ExpenseFactory(*args: Any, **kwargs: Any) -> Expense:
    return cast(Expense, _ExpenseFactory(*args, **kwargs))


def ItemFactory(*args: Any, **kwargs: Any) -> Item:
    return cast(Item, _ItemFactory(*args, **kwargs))


def SupplierFactory(*args: Any, **kwargs: Any) -> Supplier:
    return cast(Supplier, _SupplierFactory(*args, **kwargs))


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


@pytest.mark.django_db
class TestItemModelMetadata:
    """Testes de representação e metadados do modelo Item."""

    def test_item_str_contains_name_and_quantity(self, user: Any) -> None:
        """__str__ deve conter nome e quantidade."""
        wedding = WeddingFactory(user_context=user)
        contract = ContractFactory(wedding=wedding)
        item = ItemFactory(
            contract=contract, wedding=wedding, name="Buquê de Rosas", quantity=5
        )

        result = str(item)
        assert "Buquê de Rosas" in result
        assert "5x" in result

    def test_item_ordering_by_created_at_descending(self, user: Any) -> None:
        """Ordenação padrão deve ser por -created_at."""
        wedding = WeddingFactory(user_context=user)
        contract = ContractFactory(wedding=wedding)
        i1 = ItemFactory(contract=contract, wedding=wedding, name="Primeiro")
        i2 = ItemFactory(contract=contract, wedding=wedding, name="Segundo")

        with tenant_context(user.company):
            items = list(Item.objects.all())
        assert items[0] == i2
        assert items[1] == i1

    def test_item_acquisition_status_default_pending(self, user: Any) -> None:
        """Status de aquisição padrão deve ser PENDING."""
        wedding = WeddingFactory(user_context=user)
        item = ItemFactory(wedding=wedding)
        assert item.acquisition_status == Item.AcquisitionStatus.PENDING

    def test_item_quantity_default_one(self, user: Any) -> None:
        """Quantidade padrão do modelo deve ser 1 (usando build para isolar factory)."""
        wedding = WeddingFactory(user_context=user)
        item = Item(wedding=wedding, name="Teste")
        assert item.quantity == 1


@pytest.mark.django_db
class TestItemAcquisitionStatus:
    """
    Testes das transições de status de aquisição
    (BR-L04: independente de pagamento).
    """

    def test_item_can_be_pending(self, user: Any) -> None:
        """Item criado como PENDING é válido."""
        wedding = WeddingFactory(user_context=user)
        item = ItemFactory(
            wedding=wedding, acquisition_status=Item.AcquisitionStatus.PENDING
        )
        item.full_clean()

    def test_item_can_be_in_progress(self, user: Any) -> None:
        """Item pode transitar para IN_PROGRESS."""
        wedding = WeddingFactory(user_context=user)
        item = ItemFactory(
            wedding=wedding, acquisition_status=Item.AcquisitionStatus.IN_PROGRESS
        )
        item.full_clean()

    def test_item_can_be_done(self, user: Any) -> None:
        """Item pode transitar para DONE."""
        wedding = WeddingFactory(user_context=user)
        item = ItemFactory(
            wedding=wedding, acquisition_status=Item.AcquisitionStatus.DONE
        )
        item.full_clean()


@pytest.mark.django_db
class TestItemQuantityValidation:
    """Testes da regra invariante de quantidade mínima do item (clean)."""

    def test_item_quantity_zero_raises_validation_error(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        item = Item(wedding=wedding, company=user.company, name="Flores", quantity=0)
        with pytest.raises(ValidationError) as exc_info:
            item.clean()
        assert "quantity" in exc_info.value.message_dict
        assert "no mínimo 1 unidade" in str(exc_info.value.message_dict["quantity"])

    def test_item_quantity_positive_passes_clean(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        item = Item(wedding=wedding, company=user.company, name="Flores", quantity=1)
        item.clean()


@pytest.mark.django_db
class TestItemStatusTransitionValidation:
    """Testes da máquina de estados e métodos de ciclo de vida do modelo Item."""

    _VALID: list[tuple[str, str]] = [
        ("PENDING", "IN_PROGRESS"),
        ("IN_PROGRESS", "DONE"),
        ("IN_PROGRESS", "PENDING"),
        ("DONE", "IN_PROGRESS"),
    ]

    _INVALID: list[tuple[str, str]] = [
        ("PENDING", "DONE"),
        ("DONE", "PENDING"),
    ]

    @pytest.fixture
    def item_for_transition(self, user: User) -> Any:
        wedding = WeddingFactory(user_context=user)
        return lambda status: ItemFactory(wedding=wedding, acquisition_status=status)

    @pytest.mark.parametrize("from_status, to_status", _VALID)
    def test_can_transition_to_valid(
        self, item_for_transition: Any, from_status: str, to_status: str
    ) -> None:
        item = item_for_transition(from_status)
        assert item.can_transition_to(to_status) is True

    @pytest.mark.parametrize("from_status, to_status", _INVALID)
    def test_can_transition_to_invalid(
        self, item_for_transition: Any, from_status: str, to_status: str
    ) -> None:
        item = item_for_transition(from_status)
        assert item.can_transition_to(to_status) is False

    def test_can_transition_to_same_status_is_true(
        self, item_for_transition: Any
    ) -> None:
        item = item_for_transition("PENDING")
        assert item.can_transition_to("PENDING") is True
        assert item.can_transition_to(Item.AcquisitionStatus.PENDING) is True

    @pytest.mark.parametrize("from_status, to_status", _VALID)
    def test_transition_to_valid(
        self, item_for_transition: Any, from_status: str, to_status: str
    ) -> None:
        item = item_for_transition(from_status)
        item.transition_to(to_status)
        assert item.acquisition_status == to_status

    @pytest.mark.parametrize("from_status, to_status", _INVALID)
    def test_transition_to_invalid_raises_violation(
        self, item_for_transition: Any, from_status: str, to_status: str
    ) -> None:
        item = item_for_transition(from_status)
        with pytest.raises(BusinessRuleViolation) as exc_info:
            item.transition_to(to_status)
        msg = f"Não é permitido transitar de '{from_status}' para '{to_status}'"
        assert msg in str(exc_info.value.detail)

    def test_transition_to_same_status_noop(self, item_for_transition: Any) -> None:
        item = item_for_transition("PENDING")
        item.transition_to("PENDING")
        assert item.acquisition_status == "PENDING"

    def test_semantic_start(self, item_for_transition: Any) -> None:
        item = item_for_transition("PENDING")
        item.start()
        assert item.acquisition_status == Item.AcquisitionStatus.IN_PROGRESS

    def test_semantic_complete(self, item_for_transition: Any) -> None:
        item = item_for_transition("IN_PROGRESS")
        item.complete()
        assert item.acquisition_status == Item.AcquisitionStatus.DONE

    def test_semantic_reopen(self, item_for_transition: Any) -> None:
        item = item_for_transition("DONE")
        item.reopen()
        assert item.acquisition_status == Item.AcquisitionStatus.IN_PROGRESS

    def test_semantic_revert_to_pending(self, item_for_transition: Any) -> None:
        item = item_for_transition("IN_PROGRESS")
        item.revert_to_pending()
        assert item.acquisition_status == Item.AcquisitionStatus.PENDING


@pytest.mark.django_db
class TestItemContractOperations:
    """Testes de vinculação e desvinculação de contrato em Item."""

    def test_assign_contract_success(self, user: User) -> None:
        wedding = WeddingFactory(user_context=user)
        contract = ContractFactory(wedding=wedding)
        item = ItemFactory(wedding=wedding, contract=None)

        item.assign_contract(contract)
        assert item.contract == contract

    def test_assign_contract_mismatch_raises_domain_integrity_error(
        self, user: User
    ) -> None:
        wedding_1 = WeddingFactory(user_context=user)
        wedding_2 = WeddingFactory(user_context=user)
        contract_2 = ContractFactory(wedding=wedding_2)
        item_1 = ItemFactory(wedding=wedding_1, contract=None)

        with pytest.raises(DomainIntegrityError) as exc_info:
            item_1.assign_contract(contract_2)
        assert exc_info.value.code == "item_contract_wedding_mismatch"

    def test_detach_contract(self, user: User) -> None:
        wedding = WeddingFactory(user_context=user)
        contract = ContractFactory(wedding=wedding)
        item = ItemFactory(wedding=wedding, contract=contract)

        item.detach_contract()
        assert item.contract is None

    def test_clean_blocks_invalid_status_transition_on_save(self, user: User) -> None:
        wedding = WeddingFactory(user_context=user)
        item = ItemFactory(
            wedding=wedding, acquisition_status=Item.AcquisitionStatus.PENDING
        )
        item.acquisition_status = Item.AcquisitionStatus.DONE
        with pytest.raises(ValidationError):
            item.clean()


@pytest.mark.django_db
class TestItemExpenseSupplierAndPrice:
    """Testes das invariantes de despesa avulsa, fornecedor e preço estimado."""

    @staticmethod
    def _make_expense(user: User, wedding: Wedding) -> Expense:
        budget = BudgetFactory(wedding=wedding, company=user.company)
        category = BudgetCategoryFactory(
            wedding=wedding, budget=budget, company=user.company
        )
        return ExpenseFactory(
            wedding=wedding,
            category=category,
            company=user.company,
            contract=None,
        )

    def test_clean_rejects_contract_and_expense_simultaneously(
        self, user: User
    ) -> None:
        wedding = WeddingFactory(user_context=user)
        contract = ContractFactory(wedding=wedding)
        expense = self._make_expense(user, wedding)
        item = Item(
            company=user.company,
            wedding=wedding,
            contract=contract,
            expense=expense,
            name="Item Duplo",
        )
        with pytest.raises(ValidationError) as exc_info:
            item.clean()
        assert "expense" in exc_info.value.message_dict

    def test_db_constraint_rejects_contract_and_expense_simultaneously(
        self, user: User
    ) -> None:
        wedding = WeddingFactory(user_context=user)
        contract = ContractFactory(wedding=wedding)
        expense = self._make_expense(user, wedding)
        item = Item(
            company=user.company,
            wedding=wedding,
            contract=contract,
            expense=expense,
            name="Bypass Clean",
        )
        with pytest.raises(IntegrityError):
            Item.unscoped.bulk_create([item])

    def test_clean_rejects_expense_other_wedding_and_negative_price(
        self, user: User
    ) -> None:
        wedding_1 = WeddingFactory(user_context=user)
        wedding_2 = WeddingFactory(user_context=user)
        expense_2 = self._make_expense(user, wedding_2)

        item_mismatch = Item(
            company=user.company,
            wedding=wedding_1,
            expense=expense_2,
            name="Cross Wedding",
        )
        with pytest.raises(ValidationError) as exc_mismatch:
            item_mismatch.clean()
        assert "expense" in exc_mismatch.value.message_dict

        item_negative = Item(
            company=user.company,
            wedding=wedding_1,
            name="Preço Negativo",
            estimated_unit_price=Decimal("-1.00"),
        )
        with pytest.raises(ValidationError) as exc_neg:
            item_negative.clean()
        assert "estimated_unit_price" in exc_neg.value.message_dict

    def test_assign_contract_clears_supplier_and_blocks_expense(
        self, user: User
    ) -> None:
        wedding = WeddingFactory(user_context=user)
        supplier = SupplierFactory(company=user.company)
        contract = ContractFactory(wedding=wedding, supplier=supplier)
        expense = self._make_expense(user, wedding)

        item_with_supplier = ItemFactory(
            wedding=wedding, contract=None, supplier=supplier
        )
        item_with_supplier.assign_contract(contract)
        assert item_with_supplier.contract == contract
        assert item_with_supplier.supplier is None

        item_with_expense = ItemFactory(wedding=wedding, contract=None, expense=expense)
        with pytest.raises(BusinessRuleViolation) as exc_info:
            item_with_expense.assign_contract(contract)
        assert exc_info.value.code == "item_already_linked_to_expense"

    def test_assign_expense_and_detach_expense(self, user: User) -> None:
        wedding = WeddingFactory(user_context=user)
        contract = ContractFactory(wedding=wedding)
        expense = self._make_expense(user, wedding)
        other_wedding = WeddingFactory(user_context=user)
        other_expense = self._make_expense(user, other_wedding)

        item_free = ItemFactory(wedding=wedding, contract=None, expense=None)
        item_free.assign_expense(expense)
        assert item_free.expense == expense
        item_free.detach_expense()
        assert item_free.expense is None

        with pytest.raises(DomainIntegrityError) as exc_mismatch:
            item_free.assign_expense(other_expense)
        assert exc_mismatch.value.code == "item_expense_wedding_mismatch"

        item_contract = ItemFactory(wedding=wedding, contract=contract)
        with pytest.raises(BusinessRuleViolation) as exc_conflict:
            item_contract.assign_expense(expense)
        assert exc_conflict.value.code == "item_already_linked_to_contract"
