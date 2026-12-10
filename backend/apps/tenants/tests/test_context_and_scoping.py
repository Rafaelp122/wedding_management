"""Testes do contexto implícito multi-tenant (ContextVar), bypass, cascade e Auth."""

from __future__ import annotations

from typing import Any, cast

import pytest
from django.http import HttpRequest, HttpResponse
from django.test import Client as DjangoTestClient
from django.test import override_settings
from ninja_jwt.tokens import RefreshToken

from apps.clients.models import Client
from apps.contracts.models import Contract
from apps.contracts.tests.factories import PlannerContractFactory
from apps.core.exceptions import AuthenticationFailedError
from apps.core.services.social_auth.base import OAuthUserInfo
from apps.finances.models import Budget
from apps.finances.tests.factories import BudgetFactory
from apps.scheduler.models import Event, Task
from apps.scheduler.tests.factories import EventFactory, TaskFactory
from apps.tenants.context import (
    get_current_tenant_id,
    is_tenant_bypass_active,
    set_current_tenant_id,
    set_tenant_bypass,
    tenant_bypass,
    tenant_context,
)
from apps.tenants.middleware import TenantContextCleanupMiddleware
from apps.tenants.models import Company
from apps.tenants.tests.factories import CompanyFactory
from apps.users.models import User
from apps.users.services.google_auth_service import GoogleAuthService
from apps.users.services.token_service import TokenService
from apps.users.tests.factories import UserFactory
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory


class _FakeOAuthProvider:
    """Provedor OAuth falso para simular retorno do Google em testes."""

    def __init__(self, user_info: OAuthUserInfo) -> None:
        self._user_info = user_info

    def verify_token(self, token: str) -> OAuthUserInfo:
        """Retorna as informações do usuário configuradas no stub."""
        return self._user_info


def _get_auth_headers(user: User) -> dict[str, Any]:
    """Gera cabeçalho Authorization Bearer para um usuário."""
    refresh = RefreshToken.for_user(user)  # type: ignore[misc]
    access_token = str(getattr(refresh, "access_token", refresh))
    return {"HTTP_AUTHORIZATION": f"Bearer {access_token}"}


@pytest.mark.django_db
class TestTenantContextAndScoping:
    """Valida escopo implícito via ContextVar, bypass, unscoped e auto-preenchimento."""

    def test_tenant_context_scopes_explicit_and_from_queryset_managers(self) -> None:
        """Garante filtragem automática tanto em TenantManager direto quanto from_queryset."""
        company_a = cast(Company, CompanyFactory())
        company_b = cast(Company, CompanyFactory())

        wedding_a = cast(Wedding, WeddingFactory(company=company_a))
        wedding_b = cast(Wedding, WeddingFactory(company=company_b))
        budget_a = cast(Budget, BudgetFactory(company=company_a, wedding=wedding_a))
        BudgetFactory(company=company_b, wedding=wedding_b)
        contract_a = cast(
            Contract, PlannerContractFactory(company=company_a, wedding=wedding_a)
        )
        PlannerContractFactory(company=company_b, wedding=wedding_b)

        with tenant_context(company_a):
            assert list(Budget.objects.all()) == [budget_a]
            assert list(Wedding.objects.all()) == [wedding_a]
            assert list(Contract.objects.all()) == [contract_a]

            # Tentativa explícita de consultar outro tenant sob contexto ativo deve ser vazia
            assert list(Budget.objects.for_tenant(company_b)) == []
            assert list(Wedding.objects.for_tenant(company_b)) == []
            assert list(Contract.objects.for_tenant(company_b)) == []

        assert get_current_tenant_id() is None

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_fail_closed_bypass_unscoped_and_cascade_delete(self) -> None:
        """Valida TENANCY_FAIL_CLOSED=True, tenant_bypass, unscoped e CASCADE."""
        company_a = cast(Company, CompanyFactory())
        company_b = cast(Company, CompanyFactory())

        wedding_a = cast(Wedding, WeddingFactory(company=company_a))
        wedding_b = cast(Wedding, WeddingFactory(company=company_b))
        budget_a = cast(Budget, BudgetFactory(company=company_a, wedding=wedding_a))
        event_a = cast(Event, EventFactory(company=company_a, wedding=wedding_a))
        task_a = cast(Task, TaskFactory(company=company_a, wedding=wedding_a))

        # Sem contexto ativo e em modo fail-closed, objects.all() retorna vazio
        assert Wedding.objects.count() == 0
        assert Budget.objects.count() == 0

        # Bypass e manager unscoped continuam enxergando todos os registros
        with tenant_bypass():
            assert Wedding.objects.count() == 2
        assert Wedding.unscoped.count() == 2

        # base_manager_name = "unscoped" garante CASCADE sem vazamento nem bloqueio
        wedding_a.delete()

        assert not Wedding.unscoped.filter(pk=wedding_a.pk).exists()
        assert not Budget.unscoped.filter(pk=budget_a.pk).exists()
        assert not Event.unscoped.filter(pk=event_a.pk).exists()
        assert not Task.unscoped.filter(pk=task_a.pk).exists()
        assert Wedding.unscoped.filter(pk=wedding_b.pk).exists()

    def test_save_and_bulk_create_autofill_company_from_context(self) -> None:
        """Verifica que save() e bulk_create() preenchem company_id via contexto ativo."""
        company_a = cast(Company, CompanyFactory())

        with tenant_context(company_a):
            c1 = Client(
                name="Maria Silva",
                cpf="11122233344",
                email="maria.autofill@example.com",
            )
            c1.save()
            assert c1.company_id == company_a.id

            c2 = Client(
                name="João Souza",
                cpf="55566677788",
                email="joao.autofill@example.com",
            )
            created = Client.objects.bulk_create([c2])
            assert len(created) == 1
            assert created[0].company_id == company_a.id

        assert Client.objects.for_tenant(company_a).count() == 2

    def test_wedding_owned_queryset_for_wedding_variants(self) -> None:
        """Valida WeddingOwnedQuerySet.for_wedding com instância, UUID, str, int e None."""
        company = cast(Company, CompanyFactory())
        wedding_1 = cast(Wedding, WeddingFactory(company=company))
        wedding_2 = cast(Wedding, WeddingFactory(company=company))
        event_1 = cast(Event, EventFactory(company=company, wedding=wedding_1))
        event_2 = cast(Event, EventFactory(company=company, wedding=wedding_2))

        base_qs = Event.objects.for_tenant(company)

        assert list(base_qs.for_wedding(wedding_1)) == [event_1]
        assert list(base_qs.for_wedding(wedding_1.uuid)) == [event_1]
        assert list(base_qs.for_wedding(str(wedding_1.uuid))) == [event_1]
        assert list(base_qs.for_wedding(wedding_1.id)) == [event_1]
        assert set(base_qs.for_wedding(None)) == {event_1, event_2}


@pytest.mark.django_db
class TestTenantAuthAndMiddleware:
    """Valida TenantJWTAuth, TenantContextCleanupMiddleware e recusa de empresa inativa."""

    def test_jwt_auth_sets_context_during_request_and_middleware_cleans_up(
        self, client: DjangoTestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Garante ativação de tenant no request autenticado e limpeza após resposta."""
        from apps.reporting.selectors.summaries.wedding import WeddingSummarySelector

        user = cast(User, UserFactory())
        WeddingFactory(company=user.company)
        headers = _get_auth_headers(user)

        observed_tenant_ids: list[int | None] = []
        original_selector = WeddingSummarySelector.list_weddings_with_metrics

        def _spy_selector(*args: Any, **kwargs: Any) -> Any:
            observed_tenant_ids.append(get_current_tenant_id())
            return original_selector(*args, **kwargs)

        monkeypatch.setattr(
            "apps.weddings.api.WeddingSummarySelector.list_weddings_with_metrics",
            _spy_selector,
        )

        response = client.get("/api/v1/weddings/", **headers)

        assert response.status_code == 200
        assert observed_tenant_ids == [user.company_id]
        assert get_current_tenant_id() is None
        assert is_tenant_bypass_active() is False

    def test_middleware_cleans_context_on_unhandled_exception(self) -> None:
        """Garante reset dos ContextVars mesmo quando a view lança exceção."""
        company = cast(Company, CompanyFactory())

        def _raising_view(request: HttpRequest) -> HttpResponse:
            set_current_tenant_id(company.id)
            set_tenant_bypass(True)
            raise RuntimeError("Falha simulada na view.")

        middleware = TenantContextCleanupMiddleware(_raising_view)
        request = HttpRequest()

        with pytest.raises(RuntimeError, match="Falha simulada na view"):
            middleware(request)

        assert get_current_tenant_id() is None
        assert is_tenant_bypass_active() is False

    def test_jwt_auth_rejects_inactive_company(self, client: DjangoTestClient) -> None:
        """Usuário ativo vinculado a empresa inativa deve receber HTTP 401."""
        user = cast(User, UserFactory())
        headers = _get_auth_headers(user)

        user.company.is_active = False
        user.company.save(update_fields=["is_active", "updated_at"])

        response = client.get("/api/v1/weddings/", **headers)

        assert response.status_code == 401
        assert get_current_tenant_id() is None

    def test_token_and_google_auth_reject_inactive_company(self) -> None:
        """TokenService.obtain e GoogleAuthService devem rejeitar empresa inativa."""
        company = cast(Company, CompanyFactory(is_active=False))
        user = cast(
            User,
            UserFactory(
                company=company,
                email="inactive.tenant@example.com",
                is_active=True,
                is_email_verified=True,
            ),
        )

        with pytest.raises(AuthenticationFailedError) as token_exc:
            TokenService.obtain(user.email, "password123")
        assert token_exc.value.code == "invalid_credentials"

        stub_provider = _FakeOAuthProvider(
            OAuthUserInfo(
                email=user.email,
                email_verified=True,
                first_name=user.first_name,
                last_name=user.last_name,
                sub="google-sub-inactive-company",
            )
        )
        with pytest.raises(AuthenticationFailedError) as google_exc:
            GoogleAuthService.authenticate_with_google(
                "fake-google-id-token", provider=stub_provider
            )
        assert google_exc.value.code == "invalid_credentials"
