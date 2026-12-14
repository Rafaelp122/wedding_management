"""Testes unitários para atalhos multi-tenant implícitos e fixtures relacionadas."""

from typing import Any, cast
from uuid import uuid4

import pytest
from django.test import override_settings

from apps.core.exceptions import ObjectNotFoundError
from apps.core.tests.base import BaseTenantIsolationTest
from apps.notifications.models import Notification
from apps.notifications.tests.factories import NotificationFactory
from apps.tenants.context import get_current_tenant_id, tenant_bypass, tenant_context
from apps.tenants.models import Company
from apps.tenants.shortcuts import (
    get_object_or_404_scoped,
    resolve_tenant_resource,
    validate_current_tenant_ownership,
)
from apps.tenants.tests.factories import CompanyFactory
from apps.users.models import User
from apps.users.tests.factories import UserFactory
from apps.weddings.models import Wedding, WeddingClient
from apps.weddings.tests.factories import WeddingClientFactory, WeddingFactory


def _company() -> Company:
    return cast(Company, CompanyFactory())


def _wedding(**kwargs: Any) -> Wedding:
    return cast(Wedding, WeddingFactory(**kwargs))


def _participant(**kwargs: Any) -> WeddingClient:
    return cast(WeddingClient, WeddingClientFactory(**kwargs))


def _notification(company: Company) -> Notification:
    user = UserFactory(company=company)
    return cast(Notification, NotificationFactory(company=company, user=user))


@pytest.mark.django_db
class TestValidateCurrentTenantOwnership:
    """Validações de posse para instâncias pré-carregadas via ContextVar."""

    def test_returns_instance_for_active_tenant(self) -> None:
        company = _company()
        wedding = _wedding(company=company)

        with tenant_context(company):
            result = validate_current_tenant_ownership(wedding)

        assert result is wedding

    def test_raises_not_found_for_other_tenant(self) -> None:
        company_a = _company()
        company_b = _company()
        wedding_a = _wedding(company=company_a)

        with tenant_context(company_b):
            with pytest.raises(ObjectNotFoundError) as exc_info:
                validate_current_tenant_ownership(
                    wedding_a,
                    detail="Casamento não encontrado ou acesso negado.",
                    code="wedding_not_found_or_denied",
                )

        assert exc_info.value.detail == "Casamento não encontrado ou acesso negado."
        assert exc_info.value.code == "wedding_not_found_or_denied"

    def test_raises_not_found_when_no_active_context(self) -> None:
        company = _company()
        wedding = _wedding(company=company)

        with pytest.raises(ObjectNotFoundError) as exc_info:
            validate_current_tenant_ownership(wedding)

        assert exc_info.value.detail == "Recurso não encontrado ou acesso negado."
        assert exc_info.value.code == "not_found_or_denied"

    def test_raises_not_found_when_instance_has_no_company_id(self) -> None:
        company = _company()

        with tenant_context(company):
            with pytest.raises(ObjectNotFoundError):
                validate_current_tenant_ownership(company)

    def test_allows_instance_when_tenant_bypass_is_active(self) -> None:
        company_a = _company()
        company_b = _company()
        wedding_a = _wedding(company=company_a)

        with tenant_bypass():
            assert validate_current_tenant_ownership(wedding_a) is wedding_a

        with tenant_context(company_b):
            with tenant_bypass():
                assert validate_current_tenant_ownership(wedding_a) is wedding_a


@pytest.mark.django_db
class TestGetObjectOr404Scoped:
    """Testes de busca por UUID usando o contexto multi-tenant implícito."""

    def test_get_object_with_uuid_and_str_success(self) -> None:
        company = _company()
        wedding = _wedding(company=company)

        with tenant_context(company):
            assert get_object_or_404_scoped(Wedding, wedding.uuid) == wedding
            assert get_object_or_404_scoped(Wedding, str(wedding.uuid)) == wedding

    def test_get_object_cross_tenant_raises_404(self) -> None:
        company_a = _company()
        company_b = _company()
        wedding_a = _wedding(company=company_a)

        with tenant_context(company_b):
            with pytest.raises(ObjectNotFoundError) as exc_info:
                get_object_or_404_scoped(Wedding, wedding_a.uuid)

        assert exc_info.value.detail == "Casamento não encontrado ou acesso negado."
        assert exc_info.value.code == "not_found_or_denied"

    def test_get_object_feminine_model_detail_concordance(self) -> None:
        company_a = _company()
        company_b = _company()
        notification_a = _notification(company=company_a)

        with tenant_context(company_b):
            with pytest.raises(ObjectNotFoundError) as exc_info:
                get_object_or_404_scoped(Notification, notification_a.uuid)

        assert exc_info.value.detail == "Notificação não encontrada ou acesso negado."

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_get_object_fail_closed_outside_context(self) -> None:
        company = _company()
        wedding = _wedding(company=company)

        with pytest.raises(ObjectNotFoundError) as exc_info:
            get_object_or_404_scoped(Wedding, wedding.uuid)

        assert exc_info.value.code == "not_found_or_denied"

    def test_get_object_not_found_and_invalid_uuid(self) -> None:
        company = _company()

        with tenant_context(company):
            with pytest.raises(ObjectNotFoundError):
                get_object_or_404_scoped(Wedding, uuid4())

            with pytest.raises(ObjectNotFoundError):
                get_object_or_404_scoped(Wedding, "uuid-invalido")

    def test_get_object_select_related_and_prefetch_related(self) -> None:
        company = _company()
        wedding = _wedding(company=company)
        participant = _participant(company=company, wedding=wedding)

        with tenant_context(company):
            result = get_object_or_404_scoped(
                Wedding,
                wedding.uuid,
                select_related=["company"],
                prefetch_related=["participants"],
            )

        assert result == wedding
        assert "company" in result._state.fields_cache
        prefetched = getattr(result, "_prefetched_objects_cache", {})
        assert "participants" in prefetched
        assert list(prefetched["participants"]) == [participant]

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_get_object_with_explicit_tenant_bypass(self) -> None:
        company_a = _company()
        company_b = _company()
        wedding_a = _wedding(company=company_a)

        with tenant_bypass():
            assert get_object_or_404_scoped(Wedding, wedding_a.uuid) == wedding_a

        with tenant_context(company_b):
            with tenant_bypass():
                assert get_object_or_404_scoped(Wedding, wedding_a.uuid) == wedding_a


@pytest.mark.django_db
class TestResolveTenantResource:
    """Testes para resolução flexível de recurso (instância, UUID ou lookup custom)."""

    def test_resolve_with_uuid_and_string_success(self) -> None:
        company = _company()
        wedding = _wedding(company=company)

        with tenant_context(company):
            assert resolve_tenant_resource(Wedding, wedding.uuid) == wedding
            assert resolve_tenant_resource(Wedding, str(wedding.uuid)) == wedding

    def test_resolve_with_valid_instance_success(self) -> None:
        company = _company()
        wedding = _wedding(company=company)

        with tenant_context(company):
            result = resolve_tenant_resource(Wedding, wedding)

        assert result is wedding

    def test_resolve_with_cross_tenant_instance_raises_error(self) -> None:
        company_a = _company()
        company_b = _company()
        wedding_a = _wedding(company=company_a)

        with tenant_context(company_b):
            with pytest.raises(ObjectNotFoundError) as exc_info:
                resolve_tenant_resource(
                    Wedding,
                    wedding_a,
                    detail="Casamento não encontrado ou acesso negado.",
                    code="wedding_not_found_or_denied",
                )

        assert exc_info.value.detail == "Casamento não encontrado ou acesso negado."
        assert exc_info.value.code == "wedding_not_found_or_denied"

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_resolve_fail_closed_outside_context(self) -> None:
        company = _company()
        wedding = _wedding(company=company)

        with pytest.raises(ObjectNotFoundError):
            resolve_tenant_resource(Wedding, wedding)

        with pytest.raises(ObjectNotFoundError):
            resolve_tenant_resource(Wedding, wedding.uuid)

        with pytest.raises(ObjectNotFoundError):
            resolve_tenant_resource(Wedding, str(wedding.id), lookup_field="id")

    def test_resolve_with_invalid_type_raises_error(self) -> None:
        company = _company()
        invalid_input: Any = object()

        with tenant_context(company):
            with pytest.raises(ObjectNotFoundError) as exc_info:
                resolve_tenant_resource(
                    Wedding,
                    invalid_input,
                    detail="Recurso inválido.",
                    code="invalid_resource",
                )

        assert exc_info.value.detail == "Recurso inválido."
        assert exc_info.value.code == "invalid_resource"

    def test_resolve_with_custom_lookup_field_id_success_and_optimizations(
        self,
    ) -> None:
        company = _company()
        wedding = _wedding(company=company)
        participant = _participant(company=company, wedding=wedding)

        with tenant_context(company):
            result = resolve_tenant_resource(
                Wedding,
                str(wedding.id),
                lookup_field="id",
                select_related=["company"],
                prefetch_related=["participants"],
            )

        assert result == wedding
        assert "company" in result._state.fields_cache
        prefetched = getattr(result, "_prefetched_objects_cache", {})
        assert "participants" in prefetched
        assert list(prefetched["participants"]) == [participant]

    def test_resolve_with_custom_lookup_field_cross_tenant_and_invalid_value(
        self,
    ) -> None:
        company_a = _company()
        company_b = _company()
        wedding_a = _wedding(company=company_a)

        with tenant_context(company_b):
            with pytest.raises(ObjectNotFoundError) as exc_cross:
                resolve_tenant_resource(Wedding, str(wedding_a.id), lookup_field="id")

            with pytest.raises(ObjectNotFoundError) as exc_invalid:
                resolve_tenant_resource(Wedding, "nao-numerico", lookup_field="id")

        assert exc_cross.value.code == "not_found_or_denied"
        assert exc_invalid.value.detail == "Casamento não encontrado ou acesso negado."

    def test_resolve_with_explicit_tenant_bypass(self) -> None:
        company_a = _company()
        company_b = _company()
        wedding_a = _wedding(company=company_a)

        with tenant_context(company_b):
            with tenant_bypass():
                assert resolve_tenant_resource(Wedding, wedding_a) is wedding_a
                assert resolve_tenant_resource(Wedding, wedding_a.uuid) == wedding_a
                assert (
                    resolve_tenant_resource(
                        Wedding, str(wedding_a.id), lookup_field="id"
                    )
                    == wedding_a
                )


@pytest.mark.django_db
class TestTenantContextTestHelpers:
    """Valida fixture global tenant_ctx e asserção scoped de BaseTenantIsolationTest."""

    def test_tenant_ctx_fixture_scopes_user_company(
        self, user: User, tenant_ctx: Company
    ) -> None:
        assert tenant_ctx == user.company
        assert get_current_tenant_id() == user.company.id

        wedding_user = _wedding(company=user.company)
        _wedding(company=_company())

        assert list(Wedding.objects.all()) == [wedding_user]
        assert get_object_or_404_scoped(Wedding, wedding_user.uuid) == wedding_user

    def test_assert_scoped_tenant_isolation_helper(self) -> None:
        helper = BaseTenantIsolationTest()
        helper.assert_scoped_tenant_isolation(Wedding, WeddingFactory)
        helper.assert_scoped_tenant_isolation(Notification, NotificationFactory)
