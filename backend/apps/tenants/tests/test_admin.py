"""Testes do Django Admin sob TENANCY_FAIL_CLOSED=True sem contexto de tenant."""

from __future__ import annotations

from collections.abc import Iterator
from decimal import Decimal
from types import ModuleType
from typing import Any, cast

import pytest
from django.conf import settings
from django.contrib import admin
from django.contrib.auth.models import Permission
from django.contrib.messages.storage.fallback import FallbackStorage
from django.contrib.sessions.backends.base import SessionBase
from django.http import HttpResponse
from django.test import RequestFactory, override_settings
from django.urls import clear_url_caches, path

from apps.clients.models import Client
from apps.clients.tests.factories import ClientFactory
from apps.contracts.models import Contract, ContractAddendum
from apps.contracts.tests.factories import (
    ContractAddendumFactory,
    SupplierContractFactory,
)
from apps.finances.models import Budget, BudgetCategory, Expense, Installment
from apps.finances.tests.factories import (
    BudgetCategoryFactory,
    BudgetFactory,
    ExpenseFactory,
    InstallmentFactory,
)
from apps.logistics.models import Item
from apps.logistics.tests.factories import ItemFactory
from apps.scheduler.models import Event
from apps.scheduler.tests.factories import EventFactory
from apps.tenants.admin_mixins import UnscopedInlineMixin, UnscopedModelAdminMixin
from apps.tenants.context import get_current_tenant_id, is_tenant_bypass_active
from apps.tenants.models import Company
from apps.tenants.tests.factories import CompanyFactory
from apps.users.models import User
from apps.users.tests.factories import AdminFactory, UserFactory
from apps.weddings.models import Wedding, WeddingClient
from apps.weddings.tests.factories import WeddingClientFactory, WeddingFactory


def _make_admin_request(
    rf: RequestFactory, user: User, path_url: str = "/admin/"
) -> Any:
    """Cria uma requisição autenticada de Admin com suporte a sessão e mensagens."""
    request = rf.get(path_url)
    request.user = user
    request.session = cast(Any, SessionBase())
    request._messages = FallbackStorage(request)  # type: ignore[attr-defined]
    return request


@pytest.fixture
def admin_env() -> Iterator[None]:
    """Habilita django.contrib.admin, autodiscover e TENANCY_FAIL_CLOSED=True."""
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
        urlconf: Any = ModuleType("test_admin_urlconf")
        urlconf.urlpatterns = [path("admin/", admin.site.urls)]
        clear_url_caches()
        with override_settings(ROOT_URLCONF=urlconf):
            yield
        clear_url_caches()


def _create_records_for_company(company: Company) -> dict[type[Any], Any]:
    """Cria uma árvore completa de modelos TenantModel para uma empresa via factories."""
    client_obj = cast(Client, ClientFactory(company=company))
    wedding = cast(Wedding, WeddingFactory(company=company))
    wedding_client = cast(
        WeddingClient,
        WeddingClientFactory(company=company, wedding=wedding, client=client_obj),
    )
    contract = cast(
        Contract,
        SupplierContractFactory(company=company, wedding=wedding),
    )
    addendum = cast(
        ContractAddendum,
        ContractAddendumFactory(company=company, wedding=wedding, contract=contract),
    )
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
            actual_amount=Decimal("500.00"),
        ),
    )
    installment = cast(
        Installment,
        InstallmentFactory(
            company=company,
            wedding=wedding,
            expense=expense,
            amount=Decimal("500.00"),
        ),
    )
    item = cast(
        Item,
        ItemFactory(company=company, wedding=wedding, contract=contract),
    )
    event = cast(Event, EventFactory(company=company, wedding=wedding))
    return {
        Client: client_obj,
        Wedding: wedding,
        WeddingClient: wedding_client,
        Contract: contract,
        ContractAddendum: addendum,
        Budget: budget,
        BudgetCategory: category,
        Expense: expense,
        Installment: installment,
        Item: item,
        Event: event,
    }


TENANT_ADMIN_MODELS: list[type[Any]] = [
    Client,
    Wedding,
    WeddingClient,
    Contract,
    ContractAddendum,
    Budget,
    BudgetCategory,
    Expense,
    Installment,
    Item,
    Event,
]


@pytest.mark.django_db
class TestTenantAdminFailClosed:
    """Valida todos os 11 admins e 3 inlines sob TENANCY_FAIL_CLOSED=True."""

    def test_all_eleven_admins_list_and_load_without_tenant_context(
        self,
        admin_env: None,
    ) -> None:
        """Todos os 11 ModelAdmins devem listar e abrir registros de múltiplos tenants."""
        assert get_current_tenant_id() is None
        assert is_tenant_bypass_active() is False

        company_a = cast(Company, CompanyFactory())
        company_b = cast(Company, CompanyFactory())
        records_a = _create_records_for_company(company_a)
        records_b = _create_records_for_company(company_b)
        superuser = cast(User, AdminFactory(company=company_a))

        rf = RequestFactory()
        request = _make_admin_request(rf, superuser)

        for model_cls in TENANT_ADMIN_MODELS:
            # Confirma que fora do Admin o manager padrão falha fechado (0 registros).
            assert model_cls.objects.count() == 0

            model_admin = admin.site._registry[model_cls]
            assert isinstance(model_admin, UnscopedModelAdminMixin)

            qs = model_admin.get_queryset(request)
            pks = set(qs.values_list("pk", flat=True))
            obj_a = records_a[model_cls]
            obj_b = records_b[model_cls]
            assert obj_a.pk in pks
            assert obj_b.pk in pks

            assert model_admin.get_object(request, str(obj_a.pk)) == obj_a
            assert model_admin.get_object(request, str(obj_b.pk)) == obj_b

            search_qs, _ = model_admin.get_search_results(request, qs, "")
            assert search_qs.count() >= 2

            changelist_resp: Any = model_admin.changelist_view(request)
            changelist_resp.render()
            assert changelist_resp.status_code == 200
            result_pks = {
                obj.pk for obj in changelist_resp.context_data["cl"].result_list
            }
            assert obj_a.pk in result_pks
            assert obj_b.pk in result_pks

            changeform_resp: Any = model_admin.changeform_view(
                request, object_id=str(obj_a.pk)
            )
            changeform_resp.render()
            assert changeform_resp.status_code == 200

            assert get_current_tenant_id() is None
            assert is_tenant_bypass_active() is False

    def test_all_three_inlines_load_without_tenant_context(
        self,
        admin_env: None,
    ) -> None:
        """Os 3 Inlines financeiros devem carregar filhos unscoped e respeitar permissão."""
        from apps.finances.admin import (
            BudgetCategoryInline,
            ExpenseInline,
            InstallmentInline,
        )

        company_a = cast(Company, CompanyFactory())
        company_b = cast(Company, CompanyFactory())
        records_a = _create_records_for_company(company_a)
        records_b = _create_records_for_company(company_b)
        superuser = cast(User, AdminFactory(company=company_a))
        regular_user = cast(User, UserFactory(company=company_a))

        rf = RequestFactory()
        admin_request = _make_admin_request(rf, superuser)
        non_staff_request = _make_admin_request(rf, regular_user)

        inline_specs: list[tuple[type[Any], type[Any], type[Any]]] = [
            (Budget, BudgetCategoryInline, BudgetCategory),
            (BudgetCategory, ExpenseInline, Expense),
            (Expense, InstallmentInline, Installment),
        ]

        for parent_model, inline_cls, child_model in inline_specs:
            inline = inline_cls(parent_model, admin.site)
            assert isinstance(inline, UnscopedInlineMixin)

            qs = inline.get_queryset(admin_request)
            pks = set(qs.values_list("pk", flat=True))
            assert records_a[child_model].pk in pks
            assert records_b[child_model].pk in pks

            assert inline.get_queryset(non_staff_request).count() == 0

            formset_cls = inline.get_formset(admin_request, obj=records_a[parent_model])
            formset = formset_cls(instance=records_a[parent_model], queryset=qs)
            assert any(
                form.instance.pk == records_a[child_model].pk for form in formset.forms
            )

            parent_admin = admin.site._registry[parent_model]
            resp: Any = parent_admin.changeform_view(
                admin_request, object_id=str(records_a[parent_model].pk)
            )
            resp.render()
            assert resp.status_code == 200
            inline_formsets = resp.context_data["inline_admin_formsets"]
            assert any(
                form.instance.pk == records_a[child_model].pk
                for inline_fs in inline_formsets
                if inline_fs.opts.__class__ is inline_cls
                for form in inline_fs.formset.forms
            )

        # ExpenseInline também precisa listar contratos de ambos os tenants no dropdown FK.
        expense_inline = ExpenseInline(BudgetCategory, admin.site)
        expense_formset_cls = expense_inline.get_formset(
            admin_request, obj=records_a[BudgetCategory]
        )
        expense_formset = expense_formset_cls(
            instance=records_a[BudgetCategory],
            queryset=expense_inline.get_queryset(admin_request),
        )
        contract_field: Any = expense_formset.empty_form.fields["contract"]
        contract_pks = set(contract_field.queryset.values_list("pk", flat=True))
        assert records_a[Contract].pk in contract_pks
        assert records_b[Contract].pk in contract_pks

        assert get_current_tenant_id() is None
        assert is_tenant_bypass_active() is False

    def test_admin_fk_dropdown_and_save_delete_under_fail_closed(
        self,
        admin_env: None,
    ) -> None:
        """FK dropdowns, save_model e delete_model devem funcionar sem tenant_context."""
        company_a = cast(Company, CompanyFactory())
        company_b = cast(Company, CompanyFactory())
        records_a = _create_records_for_company(company_a)
        records_b = _create_records_for_company(company_b)
        superuser = cast(User, AdminFactory(company=company_a))

        rf = RequestFactory()
        request = _make_admin_request(rf, superuser)

        contract_admin = admin.site._registry[Contract]
        form_cls = contract_admin.get_form(request)
        form = form_cls()
        wedding_qs = form.fields["wedding"].queryset  # type: ignore[attr-defined]
        wedding_pks = set(wedding_qs.values_list("pk", flat=True))
        assert records_a[Wedding].pk in wedding_pks
        assert records_b[Wedding].pk in wedding_pks

        client_admin = admin.site._registry[Client]
        client_obj = cast(
            Client,
            ClientFactory.build(
                company=company_a,
                name="Cliente Admin Teste",
                cpf="12345678901",
                email="admin.client@example.com",
            ),
        )
        client_admin.save_model(request, client_obj, form=None, change=False)
        assert Client.unscoped.filter(pk=client_obj.pk).exists()

        client_admin.delete_model(request, client_obj)
        assert not Client.unscoped.filter(pk=client_obj.pk).exists()

        assert get_current_tenant_id() is None
        assert is_tenant_bypass_active() is False

    def test_admin_delete_history_bulk_formset_m2m_and_ordering_branches(
        self,
        admin_env: None,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Cobre delete_view, history_view, delete_queryset, save_formset, ordering e M2M."""
        company_a = cast(Company, CompanyFactory())
        records_a = _create_records_for_company(company_a)
        superuser = cast(User, AdminFactory(company=company_a))

        rf = RequestFactory()
        request = _make_admin_request(rf, superuser)

        contract_admin = admin.site._registry[Contract]
        wedding_admin = admin.site._registry[Wedding]
        monkeypatch.setattr(contract_admin, "ordering", ("name",))
        monkeypatch.setattr(wedding_admin, "ordering", ("date",))

        assert list(contract_admin.get_queryset(request).values_list("pk", flat=True))
        wedding_field = cast(Any, Contract._meta.get_field("wedding"))
        ordered_fk_qs = contract_admin.get_field_queryset(None, wedding_field, request)
        assert ordered_fk_qs is not None
        assert records_a[Wedding].pk in set(ordered_fk_qs.values_list("pk", flat=True))

        # Queryset explícito já passado ao formfield_for_foreignkey é preservado.
        explicit_qs = Wedding.unscoped.filter(pk=records_a[Wedding].pk)
        explicit_field = contract_admin.formfield_for_foreignkey(
            wedding_field, request, queryset=explicit_qs
        )
        assert explicit_field is not None and explicit_field.queryset is not None
        assert list(explicit_field.queryset.values_list("pk", flat=True)) == [
            records_a[Wedding].pk
        ]

        # Modelo sem atributo `unscoped` (Company) com ordering definido e campo M2M (User.user_permissions).
        class _CompanyFallbackAdmin(UnscopedModelAdminMixin, admin.ModelAdmin):  # type: ignore[type-arg]
            ordering = ("name",)

        company_fallback_admin = _CompanyFallbackAdmin(Company, admin.site)
        assert company_a in list(company_fallback_admin.get_queryset(request))
        monkeypatch.setattr(
            admin.site._registry[Company], "ordering", ("name",), raising=False
        )
        company_field = cast(Any, User._meta.get_field("company"))
        assert company_a in list(
            contract_admin.get_field_queryset(None, company_field, request) or []
        )

        class _UserM2MAdmin(UnscopedModelAdminMixin, admin.ModelAdmin):  # type: ignore[type-arg]
            pass

        user_unscoped_admin = _UserM2MAdmin(User, admin.site)
        perm_field = cast(Any, User._meta.get_field("user_permissions"))
        monkeypatch.setattr(perm_field.remote_field, "model", Permission, raising=False)
        m2m_field = user_unscoped_admin.formfield_for_manytomany(perm_field, request)
        assert m2m_field is not None

        # FK sem queryset explícito com ordering no admin relacionado cobre atribuição em kwargs.
        ordered_fk_field = contract_admin.formfield_for_foreignkey(
            wedding_field, request
        )
        assert ordered_fk_field is not None and ordered_fk_field.queryset is not None
        assert records_a[Wedding].pk in set(
            ordered_fk_field.queryset.values_list("pk", flat=True)
        )

        # delete_view, history_view, save_formset e delete_queryset sob tenant_bypass.
        client_admin = admin.site._registry[Client]
        delete_resp: Any = client_admin.delete_view(request, str(records_a[Client].pk))
        delete_resp.render()
        assert delete_resp.status_code == 200

        monkeypatch.setattr(
            admin.ModelAdmin,
            "history_view",
            lambda _self, _req, object_id, extra_context=None: (
                HttpResponse("ok")
                if is_tenant_bypass_active()
                else HttpResponse(status=500)
            ),
        )
        history_resp: Any = client_admin.history_view(
            request, str(records_a[Client].pk)
        )
        assert history_resp.status_code == 200

        budget_admin = admin.site._registry[Budget]

        class _DummyFormset:
            def __init__(self) -> None:
                self.saved = False

            def save(self) -> None:
                assert is_tenant_bypass_active() is True
                self.saved = True

        dummy_formset = _DummyFormset()
        budget_admin.save_formset(
            request, form=None, formset=dummy_formset, change=True
        )
        assert dummy_formset.saved is True

        extra_client = cast(
            Client,
            ClientFactory(
                company=company_a,
                name="Bulk Delete Client",
                cpf="99988877766",
                email="bulk@example.com",
            ),
        )
        client_admin.delete_queryset(
            request, Client.unscoped.filter(pk=extra_client.pk)
        )
        assert not Client.unscoped.filter(pk=extra_client.pk).exists()
        assert get_current_tenant_id() is None
        assert is_tenant_bypass_active() is False
