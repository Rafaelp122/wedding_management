"""
Testes unitários e de integração para Custom QuerySets e Selectors do app logistics.
Valida isolamento multi-tenant, encadeamento de métodos, filtros e buscas de itens.
"""

from __future__ import annotations

from typing import Any, cast
from uuid import uuid4

import pytest
from django.test import override_settings

from apps.contracts.tests.factories import ContractFactory as _ContractFactory
from apps.core.exceptions import ObjectNotFoundError
from apps.finances.models import Expense
from apps.finances.tests.factories import (
    BudgetCategoryFactory,
    BudgetFactory,
)
from apps.finances.tests.factories import ExpenseFactory as _ExpenseFactory
from apps.logistics.models import SupplyItem
from apps.logistics.selectors import (
    item_get_selector,
    item_list_selector,
)
from apps.logistics.tests.factories import (
    ItemFactory as _ItemFactory,
)
from apps.tenants.context import tenant_context
from apps.users.models import User
from apps.users.tests.factories import UserFactory as _UserFactory
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def ContractFactory(*args: Any, **kwargs: Any) -> Any:
    return _ContractFactory(*args, **kwargs)


def ExpenseFactory(*args: Any, **kwargs: Any) -> Expense:
    return cast(Expense, _ExpenseFactory(*args, **kwargs))


def ItemFactory(*args: Any, **kwargs: Any) -> SupplyItem:
    return cast(SupplyItem, _ItemFactory(*args, **kwargs))


def UserFactory(*args: Any, **kwargs: Any) -> User:
    return cast(User, _UserFactory(*args, **kwargs))


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


# ==============================================================================
# TESTES DE CUSTOM QUERYSET DE ITENS (ItemQuerySet)
# ==============================================================================


@pytest.mark.django_db
class TestItemQuerySet:
    """Testes para os métodos encadeáveis de ItemQuerySet (SupplyItem)."""

    def test_for_wedding_filter(self, user: User) -> None:
        """for_wedding filtra itens de um casamento específico."""
        wedding_a = WeddingFactory(user_context=user)
        wedding_b = WeddingFactory(user_context=user)
        item_a = ItemFactory(wedding=wedding_a, company=user.company)
        ItemFactory(wedding=wedding_b, company=user.company)

        with tenant_context(user.company):
            qs = SupplyItem.objects.for_wedding(wedding_a)
            assert qs.count() == 1
            assert qs.first() == item_a

    def test_for_contract_filter(self, user: User) -> None:
        """for_contract filtra itens associados a um contrato."""
        wedding = WeddingFactory(user_context=user)
        contract = ContractFactory(wedding=wedding, company=user.company)
        item_c = ItemFactory(wedding=wedding, contract=contract, company=user.company)
        ItemFactory(wedding=wedding, contract=None, company=user.company)

        with tenant_context(user.company):
            qs = SupplyItem.objects.for_contract(contract)
            assert qs.count() == 1
            assert qs.first() == item_c

    def test_unlinked_filter(self, user: User) -> None:
        """unlinked exclui itens vinculados a contrato ou a despesa avulsa."""
        wedding = WeddingFactory(user_context=user)
        contract = ContractFactory(wedding=wedding, company=user.company)
        budget = BudgetFactory(wedding=wedding, company=user.company)
        category = BudgetCategoryFactory(
            wedding=wedding, budget=budget, company=user.company
        )
        expense = ExpenseFactory(
            wedding=wedding,
            category=category,
            company=user.company,
            contract=None,
        )
        ItemFactory(wedding=wedding, contract=contract, company=user.company)
        ItemFactory(
            wedding=wedding, contract=None, expense=expense, company=user.company
        )
        unlinked_item = ItemFactory(
            wedding=wedding, contract=None, expense=None, company=user.company
        )

        with tenant_context(user.company):
            qs = SupplyItem.objects.unlinked()
            assert qs.count() == 1
            assert qs.first() == unlinked_item

            by_exp = item_list_selector(
                wedding_id=wedding.uuid, expense_id=expense.uuid
            )
            assert by_exp.count() == 1

    def test_search_filter(self, user: User) -> None:
        """search filtra itens por nome."""
        wedding = WeddingFactory(user_context=user)
        ItemFactory(
            wedding=wedding,
            company=user.company,
            name="Taças de Cristal",
        )
        ItemFactory(
            wedding=wedding,
            company=user.company,
            name="Guardanapos",
        )

        with tenant_context(user.company):
            qs = SupplyItem.objects.search("Cristal")
            assert qs.count() == 1
            item = qs.first()
            assert item is not None
            assert item.name == "Taças de Cristal"


# ==============================================================================
# TESTES DE SELECTORS DE ITENS (item_get_selector, item_list_selector)
# ==============================================================================


@pytest.mark.django_db
class TestItemSelectors:
    """Testes para os seletores de leitura de itens de suprimentos."""

    def test_item_list_selector_multitenancy(self) -> None:
        """item_list_selector respeita isolamento multitenant."""
        user_a = UserFactory()
        user_b = UserFactory()
        wedding_a = WeddingFactory(user_context=user_a)
        wedding_b = WeddingFactory(user_context=user_b)
        ItemFactory(wedding=wedding_a, company=user_a.company, name="Item A")
        ItemFactory(wedding=wedding_b, company=user_b.company, name="Item B")

        with tenant_context(user_a.company):
            qs_a = item_list_selector()
            assert qs_a.count() == 1
            item_a = qs_a.first()
            assert item_a is not None and item_a.name == "Item A"

        with tenant_context(user_b.company):
            qs_b = item_list_selector()
            assert qs_b.count() == 1
            item_b = qs_b.first()
            assert item_b is not None and item_b.name == "Item B"

    def test_item_list_selector_filters(self, user: User) -> None:
        """item_list_selector filtra por casamento, busca e contrato."""
        wedding = WeddingFactory(user_context=user)
        contract = ContractFactory(wedding=wedding, company=user.company)
        ItemFactory(
            wedding=wedding,
            contract=contract,
            company=user.company,
            name="Taças de Cristal",
        )
        ItemFactory(
            wedding=wedding,
            contract=None,
            company=user.company,
            name="Pratos Rasos",
        )

        with tenant_context(user.company):
            assert item_list_selector(wedding_id=wedding.uuid).count() == 2
            assert item_list_selector(search="Taças").count() == 1
            assert item_list_selector(contract_id=contract.uuid).count() == 1
            unlinked = item_list_selector(wedding_id=wedding.uuid, unlinked_only=True)
            assert unlinked.count() == 1
            first_unlinked = unlinked.first()
            assert first_unlinked is not None and first_unlinked.name == "Pratos Rasos"

    def test_item_get_selector_success(self, user: User) -> None:
        """item_get_selector recupera item corretamente."""
        wedding = WeddingFactory(user_context=user)
        item = ItemFactory(
            wedding=wedding, company=user.company, name="Microfone sem Fio"
        )

        with tenant_context(user.company):
            res = item_get_selector(item.uuid)
        assert res.uuid == item.uuid
        assert res.name == "Microfone sem Fio"

    def test_item_get_selector_not_found_and_multitenancy(self) -> None:
        """item_get_selector valida inexistência e isolamento."""
        user_a = UserFactory()
        user_b = UserFactory()
        wedding_b = WeddingFactory(user_context=user_b)
        item_b = ItemFactory(wedding=wedding_b, company=user_b.company)

        with tenant_context(user_a.company):
            with pytest.raises(ObjectNotFoundError):
                item_get_selector(uuid4())

            with pytest.raises(ObjectNotFoundError):
                item_get_selector(item_b.uuid)

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_item_selectors_fail_closed_outside_context(self, user: User) -> None:
        """Fora de tenant_context, selectors falham fechados."""
        wedding = WeddingFactory(user_context=user)
        item = ItemFactory(wedding=wedding, company=user.company)

        assert item_list_selector().count() == 0
        with pytest.raises(ObjectNotFoundError):
            item_get_selector(item.uuid)
