"""
Selectors para o domínio de Eventos (Calendário).
Consultas otimizadas e encapsuladas de leitura para Event.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any
from uuid import UUID

from django.utils import timezone

from apps.scheduler.managers import EventQuerySet
from apps.scheduler.models import Event
from apps.tenants.shortcuts import get_object_or_404_scoped


def event_list_selector(
    wedding_id: UUID | str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    event_type: str | None = None,
) -> EventQuerySet:
    """Lista eventos do calendário vinculados ao tenant ativo, com filtros opcionais."""
    qs = Event.objects.select_related("wedding", "company")
    if wedding_id:
        qs = qs.for_wedding(wedding_id)
    if event_type:
        qs = qs.by_type(event_type)
    if start_date is not None or end_date is not None:
        qs = qs.in_period(start_date, end_date)
    return qs.chronological()


def event_get_selector(uuid: UUID | str) -> Event:
    """
    Recupera um evento específico pelo UUID, garantindo o isolamento multitenant.

    Raises:
        ObjectNotFoundError: Se o evento não existir, pertencer a outro tenant
            ou não houver contexto de tenant ativo.
    """
    return get_object_or_404_scoped(
        Event,
        uuid,
        select_related=["wedding", "company"],
        code="event_not_found_or_denied",
    )


def scheduler_summary_selector() -> dict[str, Any]:
    """Retorna contagens e métricas consolidadas dos eventos do tenant ativo."""
    today = timezone.localdate()
    end_7_days = today + timedelta(days=7)
    tenant_events = Event.objects.all()

    total = tenant_events.count()
    upcoming_7_days = tenant_events.filter(
        start_time__date__gte=today,
        start_time__date__lte=end_7_days,
    ).count()
    with_reminder = tenant_events.filter(reminder_enabled=True).count()

    return {
        "total": total,
        "upcoming_7_days": upcoming_7_days,
        "with_reminder": with_reminder,
    }
