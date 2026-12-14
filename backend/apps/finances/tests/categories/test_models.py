from decimal import Decimal
from typing import Any, cast

import pytest
from django.core.exceptions import ValidationError

from apps.finances.models import Budget, BudgetCategory, Expense, Installment
from apps.finances.tests.factories import (
    BudgetCategoryFactory as _BudgetCategoryFactory,
)
from apps.finances.tests.factories import BudgetFactory as _BudgetFactory
from apps.finances.tests.factories import ExpenseFactory as _ExpenseFactory
from apps.finances.tests.factories import InstallmentFactory as _InstallmentFactory
from apps.tenants.context import tenant_context
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def BudgetCategoryFactory(*args: Any, **kwargs: Any) -> BudgetCategory:
    return cast(BudgetCategory, _BudgetCategoryFactory(*args, **kwargs))


def BudgetFactory(*args: Any, **kwargs: Any) -> Budget:
    return cast(Budget, _BudgetFactory(*args, **kwargs))


def ExpenseFactory(*args: Any, **kwargs: Any) -> Expense:
    return cast(Expense, _ExpenseFactory(*args, **kwargs))


def InstallmentFactory(*args: Any, **kwargs: Any) -> Installment:
    return cast(Installment, _InstallmentFactory(*args, **kwargs))


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


@pytest.mark.django_db
class TestBudgetCategoryModelMetadata:
    """Testes de representação e metadados do modelo BudgetCategory."""

    def test_budget_category_str_representation(self, user: Any) -> None:
        """__str__ deve conter o nome e o wedding."""
        wedding = WeddingFactory(
            user_context=user, bride_name="Ana", groom_name="Pedro"
        )
        budget = BudgetFactory(wedding=wedding)
        category = BudgetCategoryFactory(
            budget=budget,
            wedding=wedding,
            name="Decoração",
            allocated_budget=Decimal("5000.00"),
        )

        result = str(category)
        assert "Decoração" in result
        assert "Ana" in result

    def test_budget_category_ordering_by_name(self, user: Any) -> None:
        """Ordenação padrão deve ser por name alfabético."""
        wedding = WeddingFactory(user_context=user)
        budget = BudgetFactory(wedding=wedding)

        BudgetCategoryFactory(budget=budget, wedding=wedding, name="Zeta")
        BudgetCategoryFactory(budget=budget, wedding=wedding, name="Alfa")
        BudgetCategoryFactory(budget=budget, wedding=wedding, name="Beta")

        with tenant_context(user.company):
            categories = list(BudgetCategory.objects.filter(budget=budget))
        assert categories[0].name == "Alfa"
        assert categories[1].name == "Beta"
        assert categories[2].name == "Zeta"

    def test_budget_category_unique_name_per_budget(self, user: Any) -> None:
        """Nome deve ser único dentro do mesmo budget."""
        wedding = WeddingFactory(user_context=user)
        budget = BudgetFactory(wedding=wedding)

        BudgetCategoryFactory(budget=budget, wedding=wedding, name="Decoração")

        from django.core.exceptions import ValidationError

        with pytest.raises(ValidationError):
            BudgetCategoryFactory(budget=budget, wedding=wedding, name="Decoração")

    def test_budget_category_allocated_budget_not_negative(self, user: Any) -> None:
        """allocated_budget não pode ser negativo."""
        wedding = WeddingFactory(user_context=user)
        budget = BudgetFactory(wedding=wedding)
        category = BudgetCategory(
            company=user.company,
            budget=budget,
            wedding=wedding,
            name="Teste",
            allocated_budget=Decimal("-1.00"),
        )

        with pytest.raises(ValidationError):
            category.full_clean()


@pytest.mark.django_db
class TestBudgetCategoryClean:
    """Testes das validações do método clean()."""

    def test_clean_fails_when_budget_wedding_mismatch(self, user: Any) -> None:
        """TRAVA: orçamento pai deve pertencer ao mesmo casamento da categoria.
        O WeddingOwnedMixin captura essa violação antes do clean() customizado."""
        wedding1 = WeddingFactory(user_context=user)
        wedding2 = WeddingFactory(user_context=user)
        budget1 = BudgetFactory(wedding=wedding1)

        category = BudgetCategory(
            company=user.company,
            budget=budget1,
            wedding=wedding2,
            name="Cross-Wedding",
            allocated_budget=Decimal("1000.00"),
        )

        with pytest.raises(ValidationError) as exc_info:
            category.full_clean()

        assert "outro casamento" in str(exc_info.value).lower()


@pytest.mark.django_db
class TestBudgetCategoryTotalSpent:
    """Testes da computed property total_spent."""

    def test_total_spent_with_no_expenses(self, user: Any) -> None:
        """Sem despesas, total_spent = 0."""
        wedding = WeddingFactory(user_context=user)
        budget = BudgetFactory(wedding=wedding)
        category = BudgetCategoryFactory(budget=budget, wedding=wedding)
        assert category.total_spent == Decimal("0.00")

    def test_total_spent_sums_expenses(self, user: Any) -> None:
        """total_spent soma apenas parcelas PAID das despesas."""
        wedding = WeddingFactory(user_context=user)
        budget = BudgetFactory(wedding=wedding)
        category = BudgetCategoryFactory(budget=budget, wedding=wedding)

        expense1 = ExpenseFactory(
            wedding=wedding,
            category=category,
            actual_amount=Decimal("1500.00"),
            contract=None,
        )
        InstallmentFactory(
            expense=expense1,
            amount=Decimal("1500.00"),
            status=Installment.StatusChoices.PAID,
            paid_date="2026-01-15",
        )

        expense2 = ExpenseFactory(
            wedding=wedding,
            category=category,
            actual_amount=Decimal("3500.00"),
            contract=None,
        )
        InstallmentFactory(
            expense=expense2,
            amount=Decimal("3500.00"),
            status=Installment.StatusChoices.PAID,
            paid_date="2026-01-15",
        )

        assert category.total_spent == Decimal("5000.00")

    def test_total_spent_only_paid_installments(self, user: Any) -> None:
        """total_spent soma apenas parcelas PAID, ignorando PENDING."""
        wedding = WeddingFactory(user_context=user)
        budget = BudgetFactory(wedding=wedding)
        category = BudgetCategoryFactory(budget=budget, wedding=wedding)

        expense = ExpenseFactory(
            wedding=wedding,
            category=category,
            actual_amount=Decimal("6000.00"),
            contract=None,
        )
        InstallmentFactory(
            expense=expense,
            amount=Decimal("3000.00"),
            status=Installment.StatusChoices.PAID,
            paid_date="2026-01-15",
        )
        InstallmentFactory(
            expense=expense,
            amount=Decimal("3000.00"),
            status=Installment.StatusChoices.PENDING,
        )

        assert category.total_spent == Decimal("3000.00")

    def test_total_spent_all_pending_returns_zero(self, user: Any) -> None:
        """Todas as parcelas PENDING: total_spent = 0."""
        wedding = WeddingFactory(user_context=user)
        budget = BudgetFactory(wedding=wedding)
        category = BudgetCategoryFactory(budget=budget, wedding=wedding)

        expense = ExpenseFactory(
            wedding=wedding,
            category=category,
            actual_amount=Decimal("4000.00"),
            contract=None,
        )
        InstallmentFactory(
            expense=expense,
            amount=Decimal("4000.00"),
            status=Installment.StatusChoices.PENDING,
        )

        assert category.total_spent == Decimal("0.00")

    def test_total_spent_multiple_expenses_mixed_status(self, user: Any) -> None:
        """Soma PAID de múltiplas despesas, ignorando PENDING em todas."""
        wedding = WeddingFactory(user_context=user)
        budget = BudgetFactory(wedding=wedding)
        category = BudgetCategoryFactory(budget=budget, wedding=wedding)

        exp1 = ExpenseFactory(
            wedding=wedding,
            category=category,
            actual_amount=Decimal("3000.00"),
            contract=None,
        )
        InstallmentFactory(
            expense=exp1,
            amount=Decimal("3000.00"),
            status=Installment.StatusChoices.PAID,
            paid_date="2026-01-15",
        )

        exp2 = ExpenseFactory(
            wedding=wedding,
            category=category,
            actual_amount=Decimal("2000.00"),
            contract=None,
        )
        InstallmentFactory(
            expense=exp2,
            amount=Decimal("1000.00"),
            status=Installment.StatusChoices.PAID,
            paid_date="2026-02-15",
        )
        InstallmentFactory(
            expense=exp2,
            amount=Decimal("1000.00"),
            status=Installment.StatusChoices.PENDING,
        )

        assert category.total_spent == Decimal("4000.00")


@pytest.mark.django_db
class TestBudgetCategoryConvenienceProperties:
    """Testes de propriedades de conveniência em BudgetCategory."""

    def test_budget_utilization_percent(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        budget = BudgetFactory(wedding=wedding)
        category = BudgetCategoryFactory(
            budget=budget,
            wedding=wedding,
            allocated_budget=Decimal("5000.00"),
        )
        assert category.budget_utilization_percent == 0

        # Adiciona despesa paga de 2000 (40%)
        expense = ExpenseFactory(
            wedding=wedding,
            category=category,
            actual_amount=Decimal("2000.00"),
            contract=None,
        )
        InstallmentFactory(
            expense=expense,
            amount=Decimal("2000.00"),
            status=Installment.StatusChoices.PAID,
            paid_date="2026-01-15",
        )

        assert category.budget_utilization_percent == 40

        # Adiciona mais 4000 pago (total 6000 pago em verba de 5000 = 120%)
        expense2 = ExpenseFactory(
            wedding=wedding,
            category=category,
            actual_amount=Decimal("4000.00"),
            contract=None,
        )
        InstallmentFactory(
            expense=expense2,
            amount=Decimal("4000.00"),
            status=Installment.StatusChoices.PAID,
            paid_date="2026-02-15",
        )

        assert category.budget_utilization_percent == 120

    def test_budget_utilization_percent_zero_allocated(self, user: Any) -> None:
        wedding = WeddingFactory(user_context=user)
        budget = BudgetFactory(wedding=wedding)
        category = BudgetCategoryFactory(
            budget=budget,
            wedding=wedding,
            allocated_budget=Decimal("0.00"),
        )
        assert category.budget_utilization_percent == 0

    def test_expenses_count_annotated_fast_path(self, user: Any) -> None:
        """Quando _expenses_count está presente, utiliza o valor anotado sem query."""
        wedding = WeddingFactory(user_context=user)
        budget = BudgetFactory(wedding=wedding)
        category = BudgetCategoryFactory(
            budget=budget,
            wedding=wedding,
            allocated_budget=Decimal("1000.00"),
        )
        category._expenses_count = 7  # type: ignore[attr-defined]
        assert category.expenses_count == 7

    def test_expenses_count_query_fallback(self, user: Any) -> None:
        """Quando _expenses_count não está presente, executa count() nas despesas."""
        wedding = WeddingFactory(user_context=user)
        budget = BudgetFactory(wedding=wedding)
        category = BudgetCategoryFactory(
            budget=budget,
            wedding=wedding,
            allocated_budget=Decimal("1000.00"),
        )
        assert category.expenses_count == 0

        ExpenseFactory(
            wedding=wedding,
            category=category,
            actual_amount=Decimal("100.00"),
            contract=None,
        )
        ExpenseFactory(
            wedding=wedding,
            category=category,
            actual_amount=Decimal("200.00"),
            contract=None,
        )
        assert category.expenses_count == 2
