from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import (
    BusinessRuleViolation,
)
from apps.notifications.interfaces import send_notification_async
from apps.scheduler.models import Event
from apps.scheduler.schemas import EventIn, EventPatchIn, EventUpdateIn
from apps.tenants.context import (
    get_current_tenant_id,
    require_current_tenant_id,
    tenant_bypass,
    tenant_context,
)
from apps.tenants.shortcuts import (
    resolve_tenant_resource,
    validate_current_tenant_ownership,
)
from apps.weddings.models import Wedding


if TYPE_CHECKING:
    from apps.tenants.models import Company

logger = logging.getLogger(__name__)

_RECURRENCE_DELTAS: dict[str, timedelta] = {
    Event.RecurrenceChoices.WEEKLY: timedelta(days=7),
    Event.RecurrenceChoices.BIWEEKLY: timedelta(days=14),
    Event.RecurrenceChoices.MONTHLY: timedelta(days=30),
}


class EventService:
    """
    Camada de serviço para gestão de compromissos e calendário.
    Garante isolamento total (Multitenancy), auditoria e integridade de agendamento.

    Regras de Negócio e SSOT:
    - BR-S01 (Read-Only Guard de Pagamentos):
      docs/architecture/business-rules/scheduler/payment-event-readonly-guard.md
    - BR-S02 (Motor de Recorrência e Agendamento):
      docs/architecture/business-rules/scheduler/recurrence-rules-engine.md
    - BR-S03 (Detecção de Conflitos de Agenda):
      docs/architecture/business-rules/scheduler/schedule-conflict-validation.md
    - Hub do Domínio:
      docs/architecture/domains/scheduler-domain.md
    """

    @staticmethod
    def _validate_event_overlap(
        *,
        wedding: Wedding,
        start_time: Any,
        end_time: Any,
        event_type: str,
        force_overlap: bool,
        instance: Event | None = None,
    ) -> None:
        if (
            event_type != Event.TypeChoices.PAYMENT
            and not force_overlap
            and end_time is not None
        ):
            overlap_qs = (
                Event.objects.for_wedding(wedding)
                .filter(
                    start_time__lt=end_time,
                    end_time__gt=start_time,
                )
                .exclude(event_type=Event.TypeChoices.PAYMENT)
            )
            if instance is not None and instance.pk:
                overlap_qs = overlap_qs.exclude(pk=instance.pk)
            if overlap_qs.exists():
                raise BusinessRuleViolation(
                    "event_schedule_conflict",
                    message=(
                        "Existe outro compromisso agendado para este "
                        "horário no casamento."
                    ),
                )

    @staticmethod
    def _create_recurring_occurrences(
        *,
        wedding: Wedding,
        base_data: dict[str, Any],
        recurrence_rule: str,
        recurrence_count: int,
        force_overlap: bool,
    ) -> None:
        """Persiste ocorrências futuras de um evento recorrente (BR-S02)."""
        delta = _RECURRENCE_DELTAS.get(recurrence_rule)
        if delta is None or recurrence_count <= 1:
            return

        base_start = base_data["start_time"]
        base_end = base_data.get("end_time")

        for step in range(1, recurrence_count):
            offset = delta * step
            occ_start = base_start + offset
            occ_end = base_end + offset if base_end is not None else None

            EventService._validate_event_overlap(
                wedding=wedding,
                start_time=occ_start,
                end_time=occ_end,
                event_type=base_data.get("event_type", Event.TypeChoices.OTHER),
                force_overlap=force_overlap,
            )

            occ_data = {
                **base_data,
                "start_time": occ_start,
                "end_time": occ_end,
            }
            occurrence = Event(wedding=wedding, **occ_data)
            occurrence.save()

    @staticmethod
    def _extract_create_payload(
        payload: EventIn | dict[str, Any],
    ) -> tuple[dict[str, Any], bool, int]:
        """Extrai dados mutáveis, flag force_overlap e recurrence_count."""
        if isinstance(payload, dict):
            data = payload.copy()
            force_overlap = bool(data.pop("force_overlap", False))
            recurrence_count = int(data.pop("recurrence_count", 1))
        else:
            data = payload.model_dump(exclude_unset=True)
            force_overlap = bool(
                data.pop("force_overlap", getattr(payload, "force_overlap", False))
            )
            recurrence_count = int(
                data.pop("recurrence_count", getattr(payload, "recurrence_count", 1))
            )
        return data, force_overlap, recurrence_count

    @staticmethod
    @transaction.atomic
    def create(
        payload: EventIn | dict[str, Any],
        *,
        _caller_internal: bool = False,
        _allow_historical_start: bool = False,
    ) -> Event:
        """
        Cria um novo evento (e suas ocorrências recorrentes, se configuradas)
        para o tenant ativo no contexto.

        Raises:
            TenantContextMissingError: Se não houver contexto de tenant ativo.
            BusinessRuleViolation: Se o início estiver no passado, houver conflito
                de horário sem ``force_overlap=True`` ou for tentada a criação
                manual de um evento de pagamento (``_caller_internal=False``).
            ObjectNotFoundError: Se o casamento associado não for encontrado ou
                pertencer a outro tenant.
        """
        tenant_id = require_current_tenant_id()
        logger.info(f"Iniciando criação de Evento para company_id={tenant_id}")

        data, force_overlap, recurrence_count = EventService._extract_create_payload(
            payload
        )

        if (
            not _allow_historical_start
            and timezone.localdate(data["start_time"]) < timezone.localdate()
        ):
            raise BusinessRuleViolation(
                detail="A data e hora de início do evento não pode estar no passado.",
                code="event_start_time_in_past",
            )

        wedding_input = data.pop("wedding", None)
        data.pop("company", None)

        if not _caller_internal:
            data.pop("source_installment", None)

        # BR-S01: Eventos de pagamento são gerados automaticamente
        if not _caller_internal and data.get("event_type") == Event.TypeChoices.PAYMENT:
            raise BusinessRuleViolation(
                detail=(
                    "Eventos de pagamento são gerados automaticamente e não podem "
                    "ser criados manualmente. Use o módulo financeiro para criar "
                    "despesas com parcelas."
                ),
                code="payment_event_readonly",
            )

        wedding = resolve_tenant_resource(
            Wedding,
            wedding_input,
            code="wedding_not_found_or_denied",
            detail="Acesso negado ao casamento.",
        )

        EventService._validate_event_overlap(
            wedding=wedding,
            start_time=data["start_time"],
            end_time=data.get("end_time"),
            event_type=data.get("event_type", Event.TypeChoices.OTHER),
            force_overlap=force_overlap,
        )

        event = Event(wedding=wedding, **data)
        event.save()

        recurrence_rule = data.get("recurrence_rule") or Event.RecurrenceChoices.NONE
        if not _caller_internal and recurrence_rule != Event.RecurrenceChoices.NONE:
            EventService._create_recurring_occurrences(
                wedding=wedding,
                base_data=data,
                recurrence_rule=recurrence_rule,
                recurrence_count=recurrence_count,
                force_overlap=force_overlap,
            )

        logger.info(
            f"Evento criado com sucesso: uuid={event.uuid} no casamento "
            f"uuid={wedding.uuid}"
        )
        return event

    @staticmethod
    def _validate_update_payment_guards(instance: Event, data: dict[str, Any]) -> None:
        if instance.is_payment_event:
            raise BusinessRuleViolation(
                detail=(
                    "Eventos de pagamento são gerados automaticamente e não podem "
                    "ser editados manualmente. Acesse o módulo financeiro para ajustar."
                ),
                code="payment_event_readonly",
            )

        # BR-S01: Não é permitido alterar o tipo de um evento para PAYMENT
        if data.get("event_type") == Event.TypeChoices.PAYMENT:
            raise BusinessRuleViolation(
                detail=(
                    "Não é permitido alterar o tipo de um evento para 'pagamento'. "
                    "Eventos de pagamento são gerados automaticamente."
                ),
                code="payment_event_readonly",
            )

    @staticmethod
    def _apply_reminder_update(
        instance: Event, data: dict[str, Any], updated_fields: set[str]
    ) -> None:
        if "reminder_enabled" in data:
            rem_enabled = data.pop("reminder_enabled")
            previous_sent_at = instance.reminder_sent_at
            if rem_enabled:
                rem_min = data.pop(
                    "reminder_minutes_before", instance.reminder_minutes_before
                )
                instance.enable_reminder(rem_min)
                updated_fields.add("reminder_minutes_before")
            else:
                instance.disable_reminder()
            updated_fields.add("reminder_enabled")
            if instance.reminder_sent_at != previous_sent_at:
                updated_fields.add("reminder_sent_at")
        elif "reminder_minutes_before" in data and instance.reminder_enabled:
            rem_min = data.pop("reminder_minutes_before")
            if rem_min != instance.reminder_minutes_before:
                instance.enable_reminder(rem_min)
                updated_fields.update({"reminder_minutes_before", "reminder_sent_at"})

    @staticmethod
    @transaction.atomic
    def update(
        instance: Event,
        payload: EventPatchIn | EventUpdateIn | dict[str, Any],
    ) -> Event:
        """
        Atualiza as informações de um evento existente.

        Raises:
            ObjectNotFoundError: Se o evento pertencer a outro tenant ou não houver
                contexto de tenant ativo.
            BusinessRuleViolation: Se o evento for de pagamento ou se for
                tentada a alteração do tipo para pagamento.
        """
        validate_current_tenant_ownership(
            instance,
            detail="Evento não encontrado ou acesso negado.",
            code="event_not_found_or_denied",
        )
        tenant_id = get_current_tenant_id() or instance.company_id
        logger.info(
            f"Atualizando Evento uuid={instance.uuid} por company_id={tenant_id}"
        )

        if isinstance(payload, dict):
            data = payload.copy()
            force_overlap = bool(data.pop("force_overlap", False))
            model_fields_set = set(data.keys())
        else:
            data = payload.model_dump(exclude_unset=True)
            force_overlap = bool(
                data.pop("force_overlap", getattr(payload, "force_overlap", False))
            )
            model_fields_set = payload.model_fields_set

        EventService._validate_update_payment_guards(instance, data)

        data.pop("wedding", None)
        data.pop("company", None)

        EventService._validate_event_overlap(
            wedding=instance.wedding,
            start_time=data.get("start_time", instance.start_time),
            end_time=data.get("end_time", instance.end_time),
            event_type=data.get("event_type", instance.event_type),
            force_overlap=force_overlap,
            instance=instance,
        )

        updated_fields: set[str] = set()

        if "start_time" in data or "end_time" in data:
            new_start = data.pop("start_time", instance.start_time)
            new_end = data.pop("end_time", instance.end_time)
            previous_sent_at = instance.reminder_sent_at
            try:
                instance.reschedule(new_start, new_end)
            except DjangoValidationError as e:
                raise BusinessRuleViolation(
                    detail="; ".join(e.messages) if hasattr(e, "messages") else str(e),
                    code="event_update_validation_error",
                ) from e
            if "start_time" in model_fields_set:
                updated_fields.add("start_time")
            if "end_time" in model_fields_set:
                updated_fields.add("end_time")
            if instance.reminder_sent_at != previous_sent_at:
                updated_fields.add("reminder_sent_at")

        EventService._apply_reminder_update(instance, data, updated_fields)

        for field, value in data.items():
            setattr(instance, field, value)
            updated_fields.add(field)

        if updated_fields:
            updated_fields.add("updated_at")
            try:
                instance.save(update_fields=list(updated_fields))
            except DjangoValidationError as e:
                raise BusinessRuleViolation(
                    detail="; ".join(e.messages) if hasattr(e, "messages") else str(e),
                    code="event_update_validation_error",
                ) from e

        logger.info(f"Evento uuid={instance.uuid} atualizado com sucesso.")
        return instance

    @staticmethod
    @transaction.atomic
    def delete(instance: Event) -> None:
        """
        Exclui um evento existente.

        Raises:
            ObjectNotFoundError: Se o evento pertencer a outro tenant ou não houver
                contexto de tenant ativo.
            BusinessRuleViolation: Se o evento for do tipo pagamento.
        """
        validate_current_tenant_ownership(
            instance,
            detail="Evento não encontrado ou acesso negado.",
            code="event_not_found_or_denied",
        )
        tenant_id = get_current_tenant_id() or instance.company_id
        logger.info(
            f"Tentativa de deleção do Evento uuid={instance.uuid} por "
            f"company_id={tenant_id}"
        )

        # BR-S01: Eventos PAYMENT não podem ser deletados manualmente
        if instance.is_payment_event:
            raise BusinessRuleViolation(
                detail=(
                    "Eventos de pagamento são gerados automaticamente e não podem ser "
                    "deletados manualmente. Acesse o módulo financeiro para ajustar."
                ),
                code="payment_event_readonly",
            )

        instance.delete()
        logger.warning(
            f"Evento uuid={instance.uuid} DESTRUÍDO por company_id={tenant_id}"
        )

    @staticmethod
    def notify_upcoming_events(
        company: Company | None = None,
        window_hours: int = 24,
        now: datetime | None = None,
    ) -> int:
        """Notifica usuários ativos sobre eventos próximos com lembrete ativo.

        Opera em lote diário com janela configurável (padrão 24h) e registra
        ``reminder_sent_at`` em cada evento notificado para garantir idempotência.
        """
        reference_now = now or timezone.now()
        window_end = reference_now + timedelta(hours=window_hours)

        event_list: list[Event]
        if company is not None:
            if not company.is_active:
                return 0
            # Abre transação em Postgres para efetivar o GUC RLS na consulta inicial.
            with transaction.atomic(), tenant_context(company):
                event_list = list(
                    Event.objects.filter(
                        reminder_enabled=True,
                        reminder_sent_at__isnull=True,
                        start_time__gte=reference_now,
                        start_time__lte=window_end,
                    )
                    .select_related("company", "wedding")
                    .prefetch_related("company__users")
                )
        else:
            # Garante transação ativa em Postgres para propagar app.tenant_bypass via set_config(..., true).
            with transaction.atomic(), tenant_bypass():
                event_list = list(
                    Event.unscoped.filter(
                        company__is_active=True,
                        reminder_enabled=True,
                        reminder_sent_at__isnull=True,
                        start_time__gte=reference_now,
                        start_time__lte=window_end,
                    )
                    .select_related("company", "wedding")
                    .prefetch_related("company__users")
                )

        notified_count = 0
        for event in event_list:
            # Mantém tenant_context ativo após o commit para callbacks
            # síncronos (ImmediateBackend) rodarem sob o contexto do tenant.
            with tenant_context(event.company):
                with transaction.atomic():
                    # Reaplica após abrir a transação para propagar o GUC RLS.
                    with tenant_context(event.company):
                        active_users = [
                            u for u in event.company.users.all() if u.is_active
                        ]
                        if not active_users:
                            continue

                        local_start = timezone.localtime(event.start_time)
                        wedding_id = event.wedding.uuid if event.wedding else None
                        wedding_name = (
                            event.wedding.display_name if event.wedding else ""
                        )
                        link = (
                            f"/weddings/{event.wedding.uuid}?tab=planning"
                            if event.wedding
                            else "/scheduler"
                        )
                        message = (
                            f"O evento '{event.title}' está agendado para "
                            f"{local_start.strftime('%d/%m/%Y às %H:%M')}."
                        )

                        for user in active_users:
                            send_notification_async(
                                company_id=event.company.id,
                                user_id=user.id,
                                title="Lembrete de Evento",
                                message=message,
                                notification_type="EVENT_REMINDER",
                                link=link,
                                target_type="event",
                                target_id=event.uuid,
                                wedding_id=wedding_id,
                                wedding_name=wedding_name,
                            )

                        event.mark_reminder_sent(reference_now)
                        event.save(update_fields=["reminder_sent_at", "updated_at"])
                        notified_count += 1

        return notified_count
