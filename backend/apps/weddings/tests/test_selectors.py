"""
Testes unitários e de integração para Selectors e QuerySets do domínio de Weddings.
"""

from datetime import date, timedelta
from typing import Any, cast
from uuid import uuid4

import pytest
from django.utils import timezone

from apps.core.exceptions import BusinessRuleViolation, ObjectNotFoundError
from apps.tenants.context import tenant_context
from apps.tenants.models import Company
from apps.users.models import User
from apps.users.tests.factories import UserFactory as _UserFactory
from apps.weddings.models import Wedding
from apps.weddings.selectors import (
    wedding_count_by_month_selector,
    wedding_get_selector,
    wedding_list_selector,
    wedding_lookup_selector,
)
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def UserFactory(*args: Any, **kwargs: Any) -> User:
    return cast(User, _UserFactory(*args, **kwargs))


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


@pytest.mark.django_db
class TestWeddingQuerySet:
    """Testes para os métodos encadeáveis do WeddingQuerySet."""

    def test_search_by_groom_bride_location(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """search() filtra case-insensitive por noivo, noiva e local."""
        w1 = WeddingFactory(
            company=user.company,
            groom_name="Rodrigo Silva",
            bride_name="Fernanda Lima",
            location="Praia de Camburi",
        )
        w2 = WeddingFactory(
            company=user.company,
            groom_name="Carlos Eduardo",
            bride_name="Juliana Paes",
            location="Igreja Matriz",
        )

        qs_groom = Wedding.objects.search("rodrigo")
        assert list(qs_groom) == [w1]

        qs_bride = Wedding.objects.search("juliana")
        assert list(qs_bride) == [w2]

        qs_location = Wedding.objects.search("camburi")
        assert list(qs_location) == [w1]

        qs_empty = Wedding.objects.search("")
        assert qs_empty.count() == 2

    def test_by_status(self, user: Any, tenant_ctx: Company) -> None:
        """by_status() filtra por status válido e levanta exceção para inválido."""
        w_in_progress = WeddingFactory(
            company=user.company, status=Wedding.StatusChoices.IN_PROGRESS
        )
        w_canceled = WeddingFactory(
            company=user.company, status=Wedding.StatusChoices.CANCELED
        )

        qs_prog = Wedding.objects.by_status("IN_PROGRESS")
        assert list(qs_prog) == [w_in_progress]

        qs_canc = Wedding.objects.by_status("CANCELED")
        assert list(qs_canc) == [w_canceled]

        qs_all = Wedding.objects.by_status("")
        assert qs_all.count() == 2

        with pytest.raises(BusinessRuleViolation) as exc_info:
            Wedding.objects.by_status("INVALID_STATUS")

        assert exc_info.value.code == "wedding_invalid_status_filter"

    def test_upcoming(self, user: Any, tenant_ctx: Company) -> None:
        """upcoming() filtra casamentos até today + days."""
        today = timezone.localdate()
        w_near = WeddingFactory(company=user.company, date=today + timedelta(days=30))
        WeddingFactory(company=user.company, date=today + timedelta(days=120))

        qs = Wedding.objects.upcoming(today=today, days=90)
        assert list(qs) == [w_near]

    def test_only_lookup(self, user: Any, tenant_ctx: Company) -> None:
        """only_lookup() restringe campos e ordena por bride_name."""
        WeddingFactory(company=user.company, bride_name="Zélia", groom_name="Beto")
        WeddingFactory(company=user.company, bride_name="Alice", groom_name="Carlos")

        qs = Wedding.objects.only_lookup()
        results = list(qs)

        assert len(results) == 2
        assert results[0].bride_name == "Alice"
        assert results[1].bride_name == "Zélia"

    def test_chainable_methods(self, user: Any, tenant_ctx: Company) -> None:
        """Garante encadeamento fluente de múltiplos métodos no QuerySet."""
        today = timezone.localdate()
        w = WeddingFactory(
            company=user.company,
            bride_name="Mariana",
            groom_name="Lucas",
            status=Wedding.StatusChoices.IN_PROGRESS,
            date=today + timedelta(days=20),
        )

        qs = (
            Wedding.objects.search("Mariana")
            .by_status("IN_PROGRESS")
            .upcoming(today=today, days=60)
        )

        assert list(qs) == [w]


@pytest.mark.django_db
class TestWeddingSelectors:
    """Testes para as funções seletoras de casamento."""

    def test_wedding_list_selector_multitenancy_and_filters(self) -> None:
        user_a = UserFactory()
        user_b = UserFactory()

        w_a1 = WeddingFactory(
            company=user_a.company,
            bride_name="Ana",
            groom_name="Bruno",
            status=Wedding.StatusChoices.IN_PROGRESS,
        )
        WeddingFactory(
            company=user_a.company,
            bride_name="Carla",
            groom_name="Daniel",
            status=Wedding.StatusChoices.CANCELED,
        )
        WeddingFactory(
            company=user_b.company,
            bride_name="Ana",
            groom_name="Eduardo",
        )

        with tenant_context(user_a.company):
            qs_a = wedding_list_selector(search="Ana", status="IN_PROGRESS")
            assert list(qs_a) == [w_a1]

    def test_wedding_list_selector_fail_closed_without_context(self, user: Any) -> None:
        """Fora de tenant_context, retorna lista vazia (fail-closed)."""
        WeddingFactory(company=user.company, bride_name="Oculta")

        assert list(wedding_list_selector()) == []

    def test_wedding_get_selector_success(self, user: Any, tenant_ctx: Company) -> None:
        wedding = WeddingFactory(company=user.company, bride_name="Noiva Selector")

        result = wedding_get_selector(uuid=wedding.uuid)

        assert result.uuid == wedding.uuid
        assert result.bride_name == "Noiva Selector"

    def test_wedding_get_selector_not_found(self, tenant_ctx: Company) -> None:
        with pytest.raises(ObjectNotFoundError) as exc_info:
            wedding_get_selector(uuid=uuid4())

        assert exc_info.value.code == "wedding_not_found_or_denied"

    def test_wedding_get_selector_cross_tenant(self) -> None:
        user_a = UserFactory()
        user_b = UserFactory()
        wedding_b = WeddingFactory(company=user_b.company)

        with tenant_context(user_a.company):
            with pytest.raises(ObjectNotFoundError):
                wedding_get_selector(uuid=wedding_b.uuid)

    def test_wedding_get_selector_without_context_raises_404(self, user: Any) -> None:
        """Fora de tenant_context, wedding_get_selector falha fechado com 404."""
        wedding = WeddingFactory(company=user.company)

        with pytest.raises(ObjectNotFoundError) as exc_info:
            wedding_get_selector(uuid=wedding.uuid)

        assert exc_info.value.code == "wedding_not_found_or_denied"

    def test_wedding_lookup_selector(self, user: Any, tenant_ctx: Company) -> None:
        WeddingFactory(company=user.company, bride_name="Zilda")
        WeddingFactory(company=user.company, bride_name="Beatriz")

        qs = wedding_lookup_selector()
        items = list(qs)

        assert len(items) == 2
        assert items[0].bride_name == "Beatriz"
        assert items[1].bride_name == "Zilda"

    def test_wedding_lookup_selector_fail_closed_without_context(
        self, user: Any
    ) -> None:
        """Fora de tenant_context, wedding_lookup_selector retorna vazio."""
        WeddingFactory(company=user.company, bride_name="Oculta")

        assert list(wedding_lookup_selector()) == []

    def test_wedding_count_by_month_selector(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        future_year = date.today().year + 1
        WeddingFactory(company=user.company, date=date(future_year, 3, 10))
        WeddingFactory(company=user.company, date=date(future_year, 3, 20))
        WeddingFactory(company=user.company, date=date(future_year, 7, 15))

        counts = wedding_count_by_month_selector(year=future_year)

        assert counts == [
            {"month": 3, "count": 2},
            {"month": 7, "count": 1},
        ]

    def test_wedding_count_by_month_selector_empty(self, tenant_ctx: Company) -> None:
        counts = wedding_count_by_month_selector(year=1999)
        assert counts == []

    def test_wedding_count_by_month_selector_fail_closed_without_context(
        self, user: Any
    ) -> None:
        """Fora de tenant_context, wedding_count_by_month_selector retorna vazio."""
        future_year = date.today().year + 1
        WeddingFactory(company=user.company, date=date(future_year, 3, 10))

        assert wedding_count_by_month_selector(year=future_year) == []

    def test_wedding_list_selector_prefetches_contracts(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """wedding_list_selector pré-carrega contratos do tenant via prefetch."""
        from apps.contracts.tests.factories import PlannerContractFactory

        wedding = WeddingFactory(company=user.company, bride_name="Com Contrato")
        contract = PlannerContractFactory(wedding=wedding, company=user.company)

        items = list(wedding_list_selector())
        assert len(items) == 1
        assert "contracts" in items[0]._prefetched_objects_cache  # type: ignore[attr-defined]
        assert items[0].planner_contract == contract
