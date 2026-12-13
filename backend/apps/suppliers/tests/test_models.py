"""Testes unitários para o modelo Supplier (apps.suppliers.models)."""

from typing import cast

import pytest
from django.core.exceptions import ValidationError

from apps.suppliers.models import Supplier
from apps.suppliers.tests.factories import SupplierFactory
from apps.tenants.context import tenant_context
from apps.tenants.models import Company
from apps.tenants.tests.factories import CompanyFactory


@pytest.mark.django_db
class TestSupplierModelMetadata:
    """Testes de representação e metadados do modelo Supplier."""

    def test_supplier_str_is_name(self) -> None:
        """__str__ deve retornar o nome do fornecedor."""
        supplier = SupplierFactory.build(name="Buffet Master")
        assert str(supplier) == "Buffet Master"

    def test_supplier_ordering_by_name(self) -> None:
        """Ordenação padrão deve ser alfabética por name."""
        company = cast(Company, CompanyFactory())
        SupplierFactory.create(company=company, name="Zeta")
        SupplierFactory.create(company=company, name="Alfa")
        SupplierFactory.create(company=company, name="Beta")

        with tenant_context(company):
            suppliers = list(Supplier.objects.all())
        assert suppliers[0].name == "Alfa"
        assert suppliers[1].name == "Beta"
        assert suppliers[2].name == "Zeta"

    def test_supplier_is_active_default(self) -> None:
        """is_active deve ser True por padrão."""
        supplier = SupplierFactory.build()
        assert supplier.is_active is True


@pytest.mark.django_db
class TestSupplierCnpjValidation:
    """Testes de validação do campo CNPJ via full_clean()."""

    def test_full_clean_rejects_invalid_cnpj(self) -> None:
        """full_clean() deve disparar ValidationError para CNPJ com formato/dígito incorreto."""
        supplier = SupplierFactory.build(cnpj="123")

        with pytest.raises(ValidationError) as exc_info:
            supplier.full_clean()
        assert "cnpj" in exc_info.value.message_dict

    def test_full_clean_rejects_mathematically_invalid_cnpj(self) -> None:
        """full_clean() deve disparar ValidationError para CNPJ fictício 00.000.000/0001-00."""
        supplier = SupplierFactory.build(cnpj="00.000.000/0001-00")

        with pytest.raises(ValidationError) as exc_info:
            supplier.full_clean()
        assert "cnpj" in exc_info.value.message_dict

    def test_full_clean_accepts_valid_cnpj(self) -> None:
        """full_clean() deve aceitar CNPJ matematicamente válido."""
        supplier = SupplierFactory.create(
            cnpj="11.222.333/0001-81",
        )
        supplier.full_clean()

    def test_full_clean_accepts_empty_cnpj(self) -> None:
        """full_clean() deve aceitar CNPJ vazio (blank=True)."""
        supplier = SupplierFactory.create(
            cnpj="",
        )
        supplier.full_clean()


@pytest.mark.django_db
class TestSupplierActivation:
    """Testes de ativação e desativação semântica de fornecedor."""

    def test_deactivate_supplier(self) -> None:
        supplier = SupplierFactory.create(is_active=True)
        supplier.deactivate()
        assert supplier.is_active is False

    def test_activate_supplier(self) -> None:
        supplier = SupplierFactory.create(is_active=False)
        supplier.activate()
        assert supplier.is_active is True
