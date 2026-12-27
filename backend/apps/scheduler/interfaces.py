"""
Fachada pública (Interface) do Bounded Context do Agendador (Scheduler).
Centraliza operações síncronas invocadas por outros contextos (ex: finances, weddings).
"""

from __future__ import annotations

from datetime import datetime, time, timedelta
from typing import TYPE_CHECKING
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from apps.scheduler.models import Event
from apps.scheduler.schemas import EventIn
from apps.scheduler.services import EventService
from apps.scheduler.services.templates import get_template_events
from apps.tenants.context import require_current_tenant_id
from apps.tenants.shortcuts import validate_current_tenant_ownership


if TYPE_CHECKING:
    from apps.finances.models import Expense, Installment
    from apps.weddings.models import Wedding


@transaction.atomic
def create_payment_events_for_installments(
    *,
    expense: Expense,
    installments: list[Installment],
    total_installments: int | None = None,
) -> None:
    """
    Cria eventos PAYMENT no scheduler para cada parcela gerada.
    Ref: BR-S01 — Eventos PAYMENT são read-only no calendário.

    Raises:
        TenantContextMissingError: Se não houver contexto de tenant ativo.
        ObjectNotFoundError: Se a despesa pertencer a outro tenant.
    """
    require_current_tenant_id()
    validate_current_tenant_ownership(
        expense,
        detail="Despesa não encontrada ou acesso negado.",
        code="expense_not_found_or_denied",
    )
    resolved_total = (
        total_installments if total_installments is not None else len(installments)
    )
    for inst in installments:
        naive_start = datetime.combine(inst.due_date, time(hour=9, minute=0))
        event_start = timezone.make_aware(naive_start)
        EventService.create(
            {
                "wedding": expense.wedding,
                "title": (
                    f"Pagamento: {expense.name} - Parcela "
                    f"{inst.installment_number}/{resolved_total}"
                ),
                "event_type": "pagamento",
                "start_time": event_start,
                "description": f"Valor: R$ {inst.amount:.2f} — {expense.name}",
                "source_installment": inst,
            },
            _caller_internal=True,
        )


@transaction.atomic
def update_payment_event_for_installment(
    *,
    expense: Expense,
    installment: Installment,
    total_installments: int | None = None,
) -> None:
    """
    Sincroniza horário, descrição e título do evento PAYMENT vinculado à parcela.

    Raises:
        ObjectNotFoundError: Se a parcela pertencer a outro tenant ou não
            houver contexto de tenant ativo.
    """
    validate_current_tenant_ownership(
        installment,
        detail="Parcela não encontrada ou acesso negado.",
        code="installment_not_found_or_denied",
    )
    event = (
        Event.objects.for_wedding(expense.wedding)
        .filter(
            event_type=Event.TypeChoices.PAYMENT,
            source_installment=installment,
        )
        .first()
    )
    if event is None:
        return

    naive_start = datetime.combine(installment.due_date, time(hour=9, minute=0))
    event.start_time = timezone.make_aware(naive_start)
    event.description = f"Valor: R$ {installment.amount:.2f} — {expense.name}"
    update_fields = ["start_time", "description", "updated_at"]
    if total_installments is not None:
        event.title = (
            f"Pagamento: {expense.name} - Parcela "
            f"{installment.installment_number}/{total_installments}"
        )
        update_fields.append("title")
    event._allow_payment_mutation = True  # type: ignore[attr-defined]
    event.save(update_fields=update_fields)


@transaction.atomic
def delete_payment_events_for_expense(
    *,
    expense: Expense,
) -> None:
    """
    Remove todos os eventos PAYMENT do scheduler vinculados a uma despesa.

    Raises:
        ObjectNotFoundError: Se a despesa pertencer a outro tenant ou não
            houver contexto de tenant ativo.
    """
    validate_current_tenant_ownership(
        expense,
        detail="Despesa não encontrada ou acesso negado.",
        code="expense_not_found_or_denied",
    )
    Event.objects.for_wedding(expense.wedding).filter(
        event_type=Event.TypeChoices.PAYMENT,
        source_installment__expense=expense,
    ).delete()


@transaction.atomic
def delete_payment_event_for_installment(
    *,
    installment: Installment,
) -> None:
    """
    Remove o evento PAYMENT vinculado a uma parcela específica.

    Raises:
        ObjectNotFoundError: Se a parcela pertencer a outro tenant ou não
            houver contexto de tenant ativo.
    """
    validate_current_tenant_ownership(
        installment,
        detail="Parcela não encontrada ou acesso negado.",
        code="installment_not_found_or_denied",
    )
    Event.objects.for_wedding(installment.expense.wedding).filter(
        event_type=Event.TypeChoices.PAYMENT,
        source_installment=installment,
    ).delete()


@transaction.atomic
def apply_wedding_schedule_template(
    *,
    wedding: Wedding,
    template_name: str,
) -> int:
    """
    Aplica um template de cronograma criando eventos para o casamento.
    Calcula o offset em dias em relação à data do casamento e retorna a
    quantidade de eventos criados.

    Raises:
        TenantContextMissingError: Se não houver contexto de tenant ativo.
        ObjectNotFoundError: Se o casamento pertencer a outro tenant.
    """
    require_current_tenant_id()
    validate_current_tenant_ownership(
        wedding,
        detail="Acesso negado ao casamento.",
        code="wedding_not_found_or_denied",
    )
    template_events = get_template_events(template_name)

    for event_data in template_events:
        offset_days = int(event_data["offset_days"])
        naive_start = datetime.combine(
            wedding.date - timedelta(days=offset_days),
            time(hour=9, minute=0),
        )
        event_start = timezone.make_aware(naive_start)

        EventService.create(
            EventIn(
                wedding=wedding.uuid,
                title=event_data["title"],
                event_type=event_data["event_type"],
                start_time=event_start,
                location="",
                description="",
            ),
            _allow_historical_start=True,
        )

    return len(template_events)


def enqueue_wedding_checklist_generation(
    *,
    company_id: int | str,
    wedding_uuid: UUID | str,
    template: str | None = None,
) -> None:
    """Enfileira a geração assíncrona do checklist operacional inicial (RFC-001 / ADR-017)."""
    from apps.scheduler.tasks import generate_checklist_from_template_task

    generate_checklist_from_template_task.enqueue(
        company_id,
        str(wedding_uuid),
        template,
    )


__all__ = [
    "apply_wedding_schedule_template",
    "create_payment_events_for_installments",
    "delete_payment_event_for_installment",
    "delete_payment_events_for_expense",
    "enqueue_wedding_checklist_generation",
    "update_payment_event_for_installment",
]
