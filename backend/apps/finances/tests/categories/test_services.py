from decimal import Decimal
from typing import Any, cast, no_type_check
from uuid import uuid4

import pytest

from apps.core.exceptions import (
    BusinessRuleViolation,
    DomainIntegrityError,
    ObjectNotFoundError,
)
from apps.finances.managers import BudgetQuerySet
from apps.finances.models import Budget, BudgetCategory, Expense
from apps.finances.schemas import BudgetCategoryIn, BudgetCategoryPatchIn
from apps.finances.services.budget_category_service import BudgetCategoryService
from apps.finances.tests.factories import (
    BudgetCategoryFactory as _BudgetCategoryFactory,
)
from apps.finances.tests.factories import (
    BudgetFactory as _BudgetFactory,
)
from apps.finances.tests.factories import (
    ExpenseFactory as _ExpenseFactory,
)
from apps.tenants.context import tenant_context
from apps.tenants.exceptions import TenantContextMissingError
from apps.users.models import User
from apps.users.tests.factories import UserFactory as _UserFactory
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def BudgetCategoryFactory(*args: Any, **kwargs: Any) -> BudgetCategory:
    return cast(BudgetCategory, _BudgetCategoryFactory(*args, **kwargs))


def BudgetFactory(*args: Any, **kwargs: Any) -> Budget:
    return cast(Budget, _BudgetFactory(*args, **kwargs))


def ExpenseFactory(*args: Any, **kwargs: Any) -> Expense:
    return cast(Expense, _ExpenseFactory(*args, **kwargs))


def UserFactory(*args: Any, **kwargs: Any) -> User:
    return cast(User, _UserFactory(*args, **kwargs))


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


def _setup_budget(user: Any, **kwargs: Any) -> tuple[Wedding, Budget]:
    """Helper: cria wedding + budget no contexto do user."""
    wedding = WeddingFactory(user_context=user)
    budget = BudgetFactory(wedding=wedding, **kwargs)
    return wedding, budget


@pytest.mark.django_db
class TestBudgetCategoryServiceCreate:
    """Testes de criação de categorias via BudgetCategoryService."""

    def test_create_category_success(self, user: Any) -> None:
        """Criação de categoria vinculada ao budget do casamento."""
        wedding, budget = _setup_budget(user)

        with tenant_context(user.company):
            category = BudgetCategoryService.create(
                BudgetCategoryIn(
                    budget=budget.uuid,
                    name="Decoração",
                    allocated_budget=Decimal("5000.00"),
                ),
            )

        assert category.budget == budget
        assert category.wedding == wedding
        assert category.name == "Decoração"
        assert category.allocated_budget == Decimal("5000.00")

    def test_create_category_requires_tenant_context(self, user: Any) -> None:
        """Criação de categoria sem contexto de tenant falha ruidosamente."""
        _, budget = _setup_budget(user)

        with pytest.raises(TenantContextMissingError):
            BudgetCategoryService.create(
                BudgetCategoryIn(
                    budget=budget.uuid,
                    name="Sem Contexto",
                    allocated_budget=Decimal("1000.00"),
                ),
            )

    def test_create_category_with_budget_instance(self, user: Any) -> None:
        """create() vincula corretamente pelo UUID de Budget."""
        _, budget = _setup_budget(user)

        with tenant_context(user.company):
            category = BudgetCategoryService.create(
                BudgetCategoryIn(
                    budget=budget.uuid,
                    name="Fotografia",
                    allocated_budget=Decimal("3000.00"),
                ),
            )
        assert category.budget == budget

    def test_create_category_budget_not_found(self, user: Any) -> None:
        """UUID de orçamento inexistente levanta ObjectNotFoundError."""
        with tenant_context(user.company):
            with pytest.raises(ObjectNotFoundError) as exc_info:
                BudgetCategoryService.create(
                    BudgetCategoryIn(
                        budget=uuid4(),
                        name="Fantasma",
                        allocated_budget=Decimal("1000.00"),
                    ),
                )

        assert "budget_not_found_or_denied" in str(exc_info.value.code)

    def test_create_category_multitenancy(self) -> None:
        """Usuário A não pode criar categoria com budget do Usuário B."""
        user_a = UserFactory()
        user_b = UserFactory()
        _, budget_b = _setup_budget(user_b)

        with tenant_context(user_a.company):
            with pytest.raises(ObjectNotFoundError) as exc_info:
                BudgetCategoryService.create(
                    BudgetCategoryIn(
                        budget=budget_b.uuid,
                        name="Invasão",
                        allocated_budget=Decimal("1000.00"),
                    ),
                )

        assert "budget_not_found_or_denied" in str(exc_info.value.code)

    @no_type_check
    def test_create_category_rejects_budget_instance_from_other_tenant(self) -> None:
        """Instância de Budget pré-carregada também passa por validação tenant."""
        user_a = UserFactory()
        user_b = UserFactory()
        _, budget_b = _setup_budget(user_b)
        payload = BudgetCategoryIn.model_construct(
            budget=budget_b,
            name="Invasão por instância",
            description="",
            allocated_budget=Decimal("1000.00"),
        )

        with tenant_context(user_a.company):
            with pytest.raises(ObjectNotFoundError) as exc_info:
                BudgetCategoryService.create(payload)

        assert exc_info.value.code == "budget_not_found_or_denied"

    def test_create_category_exceeds_budget_cap_raises_error(self, user: Any) -> None:
        """
        TOCTOU: criar categoria que ultrapassa o teto do orçamento
        levanta BusinessRuleViolation.
        """
        wedding, budget = _setup_budget(user, total_estimated=Decimal("10000.00"))
        BudgetCategoryFactory(
            budget=budget,
            wedding=wedding,
            allocated_budget=Decimal("9000.00"),
        )

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                BudgetCategoryService.create(
                    BudgetCategoryIn(
                        budget=budget.uuid,
                        name="Excedente",
                        allocated_budget=Decimal("2000.00"),
                    ),
                )

        assert "budget_cap_exceeded" in str(exc_info.value.code)

    def test_create_category_uses_select_for_update(
        self, user: Any, mocker: Any
    ) -> None:
        """
        TOCTOU: create() deve usar select_for_update() no budget
        para evitar race condition na leitura da soma das categorias.
        """
        _, budget = _setup_budget(user)
        spy_lock = mocker.spy(BudgetQuerySet, "select_for_update")

        with tenant_context(user.company):
            BudgetCategoryService.create(
                BudgetCategoryIn(
                    budget=budget.uuid,
                    name="Teste Lock",
                    allocated_budget=Decimal("1000.00"),
                ),
            )

        spy_lock.assert_called_once()


@pytest.mark.django_db
class TestBudgetCategoryServiceUpdate:
    """Testes de atualização de categorias via BudgetCategoryService."""

    def test_update_category_name(self, user: Any) -> None:
        """Atualização de campos simples é permitida."""
        wedding, budget = _setup_budget(user)
        category = BudgetCategoryFactory(
            budget=budget,
            wedding=wedding,
            name="Antiga",
        )

        with tenant_context(user.company):
            updated = BudgetCategoryService.update(
                category, BudgetCategoryPatchIn(name="Nova Categoria")
            )

        assert updated.name == "Nova Categoria"

    def test_update_category_allocated_budget_exceeds_cap_raises_error(
        self, user: Any
    ) -> None:
        """
        TOCTOU: atualizar allocated_budget ultrapassando o teto
        levanta BusinessRuleViolation.
        """
        wedding, budget = _setup_budget(user, total_estimated=Decimal("10000.00"))
        _ = BudgetCategoryFactory(
            budget=budget,
            wedding=wedding,
            allocated_budget=Decimal("9000.00"),
        )
        category2 = BudgetCategoryFactory(
            budget=budget,
            wedding=wedding,
            allocated_budget=Decimal("500.00"),
            name="Outra",
        )

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                BudgetCategoryService.update(
                    category2,
                    BudgetCategoryPatchIn(
                        name="Outra", allocated_budget=Decimal("2000.00")
                    ),
                )

        assert "budget_cap_exceeded" in str(exc_info.value.code)

    def test_update_category_uses_select_for_update(
        self, user: Any, mocker: Any
    ) -> None:
        """
        TOCTOU: update() deve usar select_for_update() no budget
        para evitar race condition na leitura da soma das categorias.
        """
        wedding, budget = _setup_budget(user)
        category = BudgetCategoryFactory(
            budget=budget,
            wedding=wedding,
        )

        spy_lock = mocker.spy(BudgetQuerySet, "select_for_update")

        with tenant_context(user.company):
            BudgetCategoryService.update(
                category, BudgetCategoryPatchIn(name="Renomeada")
            )
        spy_lock.assert_called_once()

    def test_update_category_cross_tenant(self, user: Any) -> None:
        """Categoria de outro tenant não pode ser atualizada."""
        other_user = UserFactory()
        other_wedding = WeddingFactory(company=other_user.company)
        other_budget = BudgetFactory(wedding=other_wedding)
        other_category = BudgetCategoryFactory(
            budget=other_budget, wedding=other_wedding
        )

        with tenant_context(user.company):
            with pytest.raises(ObjectNotFoundError):
                BudgetCategoryService.update(
                    other_category, BudgetCategoryPatchIn(name="Hack")
                )

    def test_update_category_persists_with_update_fields(
        self, user: Any, mocker: Any
    ) -> None:
        """Verifica que update() persiste cirurgicamente apenas campos alterados."""
        wedding, budget = _setup_budget(user)
        category = BudgetCategoryFactory(
            budget=budget,
            wedding=wedding,
            name="Decoração",
        )
        spy_save = mocker.spy(category, "save")

        with tenant_context(user.company):
            updated = BudgetCategoryService.update(
                category, BudgetCategoryPatchIn(name="Decoração Floral")
            )

        assert updated.name == "Decoração Floral"
        spy_save.assert_called_once()
        _, kwargs = spy_save.call_args
        assert "update_fields" in kwargs
        assert set(kwargs["update_fields"]) == {"name", "updated_at"}


@pytest.mark.django_db
class TestBudgetCategoryServiceDelete:
    """Testes de deleção de categorias via BudgetCategoryService."""

    def test_delete_category_success(self, user: Any) -> None:
        """Deleção de categoria sem despesas vinculadas é permitida."""
        wedding, budget = _setup_budget(user)
        category = BudgetCategoryFactory(
            budget=budget,
            wedding=wedding,
        )

        with tenant_context(user.company):
            BudgetCategoryService.delete(category)
            assert BudgetCategory.objects.filter(uuid=category.uuid).count() == 0

    def test_delete_category_with_expenses_fails(self, user: Any) -> None:
        """Categoria com despesas vinculadas não pode ser deletada (PROTECT)."""
        wedding, budget = _setup_budget(user)
        category = BudgetCategoryFactory(
            budget=budget,
            wedding=wedding,
        )
        ExpenseFactory(
            wedding=wedding,
            category=category,
            contract=None,
        )

        with tenant_context(user.company):
            with pytest.raises(DomainIntegrityError) as exc_info:
                BudgetCategoryService.delete(category)

            assert "category_protected_error" in str(exc_info.value.code)
            assert BudgetCategory.objects.filter(uuid=category.uuid).count() == 1

    def test_delete_category_cross_tenant(self, user: Any) -> None:
        """Categoria de outro tenant não pode ser deletada."""
        other_user = UserFactory()
        other_wedding = WeddingFactory(company=other_user.company)
        other_budget = BudgetFactory(wedding=other_wedding)
        other_category = BudgetCategoryFactory(
            budget=other_budget, wedding=other_wedding
        )

        with tenant_context(user.company):
            with pytest.raises(ObjectNotFoundError):
                BudgetCategoryService.delete(instance=other_category)


@pytest.mark.django_db
class TestBudgetCategoryServiceSetupDefaults:
    """Testes de criação de categorias padrão via setup_defaults()."""

    def test_setup_defaults_creates_six_categories(self, user: Any) -> None:
        """setup_defaults() deve criar 6 categorias padrão."""
        wedding, budget = _setup_budget(user)

        with tenant_context(user.company):
            BudgetCategoryService.setup_defaults(wedding, budget)
            categories = BudgetCategory.objects.filter(budget=budget)
            assert categories.count() == 6

    def test_setup_defaults_expected_names(self, user: Any) -> None:
        """Categorias padrão devem ter os nomes esperados."""
        wedding, budget = _setup_budget(user)

        with tenant_context(user.company):
            BudgetCategoryService.setup_defaults(wedding, budget)
            names = set(
                BudgetCategory.objects.filter(budget=budget).values_list(
                    "name", flat=True
                )
            )
        expected = {
            "Espaço e Buffet",
            "Decoração e Flores",
            "Fotografia e Vídeo",
            "Música e Iluminação",
            "Assessoria",
            "Trajes e Beleza",
        }
        assert names == expected

    def test_setup_defaults_allocated_budget_is_zero(self, user: Any) -> None:
        """Categorias padrão são criadas com allocated_budget = 0."""
        wedding, budget = _setup_budget(user)

        with tenant_context(user.company):
            BudgetCategoryService.setup_defaults(wedding, budget)
            categories = list(BudgetCategory.objects.filter(budget=budget))
        for cat in categories:
            assert cat.allocated_budget == Decimal("0.00")

    def test_setup_defaults_is_idempotent(self, user: Any) -> None:
        """
        TOCTOU: setup_defaults() não duplica categorias quando chamado
        múltiplas vezes.
        """
        wedding, budget = _setup_budget(user)

        with tenant_context(user.company):
            BudgetCategoryService.setup_defaults(wedding, budget)
            assert BudgetCategory.objects.filter(budget=budget).count() == 6

            BudgetCategoryService.setup_defaults(wedding, budget)
            assert BudgetCategory.objects.filter(budget=budget).count() == 6

    def test_setup_defaults_requires_tenant_context(self, user: Any) -> None:
        """setup_defaults() exige contexto de tenant ativo para bulk_create seguro."""
        wedding, budget = _setup_budget(user)

        with pytest.raises(TenantContextMissingError):
            BudgetCategoryService.setup_defaults(wedding, budget)
