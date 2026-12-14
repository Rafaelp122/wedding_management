"""Testes reais de PostgreSQL Row-Level Security (RLS), roles e pooling."""

from __future__ import annotations

import copy
import datetime as dt
import uuid
from collections.abc import Iterator
from decimal import Decimal
from types import ModuleType
from typing import Any, cast

import pytest
from django.conf import settings
from django.contrib import admin
from django.contrib.messages.storage.fallback import FallbackStorage
from django.contrib.sessions.backends.base import SessionBase
from django.db import DatabaseError, close_old_connections, connection, transaction
from django.test import RequestFactory, override_settings
from django.urls import clear_url_caches, path
from django.utils import timezone
from ninja_jwt.token_blacklist.models import OutstandingToken
from pytest_django import DjangoDbBlocker

from apps.clients.models import Client
from apps.clients.tests.factories import ClientFactory
from apps.contracts.models import Contract, ContractAddendum
from apps.contracts.tests.factories import (
    ContractAddendumFactory,
    SupplierContractFactory,
    SupplierFactory,
)
from apps.finances.interfaces import add_expense_adjustment_from_addendum
from apps.finances.models import Budget, BudgetCategory, Expense, Installment
from apps.finances.services.installment_service import InstallmentService
from apps.finances.tests.factories import (
    BudgetCategoryFactory,
    BudgetFactory,
    ExpenseFactory,
    InstallmentFactory,
)
from apps.notifications.models import Notification, NotificationType
from apps.scheduler.models import Event, Task
from apps.scheduler.services.tasks import TaskService
from apps.scheduler.tests.factories import TaskFactory
from apps.suppliers.models import Supplier
from apps.tenants.context import (
    get_current_tenant_id,
    is_tenant_bypass_active,
    tenant_bypass,
    tenant_context,
)
from apps.tenants.models import Company
from apps.tenants.tests.factories import CompanyFactory
from apps.users.models import User
from apps.users.tests.factories import AdminFactory, UserFactory
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory


pytestmark = [pytest.mark.postgres_rls]

RLS_PROTECTED_TABLES: tuple[str, ...] = (
    "clients",
    "contracts",
    "contract_addendums",
    "finances_budget",
    "finances_budgetcategory",
    "finances_expense",
    "finances_installment",
    "logistics_item",
    "logistics_supplier",
    "notifications",
    "scheduler_event",
    "scheduler_task",
    "weddings_wedding",
    "wedding_participants",
)

TABLE_COUNT_QUERIES: dict[str, str] = {
    "clients": "SELECT COUNT(*) FROM clients",
    "contracts": "SELECT COUNT(*) FROM contracts",
    "contract_addendums": "SELECT COUNT(*) FROM contract_addendums",
    "finances_budget": "SELECT COUNT(*) FROM finances_budget",
    "finances_budgetcategory": "SELECT COUNT(*) FROM finances_budgetcategory",
    "finances_expense": "SELECT COUNT(*) FROM finances_expense",
    "finances_installment": "SELECT COUNT(*) FROM finances_installment",
    "logistics_item": "SELECT COUNT(*) FROM logistics_item",
    "logistics_supplier": "SELECT COUNT(*) FROM logistics_supplier",
    "notifications": "SELECT COUNT(*) FROM notifications",
    "scheduler_event": "SELECT COUNT(*) FROM scheduler_event",
    "scheduler_task": "SELECT COUNT(*) FROM scheduler_task",
    "weddings_wedding": "SELECT COUNT(*) FROM weddings_wedding",
    "wedding_participants": "SELECT COUNT(*) FROM wedding_participants",
}


@pytest.fixture(autouse=True)
def _require_postgresql() -> None:
    """Ignora a suíte RLS automaticamente fora do PostgreSQL."""
    if connection.vendor != "postgresql":
        pytest.skip("Requer PostgreSQL para validar RLS.")


@pytest.fixture
def admin_env() -> Iterator[None]:
    """Habilita django.contrib.admin e autodiscover para testar ModelAdmin sob RLS."""
    installed_apps = list(settings.INSTALLED_APPS)
    for app_label in ("django.contrib.admin", "django.contrib.messages"):
        if app_label not in installed_apps:
            installed_apps.insert(0, app_label)

    with override_settings(
        ENABLE_DJANGO_ADMIN=True,
        TENANCY_FAIL_CLOSED=True,
        INSTALLED_APPS=installed_apps,
    ):
        admin.autodiscover()
        urlconf: Any = ModuleType("test_postgres_rls_admin_urlconf")
        urlconf.urlpatterns = [path("admin/", admin.site.urls)]
        clear_url_caches()
        with override_settings(ROOT_URLCONF=urlconf):
            yield
        clear_url_caches()


def _fetch_current_guc(setting_name: str) -> str | None:
    """Retorna o valor atual de uma GUC do PostgreSQL na sessão/transação ativa."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_setting(%s, true)", [setting_name])
        row = cursor.fetchone()
    return cast(str | None, row[0]) if row is not None else None


def _fetch_pg_backend_pid() -> int:
    """Retorna o PID do backend PostgreSQL conectado à sessão atual."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_backend_pid()")
        row = cursor.fetchone()
    assert row is not None
    return int(row[0])


def _count_clients_raw_sql() -> int:
    """Executa SELECT COUNT(*) direto na tabela clients via SQL cru."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM clients")
        row = cursor.fetchone()
    assert row is not None
    return int(row[0])


def _make_admin_request(user: User) -> Any:
    """Cria requisição GET simulada para o Django Admin."""
    rf = RequestFactory()
    request = rf.get("/admin/clients/client/")
    request.user = user
    request.session = cast(Any, SessionBase())
    request._messages = FallbackStorage(request)  # type: ignore[attr-defined]
    return request


def _create_overdue_records(
    company: Company,
    *,
    today: dt.date,
) -> tuple[Installment, Task]:
    """Cria parcela e tarefa vencidas para uma empresa usando factories e tenant_context."""
    with transaction.atomic():
        with tenant_context(company):
            wedding = cast(Wedding, WeddingFactory(company=company))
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
                    contract=None,
                    actual_amount=Decimal("400.00"),
                    estimated_amount=Decimal("400.00"),
                ),
            )
            installment = cast(
                Installment,
                InstallmentFactory(
                    company=company,
                    wedding=wedding,
                    expense=expense,
                    installment_number=1,
                    amount=Decimal("400.00"),
                    due_date=today - dt.timedelta(days=2),
                    status=Installment.StatusChoices.PENDING,
                ),
            )
            task = cast(
                Task,
                TaskFactory(
                    company=company,
                    wedding=wedding,
                    is_completed=False,
                    due_date=today - dt.timedelta(days=1),
                ),
            )
    return installment, task


@pytest.mark.django_db
class TestPostgresRLSPoliciesAndIsolation:
    """Valida metadados, role NOBYPASSRLS, SQL cru, bypass e crons/Admin sob RLS."""

    def test_rls_enabled_forced_and_policy_present_on_all_14_tables(self) -> None:
        """Todas as 14 tabelas devem ter ENABLE, FORCE RLS e tenant_isolation_policy."""
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public'
                  AND c.relkind = 'r'
                  AND c.relname = ANY(%s)
                """,
                [list(RLS_PROTECTED_TABLES)],
            )
            class_rows = {
                str(row[0]): (bool(row[1]), bool(row[2])) for row in cursor.fetchall()
            }

            cursor.execute(
                """
                SELECT tablename, policyname, cmd, qual, with_check
                FROM pg_policies
                WHERE schemaname = 'public'
                  AND policyname = 'tenant_isolation_policy'
                  AND tablename = ANY(%s)
                """,
                [list(RLS_PROTECTED_TABLES)],
            )
            policy_rows = {
                str(row[0]): (
                    str(row[1]),
                    str(row[2]),
                    str(row[3] or ""),
                    str(row[4] or ""),
                )
                for row in cursor.fetchall()
            }

        assert set(class_rows.keys()) == set(RLS_PROTECTED_TABLES)
        for table_name in RLS_PROTECTED_TABLES:
            relrowsecurity, relforcerowsecurity = class_rows[table_name]
            assert relrowsecurity is True, f"{table_name} sem ENABLE ROW LEVEL SECURITY"
            assert relforcerowsecurity is True, (
                f"{table_name} sem FORCE ROW LEVEL SECURITY"
            )

        assert set(policy_rows.keys()) == set(RLS_PROTECTED_TABLES)
        for table_name in RLS_PROTECTED_TABLES:
            policy_name, cmd, qual, with_check = policy_rows[table_name]
            assert policy_name == "tenant_isolation_policy"
            assert cmd == "ALL"
            assert "app.tenant_bypass" in qual
            assert "app.current_tenant_id" in qual
            assert "app.tenant_bypass" in with_check
            assert "app.current_tenant_id" in with_check

    def test_application_role_has_no_superuser_and_no_bypassrls(self) -> None:
        """A role da aplicação deve operar sem SUPERUSER e sem BYPASSRLS."""
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT current_user, rolsuper, rolbypassrls
                FROM pg_roles
                WHERE rolname = current_user
                """
            )
            row = cursor.fetchone()

        assert row is not None
        rolname, is_super, has_bypassrls = str(row[0]), bool(row[1]), bool(row[2])
        assert rolname != "postgres"
        assert (is_super, has_bypassrls) == (False, False)

    def test_raw_sql_is_fail_closed_without_tenant_or_bypass_guc(self) -> None:
        """Sem GUC de tenant nem bypass, SELECT direto em todas as tabelas retorna 0."""
        company_a = cast(Company, CompanyFactory())
        with transaction.atomic():
            with tenant_bypass():
                ClientFactory(company=company_a)
                WeddingFactory(company=company_a)

        assert _fetch_current_guc("app.current_tenant_id") in (None, "")
        assert _fetch_current_guc("app.tenant_bypass") != "true"

        with connection.cursor() as cursor:
            for table_name, query in TABLE_COUNT_QUERIES.items():
                cursor.execute(query)
                row = cursor.fetchone()
                assert row is not None
                assert int(row[0]) == 0, f"{table_name} vazou registros sem GUC"

        with transaction.atomic():
            with tenant_bypass():
                assert _count_clients_raw_sql() >= 1

    def test_raw_sql_read_and_write_isolation_between_tenants(self) -> None:
        """Valida SELECT, INSERT, UPDATE e DELETE em SQL cru sob tenant_context."""
        company_a = cast(Company, CompanyFactory())
        company_b = cast(Company, CompanyFactory())

        with transaction.atomic():
            with tenant_bypass():
                client_a = cast(
                    Client, ClientFactory(company=company_a, name="Cliente A")
                )
                client_b = cast(
                    Client, ClientFactory(company=company_b, name="Cliente B")
                )

        with transaction.atomic():
            with tenant_context(company_a):
                with connection.cursor() as cursor:
                    cursor.execute("SELECT uuid FROM clients")
                    visible_uuids = {row[0] for row in cursor.fetchall()}
                    assert visible_uuids == {client_a.uuid}

                    cursor.execute(
                        """
                        INSERT INTO clients (
                            uuid, created_at, updated_at, company_id,
                            name, cpf, email, phone, notes
                        )
                        VALUES (%s, NOW(), NOW(), %s, %s, '', '', '', '')
                        """,
                        [uuid.uuid4(), company_a.id, "Inserido Mesma Empresa"],
                    )
                    assert cursor.rowcount == 1

                # Savepoint dedicado impede que a violação RLS aborte a transação do teste.
                with pytest.raises(DatabaseError) as insert_exc:
                    with transaction.atomic():
                        with connection.cursor() as cursor:
                            cursor.execute(
                                """
                                INSERT INTO clients (
                                    uuid, created_at, updated_at, company_id,
                                    name, cpf, email, phone, notes
                                )
                                VALUES (%s, NOW(), NOW(), %s, %s, '', '', '', '')
                                """,
                                [uuid.uuid4(), company_b.id, "Invasor Cross-Tenant"],
                            )
                assert "row-level security" in str(insert_exc.value).lower()

                with connection.cursor() as cursor:
                    cursor.execute(
                        "UPDATE clients SET name = %s WHERE id = %s",
                        ["Atualizado Empresa A", client_a.id],
                    )
                    assert cursor.rowcount == 1

                with pytest.raises(DatabaseError) as update_exc:
                    with transaction.atomic():
                        with connection.cursor() as cursor:
                            cursor.execute(
                                "UPDATE clients SET company_id = %s WHERE id = %s",
                                [company_b.id, client_a.id],
                            )
                assert "row-level security" in str(update_exc.value).lower()

                with connection.cursor() as cursor:
                    cursor.execute(
                        "UPDATE clients SET name = %s WHERE id = %s",
                        ["Alteracao Indevida", client_b.id],
                    )
                    assert cursor.rowcount == 0

                    cursor.execute("DELETE FROM clients WHERE id = %s", [client_b.id])
                    assert cursor.rowcount == 0

        with transaction.atomic():
            with tenant_bypass():
                persisted_b = Client.unscoped.get(pk=client_b.pk)
                assert persisted_b.name == "Cliente B"

    def test_tenant_bypass_grants_controlled_access_and_restores_guc_on_exit(
        self,
    ) -> None:
        """tenant_bypass libera leitura multi-tenant e restaura a GUC ao sair do bloco."""
        company_a = cast(Company, CompanyFactory())
        company_b = cast(Company, CompanyFactory())

        with transaction.atomic():
            with tenant_bypass():
                client_a = cast(Client, ClientFactory(company=company_a))
                client_b = cast(Client, ClientFactory(company=company_b))

        assert _count_clients_raw_sql() == 0

        with transaction.atomic():
            with tenant_bypass():
                assert _fetch_current_guc("app.tenant_bypass") == "true"
                with connection.cursor() as cursor:
                    cursor.execute("SELECT uuid FROM clients")
                    visible_uuids = {row[0] for row in cursor.fetchall()}
                assert {client_a.uuid, client_b.uuid} <= visible_uuids

        assert _fetch_current_guc("app.tenant_bypass") != "true"
        assert _count_clients_raw_sql() == 0

    def test_global_crons_and_client_admin_work_under_postgres_rls(
        self,
        admin_env: None,
        django_capture_on_commit_callbacks: Any,
    ) -> None:
        """Crons globais e ClientAdmin operam sob RLS sem erro de permissão."""
        today = timezone.localdate()
        company_a = cast(Company, CompanyFactory())
        company_b = cast(Company, CompanyFactory())
        UserFactory(company=company_a, is_active=True)
        UserFactory(company=company_b, is_active=True)
        superuser = cast(User, AdminFactory())

        inst_a, _task_a = _create_overdue_records(company_a, today=today)
        inst_b, _task_b = _create_overdue_records(company_b, today=today)
        with transaction.atomic():
            with tenant_bypass():
                client_a = cast(Client, ClientFactory(company=company_a))
                client_b = cast(Client, ClientFactory(company=company_b))

        with django_capture_on_commit_callbacks(execute=True):
            updated_count = InstallmentService.mark_overdue_installments(
                company=None,
                today=today,
            )
            notified_count = TaskService.notify_due_tasks(company=None, today=today)

        assert updated_count >= 2
        assert notified_count >= 2

        with transaction.atomic():
            with tenant_bypass():
                inst_a.refresh_from_db()
                inst_b.refresh_from_db()
                assert inst_a.status == Installment.StatusChoices.OVERDUE
                assert inst_b.status == Installment.StatusChoices.OVERDUE

        with tenant_context(company_a):
            assert (
                Notification.objects.filter(
                    type=NotificationType.OVERDUE_INSTALLMENT
                ).count()
                == 1
            )
            assert (
                Notification.objects.filter(
                    type=NotificationType.CHECKLIST_ITEM_OVERDUE
                ).count()
                == 1
            )
        with tenant_context(company_b):
            assert (
                Notification.objects.filter(
                    type=NotificationType.OVERDUE_INSTALLMENT
                ).count()
                == 1
            )
            assert (
                Notification.objects.filter(
                    type=NotificationType.CHECKLIST_ITEM_OVERDUE
                ).count()
                == 1
            )

        client_admin = admin.site._registry[Client]
        admin_request = _make_admin_request(superuser)

        # Sem tenant_bypass ativo no PostgreSQL, o SQL cru do Admin falha fechado.
        assert list(client_admin.get_queryset(admin_request)) == []

        with transaction.atomic():
            with tenant_bypass():
                admin_pks = set(
                    client_admin.get_queryset(admin_request).values_list(
                        "pk", flat=True
                    )
                )
        assert {client_a.pk, client_b.pk} <= admin_pks
        assert get_current_tenant_id() is None
        assert is_tenant_bypass_active() is False


class TestPostgresRLSPersistentConnection:
    """Valida reutilização de conexão com CONN_MAX_AGE=60 entre requests HTTP."""

    def test_conn_max_age_60_consecutive_http_requests_no_guc_leak(
        self,
        django_db_setup: None,
        django_db_blocker: DjangoDbBlocker,
    ) -> None:
        """GET/POST consecutivos via JWTClient não vazam GUCs com CONN_MAX_AGE=60."""
        # Usa django_db_blocker em vez de transaction=True para evitar flush/TRUNCATE,
        # pois a role da aplicação (wedding_app) possui apenas DML (SELECT/INSERT/UPDATE/DELETE).
        from conftest import JWTClient

        with django_db_blocker.unblock():
            orig_conn_max_age = connection.settings_dict["CONN_MAX_AGE"]
            databases_override = copy.deepcopy(settings.DATABASES)
            databases_override["default"]["CONN_MAX_AGE"] = 60

            company_a: Company | None = None
            company_b: Company | None = None
            user_a: User | None = None
            user_b: User | None = None

            try:
                connection.close()
                with override_settings(DATABASES=databases_override):
                    connection.settings_dict["CONN_MAX_AGE"] = 60
                    connection.ensure_connection()

                    initial_pg_conn = connection.connection
                    initial_pid = _fetch_pg_backend_pid()

                    assert connection.in_atomic_block is False
                    assert _fetch_current_guc("app.current_tenant_id") in (None, "")
                    assert _fetch_current_guc("app.tenant_bypass") in (None, "")
                    assert _count_clients_raw_sql() == 0

                    company_a = cast(Company, CompanyFactory())
                    company_b = cast(Company, CompanyFactory())
                    user_a = cast(User, UserFactory(company=company_a, is_active=True))
                    user_b = cast(User, UserFactory(company=company_b, is_active=True))

                    with transaction.atomic():
                        with tenant_bypass():
                            client_a = cast(
                                Client,
                                ClientFactory(company=company_a, name="Cliente HTTP A"),
                            )
                            client_b = cast(
                                Client,
                                ClientFactory(company=company_b, name="Cliente HTTP B"),
                            )

                    http_a = JWTClient(user=user_a)
                    http_b = JWTClient(user=user_b)
                    http_anon = JWTClient()

                    resp_get_a = http_a.get("/api/v1/clients/")
                    close_old_connections()
                    assert resp_get_a.status_code == 200
                    assert [item["uuid"] for item in resp_get_a.json()["items"]] == [
                        str(client_a.uuid)
                    ]
                    assert connection.connection is initial_pg_conn
                    assert _fetch_pg_backend_pid() == initial_pid
                    assert _fetch_current_guc("app.current_tenant_id") in (None, "")
                    assert _fetch_current_guc("app.tenant_bypass") in (None, "")
                    assert _count_clients_raw_sql() == 0

                    resp_post_a = http_a.post(
                        "/api/v1/clients/",
                        data={
                            "name": "Cliente POST RLS",
                            "cpf": "12345678909",
                            "email": "post.rls@example.com",
                            "phone": "11999990000",
                            "notes": "",
                        },
                        content_type="application/json",
                    )
                    close_old_connections()
                    assert resp_post_a.status_code == 201
                    assert connection.connection is initial_pg_conn
                    assert _fetch_pg_backend_pid() == initial_pid
                    assert _fetch_current_guc("app.current_tenant_id") in (None, "")
                    assert _fetch_current_guc("app.tenant_bypass") in (None, "")
                    assert _count_clients_raw_sql() == 0

                    resp_get_b = http_b.get("/api/v1/clients/")
                    close_old_connections()
                    assert resp_get_b.status_code == 200
                    assert [item["uuid"] for item in resp_get_b.json()["items"]] == [
                        str(client_b.uuid)
                    ]
                    assert connection.connection is initial_pg_conn
                    assert _fetch_pg_backend_pid() == initial_pid
                    assert _fetch_current_guc("app.current_tenant_id") in (None, "")
                    assert _fetch_current_guc("app.tenant_bypass") in (None, "")
                    assert _count_clients_raw_sql() == 0

                    resp_anon = http_anon.get("/api/v1/clients/")
                    close_old_connections()
                    assert resp_anon.status_code == 401
                    assert connection.connection is initial_pg_conn
                    assert _fetch_pg_backend_pid() == initial_pid
                    assert _fetch_current_guc("app.current_tenant_id") in (None, "")
                    assert _fetch_current_guc("app.tenant_bypass") in (None, "")
                    assert _count_clients_raw_sql() == 0
            finally:
                company_ids = [c.id for c in (company_a, company_b) if c is not None]
                user_ids = [u.id for u in (user_a, user_b) if u is not None]
                with transaction.atomic():
                    with tenant_bypass():
                        if company_ids:
                            Client.unscoped.filter(company_id__in=company_ids).delete()
                        if user_ids:
                            OutstandingToken.objects.filter(
                                user_id__in=user_ids
                            ).delete()
                            User.objects.filter(id__in=user_ids).delete()
                        if company_ids:
                            Company.objects.filter(id__in=company_ids).delete()
                connection.settings_dict["CONN_MAX_AGE"] = orig_conn_max_age
                connection.close()

    @pytest.mark.postgres_rls
    def test_add_expense_adjustment_from_addendum_on_commit_inserts_event_under_rls(
        self,
        django_db_setup: None,
        django_db_blocker: DjangoDbBlocker,
    ) -> None:
        """on_commit de aditivo reabre transação e insere Event sob FORCE RLS sem vazar."""
        with django_db_blocker.unblock():
            company_a: Company | None = None
            company_b: Company | None = None
            user_a: User | None = None
            user_b: User | None = None

            try:
                connection.close()
                connection.ensure_connection()
                assert connection.in_atomic_block is False

                company_a = cast(Company, CompanyFactory())
                company_b = cast(Company, CompanyFactory())
                user_a = cast(User, UserFactory(company=company_a, is_active=True))
                user_b = cast(User, UserFactory(company=company_b, is_active=True))
                today = timezone.localdate()

                with transaction.atomic(), tenant_context(company_a):
                    wedding_a = cast(Wedding, WeddingFactory(user_context=user_a))
                    supplier_a = cast(Supplier, SupplierFactory(company=company_a))
                    contract_a = cast(
                        Contract,
                        SupplierContractFactory(
                            company=company_a,
                            wedding=wedding_a,
                            supplier=supplier_a,
                            total_amount=Decimal("2000.00"),
                        ),
                    )
                    budget_a = cast(
                        Budget,
                        BudgetFactory(
                            company=company_a,
                            wedding=wedding_a,
                            total_estimated=Decimal("10000.00"),
                        ),
                    )
                    category_a = cast(
                        BudgetCategory,
                        BudgetCategoryFactory(
                            company=company_a,
                            wedding=wedding_a,
                            budget=budget_a,
                            allocated_budget=Decimal("5000.00"),
                        ),
                    )
                    expense_a = cast(
                        Expense,
                        ExpenseFactory(
                            company=company_a,
                            wedding=wedding_a,
                            category=category_a,
                            contract=contract_a,
                            actual_amount=Decimal("2000.00"),
                            estimated_amount=Decimal("2000.00"),
                        ),
                    )
                    due_1 = today + dt.timedelta(days=15)
                    InstallmentFactory(
                        company=company_a,
                        wedding=wedding_a,
                        expense=expense_a,
                        installment_number=1,
                        amount=Decimal("2000.00"),
                        due_date=due_1,
                        status=Installment.StatusChoices.PENDING,
                    )
                    ContractAddendumFactory(
                        company=company_a,
                        wedding=wedding_a,
                        contract=contract_a,
                        amount=Decimal("500.00"),
                        status=ContractAddendum.StatusChoices.SIGNED,
                        signed_date=today,
                    )

                with transaction.atomic(), tenant_context(company_b):
                    WeddingFactory(user_context=user_b)

                with override_settings(TENANCY_FAIL_CLOSED=True):
                    with transaction.atomic(), tenant_context(company_a):
                        updated = add_expense_adjustment_from_addendum(
                            contract_uuid=contract_a.uuid,
                            addendum_amount=Decimal("500.00"),
                        )

                    assert updated is not None
                    assert updated.actual_amount == Decimal("2500.00")
                    assert get_current_tenant_id() is None
                    assert _fetch_current_guc("app.current_tenant_id") in (None, "")

                    with connection.cursor() as cursor:
                        cursor.execute("SELECT COUNT(*) FROM scheduler_event")
                        row = cursor.fetchone()
                        assert row is not None and int(row[0]) == 0

                    with transaction.atomic(), tenant_context(company_a):
                        adj_installment = Installment.objects.get(
                            expense=expense_a,
                            installment_number=2,
                        )
                        events_a = list(
                            Event.objects.filter(
                                wedding=wedding_a,
                                event_type=Event.TypeChoices.PAYMENT,
                                source_installment=adj_installment,
                            )
                        )
                        assert len(events_a) == 1
                        assert events_a[0].company_id == company_a.id
                        with connection.cursor() as cursor:
                            cursor.execute(
                                "SELECT COUNT(*) FROM scheduler_event WHERE id = %s",
                                [events_a[0].id],
                            )
                            row = cursor.fetchone()
                            assert row is not None and int(row[0]) == 1

                    with transaction.atomic(), tenant_context(company_b):
                        assert Event.objects.filter(pk=events_a[0].pk).count() == 0
                        with connection.cursor() as cursor:
                            cursor.execute(
                                "SELECT COUNT(*) FROM scheduler_event WHERE id = %s",
                                [events_a[0].id],
                            )
                            row = cursor.fetchone()
                            assert row is not None and int(row[0]) == 0
            finally:
                company_ids = [c.id for c in (company_a, company_b) if c is not None]
                user_ids = [u.id for u in (user_a, user_b) if u is not None]
                with transaction.atomic(), tenant_bypass():
                    if company_ids:
                        Event.unscoped.filter(company_id__in=company_ids).delete()
                        Installment.unscoped.filter(company_id__in=company_ids).delete()
                        Expense.unscoped.filter(company_id__in=company_ids).delete()
                        BudgetCategory.unscoped.filter(
                            company_id__in=company_ids
                        ).delete()
                        Budget.unscoped.filter(company_id__in=company_ids).delete()
                        ContractAddendum.unscoped.filter(
                            company_id__in=company_ids
                        ).delete()
                        Contract.unscoped.filter(company_id__in=company_ids).delete()
                        Supplier.unscoped.filter(company_id__in=company_ids).delete()
                        Wedding.unscoped.filter(company_id__in=company_ids).delete()
                    if user_ids:
                        User.objects.filter(id__in=user_ids).delete()
                    if company_ids:
                        Company.objects.filter(id__in=company_ids).delete()
                connection.close()
