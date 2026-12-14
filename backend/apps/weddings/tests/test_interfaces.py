"""Testes unitários para as interfaces públicas de Casamentos."""

import uuid
from typing import Any

import pytest

from apps.tenants.context import tenant_context
from apps.tenants.models import Company
from apps.tenants.tests.factories import CompanyFactory
from apps.weddings.interfaces import get_wedding_display_name
from apps.weddings.tests.factories import WeddingFactory


@pytest.mark.django_db
class TestWeddingInterfaces:
    """Valida os contratos da fachada pública de casamentos."""

    def test_get_wedding_display_name_success(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """Garante que o nome formatado de exibição é retornado com sucesso."""
        wedding: Any = WeddingFactory(
            user_context=user,
            bride_name="Juliana",
            groom_name="Rodrigo",
        )

        display_name = get_wedding_display_name(wedding_uuid=wedding.uuid)

        assert display_name == "Casamento de Juliana e Rodrigo"

    def test_get_wedding_display_name_isolated_per_tenant(self, user: Any) -> None:
        """Garante isolamento multitenant entre empresas distintas."""
        wedding: Any = WeddingFactory(
            user_context=user,
            bride_name="Juliana",
            groom_name="Rodrigo",
        )
        other_company: Any = CompanyFactory()

        with tenant_context(other_company):
            display_name = get_wedding_display_name(wedding_uuid=wedding.uuid)

        assert display_name is None

    def test_get_wedding_display_name_without_context_returns_none(
        self, user: Any
    ) -> None:
        """Fora de tenant_context, retorna None (fail-closed)."""
        wedding: Any = WeddingFactory(
            user_context=user,
            bride_name="Juliana",
            groom_name="Rodrigo",
        )

        assert get_wedding_display_name(wedding_uuid=wedding.uuid) is None

    def test_get_wedding_display_name_nonexistent_returns_none(
        self, tenant_ctx: Company
    ) -> None:
        """Retorna None quando o UUID do casamento não existe."""
        display_name = get_wedding_display_name(wedding_uuid=uuid.uuid4())

        assert display_name is None
