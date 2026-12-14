from __future__ import annotations

import logging
from typing import Any, cast
from uuid import uuid4

import pytest
from django.test import override_settings

from apps.notifications.models import Notification, NotificationType
from apps.notifications.tasks import dispatch_async_notification_task
from apps.tenants.context import get_current_tenant_id, tenant_context
from apps.tenants.models import Company
from apps.tenants.tests.factories import CompanyFactory
from apps.users.models import User
from apps.users.tests.factories import UserFactory
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory


@pytest.mark.django_db
class TestNotificationTasks:
    """Testes de integração para as tarefas assíncronas de notificação."""

    def test_dispatch_async_notification_task_with_pk_ids(self, user: Any) -> None:
        dispatch_async_notification_task.func(
            company_id=user.company.id,
            user_id=user.id,
            title="Async Task Title",
            message="Async Task Message",
            notification_type=NotificationType.GENERAL,
        )

        with tenant_context(user.company):
            notification = Notification.objects.get(user=user, title="Async Task Title")
        assert notification.message == "Async Task Message"
        assert notification.company == user.company

    def test_dispatch_async_notification_task_with_uuids(self, user: Any) -> None:
        target_uuid = str(uuid4())
        wedding_uuid = str(uuid4())

        dispatch_async_notification_task.func(
            company_id=str(user.company.uuid),
            user_id=str(user.uuid),
            title="Async UUID Title",
            message="Async UUID Message",
            notification_type=NotificationType.OVERDUE_INSTALLMENT,
            link="/weddings",
            target_type="installment",
            target_id=target_uuid,
            wedding_id=wedding_uuid,
        )

        with tenant_context(user.company):
            notification = Notification.objects.get(user=user, title="Async UUID Title")
        assert str(notification.target_id) == target_uuid
        assert str(notification.wedding_id) == wedding_uuid

    @override_settings(TENANCY_FAIL_CLOSED=True)
    @pytest.mark.parametrize("use_uuid", [False, True])
    def test_fail_closed_active_company_creates_notification(
        self, user: Any, use_uuid: bool
    ) -> None:
        """Sob TENANCY_FAIL_CLOSED=True, empresa e usuário ativos criam notificação."""
        wedding = cast(Wedding, WeddingFactory(company=user.company))
        company_ref: int | str = str(user.company.uuid) if use_uuid else user.company.id
        user_ref: int | str = str(user.uuid) if use_uuid else user.id

        dispatch_async_notification_task.func(
            company_id=company_ref,
            user_id=user_ref,
            title="Notificação Fail-Closed",
            message="Mensagem válida",
            notification_type=NotificationType.GENERAL,
            wedding_id=str(wedding.uuid),
        )

        with tenant_context(user.company):
            notification = Notification.objects.get(
                user=user, title="Notificação Fail-Closed"
            )
        assert notification.wedding_name == wedding.display_name
        assert get_current_tenant_id() is None

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_fail_closed_inactive_company_skips_notification(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Empresa inativa não cria notificação nem lança exceção."""
        inactive_company = cast(Company, CompanyFactory(is_active=False))
        company_user = cast(User, UserFactory(company=inactive_company, is_active=True))

        with caplog.at_level(logging.WARNING):
            dispatch_async_notification_task.func(
                company_id=inactive_company.id,
                user_id=company_user.id,
                title="Ignorada",
                message="Não deve persistir",
            )

        assert Notification.unscoped.count() == 0
        assert "inativa ou inexistente" in caplog.text
        assert get_current_tenant_id() is None

    @override_settings(TENANCY_FAIL_CLOSED=True)
    @pytest.mark.parametrize(
        "invalid_company_id",
        [999999, "invalid-company-id", str(uuid4())],
    )
    def test_fail_closed_nonexistent_company_does_not_raise(
        self,
        user: Any,
        caplog: pytest.LogCaptureFixture,
        invalid_company_id: int | str,
    ) -> None:
        """Empresa inexistente ou identificador inválido retorna sem exceção."""
        with caplog.at_level(logging.WARNING):
            dispatch_async_notification_task.func(
                company_id=invalid_company_id,
                user_id=user.id,
                title="Ignorada",
                message="Não deve persistir",
            )

        assert Notification.unscoped.count() == 0
        assert "inativa ou inexistente" in caplog.text
        assert get_current_tenant_id() is None

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_fail_closed_inactive_user_skips_notification(
        self, user: Any, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Usuário inativo na empresa não recebe notificação nem lança exceção."""
        inactive_user = cast(User, UserFactory(company=user.company, is_active=False))

        with caplog.at_level(logging.WARNING):
            dispatch_async_notification_task.func(
                company_id=user.company.id,
                user_id=inactive_user.id,
                title="Usuário Inativo",
                message="Não deve persistir",
            )

        assert Notification.unscoped.count() == 0
        assert "inativo, inexistente ou fora da empresa" in caplog.text
        assert get_current_tenant_id() is None

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_fail_closed_cross_tenant_user_skips_notification(
        self, user: Any, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Usuário de outra empresa é rejeitado com warning e sem criar notificação."""
        other_user = cast(User, UserFactory(is_active=True))

        with caplog.at_level(logging.WARNING):
            dispatch_async_notification_task.func(
                company_id=user.company.id,
                user_id=other_user.id,
                title="Cross Tenant",
                message="Não deve persistir",
            )

        assert Notification.unscoped.count() == 0
        assert "inativo, inexistente ou fora da empresa" in caplog.text
        assert get_current_tenant_id() is None

    @override_settings(TENANCY_FAIL_CLOSED=True)
    @pytest.mark.parametrize(
        "invalid_user_id",
        [999999, "invalid-user-id", str(uuid4())],
    )
    def test_fail_closed_nonexistent_user_does_not_raise(
        self,
        user: Any,
        caplog: pytest.LogCaptureFixture,
        invalid_user_id: int | str,
    ) -> None:
        """Usuário inexistente ou identificador inválido retorna sem exceção."""
        with caplog.at_level(logging.WARNING):
            dispatch_async_notification_task.func(
                company_id=user.company.id,
                user_id=invalid_user_id,
                title="Usuário Inexistente",
                message="Não deve persistir",
            )

        assert Notification.unscoped.count() == 0
        assert "inativo, inexistente ou fora da empresa" in caplog.text
        assert get_current_tenant_id() is None
