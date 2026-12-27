"""Testes das tarefas assíncronas do domínio de Casamentos (apps.weddings)."""

from __future__ import annotations

import logging
from typing import Any, cast
from uuid import uuid4

import pytest
from django.test import override_settings

from apps.scheduler.models import ChecklistItem
from apps.scheduler.services.templates import CHECKLIST_TEMPLATES
from apps.tenants.context import get_current_tenant_id, tenant_context
from apps.tenants.models import Company
from apps.tenants.tests.factories import CompanyFactory as _CompanyFactory
from apps.weddings.models import Wedding
from apps.weddings.tasks import on_wedding_activated_task, on_wedding_canceled_task
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def CompanyFactory(*args: Any, **kwargs: Any) -> Company:
    return cast(Company, _CompanyFactory(*args, **kwargs))


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


@pytest.mark.django_db
class TestOnWeddingActivatedTask:
    """Valida a task pós-ativação de casamento sob TENANCY_FAIL_CLOSED."""

    @override_settings(TENANCY_FAIL_CLOSED=True)
    @pytest.mark.parametrize("use_uuid", [False, True])
    def test_fail_closed_active_company_generates_checklist(
        self, use_uuid: bool
    ) -> None:
        """Sob TENANCY_FAIL_CLOSED=True, empresa ativa dispara geração de checklist."""
        company = CompanyFactory(is_active=True)
        wedding = WeddingFactory(company=company)
        company_ref: int | str = str(company.uuid) if use_uuid else company.id

        on_wedding_activated_task.func(
            company_ref,
            str(wedding.uuid),
            template="religious_12m",
        )

        with tenant_context(company):
            items = ChecklistItem.objects.for_wedding(wedding)
            assert items.count() == len(CHECKLIST_TEMPLATES["religious_12m"])
        assert get_current_tenant_id() is None

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_fail_closed_inactive_company_skips_activation(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Empresa inativa não gera checklist nem lança exceção."""
        inactive_company = CompanyFactory(is_active=False)
        wedding = WeddingFactory(company=inactive_company)

        with caplog.at_level(logging.WARNING):
            on_wedding_activated_task.func(
                inactive_company.id,
                str(wedding.uuid),
            )

        assert ChecklistItem.unscoped.count() == 0
        assert "inativa ou inexistente" in caplog.text
        assert get_current_tenant_id() is None

    @override_settings(TENANCY_FAIL_CLOSED=True)
    @pytest.mark.parametrize(
        "invalid_company_id",
        [999999, "invalid-company-id", str(uuid4())],
    )
    def test_fail_closed_nonexistent_company_does_not_raise(
        self,
        caplog: pytest.LogCaptureFixture,
        invalid_company_id: int | str,
    ) -> None:
        """Empresa inexistente ou identificador inválido retorna sem exceção."""
        with caplog.at_level(logging.WARNING):
            on_wedding_activated_task.func(
                invalid_company_id,
                str(uuid4()),
            )

        assert ChecklistItem.unscoped.count() == 0
        assert "inativa ou inexistente" in caplog.text
        assert get_current_tenant_id() is None

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_fail_closed_cross_tenant_wedding_skips_activation(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Casamento de outro tenant não é acessado nem gera checklist."""
        company_a = CompanyFactory(is_active=True)
        company_b = CompanyFactory(is_active=True)
        wedding_b = WeddingFactory(company=company_b)

        with caplog.at_level(logging.WARNING):
            on_wedding_activated_task.func(
                company_a.id,
                str(wedding_b.uuid),
            )

        assert ChecklistItem.unscoped.count() == 0
        assert "não encontrado" in caplog.text
        assert get_current_tenant_id() is None


@pytest.mark.django_db
class TestOnWeddingCanceledTask:
    """Valida a task pós-cancelamento de casamento sob TENANCY_FAIL_CLOSED."""

    @override_settings(TENANCY_FAIL_CLOSED=True)
    @pytest.mark.parametrize("use_uuid", [False, True])
    def test_fail_closed_active_company_executes_within_tenant_context(
        self,
        caplog: pytest.LogCaptureFixture,
        use_uuid: bool,
    ) -> None:
        """Sob TENANCY_FAIL_CLOSED=True, empresa ativa executa a task normalmente."""
        company = CompanyFactory(is_active=True)
        wedding = WeddingFactory(company=company)
        company_ref: int | str = str(company.uuid) if use_uuid else company.id

        with caplog.at_level(logging.INFO):
            on_wedding_canceled_task.func(company_ref, str(wedding.uuid))

        assert "Executando task de cancelamento pós-commit" in caplog.text
        assert str(wedding.uuid) in caplog.text
        assert get_current_tenant_id() is None

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_fail_closed_inactive_company_skips_without_exception(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Empresa inativa não executa processamento nem lança exceção."""
        inactive_company = CompanyFactory(is_active=False)
        wedding = WeddingFactory(company=inactive_company)

        with caplog.at_level(logging.INFO):
            on_wedding_canceled_task.func(
                inactive_company.id,
                str(wedding.uuid),
            )

        assert "inativa ou inexistente" in caplog.text
        assert "Executando task de cancelamento pós-commit" not in caplog.text
        assert get_current_tenant_id() is None

    @override_settings(TENANCY_FAIL_CLOSED=True)
    @pytest.mark.parametrize(
        "invalid_company_id",
        [999999, "invalid-company-id", str(uuid4())],
    )
    def test_fail_closed_nonexistent_company_does_not_raise(
        self,
        caplog: pytest.LogCaptureFixture,
        invalid_company_id: int | str,
    ) -> None:
        """Empresa inexistente ou identificador inválido retorna sem exceção."""
        with caplog.at_level(logging.WARNING):
            on_wedding_canceled_task.func(invalid_company_id, str(uuid4()))

        assert "inativa ou inexistente" in caplog.text
        assert get_current_tenant_id() is None
