"""Testes das tarefas assíncronas do domínio de Contratos (apps.contracts)."""

from __future__ import annotations

import datetime as dt
import logging
from decimal import Decimal
from typing import Any, cast
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from django.test import override_settings

from apps.contracts.models import Contract, ContractAddendum
from apps.contracts.tasks import (
    evaluate_guest_count_impact_task,
    on_contract_addendum_signed_task,
)
from apps.contracts.tests.factories import (
    ContractAddendumFactory as _ContractAddendumFactory,
)
from apps.contracts.tests.factories import (
    SupplierContractFactory as _SupplierContractFactory,
)
from apps.notifications.models import Notification
from apps.tenants.context import get_current_tenant_id, tenant_context
from apps.tenants.models import Company
from apps.tenants.tests.factories import CompanyFactory as _CompanyFactory
from apps.users.models import User
from apps.users.tests.factories import UserFactory as _UserFactory
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def CompanyFactory(*args: Any, **kwargs: Any) -> Company:
    return cast(Company, _CompanyFactory(*args, **kwargs))


def UserFactory(*args: Any, **kwargs: Any) -> User:
    return cast(User, _UserFactory(*args, **kwargs))


def SupplierContractFactory(*args: Any, **kwargs: Any) -> Contract:
    return cast(Contract, _SupplierContractFactory(*args, **kwargs))


def ContractAddendumFactory(*args: Any, **kwargs: Any) -> ContractAddendum:
    return cast(ContractAddendum, _ContractAddendumFactory(*args, **kwargs))


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


@pytest.mark.django_db
class TestOnContractAddendumSignedTask:
    """Valida a reação pós-commit à assinatura de aditivos."""

    def test_notifies_tenant_users_on_signed_addendum(
        self, user: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Task válida resolve a cadeia e notifica usuários ativos."""
        wedding = WeddingFactory(company=user.company)
        contract = SupplierContractFactory(
            company=user.company,
            wedding=wedding,
            total_amount=Decimal("5000.00"),
        )
        addendum = ContractAddendumFactory(
            company=user.company,
            wedding=wedding,
            contract=contract,
            amount=Decimal("1500.00"),
            status=ContractAddendum.StatusChoices.SIGNED,
            signed_date=dt.date.today(),
        )
        mock_notify = MagicMock()
        monkeypatch.setattr(
            "apps.notifications.interfaces.notify_contract_addendum_signed",
            mock_notify,
        )

        on_contract_addendum_signed_task.func(
            user.company.id,
            str(contract.uuid),
            str(addendum.uuid),
            str(addendum.amount),
        )

        mock_notify.assert_called_once()
        _, kwargs = mock_notify.call_args
        assert kwargs["addendum_uuid"] == addendum.uuid
        assert kwargs["addendum_amount"] == Decimal("1500.00")
        assert kwargs["wedding_uuid"] == wedding.uuid
        assert user in kwargs["users"]

    def test_ignores_missing_contract(
        self, user: Any, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Contrato inexistente não dispara notificação nem exceção."""
        mock_notify = MagicMock()
        monkeypatch.setattr(
            "apps.notifications.interfaces.notify_contract_addendum_signed",
            mock_notify,
        )

        on_contract_addendum_signed_task.func(
            user.company.id,
            "00000000-0000-0000-0000-000000000000",
            "00000000-0000-0000-0000-000000000000",
            "100.00",
        )

        mock_notify.assert_not_called()

    @override_settings(TENANCY_FAIL_CLOSED=True)
    @pytest.mark.parametrize("use_uuid", [False, True])
    def test_fail_closed_active_company_creates_notification(
        self,
        user: Any,
        django_capture_on_commit_callbacks: Any,
        use_uuid: bool,
    ) -> None:
        """Sob TENANCY_FAIL_CLOSED=True, empresa ativa gera notificações normalmente."""
        wedding = WeddingFactory(company=user.company)
        contract = SupplierContractFactory(
            company=user.company,
            wedding=wedding,
            total_amount=Decimal("5000.00"),
        )
        addendum = ContractAddendumFactory(
            company=user.company,
            wedding=wedding,
            contract=contract,
            amount=Decimal("1500.00"),
            status=ContractAddendum.StatusChoices.SIGNED,
            signed_date=dt.date.today(),
        )
        company_ref: int | str = str(user.company.uuid) if use_uuid else user.company.id

        with django_capture_on_commit_callbacks(execute=True):
            on_contract_addendum_signed_task.func(
                company_ref,
                str(contract.uuid),
                str(addendum.uuid),
                str(addendum.amount),
            )

        assert get_current_tenant_id() is None
        with tenant_context(user.company):
            notif = Notification.objects.filter(
                user=user, target_id=contract.uuid
            ).first()
            assert notif is not None
            assert f"contract_id={contract.uuid}" in notif.link

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_fail_closed_inactive_company_skips_notification(
        self,
        caplog: pytest.LogCaptureFixture,
        django_capture_on_commit_callbacks: Any,
    ) -> None:
        """Empresa inativa não gera notificações nem lança exceção."""
        inactive_company = CompanyFactory(is_active=False)
        UserFactory(company=inactive_company, is_active=True)
        wedding = WeddingFactory(company=inactive_company)
        contract = SupplierContractFactory(
            company=inactive_company,
            wedding=wedding,
            total_amount=Decimal("5000.00"),
        )
        addendum = ContractAddendumFactory(
            company=inactive_company,
            wedding=wedding,
            contract=contract,
            amount=Decimal("1500.00"),
            status=ContractAddendum.StatusChoices.SIGNED,
            signed_date=dt.date.today(),
        )

        with (
            caplog.at_level(logging.WARNING),
            django_capture_on_commit_callbacks(execute=True),
        ):
            on_contract_addendum_signed_task.func(
                inactive_company.id,
                str(contract.uuid),
                str(addendum.uuid),
                str(addendum.amount),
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
        caplog: pytest.LogCaptureFixture,
        django_capture_on_commit_callbacks: Any,
        invalid_company_id: int | str,
    ) -> None:
        """Empresa inexistente ou identificador inválido retorna sem exceção."""
        with (
            caplog.at_level(logging.WARNING),
            django_capture_on_commit_callbacks(execute=True),
        ):
            on_contract_addendum_signed_task.func(
                invalid_company_id,
                str(uuid4()),
                str(uuid4()),
                "100.00",
            )

        assert Notification.unscoped.count() == 0
        assert "inativa ou inexistente" in caplog.text
        assert get_current_tenant_id() is None


@pytest.mark.django_db
class TestEvaluateGuestCountImpactTask:
    """Valida a avaliação assíncrona de impacto no número de convidados."""

    @override_settings(TENANCY_FAIL_CLOSED=True)
    @pytest.mark.parametrize("use_uuid", [False, True])
    def test_fail_closed_active_company_evaluates_impacted_contracts(
        self,
        user: Any,
        caplog: pytest.LogCaptureFixture,
        monkeypatch: pytest.MonkeyPatch,
        use_uuid: bool,
    ) -> None:
        """Empresa ativa avalia contratos sob tenant_context e registra impacto."""
        from apps.contracts import interfaces as contracts_interfaces

        wedding = WeddingFactory(company=user.company)
        SupplierContractFactory(
            company=user.company,
            wedding=wedding,
            name="Buffet Imperial",
        )
        observed_tenant_ids: list[int | None] = []
        original_list = contracts_interfaces.list_contracts_for_wedding

        def _spy_list_contracts(*args: Any, **kwargs: Any) -> list[Contract]:
            observed_tenant_ids.append(get_current_tenant_id())
            return original_list(*args, **kwargs)

        monkeypatch.setattr(
            "apps.contracts.interfaces.list_contracts_for_wedding",
            _spy_list_contracts,
        )
        company_ref: int | str = str(user.company.uuid) if use_uuid else user.company.id

        with caplog.at_level(logging.INFO):
            evaluate_guest_count_impact_task.func(
                company_ref,
                str(wedding.uuid),
                100,
                150,
            )

        assert observed_tenant_ids == [user.company.id]
        assert "Buffet Imperial" in caplog.text
        assert get_current_tenant_id() is None

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_fail_closed_inactive_company_skips_without_exception(
        self,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """Empresa inativa não avalia contratos e não lança exceção."""
        inactive_company = CompanyFactory(is_active=False)
        wedding = WeddingFactory(company=inactive_company)
        SupplierContractFactory(
            company=inactive_company,
            wedding=wedding,
            name="Buffet Inativo",
        )

        with caplog.at_level(logging.WARNING):
            evaluate_guest_count_impact_task.func(
                inactive_company.id,
                str(wedding.uuid),
                100,
                150,
            )

        assert "inativa ou inexistente" in caplog.text
        assert "Buffet Inativo" not in caplog.text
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
            evaluate_guest_count_impact_task.func(
                invalid_company_id,
                str(uuid4()),
                100,
                150,
            )

        assert "inativa ou inexistente" in caplog.text
        assert get_current_tenant_id() is None
