"""Testes das tarefas assíncronas do domínio de Agendamento (apps.scheduler)."""

from __future__ import annotations

import logging
from typing import Any, cast
from uuid import uuid4

import pytest
from django.test import override_settings

from apps.scheduler.models import ChecklistItem
from apps.scheduler.tasks import (
    DEFAULT_CHECKLIST_TEMPLATES,
    generate_checklist_from_template_task,
)
from apps.scheduler.tests.factories import TaskFactory as _TaskFactory
from apps.tenants.context import get_current_tenant_id, tenant_context
from apps.tenants.models import Company
from apps.tenants.tests.factories import CompanyFactory as _CompanyFactory
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def CompanyFactory(*args: Any, **kwargs: Any) -> Company:
    return cast(Company, _CompanyFactory(*args, **kwargs))


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


def TaskFactory(*args: Any, **kwargs: Any) -> ChecklistItem:
    return cast(ChecklistItem, _TaskFactory(*args, **kwargs))


@pytest.mark.django_db
class TestGenerateChecklistFromTemplateTask:
    """Valida a geração assíncrona de checklist sob isolamento multi-tenant."""

    @override_settings(TENANCY_FAIL_CLOSED=True)
    @pytest.mark.parametrize("use_uuid", [False, True])
    def test_fail_closed_active_company_creates_checklist_items(
        self, use_uuid: bool
    ) -> None:
        """Sob TENANCY_FAIL_CLOSED=True, empresa ativa gera os itens do checklist."""
        company = CompanyFactory(is_active=True)
        wedding = WeddingFactory(company=company)
        company_ref: int | str = str(company.uuid) if use_uuid else company.id

        generate_checklist_from_template_task.func(
            company_ref,
            str(wedding.uuid),
        )

        with tenant_context(company):
            items = ChecklistItem.objects.for_wedding(wedding)
            assert items.count() == len(DEFAULT_CHECKLIST_TEMPLATES)
        assert get_current_tenant_id() is None

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_fail_closed_active_company_does_not_duplicate_existing_items(
        self, user: Any
    ) -> None:
        """Casamento que já possui itens de checklist não gera duplicidades."""
        wedding = WeddingFactory(company=user.company)
        TaskFactory(company=user.company, wedding=wedding)

        generate_checklist_from_template_task.func(
            user.company.id,
            str(wedding.uuid),
        )

        with tenant_context(user.company):
            assert ChecklistItem.objects.for_wedding(wedding).count() == 1
        assert get_current_tenant_id() is None

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_fail_closed_inactive_company_skips_creation(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Empresa inativa não cria itens de checklist e não lança exceção."""
        inactive_company = CompanyFactory(is_active=False)
        wedding = WeddingFactory(company=inactive_company)

        with caplog.at_level(logging.WARNING):
            generate_checklist_from_template_task.func(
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
            generate_checklist_from_template_task.func(
                invalid_company_id,
                str(uuid4()),
            )

        assert ChecklistItem.unscoped.count() == 0
        assert "inativa ou inexistente" in caplog.text
        assert get_current_tenant_id() is None

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_fail_closed_missing_wedding_skips_creation(
        self, user: Any, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Casamento inexistente para a empresa não cria itens nem lança exceção."""
        with caplog.at_level(logging.WARNING):
            generate_checklist_from_template_task.func(
                user.company.id,
                str(uuid4()),
            )

        assert ChecklistItem.unscoped.count() == 0
        assert "não encontrado" in caplog.text
        assert get_current_tenant_id() is None
