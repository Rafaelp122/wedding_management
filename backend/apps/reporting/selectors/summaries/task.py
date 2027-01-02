"""
Selectors para consolidação de resumos e estatísticas de tarefas.
"""

from __future__ import annotations

import logging
from datetime import date
from typing import TYPE_CHECKING, Any

from django.db.models import Count, F, Q
from django.utils import timezone

from apps.scheduler.models import Event, Task


if TYPE_CHECKING:
    from apps.weddings.models import Wedding


logger = logging.getLogger(__name__)


class TaskSummarySelector:
    """
    Camada de consulta para consolidação de resumos e estatísticas de tarefas.
    Agrega informações sobre tarefas atrasadas, totais por casamento
    e listagens de pendências urgentes do tenant ativo.
    """

    @staticmethod
    def urgent_tasks_count(*, today: date | None = None) -> int:
        """Retorna a quantidade de tarefas não concluídas e atrasadas do tenant ativo."""
        today = today or date.today()
        return int(Task.objects.filter(is_completed=False, due_date__lte=today).count())

    @staticmethod
    def wedding_task_stats(*, wedding: Wedding) -> tuple[int, int]:
        """Retorna as estatísticas de tarefas concluídas e totais de um casamento."""
        tasks = Task.objects.filter(wedding=wedding)
        total = int(tasks.count())
        completed = int(tasks.filter(is_completed=True).count())
        return completed, total

    @staticmethod
    def urgent_tasks(
        *, wedding: Wedding, today: date | None = None, limit: int = 3
    ) -> list[dict[str, Any]]:
        """
        Retorna as tarefas urgentes (atrasadas ou sem prazo) de um casamento.

        Ordena as tarefas de forma ascendente pela data de vencimento, com
        valores nulos ao final.
        """
        today = today or date.today()
        urgent = (
            Task.objects.filter(wedding=wedding, is_completed=False)
            .filter(Q(due_date__lte=today) | Q(due_date__isnull=True))
            .order_by(F("due_date").asc(nulls_last=True))[:limit]
        )
        return [
            {
                "uuid": t.uuid,
                "title": t.title,
                "due_date": t.due_date,
            }
            for t in urgent
        ]

    @staticmethod
    def upcoming_events(*, wedding: Wedding, limit: int = 3) -> list[dict[str, Any]]:
        """Retorna os próximos eventos operacionais do cronograma de um casamento."""
        now = timezone.now()
        events = (
            Event.objects.filter(wedding=wedding, start_time__gte=now)
            .exclude(event_type=Event.TypeChoices.PAYMENT)
            .order_by("start_time")[:limit]
        )
        return [
            {
                "uuid": ev.uuid,
                "title": ev.title,
                "start_time": ev.start_time,
                "event_type": ev.event_type,
                "location": ev.location,
            }
            for ev in events
        ]

    @staticmethod
    def tasks_progress_by_wedding(
        year: int | None = None, limit: int = 10
    ) -> list[dict[str, Any]]:
        """
        Agrupa tarefas por casamento no tenant ativo via SQL Count("id") e
        Count("id", filter=Q(is_completed=True)).
        """
        qs = Task.objects.all()
        if year is not None:
            qs = qs.filter(wedding__date__year=year)

        grouped = (
            qs.values(
                "wedding__uuid",
                "wedding__bride_name",
                "wedding__groom_name",
            )
            .annotate(
                total_tasks=Count("id"),
                completed_tasks=Count("id", filter=Q(is_completed=True)),
            )
            .order_by("-total_tasks", "wedding__bride_name")[:limit]
        )

        result: list[dict[str, Any]] = []
        for row in grouped:
            total = int(row["total_tasks"])
            completed = int(row["completed_tasks"])
            progress_pct = round((completed / total) * 100) if total > 0 else 0
            bride = row["wedding__bride_name"] or ""
            groom = row["wedding__groom_name"] or ""
            wedding_name = f"{bride} e {groom}".strip()
            result.append(
                {
                    "wedding_uuid": row["wedding__uuid"],
                    "wedding_name": wedding_name,
                    "total_tasks": total,
                    "completed_tasks": completed,
                    "progress_pct": progress_pct,
                }
            )
        return result

    @staticmethod
    def urgent_tasks_detail(
        *,
        today: date | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Retorna as Top N tarefas atrasadas do tenant ativo."""
        today = today or date.today()

        tasks = (
            Task.objects.filter(is_completed=False, due_date__lte=today)
            .select_related("wedding")
            .order_by("due_date", "created_at")[:limit]
        )

        return [
            {
                "uuid": t.uuid,
                "wedding_name": (
                    f"{t.wedding.bride_name} e {t.wedding.groom_name}"
                    if t.wedding
                    else ""
                ),
                "title": t.title,
                "due_date": t.due_date,
            }
            for t in tasks
        ]


tasks_progress_by_wedding = TaskSummarySelector.tasks_progress_by_wedding
urgent_tasks_detail = TaskSummarySelector.urgent_tasks_detail
