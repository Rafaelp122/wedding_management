"""
Selectors para resumos e estatísticas consolidadas de casamentos.
"""

from __future__ import annotations

from datetime import date
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db.models import Count, OuterRef, Q, QuerySet, Subquery
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.core.exceptions import ObjectNotFoundError
from apps.finances.models import Budget, Installment
from apps.scheduler.models import Task
from apps.tenants.context import get_current_tenant_id, is_tenant_bypass_active
from apps.weddings.models import Wedding
from apps.weddings.selectors import wedding_prefetch_relations


class WeddingSummarySelector:
    """
    Camada de consulta analítica para consolidação de resumos, métricas e
    estatísticas de casamentos.
    Centraliza subqueries cruzadas com outros domínios (finances, scheduler)
    para manter os models do domínio weddings puros.
    """

    @staticmethod
    def list_weddings_with_metrics(
        *,
        search: str = "",
        status: str = "",
    ) -> QuerySet[Wedding]:
        """Retorna o QuerySet encadeável de casamentos do tenant ativo com métricas embutidas
        (orçamento total, parcelas em atraso e tarefas pendentes).
        """
        if get_current_tenant_id() is None and not is_tenant_bypass_active():
            return Wedding.objects.none().search(search).by_status(status)

        qs = (
            Wedding.objects.select_related("company")
            .prefetch_related(*wedding_prefetch_relations())
            .search(search)
            .by_status(status)
        )

        today = timezone.localdate()
        return qs.annotate(
            total_budget=Subquery(
                Budget.unscoped.filter(
                    wedding=OuterRef("pk"), company=OuterRef("company")
                ).values("total_estimated")[:1]
            ),
            overdue_installments=Coalesce(
                Subquery(
                    Installment.unscoped.filter(
                        Q(status=Installment.StatusChoices.OVERDUE)
                        | Q(
                            status=Installment.StatusChoices.PENDING,
                            due_date__lt=today,
                        ),
                        wedding=OuterRef("pk"),
                        company=OuterRef("company"),
                    )
                    .values("wedding")
                    .annotate(cnt=Count("id"))
                    .values("cnt")[:1]
                ),
                0,
            ),
            incomplete_tasks=Coalesce(
                Subquery(
                    Task.unscoped.filter(
                        wedding=OuterRef("pk"),
                        company=OuterRef("company"),
                        is_completed=False,
                    )
                    .values("wedding")
                    .annotate(cnt=Count("id"))
                    .values("cnt")[:1]
                ),
                0,
            ),
        )

    @staticmethod
    def get_wedding_with_metrics(*, uuid: UUID | str) -> Wedding:
        """Retorna um casamento específico anotado com métricas do tenant ativo.

        Raises:
            ObjectNotFoundError: Se o casamento não existir, pertencer a outro tenant
                ou não houver contexto de tenant ativo.
        """
        try:
            return WeddingSummarySelector.list_weddings_with_metrics().get(uuid=uuid)
        except (Wedding.DoesNotExist, ValueError, ValidationError) as e:
            raise ObjectNotFoundError(
                detail="Casamento não encontrado ou acesso negado.",
                code="wedding_not_found_or_denied",
            ) from e

    @staticmethod
    def critical_weddings(
        *,
        today: date,
        limit: int = 5,
    ) -> QuerySet[Wedding]:
        """Retorna os casamentos em andamento nos próximos 90 dias anotados com
        métricas críticas.
        """
        qs = Wedding.objects.by_status(Wedding.StatusChoices.IN_PROGRESS).upcoming(
            today=today, days=90
        )

        return qs.annotate(
            incomplete_tasks=Coalesce(
                Subquery(
                    Task.unscoped.filter(
                        wedding=OuterRef("pk"),
                        company=OuterRef("company"),
                        is_completed=False,
                    )
                    .values("wedding")
                    .annotate(cnt=Count("id"))
                    .values("cnt")[:1]
                ),
                0,
            ),
            pending_installments=Coalesce(
                Subquery(
                    Installment.unscoped.filter(
                        wedding=OuterRef("pk"),
                        company=OuterRef("company"),
                        status=Installment.StatusChoices.PENDING,
                    )
                    .values("wedding")
                    .annotate(cnt=Count("id"))
                    .values("cnt")[:1]
                ),
                0,
            ),
            overdue_tasks=Coalesce(
                Subquery(
                    Task.unscoped.filter(
                        wedding=OuterRef("pk"),
                        company=OuterRef("company"),
                        is_completed=False,
                        due_date__lt=today,
                    )
                    .values("wedding")
                    .annotate(cnt=Count("id"))
                    .values("cnt")[:1]
                ),
                0,
            ),
            overdue_installments=Coalesce(
                Subquery(
                    Installment.unscoped.filter(
                        Q(status=Installment.StatusChoices.OVERDUE)
                        | Q(
                            status=Installment.StatusChoices.PENDING,
                            due_date__lt=today,
                        ),
                        wedding=OuterRef("pk"),
                        company=OuterRef("company"),
                    )
                    .values("wedding")
                    .annotate(cnt=Count("id"))
                    .values("cnt")[:1]
                ),
                0,
            ),
        ).order_by("date")[:limit]

    @staticmethod
    def upcoming_weddings_detail(
        *,
        today: date | None = None,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        """Retorna os Top N casamentos futuros do tenant ativo com contagem regressiva de dias."""
        today = today or date.today()
        weddings = (
            Wedding.objects.exclude(status=Wedding.StatusChoices.CANCELED)
            .filter(date__gte=today)
            .order_by("date")[:limit]
        )
        return [
            {
                "uuid": w.uuid,
                "bride_name": w.bride_name,
                "groom_name": w.groom_name,
                "date": w.date,
                "days_until": w.get_days_until(today),
            }
            for w in weddings
        ]


upcoming_weddings_detail = WeddingSummarySelector.upcoming_weddings_detail
