"""
Selectors para consolidação de resumos e relatórios financeiros.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any, TypedDict
from uuid import UUID

from django.db.models import Q, Sum
from django.db.models.functions import ExtractMonth
from django.utils import timezone

from apps.finances.models import Budget, BudgetCategory, Installment


if TYPE_CHECKING:
    from apps.weddings.models import Wedding


logger = logging.getLogger(__name__)


class _UpcomingInstallment(TypedDict):
    uuid: UUID
    expense_uuid: UUID | None
    expense_name: str
    installment_number: int
    amount: str
    due_date: date
    status: str


class _CategorySummary(TypedDict):
    uuid: UUID
    name: str
    allocated: str
    spent: str
    percentage: int


class FinancialSummarySelector:
    """
    Camada de consulta para consolidação de resumos e relatórios financeiros.
    Agrega informações sobre parcelas pendentes, vencidas, uso de orçamento
    e distribuição de gastos por categorias de orçamento do tenant ativo.
    """

    @staticmethod
    def pending_installments_7d(*, today: date | None = None) -> Decimal:
        """Retorna o valor total de parcelas pendentes que vencem nos próximos 7 dias."""
        today = today or timezone.localdate()
        seven_days = today + timedelta(days=7)
        total = Installment.objects.filter(
            status=Installment.StatusChoices.PENDING,
            due_date__gte=today,
            due_date__lte=seven_days,
        ).aggregate(total=Sum("amount"))["total"]
        return total or Decimal("0.00")

    @staticmethod
    def overdue_installments(*, today: date | None = None) -> tuple[Decimal, int]:
        """
        Retorna o valor total acumulado e a quantidade de parcelas atrasadas.

        Considera parcelas com status explícito de atraso (OVERDUE) ou
        pendentes com vencimento anterior à data de referência.
        """
        today = today or timezone.localdate()
        qs = Installment.objects.filter(
            Q(status=Installment.StatusChoices.OVERDUE)
            | Q(status=Installment.StatusChoices.PENDING, due_date__lt=today)
        )
        amount = qs.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        return amount, qs.count()

    @staticmethod
    def budget_percentage_used(*, wedding: Wedding) -> float:
        """
        Calcula o percentual real do orçamento estimado consumido até o momento.

        Permite valores acima de 100% para evidenciar estouro orçamentário.
        """
        try:
            budget = Budget.objects.with_total_spent().get(wedding=wedding)
            total_spent = budget.total_overall_spent
            total_est = budget.total_estimated
            if total_est > 0:
                pct = float(total_spent) / float(total_est) * 100
                return round(pct, 1)
            return 0.0
        except Budget.DoesNotExist:
            return 0.0

    @staticmethod
    def overdue_installments_count(
        *, wedding: Wedding, today: date | None = None
    ) -> int:
        """Retorna a quantidade de parcelas atrasadas de um casamento específico."""
        today = today or timezone.localdate()
        return int(
            Installment.objects.filter(wedding=wedding)
            .filter(
                Q(status=Installment.StatusChoices.OVERDUE)
                | Q(status=Installment.StatusChoices.PENDING, due_date__lt=today)
            )
            .count()
        )

    @staticmethod
    def upcoming_installments(
        *, wedding: Wedding, today: date | None = None
    ) -> list[_UpcomingInstallment]:
        """
        Retorna até 5 parcelas a vencer nos próximos 30 dias de um casamento.

        Também inclui parcelas que já estejam vencidas (status OVERDUE).
        """
        today = today or timezone.localdate()
        date_limit = today + timedelta(days=30)

        installments = (
            Installment.objects.filter(
                wedding=wedding,
                due_date__lte=date_limit,
            )
            .filter(
                Q(status=Installment.StatusChoices.OVERDUE)
                | Q(
                    status=Installment.StatusChoices.PENDING,
                    due_date__gte=today,
                )
            )
            .select_related("expense")
            .order_by("due_date")[:5]
        )
        return [
            {
                "uuid": inst.uuid,
                "expense_uuid": inst.expense.uuid if inst.expense_id else None,
                "expense_name": inst.expense.name if inst.expense_id else "",
                "installment_number": inst.installment_number,
                "amount": str(inst.amount),
                "due_date": inst.due_date,
                "status": inst.status,
            }
            for inst in installments
        ]

    @staticmethod
    def categories_summary(*, wedding: Wedding) -> list[_CategorySummary]:
        """Gera um resumo de categorias de orçamento com alocação e gastos."""
        categories = (
            BudgetCategory.objects.with_total_spent()
            .filter(wedding=wedding)
            .select_related("budget")
        )
        result: list[_CategorySummary] = []
        for cat in categories:
            spent = cat.total_spent
            alloc = cat.allocated_budget
            pct = round(float(spent) / float(alloc) * 100) if alloc > 0 else 0
            result.append(
                {
                    "uuid": cat.uuid,
                    "name": cat.name,
                    "allocated": str(alloc),
                    "spent": str(spent),
                    "percentage": pct,
                }
            )
        logger.info(
            "Categorias computadas: wedding=%s, total=%s", wedding.uuid, len(result)
        )
        return result

    @staticmethod
    def cash_flow_by_month(year: int) -> list[dict[str, Any]]:
        """
        Calcula em SQL agrupado por mês (1 a 12) a soma de parcelas PAID e PENDING
        no ano especificado (due_date__year=year).
        """
        monthly_qs = (
            Installment.objects.filter(due_date__year=year)
            .annotate(month=ExtractMonth("due_date"))
            .values("month")
            .annotate(
                paid=Sum("amount", filter=Q(status=Installment.StatusChoices.PAID)),
                pending=Sum(
                    "amount",
                    filter=Q(
                        status__in=[
                            Installment.StatusChoices.PENDING,
                            Installment.StatusChoices.OVERDUE,
                        ]
                    ),
                ),
            )
        )

        data_by_month: dict[int, Any] = {item["month"]: item for item in monthly_qs}

        result: list[dict[str, Any]] = []
        for m in range(1, 13):
            row: dict[str, Any] = data_by_month.get(m, {})
            paid = row.get("paid") or Decimal("0.00")
            pending = row.get("pending") or Decimal("0.00")
            result.append(
                {
                    "month": m,
                    "paid": f"{paid:.2f}",
                    "pending": f"{pending:.2f}",
                }
            )
        return result

    @staticmethod
    def upcoming_installments_detail(
        *,
        today: date | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Retorna as Top N parcelas a vencer nos próximos 7 dias do tenant ativo."""
        today = today or timezone.localdate()
        seven_days = today + timedelta(days=7)

        installments = (
            Installment.objects.filter(
                status=Installment.StatusChoices.PENDING,
                due_date__gte=today,
                due_date__lte=seven_days,
            )
            .select_related("wedding")
            .order_by("due_date", "installment_number")[:limit]
        )

        return [
            {
                "uuid": inst.uuid,
                "wedding_name": (
                    f"{inst.wedding.bride_name} e {inst.wedding.groom_name}"
                    if inst.wedding
                    else ""
                ),
                "amount": f"{inst.amount:.2f}",
                "due_date": inst.due_date,
                "installment_number": inst.installment_number,
                "status": inst.status,
            }
            for inst in installments
        ]

    @staticmethod
    def overdue_installments_detail(
        *,
        today: date | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Retorna as Top N parcelas atrasadas do tenant ativo."""
        today = today or timezone.localdate()

        installments = (
            Installment.objects.filter(
                Q(status=Installment.StatusChoices.OVERDUE)
                | Q(status=Installment.StatusChoices.PENDING, due_date__lt=today)
            )
            .select_related("wedding")
            .order_by("due_date", "installment_number")[:limit]
        )

        return [
            {
                "uuid": inst.uuid,
                "wedding_name": (
                    f"{inst.wedding.bride_name} e {inst.wedding.groom_name}"
                    if inst.wedding
                    else ""
                ),
                "amount": f"{inst.amount:.2f}",
                "due_date": inst.due_date,
                "installment_number": inst.installment_number,
                "status": inst.status,
            }
            for inst in installments
        ]


cash_flow_by_month = FinancialSummarySelector.cash_flow_by_month
upcoming_installments_detail = FinancialSummarySelector.upcoming_installments_detail
overdue_installments_detail = FinancialSummarySelector.overdue_installments_detail
