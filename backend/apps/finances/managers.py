"""
QuerySets e Managers customizados para o domínio financeiro.
Implementa métodos encadeáveis para consultas expressivas e reutilizáveis.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, cast
from uuid import UUID

from django.db.models import Count, F, Min, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Coalesce

from apps.tenants.managers import TenantManager, WeddingOwnedQuerySet


if TYPE_CHECKING:
    from apps.finances.models.budget import Budget
    from apps.finances.models.budget_category import BudgetCategory
    from apps.finances.models.expense import Expense
    from apps.finances.models.installment import Installment  # noqa: F401
    from apps.weddings.models import Wedding


class BudgetQuerySet(WeddingOwnedQuerySet["Budget"]):
    """QuerySet customizado para Budget com métodos encadeáveis."""

    def with_total_spent(self) -> BudgetQuerySet:
        """Anota cada orçamento com o total geral pago e total alocado."""
        from apps.finances.models.budget_category import BudgetCategory
        from apps.finances.models.installment import Installment

        allocated_subquery = Subquery(
            BudgetCategory.unscoped.filter(
                company=OuterRef("company"),
                budget_id=OuterRef("pk"),
            )
            .values("budget_id")
            .annotate(total=Sum("allocated_budget"))
            .values("total")[:1]
        )

        return self.annotate(
            _total_allocated=Coalesce(allocated_subquery, Decimal("0.00")),
            _total_overall_spent=Coalesce(
                Sum(
                    "categories__expenses__installments__amount",
                    filter=Q(
                        categories__expenses__installments__status=Installment.StatusChoices.PAID
                    ),
                ),
                Decimal("0.00"),
            ),
        )


class BudgetManager(TenantManager["Budget"]):
    """Manager customizado para Budget."""

    _queryset_class = BudgetQuerySet

    def get_queryset(self) -> BudgetQuerySet:
        return cast(BudgetQuerySet, super().get_queryset())

    def with_total_spent(self) -> BudgetQuerySet:
        """Anota cada orçamento com o total geral pago."""
        return self.get_queryset().with_total_spent()

    def for_wedding(
        self, wedding: Wedding | UUID | str | int | None = None
    ) -> BudgetQuerySet:
        """Filtra orçamentos associados a um casamento específico."""
        return self.get_queryset().for_wedding(wedding)


class BudgetCategoryQuerySet(WeddingOwnedQuerySet["BudgetCategory"]):
    """QuerySet customizado para BudgetCategory com métodos encadeáveis."""

    def with_total_spent(self) -> BudgetCategoryQuerySet:
        """
        Anota cada categoria com o total pago (soma de parcelas PAID)
        e a contagem de despesas.
        """
        from apps.finances.models.installment import Installment

        return self.annotate(
            _total_spent=Coalesce(
                Sum(
                    "expenses__installments__amount",
                    filter=Q(
                        expenses__installments__status=Installment.StatusChoices.PAID
                    ),
                ),
                Decimal("0.00"),
            ),
            _expenses_count=Count("expenses", distinct=True),
        )

    def for_budget(
        self, budget: Budget | UUID | str | int | None = None
    ) -> BudgetCategoryQuerySet:
        """Filtra categorias pertencentes a um orçamento específico."""
        if not budget:
            return self
        if hasattr(budget, "_meta"):
            return self.filter(budget=budget)  # type: ignore[misc]
        if hasattr(budget, "uuid"):
            return self.filter(budget__uuid=budget.uuid)
        if isinstance(budget, int):
            return self.filter(budget_id=budget)
        return self.filter(budget__uuid=budget)


class BudgetCategoryManager(TenantManager["BudgetCategory"]):
    """Manager customizado para BudgetCategory."""

    _queryset_class = BudgetCategoryQuerySet

    def get_queryset(self) -> BudgetCategoryQuerySet:
        return cast(BudgetCategoryQuerySet, super().get_queryset())

    def with_total_spent(self) -> BudgetCategoryQuerySet:
        """Anota cada categoria com o total pago (soma de parcelas PAID)."""
        return self.get_queryset().with_total_spent()

    def for_budget(
        self, budget: Budget | UUID | str | int | None = None
    ) -> BudgetCategoryQuerySet:
        """Filtra categorias pertencentes a um orçamento específico."""
        return self.get_queryset().for_budget(budget)

    def for_wedding(
        self, wedding: Wedding | UUID | str | int | None = None
    ) -> BudgetCategoryQuerySet:
        """Filtra categorias pertencentes a um casamento específico."""
        return self.get_queryset().for_wedding(wedding)


class ExpenseQuerySet(WeddingOwnedQuerySet["Expense"]):
    """QuerySet customizado para Expense com métodos encadeáveis."""

    def with_details(self) -> ExpenseQuerySet:
        """Anota cada despesa com contagem de parcelas, datas de vencimento e totais."""
        from apps.finances.models.installment import Installment

        today = date.today()
        overdue_filter = Q(installments__status=Installment.StatusChoices.OVERDUE) | Q(
            installments__status=Installment.StatusChoices.PENDING,
            installments__due_date__lt=today,
        )
        unpaid_filter = Q(
            installments__status__in=[
                Installment.StatusChoices.PENDING,
                Installment.StatusChoices.OVERDUE,
            ]
        )

        return self.select_related(
            "category", "contract", "contract__supplier", "supplier", "wedding"
        ).annotate(
            installments_count=Count("installments"),
            paid_installments_count=Count(
                "installments",
                filter=Q(installments__status=Installment.StatusChoices.PAID),
            ),
            overdue_installments_count=Count(
                "installments",
                filter=overdue_filter,
            ),
            _next_due_date=Min("installments__due_date", filter=unpaid_filter),
            _first_due_date=Min("installments__due_date"),
            total_paid=Coalesce(
                Sum(
                    "installments__amount",
                    filter=Q(installments__status=Installment.StatusChoices.PAID),
                ),
                Decimal("0.00"),
            ),
            total_pending=Coalesce(
                Sum("installments__amount", filter=unpaid_filter),
                Decimal("0.00"),
            ),
        )

    def by_status(self, status: str | None) -> ExpenseQuerySet:
        """Filtra despesas pelo status calculado a partir das anotações de parcelas."""
        if not status:
            return self
        normalized = status.upper()
        if normalized == "SETTLED":
            return self.filter(  # type: ignore[misc]
                installments_count__gt=0,
                paid_installments_count=F("installments_count"),
            )
        if normalized == "OVERDUE":
            return self.filter(  # type: ignore[misc]
                overdue_installments_count__gt=0
            ).exclude(
                installments_count__gt=0,
                paid_installments_count=F("installments_count"),
            )
        if normalized == "PARTIALLY_PAID":
            return self.filter(  # type: ignore[misc]
                paid_installments_count__gt=0,
                overdue_installments_count=0,
            ).filter(paid_installments_count__lt=F("installments_count"))
        if normalized == "PENDING":
            return self.filter(
                Q(installments_count=0)
                | Q(paid_installments_count=0, overdue_installments_count=0)
            )
        return self

    def search(self, query: str | None) -> ExpenseQuerySet:
        """Filtra despesas por texto em nome, descrição, categoria, contrato ou fornecedor."""
        if not query or not query.strip():
            return self
        term = query.strip()
        return self.filter(
            Q(name__icontains=term)
            | Q(description__icontains=term)
            | Q(category__name__icontains=term)
            | Q(contract__name__icontains=term)
            | Q(supplier__name__icontains=term)
            | Q(contract__supplier__name__icontains=term)
        )

    def has_contract(self, value: bool | None) -> ExpenseQuerySet:
        """Filtra despesas com ou sem contrato vinculado."""
        if value is None:
            return self
        return self.filter(contract__isnull=not value)

    def order_by_safe(self, ordering: str | None) -> ExpenseQuerySet:
        """Aplica ordenação segura baseada em whitelist de campos."""
        if not ordering:
            return self.order_by("-created_at")
        key = ordering.strip()
        if key == "next_due_date":
            return self.order_by(
                F("_next_due_date").asc(nulls_last=True), "-created_at"
            )
        if key == "-next_due_date":
            return self.order_by(
                F("_next_due_date").desc(nulls_last=True), "-created_at"
            )
        if key == "first_due_date":
            return self.order_by(
                F("_first_due_date").asc(nulls_last=True), "-created_at"
            )
        if key == "-first_due_date":
            return self.order_by(
                F("_first_due_date").desc(nulls_last=True), "-created_at"
            )
        allowed = {
            "created_at",
            "-created_at",
            "name",
            "-name",
            "actual_amount",
            "-actual_amount",
            "estimated_amount",
            "-estimated_amount",
        }
        if key in allowed:
            return self.order_by(key)
        return self.order_by("-created_at")

    def by_category(
        self, category: BudgetCategory | UUID | str | int | None = None
    ) -> ExpenseQuerySet:
        """Filtra despesas pertencentes a uma categoria específica."""
        if not category:
            return self
        if hasattr(category, "_meta"):
            return self.filter(category=category)  # type: ignore[misc]
        if hasattr(category, "uuid"):
            return self.filter(category__uuid=category.uuid)
        if isinstance(category, int):
            return self.filter(category_id=category)
        return self.filter(category__uuid=category)

    def in_date_range(
        self,
        start_date: date | datetime | None = None,
        end_date: date | datetime | None = None,
    ) -> ExpenseQuerySet:
        """Filtra despesas dentro de um intervalo de datas de criação."""
        qs = self
        if start_date is not None:
            if isinstance(start_date, datetime):
                qs = qs.filter(created_at__gte=start_date)
            else:
                qs = qs.filter(created_at__date__gte=start_date)
        if end_date is not None:
            if isinstance(end_date, datetime):
                qs = qs.filter(created_at__lte=end_date)
            else:
                qs = qs.filter(created_at__date__lte=end_date)
        return qs


class ExpenseManager(TenantManager["Expense"]):
    """Manager customizado para Expense."""

    _queryset_class = ExpenseQuerySet

    def get_queryset(self) -> ExpenseQuerySet:
        return cast(ExpenseQuerySet, super().get_queryset())

    def with_details(self) -> ExpenseQuerySet:
        """Anota cada despesa com contagem de parcelas e valores totais."""
        return self.get_queryset().with_details()

    def by_category(
        self, category: BudgetCategory | UUID | str | int | None = None
    ) -> ExpenseQuerySet:
        """Filtra despesas pertencentes a uma categoria específica."""
        return self.get_queryset().by_category(category)

    def by_status(self, status: str | None) -> ExpenseQuerySet:
        """Filtra despesas pelo status calculado."""
        return self.get_queryset().by_status(status)

    def search(self, query: str | None) -> ExpenseQuerySet:
        """Filtra despesas por texto livre."""
        return self.get_queryset().search(query)

    def has_contract(self, value: bool | None) -> ExpenseQuerySet:
        """Filtra despesas com ou sem contrato vinculado."""
        return self.get_queryset().has_contract(value)

    def order_by_safe(self, ordering: str | None) -> ExpenseQuerySet:
        """Aplica ordenação segura baseada em whitelist."""
        return self.get_queryset().order_by_safe(ordering)

    def for_wedding(
        self, wedding: Wedding | UUID | str | int | None = None
    ) -> ExpenseQuerySet:
        """Filtra despesas associadas a um casamento específico."""
        return self.get_queryset().for_wedding(wedding)

    def in_date_range(
        self,
        start_date: date | datetime | None = None,
        end_date: date | datetime | None = None,
    ) -> ExpenseQuerySet:
        """Filtra despesas dentro de um intervalo de datas de criação."""
        return self.get_queryset().in_date_range(
            start_date=start_date, end_date=end_date
        )


class InstallmentQuerySet(WeddingOwnedQuerySet["Installment"]):
    """QuerySet customizado para Installment com métodos encadeáveis."""

    def pending(self) -> InstallmentQuerySet:
        """Filtra parcelas com status pendente (PENDING)."""
        from apps.finances.models.installment import Installment

        return self.filter(status=Installment.StatusChoices.PENDING)

    def overdue(self) -> InstallmentQuerySet:
        """Filtra parcelas com status atrasado (OVERDUE)."""
        from apps.finances.models.installment import Installment

        return self.filter(status=Installment.StatusChoices.OVERDUE)

    def paid(self) -> InstallmentQuerySet:
        """Filtra parcelas com status pago (PAID)."""
        from apps.finances.models.installment import Installment

        return self.filter(status=Installment.StatusChoices.PAID)

    def due_in_next_days(
        self, days: int = 7, today: date | None = None
    ) -> InstallmentQuerySet:
        """Filtra parcelas com vencimento nos próximos N dias da data de referência."""
        if today is None:
            today = date.today()
        return self.filter(
            due_date__gte=today,
            due_date__lte=today + timedelta(days=days),
        )

    def due_in_range(
        self,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> InstallmentQuerySet:
        """Filtra parcelas com vencimento dentro de um intervalo de datas."""
        qs = self
        if start_date is not None:
            qs = qs.filter(due_date__gte=start_date)
        if end_date is not None:
            qs = qs.filter(due_date__lte=end_date)
        return qs

    def for_expense(
        self, expense: Expense | UUID | str | int | None = None
    ) -> InstallmentQuerySet:
        """Filtra parcelas associadas a uma despesa específica."""
        if not expense:
            return self
        if hasattr(expense, "_meta"):
            return self.filter(expense=expense)  # type: ignore[misc]
        if hasattr(expense, "uuid"):
            return self.filter(expense__uuid=expense.uuid)
        if isinstance(expense, int):
            return self.filter(expense_id=expense)
        return self.filter(expense__uuid=expense)

    def by_category(
        self, category: BudgetCategory | UUID | str | int | None = None
    ) -> InstallmentQuerySet:
        """Filtra parcelas pertencentes a uma categoria orçamentária."""
        if not category:
            return self
        if hasattr(category, "_meta"):
            return self.filter(expense__category=category)  # type: ignore[misc]
        if hasattr(category, "uuid"):
            return self.filter(expense__category__uuid=category.uuid)
        if isinstance(category, int):
            return self.filter(expense__category_id=category)
        return self.filter(expense__category__uuid=category)

    def search(self, query: str | None) -> InstallmentQuerySet:
        """Filtra parcelas por texto em nome da despesa, categoria ou observações."""
        if not query or not query.strip():
            return self
        term = query.strip()
        return self.filter(
            Q(expense__name__icontains=term)
            | Q(expense__category__name__icontains=term)
            | Q(notes__icontains=term)
        )

    def overdue_only(self, today: date | None = None) -> InstallmentQuerySet:
        """Filtra parcelas explicitamente vencidas ou pendentes com data anterior."""
        from apps.finances.models.installment import Installment

        ref_date = today or date.today()
        return self.filter(
            Q(status=Installment.StatusChoices.OVERDUE)
            | Q(status=Installment.StatusChoices.PENDING, due_date__lt=ref_date)
        )

    def order_by_safe(self, ordering: str | None) -> InstallmentQuerySet:
        """Aplica ordenação segura baseada em whitelist de campos."""
        if not ordering:
            return self.order_by("due_date", "installment_number")
        key = ordering.strip()
        allowed = {
            "due_date",
            "-due_date",
            "amount",
            "-amount",
            "installment_number",
            "-installment_number",
            "status",
            "-status",
            "created_at",
            "-created_at",
        }
        if key in allowed:
            return self.order_by(key, "installment_number")
        return self.order_by("due_date", "installment_number")


class InstallmentManager(TenantManager["Installment"]):
    """Manager customizado para Installment."""

    _queryset_class = InstallmentQuerySet

    def get_queryset(self) -> InstallmentQuerySet:
        return cast(InstallmentQuerySet, super().get_queryset())

    def pending(self) -> InstallmentQuerySet:
        """Filtra parcelas com status pendente (PENDING)."""
        return self.get_queryset().pending()

    def overdue(self) -> InstallmentQuerySet:
        """Filtra parcelas com status atrasado (OVERDUE)."""
        return self.get_queryset().overdue()

    def paid(self) -> InstallmentQuerySet:
        """Filtra parcelas com status pago (PAID)."""
        return self.get_queryset().paid()

    def due_in_next_days(
        self, days: int = 7, today: date | None = None
    ) -> InstallmentQuerySet:
        """Filtra parcelas com vencimento nos próximos N dias."""
        return self.get_queryset().due_in_next_days(days=days, today=today)

    def due_in_range(
        self,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> InstallmentQuerySet:
        """Filtra parcelas com vencimento dentro de um intervalo de datas."""
        return self.get_queryset().due_in_range(
            start_date=start_date, end_date=end_date
        )

    def for_wedding(
        self, wedding: Wedding | UUID | str | int | None = None
    ) -> InstallmentQuerySet:
        """Filtra parcelas associadas a um casamento específico."""
        return self.get_queryset().for_wedding(wedding)

    def for_expense(
        self, expense: Expense | UUID | str | int | None = None
    ) -> InstallmentQuerySet:
        """Filtra parcelas associadas a uma despesa específica."""
        return self.get_queryset().for_expense(expense)

    def by_category(
        self, category: BudgetCategory | UUID | str | int | None = None
    ) -> InstallmentQuerySet:
        """Filtra parcelas por categoria orçamentária."""
        return self.get_queryset().by_category(category)

    def search(self, query: str | None) -> InstallmentQuerySet:
        """Filtra parcelas por texto livre."""
        return self.get_queryset().search(query)

    def overdue_only(self, today: date | None = None) -> InstallmentQuerySet:
        """Filtra parcelas vencidas ou pendentes atrasadas."""
        return self.get_queryset().overdue_only(today=today)

    def order_by_safe(self, ordering: str | None) -> InstallmentQuerySet:
        """Aplica ordenação segura baseada em whitelist."""
        return self.get_queryset().order_by_safe(ordering)
