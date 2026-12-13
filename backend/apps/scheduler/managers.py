"""
QuerySets e Managers customizados para o domínio de agendamento (Scheduler).
"""

from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING

from django.db import models

from apps.tenants.managers import TenantManager, WeddingOwnedQuerySet


if TYPE_CHECKING:
    from apps.scheduler.models import Event, Task  # noqa: F401


class TaskQuerySet(WeddingOwnedQuerySet["Task"]):
    """QuerySet customizado para Task com métodos encadeáveis."""

    def completed(self) -> TaskQuerySet:
        """
        Filtra apenas tarefas concluídas.

        Returns:
            TaskQuerySet com tarefas marcadas como concluídas.
        """
        return self.filter(is_completed=True)

    def pending(self) -> TaskQuerySet:
        """
        Filtra apenas tarefas pendentes (não concluídas).

        Returns:
            TaskQuerySet com tarefas pendentes.
        """
        return self.filter(is_completed=False)

    def urgent(self, today: date) -> TaskQuerySet:
        """
        Filtra tarefas pendentes e atrasadas/vencendo até a data de referência.

        Args:
            today: Data de referência para verificar vencimento.

        Returns:
            TaskQuerySet com tarefas urgentes.
        """
        return self.pending().filter(due_date__lte=today)

    def due_in_range(
        self, start_date: date | None = None, end_date: date | None = None
    ) -> TaskQuerySet:
        """
        Filtra tarefas com prazo de vencimento dentro de um intervalo de datas.

        Args:
            start_date: Data inicial do intervalo (inclusive).
            end_date: Data final do intervalo (inclusive).

        Returns:
            TaskQuerySet filtrado pelo intervalo de vencimento.
        """
        qs = self
        if start_date is not None:
            qs = qs.filter(due_date__gte=start_date)
        if end_date is not None:
            qs = qs.filter(due_date__lte=end_date)
        return qs


# Alias canônico para alinhamento com a RFC-001 (ADR-031)
ChecklistItemQuerySet = TaskQuerySet


class EventQuerySet(WeddingOwnedQuerySet["Event"]):
    """QuerySet customizado para Event com métodos encadeáveis."""

    def chronological(self) -> EventQuerySet:
        """
        Ordena os eventos cronologicamente por horário de início.

        Returns:
            EventQuerySet ordenado por start_time ascendente.
        """
        return self.order_by("start_time")

    def in_period(
        self,
        start_datetime: datetime | date | None = None,
        end_datetime: datetime | date | None = None,
    ) -> EventQuerySet:
        """
        Filtra eventos dentro de um período específico.

        Args:
            start_datetime: Data/hora inicial do período (inclusive).
            end_datetime: Data/hora final do período (inclusive).

        Returns:
            EventQuerySet filtrado pelo período.
        """
        qs = self
        if start_datetime is not None:
            if isinstance(start_datetime, datetime):
                qs = qs.filter(start_time__gte=start_datetime)
            else:
                qs = qs.filter(start_time__date__gte=start_datetime)
        if end_datetime is not None:
            if isinstance(end_datetime, datetime):
                qs = qs.filter(start_time__lte=end_datetime)
            else:
                qs = qs.filter(start_time__date__lte=end_datetime)
        return qs

    def by_type(self, event_type: str | models.TextChoices) -> EventQuerySet:
        """
        Filtra eventos pelo tipo especificado.

        Args:
            event_type: Tipo do evento (ex: 'reuniao', 'pagamento', etc.).

        Returns:
            EventQuerySet filtrado pelo tipo.
        """
        return self.filter(event_type=event_type)


TaskManager = TenantManager.from_queryset(TaskQuerySet)
EventManager = TenantManager.from_queryset(EventQuerySet)
