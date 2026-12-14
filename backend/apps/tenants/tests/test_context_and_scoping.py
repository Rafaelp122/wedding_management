"""Testes do contexto implícito multi-tenant (ContextVar), bypass, cascade e Auth."""

from __future__ import annotations

import datetime as dt
import importlib
from contextlib import contextmanager
from decimal import Decimal
from typing import Any, cast

import pytest
from django.db import connection, transaction
from django.http import HttpRequest, HttpResponse
from django.test import Client as DjangoTestClient
from django.test import override_settings
from ninja_jwt.tokens import RefreshToken

from apps.clients.models import Client
from apps.contracts.models import Contract, ContractAddendum
from apps.contracts.tests.factories import (
    ContractAddendumFactory,
    PlannerContractFactory,
)
from apps.core.exceptions import AuthenticationFailedError
from apps.core.services.social_auth.base import OAuthUserInfo
from apps.finances.managers import BudgetQuerySet
from apps.finances.models import Budget, Installment
from apps.finances.tests.factories import (
    BudgetCategoryFactory,
    BudgetFactory,
    ExpenseFactory,
    InstallmentFactory,
)
from apps.reporting.selectors.summaries.contract import ContractSummarySelector
from apps.reporting.selectors.summaries.wedding import WeddingSummarySelector
from apps.scheduler.models import Event, Task
from apps.scheduler.tests.factories import EventFactory, TaskFactory
from apps.tenants.admin_mixins import _admin_tenant_bypass
from apps.tenants.context import (
    apply_postgres_rls_bypass,
    get_current_company,
    get_current_tenant_id,
    is_tenant_bypass_active,
    require_current_company,
    require_current_tenant_id,
    reset_current_tenant_id,
    set_current_company,
    set_current_tenant_id,
    set_tenant_bypass,
    tenant_bypass,
    tenant_context,
)
from apps.tenants.exceptions import TenantContextMissingError
from apps.tenants.middleware import (
    TenantContextCleanupMiddleware,
    TenantRLSTransactionMiddleware,
)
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

    def test_tenant_context_skips_rls_set_config_when_needs_rollback(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Não deve executar set_config em transação abortada (needs_rollback=True)."""
        from unittest.mock import MagicMock

        from django.db import connection

        company = cast(Company, CompanyFactory())
        monkeypatch.setattr(connection, "vendor", "postgresql")
        monkeypatch.setattr(connection, "in_atomic_block", True)
        monkeypatch.setattr(connection, "needs_rollback", False)
        mock_cursor = MagicMock()
        monkeypatch.setattr(connection, "cursor", mock_cursor)

        with pytest.raises(ValueError, match="erro_original_db"):
            with tenant_context(company):
                monkeypatch.setattr(connection, "needs_rollback", True)
                raise ValueError("erro_original_db")

        assert mock_cursor.call_count == 1
        assert get_current_tenant_id() is None

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_correlated_subqueries_work_fail_closed_without_active_context(
        self,
    ) -> None:
        """Subqueries com OuterRef('company') não podem zerar com TENANCY_FAIL_CLOSED=True."""
        company = cast(Company, CompanyFactory())
        today = dt.date.today()
        wedding = cast(
            Wedding,
            WeddingFactory(
                company=company,
                status=Wedding.StatusChoices.IN_PROGRESS,
                date=today + dt.timedelta(days=15),
            ),
        )
        budget = cast(
            Budget,
            BudgetFactory(
                company=company, wedding=wedding, total_estimated=Decimal("5000.00")
            ),
        )
        category = cast(
            Any,
            BudgetCategoryFactory(
                company=company,
                wedding=wedding,
                budget=budget,
                allocated_budget=Decimal("2000.00"),
            ),
        )
        contract = cast(
            Contract,
            PlannerContractFactory(
                company=company, wedding=wedding, total_amount=Decimal("1000.00")
            ),
        )
        ContractAddendumFactory(
            company=company,
            wedding=wedding,
            contract=contract,
            amount=Decimal("500.00"),
            status=ContractAddendum.StatusChoices.SIGNED,
            signed_date=today,
        )
        expense = cast(
            Any,
            ExpenseFactory(
                company=company,
                wedding=wedding,
                category=category,
                contract=contract,
                actual_amount=Decimal("1500.00"),
                estimated_amount=Decimal("1500.00"),
            ),
        )
        InstallmentFactory(
            company=company,
            wedding=wedding,
            expense=expense,
            installment_number=1,
            amount=Decimal("600.00"),
            due_date=today - dt.timedelta(days=10),
            paid_date=today - dt.timedelta(days=10),
            status=Installment.StatusChoices.PAID,
        )
        InstallmentFactory(
            company=company,
            wedding=wedding,
            expense=expense,
            installment_number=2,
            amount=Decimal("900.00"),
            due_date=today - dt.timedelta(days=2),
            status=Installment.StatusChoices.OVERDUE,
        )
        TaskFactory(
            company=company,
            wedding=wedding,
            is_completed=False,
            due_date=today - dt.timedelta(days=1),
        )

        assert get_current_tenant_id() is None

        annotated_budget: Any = (
            cast(BudgetQuerySet, Budget.objects.for_tenant(company))
            .with_total_spent()
            .get(pk=budget.pk)
        )
        assert annotated_budget._total_allocated == Decimal("2000.00")

        annotated_contract = (
            Contract.objects.for_tenant(company).with_totals().get(pk=contract.pk)
        )
        assert annotated_contract.addendums_total == Decimal("500.00")
        assert annotated_contract.effective_amount == Decimal("1500.00")

        annotated_reporting_contract: Any = (
            ContractSummarySelector.annotate_financial_totals(
                Contract.objects.for_tenant(company)
            ).get(pk=contract.pk)
        )
        assert annotated_reporting_contract.expense_id == expense.uuid
        assert annotated_reporting_contract.total_paid == Decimal("600.00")

        with tenant_context(company):
            wedding_metric: Any = (
                WeddingSummarySelector.list_weddings_with_metrics().get(pk=wedding.pk)
            )
            assert wedding_metric.total_budget == Decimal("5000.00")
            assert wedding_metric.overdue_installments == 1
            assert wedding_metric.incomplete_tasks == 1

            critical_weddings = list(
                WeddingSummarySelector.critical_weddings(today=today)
            )
            critical_wedding: Any = next(
                w for w in critical_weddings if w.pk == wedding.pk
            )
            assert critical_wedding.overdue_tasks == 1
            assert critical_wedding.overdue_installments == 1

    def test_require_current_tenant_id_raises_without_context_and_returns_active_id(
        self,
    ) -> None:
        """require_current_tenant_id falha ruidosamente sem contexto e retorna ID ativo."""
        company = cast(Company, CompanyFactory())

        with pytest.raises(TenantContextMissingError) as exc_info:
            require_current_tenant_id()
        assert isinstance(exc_info.value, RuntimeError)
        assert "contexto de tenant ativo" in str(exc_info.value)

        with tenant_context(company):
            assert require_current_tenant_id() == company.id

        with pytest.raises(TenantContextMissingError):
            require_current_tenant_id()

    def test_require_current_company_cache_hit_fallback_invalidation_and_missing(
        self, django_assert_num_queries: Any
    ) -> None:
        """Valida cache em ContextVar, fallback por PK, invalidação e erro se inexistente."""
        company_a = cast(Company, CompanyFactory())
        company_b = cast(Company, CompanyFactory())

        with pytest.raises(TenantContextMissingError):
            require_current_company()

        # Passar instância de Company aquece o cache: 0 queries em require_current_company.
        with tenant_context(company_a):
            assert get_current_company() == company_a
            with django_assert_num_queries(0):
                assert require_current_company() == company_a

            # Contexto aninhado via int com mesmo ID preserva o cache da instância.
            with tenant_context(company_a.id):
                assert get_current_company() == company_a
                with django_assert_num_queries(0):
                    assert require_current_company() == company_a

            # Contexto aninhado via int de outro tenant invalida o cache anterior.
            with tenant_context(company_b.id):
                assert get_current_company() is None
                with django_assert_num_queries(1):
                    assert require_current_company() == company_b
                with django_assert_num_queries(0):
                    assert require_current_company() == company_b

            # Ao sair do aninhamento, restaura a Company original no ContextVar.
            assert get_current_company() == company_a

        assert get_current_company() is None

        # Quando apenas tenant_id está setado e Company não existe no banco, falha ruidosamente.
        token = set_current_tenant_id(999_999_999)
        try:
            with pytest.raises(TenantContextMissingError):
                require_current_company()
        finally:
            reset_current_tenant_id(token)

    def test_apply_postgres_rls_bypass_and_nested_tenant_bypass(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Propaga app.tenant_bypass em Postgres atômico, preserva aninhamento e respeita rollback."""
        executed_calls: list[tuple[str, list[Any]]] = []

        class _RecordingCursor:
            def __enter__(self) -> _RecordingCursor:
                return self

            def __exit__(self, *args: Any) -> None:
                return None

            def execute(self, sql: str, params: list[Any] | None = None) -> None:
                executed_calls.append((sql, list(params or [])))

        # Fora de Postgres ou fora de transação atômica é no-op.
        monkeypatch.setattr(connection, "cursor", lambda: _RecordingCursor())
        monkeypatch.setattr(connection, "vendor", "sqlite")
        monkeypatch.setattr(connection, "in_atomic_block", True)
        monkeypatch.setattr(connection, "needs_rollback", False)
        apply_postgres_rls_bypass(True)
        assert executed_calls == []

        monkeypatch.setattr(connection, "vendor", "postgresql")
        monkeypatch.setattr(connection, "in_atomic_block", False)
        apply_postgres_rls_bypass(True)
        assert executed_calls == []

        # Dentro de transação PostgreSQL saudável: propaga e restaura aninhamento.
        monkeypatch.setattr(connection, "in_atomic_block", True)
        with tenant_bypass():
            assert is_tenant_bypass_active() is True
            with tenant_bypass():
                assert is_tenant_bypass_active() is True
            assert is_tenant_bypass_active() is True

        assert is_tenant_bypass_active() is False
        assert executed_calls == [
            ("SELECT set_config('app.tenant_bypass', %s, true)", ["true"]),
            ("SELECT set_config('app.tenant_bypass', %s, true)", ["true"]),
            ("SELECT set_config('app.tenant_bypass', %s, true)", ["true"]),
            ("SELECT set_config('app.tenant_bypass', %s, true)", [""]),
        ]

        # Com needs_rollback=True, não executa set_config ao sair do tenant_bypass.
        executed_calls.clear()
        with pytest.raises(ValueError, match="abortado"):
            with tenant_bypass():
                monkeypatch.setattr(connection, "needs_rollback", True)
                raise ValueError("abortado")

        assert is_tenant_bypass_active() is False
        assert executed_calls == [
            ("SELECT set_config('app.tenant_bypass', %s, true)", ["true"]),
        ]

    def test_postgres_rls_migration_executes_all_14_tables_and_skips_sqlite(
        self,
    ) -> None:
        """Valida migration 0002_enable_postgres_rls em Postgres e no-op em SQLite."""
        migration_mod = importlib.import_module(
            "apps.tenants.migrations.0002_enable_postgres_rls"
        )
        executed_sql: list[str] = []

        class _FakeSchemaEditor:
            def __init__(self, vendor: str) -> None:
                self.connection = type("_Conn", (), {"vendor": vendor})()

            def quote_name(self, name: str) -> str:
                return f'"{name}"'

            def execute(self, sql: str) -> None:
                executed_sql.append(sql)

        migration_mod.enable_rls(None, _FakeSchemaEditor("sqlite"))
        migration_mod.disable_rls(None, _FakeSchemaEditor("sqlite"))
        assert executed_sql == []

        migration_mod.enable_rls(None, _FakeSchemaEditor("postgresql"))
        assert len(migration_mod.TENANT_TABLES) == 14
        assert len(executed_sql) == 14 * 4
        assert all(
            any(
                f'CREATE POLICY tenant_isolation_policy ON "{table}"' in stmt
                for stmt in executed_sql
            )
            for table in migration_mod.TENANT_TABLES
        )

        executed_sql.clear()
        migration_mod.disable_rls(None, _FakeSchemaEditor("postgresql"))
        assert len(executed_sql) == 14 * 3
        assert all(
            any(
                f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY;' == stmt
                for stmt in executed_sql
            )
            for table in migration_mod.TENANT_TABLES
        )


@pytest.mark.django_db
class TestTenantAuthAndMiddleware:
    """Valida TenantJWTAuth, middlewares RLS e recusa de empresa inativa."""

    def test_jwt_auth_sets_context_during_request_and_middleware_cleans_up(
        self, client: DjangoTestClient, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Garante ativação de tenant + cache de Company + RLS e limpeza após resposta."""
        from apps.reporting.selectors.summaries.wedding import WeddingSummarySelector

        user = cast(User, UserFactory())
        WeddingFactory(company=user.company)
        headers = _get_auth_headers(user)

        observed_tenant_ids: list[int | None] = []
        observed_companies: list[Company | None] = []
        applied_rls_ids: list[int | None] = []
        original_selector = WeddingSummarySelector.list_weddings_with_metrics

        def _spy_selector(*args: Any, **kwargs: Any) -> Any:
            observed_tenant_ids.append(get_current_tenant_id())
            observed_companies.append(get_current_company())
            return original_selector(*args, **kwargs)

        def _spy_apply_rls(tenant_id: int | None) -> None:
            applied_rls_ids.append(tenant_id)

        monkeypatch.setattr(
            "apps.weddings.api.WeddingSummarySelector.list_weddings_with_metrics",
            _spy_selector,
        )
        monkeypatch.setattr(
            "apps.users.auth.apply_postgres_rls_tenant",
            _spy_apply_rls,
        )

        response = client.get("/api/v1/weddings/", **headers)

        assert response.status_code == 200
        assert observed_tenant_ids == [user.company_id]
        assert observed_companies == [user.company]
        assert applied_rls_ids == [user.company_id]
        assert get_current_tenant_id() is None
        assert get_current_company() is None
        assert is_tenant_bypass_active() is False

    def test_middleware_cleans_context_on_unhandled_exception(self) -> None:
        """Garante reset dos ContextVars (incluindo Company) quando a view lança exceção."""
        company = cast(Company, CompanyFactory())

        def _raising_view(request: HttpRequest) -> HttpResponse:
            set_current_tenant_id(company.id)
            set_current_company(company)
            set_tenant_bypass(True)
            raise RuntimeError("Falha simulada na view.")

        middleware = TenantContextCleanupMiddleware(_raising_view)
        request = HttpRequest()

        with pytest.raises(RuntimeError, match="Falha simulada na view"):
            middleware(request)

        assert get_current_tenant_id() is None
        assert get_current_company() is None
        assert is_tenant_bypass_active() is False

    def test_rls_transaction_middleware_wraps_api_and_skips_exempt_paths(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Abre transaction.atomic() para /api/v1/... em Postgres e ignora cron/health."""
        atomic_events: list[str] = []

        @contextmanager
        def _fake_atomic(*args: Any, **kwargs: Any) -> Any:
            atomic_events.append("enter")
            try:
                yield
            finally:
                atomic_events.append("exit")

        monkeypatch.setattr(transaction, "atomic", _fake_atomic)

        def _ok_view(request: HttpRequest) -> HttpResponse:
            atomic_events.append(f"view:{request.path}")
            return HttpResponse("ok")

        middleware = TenantRLSTransactionMiddleware(_ok_view)

        # Em Postgres fora de bloco atômico, /api/v1/weddings/ abre e fecha transação.
        monkeypatch.setattr(connection, "vendor", "postgresql")
        monkeypatch.setattr(connection, "in_atomic_block", False)
        req_api = HttpRequest()
        req_api.path = "/api/v1/weddings/"
        resp = middleware(req_api)
        assert resp.status_code == 200
        assert atomic_events == ["enter", "view:/api/v1/weddings/", "exit"]

        # Rotas isentas (/api/v1/internal/cron/ e /api/v1/health) não abrem transação global.
        atomic_events.clear()
        for exempt_path in ("/api/v1/internal/cron/daily-batch/", "/api/v1/health"):
            req_exempt = HttpRequest()
            req_exempt.path = exempt_path
            middleware(req_exempt)
        assert atomic_events == [
            "view:/api/v1/internal/cron/daily-batch/",
            "view:/api/v1/health",
        ]

        # Se já estiver em bloco atômico ou fora de Postgres, não abre outra transação.
        atomic_events.clear()
        monkeypatch.setattr(connection, "in_atomic_block", True)
        middleware(req_api)
        monkeypatch.setattr(connection, "in_atomic_block", False)
        monkeypatch.setattr(connection, "vendor", "sqlite")
        middleware(req_api)
        assert atomic_events == ["view:/api/v1/weddings/", "view:/api/v1/weddings/"]

    def test_admin_tenant_bypass_opens_atomic_transaction_under_postgres_outside_http(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Admin fora de HTTP sob Postgres deve abrir atomic() para propagar bypass no RLS."""
        events: list[str] = []

        @contextmanager
        def _fake_atomic(*args: Any, **kwargs: Any) -> Any:
            events.append("atomic_enter")
            monkeypatch.setattr(connection, "in_atomic_block", True)
            try:
                yield
            finally:
                monkeypatch.setattr(connection, "in_atomic_block", False)
                events.append("atomic_exit")

        monkeypatch.setattr(transaction, "atomic", _fake_atomic)
        monkeypatch.setattr(connection, "vendor", "postgresql")
        monkeypatch.setattr(connection, "in_atomic_block", False)
        monkeypatch.setattr(connection, "needs_rollback", False)
        monkeypatch.setattr(
            "apps.tenants.context.apply_postgres_rls_bypass",
            lambda enabled: events.append(f"rls_bypass:{enabled}"),
        )

        with _admin_tenant_bypass():
            assert is_tenant_bypass_active() is True
            events.append("body")

        assert is_tenant_bypass_active() is False
        assert events == [
            "atomic_enter",
            "rls_bypass:True",
            "body",
            "rls_bypass:False",
            "atomic_exit",
        ]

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
