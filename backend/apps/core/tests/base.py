"""
Classe base para testes de arquitetura e isolamento multi-tenant.

Este módulo define a classe BaseTenantIsolationTest com utilitários e asserções
para garantir que modelos do sistema respeitam o isolamento por empresa (company)
via contexto implícito (`tenant_context`), modo fail-closed (`TENANCY_FAIL_CLOSED`)
e atalhos scoped (`get_object_or_404_scoped`, `resolve_tenant_resource`).
"""

from typing import Any, ClassVar, cast

import factory
import pytest
from django.db import models
from django.test import override_settings

from apps.core.exceptions import ObjectNotFoundError
from apps.tenants.context import tenant_context
from apps.tenants.models import Company
from apps.tenants.shortcuts import (
    get_object_or_404_scoped,
    resolve_tenant_resource,
)
from apps.tenants.tests.factories import CompanyFactory
from apps.weddings.tests.factories import WeddingFactory


@pytest.mark.django_db
class BaseTenantIsolationTest:
    """
    Classe base reutilizável para validação de isolamento multi-tenant de modelos.

    Fornece métodos helpers que instanciam recursos via factories para duas
    empresas distintas (Company A e Company B) e realizam as verificações
    de segurança vertical.
    """

    model_class: ClassVar[type[models.Model] | None] = None
    factory_class: ClassVar[type[factory.django.DjangoModelFactory[Any]] | None] = None

    def create_company(self) -> Company:
        """
        Cria e retorna uma nova empresa utilizando a CompanyFactory.

        Returns:
            Instância de Company criada para o teste.
        """
        return cast(Company, CompanyFactory())

    def create_factory_instance(
        self,
        factory_cls: type[factory.django.DjangoModelFactory[Any]],
        company: Company,
        **kwargs: Any,
    ) -> models.Model:
        """
        Instancia um objeto de modelo vinculado a uma empresa específica.

        Caso o modelo possua o campo 'wedding' (WeddingOwnedMixin) e este não tenha
        sido informado via kwargs, cria automaticamente um casamento associado à mesma
        empresa para manter a integridade relacional.

        Args:
            factory_cls: Classe da fábrica (FactoryBoy) do modelo.
            company: Instância da empresa dona do recurso.
            **kwargs: Atributos adicionais para a fábrica.

        Returns:
            Instância do modelo salva no banco de dados.
        """
        model_cls = factory_cls._meta.model
        params: dict[str, Any] = {}

        if factory_cls.__name__ == "ExpenseFactory" and "category" not in kwargs:
            from apps.finances.tests.factories import BudgetCategoryFactory

            wedding = kwargs.get("wedding") or WeddingFactory(company=company)
            category = BudgetCategoryFactory(company=company, wedding=wedding)
            params["wedding"] = wedding
            params["category"] = category
            params["company"] = company
        elif factory_cls.__name__ == "InstallmentFactory" and "expense" not in kwargs:
            from apps.finances.tests.factories import (
                BudgetCategoryFactory,
                ExpenseFactory,
            )

            wedding = kwargs.get("wedding") or WeddingFactory(company=company)
            category = BudgetCategoryFactory(company=company, wedding=wedding)
            expense = ExpenseFactory(
                company=company, wedding=wedding, category=category
            )
            params["wedding"] = wedding
            params["expense"] = expense
            params["company"] = company
        elif (
            factory_cls.__name__ == "ContractAddendumFactory"
            and "contract" not in kwargs
        ):
            from apps.contracts.tests.factories import SupplierContractFactory

            wedding = kwargs.get("wedding") or WeddingFactory(company=company)
            contract = SupplierContractFactory(company=company, wedding=wedding)
            params["wedding"] = wedding
            params["contract"] = contract
            params["company"] = company
        elif factory_cls.__name__ == "NotificationFactory" and "user" not in kwargs:
            from apps.users.tests.factories import UserFactory

            user = UserFactory(company=company)
            params["user"] = user
            params["company"] = company
        elif hasattr(model_cls, "wedding") and "wedding" not in kwargs:
            wedding = WeddingFactory(company=company)
            params["wedding"] = wedding
        elif "company" not in kwargs:
            params["company"] = company

        params.update(kwargs)
        return cast(models.Model, factory_cls(**params))

    def assert_tenant_isolation(
        self,
        model_cls: type[models.Model],
        factory_cls: type[factory.django.DjangoModelFactory[Any]],
    ) -> None:
        """Executa a suíte de testes de isolamento multi-tenant implícito para um modelo."""
        self.assert_scoped_tenant_isolation(model_cls, factory_cls)

    def assert_scoped_tenant_isolation(
        self,
        model_cls: type[models.Model],
        factory_cls: type[factory.django.DjangoModelFactory[Any]],
    ) -> None:
        """
        Valida o isolamento multi-tenant implícito via ContextVar e atalhos scoped.

        Verifica falha fechada fora de contexto (TENANCY_FAIL_CLOSED=True),
        filtragem automática de Model.objects.*, get_object_or_404_scoped e
        resolve_tenant_resource sem passagem explícita de company.
        """
        company_a = self.create_company()
        company_b = self.create_company()

        obj_a = self.create_factory_instance(factory_cls, company_a)
        obj_b = self.create_factory_instance(factory_cls, company_b)

        with override_settings(TENANCY_FAIL_CLOSED=True):
            assert list(model_cls.objects.all()) == []  # type: ignore[attr-defined]
            with pytest.raises(ObjectNotFoundError):
                get_object_or_404_scoped(model_cls, obj_a.uuid)  # type: ignore[attr-defined]
            with pytest.raises(ObjectNotFoundError):
                resolve_tenant_resource(model_cls, obj_a.uuid)  # type: ignore[attr-defined]
            with pytest.raises(ObjectNotFoundError):
                resolve_tenant_resource(model_cls, obj_a)

            with tenant_context(company_a):
                qs_a = model_cls.objects.all()  # type: ignore[attr-defined]
                assert obj_a in qs_a
                assert obj_b not in qs_a

                assert get_object_or_404_scoped(model_cls, obj_a.uuid) == obj_a  # type: ignore[attr-defined]
                assert (
                    resolve_tenant_resource(model_cls, obj_a.uuid) == obj_a  # type: ignore[attr-defined]
                )
                assert resolve_tenant_resource(model_cls, obj_a) == obj_a

                with pytest.raises(ObjectNotFoundError) as exc_info:
                    get_object_or_404_scoped(model_cls, obj_b.uuid)  # type: ignore[attr-defined]
                assert exc_info.value.code == "not_found_or_denied"

                with pytest.raises(ObjectNotFoundError):
                    resolve_tenant_resource(model_cls, obj_b.uuid)  # type: ignore[attr-defined]
                with pytest.raises(ObjectNotFoundError):
                    resolve_tenant_resource(model_cls, obj_b)

            with tenant_context(company_b):
                qs_b = model_cls.objects.all()  # type: ignore[attr-defined]
                assert obj_b in qs_b
                assert obj_a not in qs_b
                assert get_object_or_404_scoped(model_cls, obj_b.uuid) == obj_b  # type: ignore[attr-defined]
