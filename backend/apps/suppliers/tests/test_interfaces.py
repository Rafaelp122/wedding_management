"""Testes unitários para as interfaces públicas do domínio de Fornecedores."""

from __future__ import annotations

from typing import Any, cast

import pytest

from apps.core.exceptions import ObjectNotFoundError
from apps.suppliers.interfaces import (
    get_supplier_for_company,
    list_active_suppliers_for_company,
)
from apps.suppliers.models import Supplier
from apps.suppliers.tests.factories import SupplierFactory as _SupplierFactory
from apps.tenants.context import tenant_context
from apps.tenants.models import Company
from apps.tenants.tests.factories import CompanyFactory as _CompanyFactory


def SupplierFactory(*args: Any, **kwargs: Any) -> Supplier:
    return cast(Supplier, _SupplierFactory(*args, **kwargs))


def CompanyFactory(*args: Any, **kwargs: Any) -> Company:
    return cast(Company, _CompanyFactory(*args, **kwargs))


@pytest.mark.django_db
class TestSupplierInterfaces:
    """Testes das fachadas síncronas expostas por apps.suppliers.interfaces."""

    def test_get_supplier_for_company_resolves_uuid_str_and_instance(self) -> None:
        """Resolve fornecedor por UUID, string ou instância no tenant ativo."""
        company = CompanyFactory()
        supplier = SupplierFactory(company=company, name="Buffet Real")

        with tenant_context(company):
            assert (
                get_supplier_for_company(supplier_uuid_or_id=supplier.uuid) == supplier
            )
            assert (
                get_supplier_for_company(supplier_uuid_or_id=str(supplier.uuid))
                == supplier
            )
            assert get_supplier_for_company(supplier_uuid_or_id=supplier) == supplier

    def test_get_supplier_for_company_cross_tenant_raises_404(self) -> None:
        """Lança ObjectNotFoundError ao tentar resolver fornecedor de outro tenant."""
        company_a = CompanyFactory()
        company_b = CompanyFactory()
        supplier_a = SupplierFactory(company=company_a)

        with tenant_context(company_b):
            with pytest.raises(ObjectNotFoundError):
                get_supplier_for_company(supplier_uuid_or_id=supplier_a.uuid)
            with pytest.raises(ObjectNotFoundError):
                get_supplier_for_company(supplier_uuid_or_id=str(supplier_a.uuid))
            with pytest.raises(ObjectNotFoundError):
                get_supplier_for_company(supplier_uuid_or_id=supplier_a)

    def test_get_supplier_for_company_without_context_raises_404(self) -> None:
        """Lança ObjectNotFoundError quando não há contexto de tenant ativo."""
        company = CompanyFactory()
        supplier = SupplierFactory(company=company)

        with pytest.raises(ObjectNotFoundError):
            get_supplier_for_company(supplier_uuid_or_id=supplier.uuid)
        with pytest.raises(ObjectNotFoundError):
            get_supplier_for_company(supplier_uuid_or_id=supplier)

    def test_list_active_suppliers_for_company_filters_active_and_tenant(self) -> None:
        """Lista apenas fornecedores ativos do tenant ativo ordenados por nome."""
        company_a = CompanyFactory()
        company_b = CompanyFactory()

        s_beta = SupplierFactory(company=company_a, name="Beta Eventos", is_active=True)
        s_alfa = SupplierFactory(company=company_a, name="Alfa Flores", is_active=True)
        SupplierFactory(company=company_a, name="Gama Inativo", is_active=False)
        SupplierFactory(company=company_b, name="Outro Tenant Ativo", is_active=True)

        with tenant_context(company_a):
            result = list_active_suppliers_for_company()

        assert result == [s_alfa, s_beta]

    def test_list_active_suppliers_for_company_fail_closed_without_context(
        self,
    ) -> None:
        """Retorna lista vazia quando não há contexto de tenant ativo."""
        company = CompanyFactory()
        SupplierFactory(company=company, name="Fornecedor Ativo", is_active=True)

        assert list_active_suppliers_for_company() == []
