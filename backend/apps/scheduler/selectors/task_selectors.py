"""
Selectors para o domínio de Tarefas (Checklist).
Consultas otimizadas e encapsuladas de leitura para Task.
"""

from __future__ import annotations

from datetime import date
from typing import Any
from uuid import UUID

from django.db.models import Count, Q
from django.utils import timezone

from apps.scheduler.managers import TaskQuerySet
from apps.scheduler.models import Event, Task
from apps.tenants.shortcuts import get_object_or_404_scoped


def task_list_selector(
    wedding_id: UUID | str | None = None,
    is_completed: bool | None = None,
    status: str | None = None,
) -> TaskQuerySet:
    """Lista tarefas do checklist vinculadas ao tenant ativo, com filtros opcionais."""
    qs = Task.objects.select_related("wedding")
    if wedding_id:
        qs = qs.for_wedding(wedding_id)
    if status == "pending":
        qs = qs.pending()
    elif status == "overdue":
        qs = qs.overdue(timezone.localdate())
    elif status == "completed":
        qs = qs.completed()
    elif is_completed is not None:
        qs = qs.completed() if is_completed else qs.pending()
    return qs


def task_get_selector(uuid: UUID | str) -> Task:
    """
    Recupera uma tarefa específica pelo UUID, garantindo o isolamento multitenant.

    Raises:
        ObjectNotFoundError: Se a tarefa não existir, pertencer a outro tenant
            ou não houver contexto de tenant ativo.
    """
    return get_object_or_404_scoped(
        Task,
        uuid,
        select_related=["wedding", "company"],
        code="task_not_found_or_denied",
    )


def task_urgent_list_selector(today: date) -> TaskQuerySet:
    """Lista tarefas urgentes (pendentes e vencidas/a vencer até hoje) do tenant ativo."""
    return Task.objects.select_related("wedding").urgent(today)


def get_wedding_timeline_compression_selector(
    wedding_uuid: UUID | str,
) -> dict[str, Any]:
    """
    Analisa a linha do tempo do casamento para detectar compressão temporal (RFC-001).

    Calcula a proximidade da celebração (se inferior a 90 dias) e gera alertas orientadores
    para a assessoria priorizar etapas críticas.
    """
    from django.utils import timezone

    from apps.weddings.models import Wedding

    wedding = get_object_or_404_scoped(
        Wedding,
        wedding_uuid,
        code="wedding_not_found_or_denied",
    )

    today = timezone.localdate()
    if not wedding.date:
        return {
            "is_timeline_compressed": False,
            "compressed_timeline_message": None,
            "days_until_wedding": None,
        }

    days_until_wedding = (wedding.date - today).days
    is_compressed = days_until_wedding < 90
    message: str | None = None

    if is_compressed:
        if days_until_wedding < 0:
            message = (
                "Celebração realizada. Verifique pendências e encerramento operacional."
            )
        elif days_until_wedding <= 30:
            message = (
                f"Atenção crítica: Restam apenas {days_until_wedding} dias até a celebração! "
                "Cronograma em reta final urgente."
            )
        else:
            message = (
                f"Atenção: Cronograma comprimido ({days_until_wedding} dias até a celebração). "
                "Recomenda-se priorizar a contratação de itens essenciais e checklist crítico."
            )

    return {
        "is_timeline_compressed": is_compressed,
        "compressed_timeline_message": message,
        "days_until_wedding": days_until_wedding,
    }


def planning_summary_selector(*, wedding_id: UUID | str) -> dict[str, int]:
    """
    Retorna contagens agregadas de checklist e eventos de um casamento.

    Permite manter KPIs e contadores de filtros exatos mesmo sob paginação
    server-side nas listagens de tarefas e eventos.

    Raises:
        ObjectNotFoundError: Se o casamento não existir ou pertencer a outro tenant.
    """
    from apps.weddings.models import Wedding

    wedding = get_object_or_404_scoped(
        Wedding,
        wedding_id,
        code="wedding_not_found_or_denied",
    )

    today = timezone.localdate()
    now = timezone.now()

    task_stats = Task.objects.for_wedding(wedding).aggregate(
        tasks_total=Count("id"),
        tasks_pending=Count("id", filter=Q(is_completed=False)),
        tasks_completed=Count("id", filter=Q(is_completed=True)),
        tasks_overdue=Count(
            "id",
            filter=Q(is_completed=False, due_date__lt=today),
        ),
    )
    event_stats = Event.objects.for_wedding(wedding).aggregate(
        events_total=Count("id"),
        events_upcoming=Count("id", filter=Q(start_time__gte=now)),
    )

    return {
        "tasks_total": int(task_stats["tasks_total"] or 0),
        "tasks_pending": int(task_stats["tasks_pending"] or 0),
        "tasks_completed": int(task_stats["tasks_completed"] or 0),
        "tasks_overdue": int(task_stats["tasks_overdue"] or 0),
        "events_total": int(event_stats["events_total"] or 0),
        "events_upcoming": int(event_stats["events_upcoming"] or 0),
    }
