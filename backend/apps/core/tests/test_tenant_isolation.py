"""
Suíte de testes de isolamento multi-tenant para os modelos principais.

Utiliza a classe base BaseTenantIsolationTest para aplicar testes parametrizados
garantindo que cada modelo de tenant aplica isolamento implícito via ContextVar
(tenant_context), modo fail-closed (TENANCY_FAIL_CLOSED) e atalhos scoped
(get_object_or_404_scoped e resolve_tenant_resource).

Destaques Técnicos:
- NUNCA utiliza .objects.create() diretamente, respeitando as factories.
- Cobre modelos de clients, weddings, finances, contracts, suppliers, logistics,
  scheduler e notifications.
"""

from typing import Any

import factory
import pytest
from django.db import models

from apps.clients.models import Client
from apps.clients.tests.factories import ClientFactory
from apps.contracts.models import Contract, ContractAddendum
from apps.contracts.tests.factories import ContractAddendumFactory, SupplierFactory
from apps.core.tests.base import BaseTenantIsolationTest
from apps.finances.models import Budget, BudgetCategory, Expense, Installment
from apps.finances.tests.factories import (
    BudgetCategoryFactory,
    BudgetFactory,
    ExpenseFactory,
    InstallmentFactory,
)
from apps.logistics.models import Item as LogisticsItem
from apps.logistics.tests.factories import (
    ContractFactory,
    ItemFactory,
)
from apps.notifications.models import Notification
from apps.notifications.tests.factories import NotificationFactory
from apps.scheduler.models import Event, Task
from apps.scheduler.tests.factories import EventFactory, TaskFactory
from apps.suppliers.models import Supplier
from apps.weddings.models import Wedding, WeddingClient
from apps.weddings.tests.factories import WeddingClientFactory, WeddingFactory


@pytest.mark.django_db
class TestTenantIsolation(BaseTenantIsolationTest):
    """
    Testes concretos e parametrizados de isolamento multi-tenant.

    Aplica as asserções reutilizáveis da BaseTenantIsolationTest sobre todos os
    modelos concretos vinculados a TenantModel no sistema.
    """

    @pytest.mark.parametrize(
        "model_cls,factory_cls",
        [
            (Client, ClientFactory),
            (Wedding, WeddingFactory),
            (WeddingClient, WeddingClientFactory),
            (Budget, BudgetFactory),
            (BudgetCategory, BudgetCategoryFactory),
            (Expense, ExpenseFactory),
            (Installment, InstallmentFactory),
            (Supplier, SupplierFactory),
            (Contract, ContractFactory),
            (ContractAddendum, ContractAddendumFactory),
            (LogisticsItem, ItemFactory),
            (Event, EventFactory),
            (Task, TaskFactory),
            (Notification, NotificationFactory),
        ],
    )
    def test_model_tenant_isolation(
        self,
        model_cls: type[models.Model],
        factory_cls: type[factory.django.DjangoModelFactory[Any]],
    ) -> None:
        """
        Executa os testes de isolamento de tenant para o modelo e fábrica especificados.

        Args:
            model_cls: Classe do modelo Django sob teste.
            factory_cls: Fábrica FactoryBoy correspondente.
        """
        self.assert_tenant_isolation(model_cls, factory_cls)
