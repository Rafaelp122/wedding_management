from datetime import timedelta
from typing import Any, cast, no_type_check
from uuid import uuid4

import pytest
from django.test import override_settings
from django.utils import timezone

from apps.core.exceptions import BusinessRuleViolation, ObjectNotFoundError
from apps.scheduler.models import Event
from apps.scheduler.schemas import EventIn, EventPatchIn
from apps.scheduler.services.events import EventService
from apps.scheduler.tests.factories import EventFactory as _EventFactory
from apps.tenants.context import tenant_context
from apps.tenants.exceptions import TenantContextMissingError
from apps.users.models import User
from apps.users.tests.factories import UserFactory as _UserFactory
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def EventFactory(*args: Any, **kwargs: Any) -> Event:
    return cast(Event, _EventFactory(*args, **kwargs))


def UserFactory(*args: Any, **kwargs: Any) -> User:
    return cast(User, _UserFactory(*args, **kwargs))


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


@pytest.mark.django_db
class TestEventServiceCreate:
    """Testes de criação de eventos via EventService."""

    @pytest.mark.parametrize("use_dict", [False, True])
    def test_create_event_rejects_past_start_time(
        self, user: Any, use_dict: bool
    ) -> None:
        """BR-VAL02: criação rejeita início no passado em ambos os payloads."""
        wedding = WeddingFactory(user_context=user)
        data: dict[str, Any] = {
            "wedding": wedding.uuid,
            "title": "Evento no passado",
            "event_type": Event.TypeChoices.MEETING,
            "start_time": timezone.now() - timedelta(days=1),
        }
        payload: EventIn | dict[str, Any] = data if use_dict else EventIn(**data)

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                EventService.create(payload)

            assert exc_info.value.code == "event_start_time_in_past"
            assert "não pode estar no passado" in exc_info.value.detail
            assert Event.objects.count() == 0

    def test_create_event_success(self, user: Any) -> None:
        """Criação de evento vinculado ao casamento."""
        wedding = WeddingFactory(user_context=user)
        now = timezone.now()

        data: dict[str, Any] = {
            "wedding": wedding.uuid,
            "title": "Prova de Vestido",
            "event_type": Event.TypeChoices.MEETING,
            "start_time": now + timedelta(days=30),
        }

        with tenant_context(user.company):
            event = EventService.create(EventIn(**data))

        assert event.wedding == wedding
        assert event.title == "Prova de Vestido"
        assert event.company == user.company

    def test_create_event_with_wedding_instance(self, user: Any) -> None:
        """create() aceita instância de Wedding, não só UUID."""
        wedding = WeddingFactory(user_context=user)

        data: dict[str, Any] = {
            "wedding": wedding,
            "title": "Reunião com Buffet",
            "event_type": Event.TypeChoices.VISIT,
            "start_time": timezone.now() + timedelta(days=15),
        }

        with tenant_context(user.company):
            event = EventService.create(data)
        assert event.wedding == wedding

    def test_create_event_wedding_not_found(self, user: Any) -> None:
        """UUID de wedding inexistente levanta ObjectNotFoundError."""
        data: dict[str, Any] = {
            "wedding": uuid4(),
            "title": "Evento Fantasma",
            "event_type": Event.TypeChoices.OTHER,
            "start_time": timezone.now() + timedelta(days=1),
        }

        with tenant_context(user.company):
            with pytest.raises(ObjectNotFoundError) as exc_info:
                EventService.create(EventIn(**data))

        assert "wedding_not_found_or_denied" in str(exc_info.value.code)

    def test_create_event_multitenancy(self) -> None:
        """Usuário A não pode criar evento com wedding do Usuário B."""
        user_a = UserFactory()
        user_b = UserFactory()
        wedding_b = WeddingFactory(user_context=user_b)

        data: dict[str, Any] = {
            "wedding": wedding_b.uuid,
            "title": "Invasão",
            "event_type": Event.TypeChoices.OTHER,
            "start_time": timezone.now() + timedelta(days=1),
        }

        with tenant_context(user_a.company):
            with pytest.raises(ObjectNotFoundError) as exc_info:
                EventService.create(EventIn(**data))

        assert "wedding_not_found_or_denied" in str(exc_info.value.code)

    @no_type_check
    def test_create_event_rejects_wedding_instance_from_other_tenant(self) -> None:
        """Instância de Wedding pré-carregada também passa por validação tenant."""
        user_a = UserFactory()
        user_b = UserFactory()
        wedding_b = WeddingFactory(user_context=user_b)
        data: dict[str, Any] = {
            "wedding": wedding_b,
            "title": "Invasão por instância",
            "event_type": Event.TypeChoices.OTHER,
            "start_time": timezone.now() + timedelta(days=1),
        }

        with tenant_context(user_a.company):
            with pytest.raises(ObjectNotFoundError) as exc_info:
                EventService.create(data)

        assert exc_info.value.code == "wedding_not_found_or_denied"

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_create_event_fails_without_context(self, user: Any) -> None:
        """Fora de tenant_context, create() falha ruidosamente."""
        wedding = WeddingFactory(user_context=user)
        payload = EventIn(
            wedding=wedding.uuid,
            title="Sem Contexto",
            event_type=Event.TypeChoices.MEETING,
            start_time=timezone.now() + timedelta(days=1),
        )

        with pytest.raises(TenantContextMissingError):
            EventService.create(payload)

    def test_create_payment_event_blocked(self, user: Any) -> None:
        """BR-S01: Eventos PAYMENT não podem ser criados manualmente."""
        wedding = WeddingFactory(user_context=user)

        data: dict[str, Any] = {
            "wedding": wedding.uuid,
            "title": "Pagamento Manual",
            "event_type": Event.TypeChoices.PAYMENT,
            "start_time": timezone.now() + timedelta(days=30),
        }

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                EventService.create(EventIn(**data))

            assert exc_info.value.code == "payment_event_readonly"
            assert Event.objects.count() == 0

    def test_create_payment_event_internal_allowed(self, user: Any) -> None:
        """BR-S01: Chamadas internas (_caller_internal=True) podem criar PAYMENT."""
        wedding = WeddingFactory(user_context=user)
        start_time_today = timezone.localtime().replace(
            hour=0,
            minute=0,
            second=0,
            microsecond=0,
        )

        data: dict[str, Any] = {
            "wedding": wedding.uuid,
            "title": "Pagamento: Buffet - Parcela 1/3",
            "event_type": Event.TypeChoices.PAYMENT,
            "start_time": start_time_today,
        }

        with tenant_context(user.company):
            event = EventService.create(data, _caller_internal=True)

        assert event.event_type == Event.TypeChoices.PAYMENT
        assert event.title == "Pagamento: Buffet - Parcela 1/3"

    def test_create_past_payment_event_internal_rejected(self, user: Any) -> None:
        """BR-VAL02: Eventos financeiros internos também rejeitam data passada."""
        wedding = WeddingFactory(user_context=user)
        data: dict[str, Any] = {
            "wedding": wedding.uuid,
            "title": "Pagamento vencido",
            "event_type": Event.TypeChoices.PAYMENT,
            "start_time": timezone.now() - timedelta(days=1),
        }

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                EventService.create(data, _caller_internal=True)

        assert exc_info.value.code == "event_start_time_in_past"

    def test_create_historical_template_event_allowed(self, user: Any) -> None:
        """Templates podem gerar marcos históricos anteriores à data atual."""
        wedding = WeddingFactory(user_context=user)
        data = {
            "wedding": wedding.uuid,
            "title": "Marco histórico do template",
            "event_type": Event.TypeChoices.MEETING,
            "start_time": timezone.now() - timedelta(days=1),
        }

        with tenant_context(user.company):
            event = EventService.create(
                data,
                _allow_historical_start=True,
            )

        assert event.start_time == data["start_time"]

    def test_create_event_overlap_blocked_when_force_overlap_false(
        self, user: Any
    ) -> None:
        """Criação com sobreposição de horário é bloqueada com force_overlap=False."""
        wedding = WeddingFactory(user_context=user)
        now = timezone.now() + timedelta(days=2)
        EventFactory(
            wedding=wedding,
            start_time=now,
            end_time=now + timedelta(hours=2),
            event_type=Event.TypeChoices.MEETING,
        )

        payload = EventIn(
            wedding=wedding.uuid,
            title="Conflito de Reunião",
            event_type=Event.TypeChoices.MEETING,
            start_time=now + timedelta(hours=1),
            end_time=now + timedelta(hours=3),
            force_overlap=False,
        )

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                EventService.create(payload)

        assert exc_info.value.code == "event_schedule_conflict"
        assert exc_info.value.status_code == 422
        assert "Existe outro compromisso agendado" in exc_info.value.detail

    def test_create_event_overlap_allowed_when_force_overlap_true(
        self, user: Any
    ) -> None:
        """Criação com sobreposição de horário é permitida com force_overlap=True."""
        wedding = WeddingFactory(user_context=user)
        now = timezone.now() + timedelta(days=2)
        EventFactory(
            wedding=wedding,
            start_time=now,
            end_time=now + timedelta(hours=2),
            event_type=Event.TypeChoices.MEETING,
        )

        payload = EventIn(
            wedding=wedding.uuid,
            title="Reunião Concorrente",
            event_type=Event.TypeChoices.MEETING,
            start_time=now + timedelta(hours=1),
            end_time=now + timedelta(hours=3),
            force_overlap=True,
        )

        with tenant_context(user.company):
            created = EventService.create(payload)
        assert created.uuid is not None
        assert created.title == "Reunião Concorrente"

    def test_create_event_overlap_ignores_payment_events(self, user: Any) -> None:
        """Sobreposição com eventos do tipo PAYMENT é ignorada."""
        wedding = WeddingFactory(user_context=user)
        now = timezone.now() + timedelta(days=2)
        EventFactory(
            wedding=wedding,
            start_time=now,
            end_time=now + timedelta(hours=2),
            event_type=Event.TypeChoices.PAYMENT,
        )

        payload = EventIn(
            wedding=wedding.uuid,
            title="Reunião Durante Pagamento",
            event_type=Event.TypeChoices.MEETING,
            start_time=now + timedelta(hours=1),
            end_time=now + timedelta(hours=3),
            force_overlap=False,
        )

        with tenant_context(user.company):
            created = EventService.create(payload)
        assert created.uuid is not None

    def test_create_event_overlap_ignores_different_wedding(self, user: Any) -> None:
        """Sobreposição só é restrita ao mesmo casamento."""
        wedding1 = WeddingFactory(user_context=user)
        wedding2 = WeddingFactory(user_context=user)
        now = timezone.now() + timedelta(days=2)
        EventFactory(
            wedding=wedding1,
            start_time=now,
            end_time=now + timedelta(hours=2),
            event_type=Event.TypeChoices.MEETING,
        )

        payload = EventIn(
            wedding=wedding2.uuid,
            title="Reunião Casamento 2",
            event_type=Event.TypeChoices.MEETING,
            start_time=now + timedelta(hours=1),
            end_time=now + timedelta(hours=3),
            force_overlap=False,
        )

        with tenant_context(user.company):
            created = EventService.create(payload)
        assert created.uuid is not None


@pytest.mark.django_db
class TestEventServiceUpdate:
    """Testes de atualização de eventos via EventService."""

    def test_update_event_allows_past_start_time(self, user: Any) -> None:
        """BR-VAL02: edição permite data passada para correção histórica."""
        wedding = WeddingFactory(user_context=user)
        event = EventFactory(wedding=wedding)
        past_start_time = timezone.now() - timedelta(days=1)

        with tenant_context(user.company):
            updated = EventService.update(
                event,
                EventPatchIn.model_construct(start_time=past_start_time),
            )

        assert updated.start_time == past_start_time

    def test_update_event_title(self, user: Any) -> None:
        """Atualização de título é permitida."""
        wedding = WeddingFactory(user_context=user)
        event = EventFactory(wedding=wedding, title="Título Antigo")

        with tenant_context(user.company):
            updated = EventService.update(
                event, EventPatchIn.model_construct(title="Título Novo")
            )

        assert updated.title == "Título Novo"

    def test_update_event_cannot_change_wedding(self, user: Any) -> None:
        """Wedding é bloqueado no update."""
        wedding1 = WeddingFactory(user_context=user)
        wedding2 = WeddingFactory(user_context=user)
        event = EventFactory(wedding=wedding1)

        with tenant_context(user.company):
            updated = EventService.update(
                event, EventPatchIn.model_construct(wedding=wedding2.uuid)
            )

        assert updated.wedding == wedding1

    def test_update_event_toggle_reminder(self, user: Any) -> None:
        """Habilitar/desabilitar lembrete é permitido."""
        wedding = WeddingFactory(user_context=user)
        event = EventFactory(wedding=wedding, reminder_enabled=False)

        with tenant_context(user.company):
            updated = EventService.update(
                event, EventPatchIn.model_construct(reminder_enabled=True)
            )

            assert updated.reminder_enabled is True

            disabled = EventService.update(
                updated, EventPatchIn.model_construct(reminder_enabled=False)
            )

        assert disabled.reminder_enabled is False

    def test_update_cannot_change_event_type_to_payment(self, user: Any) -> None:
        """BR-S01: Não pode alterar event_type de um evento para PAYMENT."""
        wedding = WeddingFactory(user_context=user)
        event = EventFactory(
            wedding=wedding,
            event_type=Event.TypeChoices.MEETING,
            title="Reunião Normal",
        )

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                EventService.update(
                    event,
                    EventPatchIn.model_construct(event_type=Event.TypeChoices.PAYMENT),
                )

        assert exc_info.value.code == "payment_event_readonly"

    def test_update_payment_event_blocked(self, user: Any) -> None:
        """BR-S01: Eventos PAYMENT não podem ser editados manualmente."""
        wedding = WeddingFactory(user_context=user)
        event = EventFactory(
            wedding=wedding,
            event_type=Event.TypeChoices.PAYMENT,
            title="Pagamento: Buffet - Parcela 1/3",
        )

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                EventService.update(
                    event,
                    EventPatchIn.model_construct(title="Novo título"),
                )

        assert exc_info.value.code == "payment_event_readonly"

    def test_update_payment_event_all_fields_blocked(self, user: Any) -> None:
        """BR-S01: Nenhum campo de evento PAYMENT pode ser alterado."""
        wedding = WeddingFactory(user_context=user)
        event = EventFactory(
            wedding=wedding,
            event_type=Event.TypeChoices.PAYMENT,
            title="Pagamento: Decoração - Parcela 2/5",
        )

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation):
                EventService.update(
                    event,
                    EventPatchIn.model_construct(
                        start_time=timezone.now() + timedelta(days=10)
                    ),
                )

    def test_update_non_payment_event_allowed(self, user: Any) -> None:
        """Eventos não-PAYMENT podem ser editados normalmente."""
        wedding = WeddingFactory(user_context=user)
        event = EventFactory(
            wedding=wedding,
            event_type=Event.TypeChoices.MEETING,
            title="Reunião com Buffet",
        )

        with tenant_context(user.company):
            updated = EventService.update(
                event,
                EventPatchIn.model_construct(title="Reunião com Buffet Atualizada"),
            )

        assert updated.title == "Reunião com Buffet Atualizada"

    def test_update_event_cross_tenant(self, user: Any) -> None:
        """Evento de outro tenant não pode ser atualizado."""
        other_user = UserFactory()
        other_wedding = WeddingFactory(user_context=other_user)
        other_event = EventFactory(wedding=other_wedding)

        with tenant_context(user.company):
            with pytest.raises(ObjectNotFoundError):
                EventService.update(
                    other_event,
                    EventPatchIn.model_construct(title="Hack"),
                )

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_update_event_fails_without_context(self, user: Any) -> None:
        """Fora de tenant_context, update() levanta ObjectNotFoundError."""
        wedding = WeddingFactory(user_context=user)
        event = EventFactory(wedding=wedding)

        with pytest.raises(ObjectNotFoundError):
            EventService.update(
                event, EventPatchIn.model_construct(title="Sem Contexto")
            )

    def test_update_event_persists_with_update_fields(
        self, user: Any, mocker: Any
    ) -> None:
        """Verifica que update() persiste cirurgicamente apenas campos alterados."""
        wedding = WeddingFactory(user_context=user)
        event = EventFactory(
            wedding=wedding, title="Título Inicial", location="Local A"
        )
        spy_save = mocker.spy(event, "save")

        with tenant_context(user.company):
            updated = EventService.update(
                event,
                EventPatchIn(title="Título Atualizado", location="Local B"),
            )

        assert updated.title == "Título Atualizado"
        assert updated.location == "Local B"
        spy_save.assert_called_once()
        _, kwargs = spy_save.call_args
        assert "update_fields" in kwargs
        assert set(kwargs["update_fields"]) == {"title", "location", "updated_at"}

    def test_update_event_validation_error_converted_to_business_rule_violation(
        self, user: Any
    ) -> None:
        """Verifica que ValidationError do modelo é convertido em
        BusinessRuleViolation."""
        wedding = WeddingFactory(user_context=user)
        now = timezone.now()
        event = EventFactory(
            wedding=wedding,
            start_time=now + timedelta(days=10),
            end_time=now + timedelta(days=10, hours=2),
        )

        # Passar end_time anterior ao start_time existente no banco
        invalid_end_time = now + timedelta(days=5)

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                EventService.update(
                    event,
                    EventPatchIn(end_time=invalid_end_time),
                )

        assert exc_info.value.code == "event_update_validation_error"
        assert "A hora de término não pode ser anterior à hora de início" in str(
            exc_info.value.detail
        )

    def test_update_event_overlap_blocked_when_force_overlap_false(
        self, user: Any
    ) -> None:
        """Edição com sobreposição em outro evento é bloqueada."""
        wedding = WeddingFactory(user_context=user)
        now = timezone.now() + timedelta(days=3)
        EventFactory(
            wedding=wedding,
            start_time=now,
            end_time=now + timedelta(hours=2),
            event_type=Event.TypeChoices.MEETING,
        )
        event2 = EventFactory(
            wedding=wedding,
            start_time=now + timedelta(hours=5),
            end_time=now + timedelta(hours=7),
            event_type=Event.TypeChoices.MEETING,
        )

        payload = EventPatchIn(
            start_time=now + timedelta(hours=1),
            end_time=now + timedelta(hours=3),
            force_overlap=False,
        )

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                EventService.update(event2, payload)

        assert exc_info.value.code == "event_schedule_conflict"
        assert exc_info.value.status_code == 422
        assert "Existe outro compromisso agendado" in exc_info.value.detail

    def test_update_event_overlap_allowed_when_force_overlap_true(
        self, user: Any
    ) -> None:
        """Edição com sobreposição é permitida quando force_overlap=True."""
        wedding = WeddingFactory(user_context=user)
        now = timezone.now() + timedelta(days=3)
        EventFactory(
            wedding=wedding,
            start_time=now,
            end_time=now + timedelta(hours=2),
            event_type=Event.TypeChoices.MEETING,
        )
        event2 = EventFactory(
            wedding=wedding,
            start_time=now + timedelta(hours=5),
            end_time=now + timedelta(hours=7),
            event_type=Event.TypeChoices.MEETING,
        )

        payload = EventPatchIn(
            start_time=now + timedelta(hours=1),
            end_time=now + timedelta(hours=3),
            force_overlap=True,
        )

        with tenant_context(user.company):
            updated = EventService.update(event2, payload)
        assert updated.start_time == now + timedelta(hours=1)

    def test_update_event_does_not_conflict_with_itself(self, user: Any) -> None:
        """Edição do próprio evento não causa falso conflito de overlap."""
        wedding = WeddingFactory(user_context=user)
        now = timezone.now() + timedelta(days=3)
        event = EventFactory(
            wedding=wedding,
            start_time=now,
            end_time=now + timedelta(hours=2),
            event_type=Event.TypeChoices.MEETING,
        )

        payload = EventPatchIn(title="Novo Título Sem Conflito", force_overlap=False)
        with tenant_context(user.company):
            updated = EventService.update(event, payload)
        assert updated.title == "Novo Título Sem Conflito"


@pytest.mark.django_db
class TestEventServiceDelete:
    """Testes de deleção de eventos via EventService."""

    def test_delete_event_success(self, user: Any) -> None:
        """Deleção de evento sem dependências é permitida."""
        wedding = WeddingFactory(user_context=user)
        event = EventFactory(wedding=wedding)

        with tenant_context(user.company):
            EventService.delete(instance=event)
            assert Event.objects.filter(uuid=event.uuid).count() == 0

    def test_delete_payment_event_blocked(self, user: Any) -> None:
        """BR-S01: Eventos PAYMENT não podem ser deletados manualmente."""
        wedding = WeddingFactory(user_context=user)
        event = EventFactory(
            wedding=wedding,
            event_type=Event.TypeChoices.PAYMENT,
            title="Pagamento: Buffet - Parcela 1/3",
        )

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                EventService.delete(instance=event)

            assert exc_info.value.code == "payment_event_readonly"
            assert Event.objects.filter(uuid=event.uuid).exists()

    def test_delete_non_payment_event_allowed(self, user: Any) -> None:
        """Eventos não-PAYMENT podem ser deletados normalmente."""
        wedding = WeddingFactory(user_context=user)
        event = EventFactory(
            wedding=wedding,
            event_type=Event.TypeChoices.MEETING,
        )

        with tenant_context(user.company):
            EventService.delete(instance=event)
            assert Event.objects.filter(uuid=event.uuid).count() == 0

    def test_delete_event_cross_tenant(self, user: Any) -> None:
        """Evento de outro tenant não pode ser deletado."""
        other_user = UserFactory()
        other_wedding = WeddingFactory(user_context=other_user)
        other_event = EventFactory(wedding=other_wedding)

        with tenant_context(user.company):
            with pytest.raises(ObjectNotFoundError):
                EventService.delete(instance=other_event)

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_delete_event_fails_without_context(self, user: Any) -> None:
        """Fora de tenant_context, delete() levanta ObjectNotFoundError."""
        wedding = WeddingFactory(user_context=user)
        event = EventFactory(wedding=wedding)

        with pytest.raises(ObjectNotFoundError):
            EventService.delete(instance=event)


@pytest.mark.django_db
class TestEventServiceRecurrence:
    """Testes de materialização atômica de eventos recorrentes (BR-S02)."""

    @pytest.mark.parametrize(
        ("rule", "expected_days"),
        [
            (Event.RecurrenceChoices.WEEKLY, 7),
            (Event.RecurrenceChoices.BIWEEKLY, 14),
            (Event.RecurrenceChoices.MONTHLY, 30),
        ],
    )
    def test_create_recurring_events_materializes_occurrences(
        self, user: Any, rule: str, expected_days: int
    ) -> None:
        """Cria evento base + ocorrências com deslocamento exato de start e end."""
        wedding = WeddingFactory(user_context=user)
        base_start = timezone.now() + timedelta(days=5)
        base_end = base_start + timedelta(hours=1)

        with tenant_context(user.company):
            base_event = EventService.create(
                EventIn(
                    wedding=wedding.uuid,
                    title="Reunião de alinhamento",
                    event_type=Event.TypeChoices.MEETING,
                    start_time=base_start,
                    end_time=base_end,
                    recurrence_rule=rule,
                    recurrence_count=3,
                ),
            )
            events = list(Event.objects.filter(wedding=wedding).order_by("start_time"))

        assert len(events) == 3
        assert events[0].uuid == base_event.uuid
        for idx, event in enumerate(events):
            assert event.start_time == base_start + timedelta(days=expected_days * idx)
            assert event.end_time == base_end + timedelta(days=expected_days * idx)

    def test_create_recurring_conflict_rolls_back_all_occurrences(
        self, user: Any
    ) -> None:
        """Conflito em ocorrência futura desfaz toda a série atomicamente."""
        wedding = WeddingFactory(user_context=user)
        base_start = timezone.now() + timedelta(days=10)
        base_end = base_start + timedelta(hours=2)

        EventFactory(
            wedding=wedding,
            start_time=base_start + timedelta(days=7),
            end_time=base_end + timedelta(days=7),
            event_type=Event.TypeChoices.VISIT,
        )

        with tenant_context(user.company):
            with pytest.raises(BusinessRuleViolation) as exc_info:
                EventService.create(
                    EventIn(
                        wedding=wedding.uuid,
                        title="Reunião semanal",
                        event_type=Event.TypeChoices.MEETING,
                        start_time=base_start,
                        end_time=base_end,
                        recurrence_rule=Event.RecurrenceChoices.WEEKLY,
                        recurrence_count=3,
                        force_overlap=False,
                    ),
                )
            remaining = Event.objects.filter(wedding=wedding).count()

        assert exc_info.value.code == "event_schedule_conflict"
        assert remaining == 1

    def test_create_recurring_with_force_overlap_allows_all_occurrences(
        self, user: Any
    ) -> None:
        """force_overlap=True permite criar série mesmo com conflito futuro."""
        wedding = WeddingFactory(user_context=user)
        base_start = timezone.now() + timedelta(days=10)
        base_end = base_start + timedelta(hours=2)

        EventFactory(
            wedding=wedding,
            start_time=base_start + timedelta(days=7),
            end_time=base_end + timedelta(days=7),
            event_type=Event.TypeChoices.VISIT,
        )

        with tenant_context(user.company):
            EventService.create(
                EventIn(
                    wedding=wedding.uuid,
                    title="Reunião semanal",
                    event_type=Event.TypeChoices.MEETING,
                    start_time=base_start,
                    end_time=base_end,
                    recurrence_rule=Event.RecurrenceChoices.WEEKLY,
                    recurrence_count=3,
                    force_overlap=True,
                ),
            )
            total = Event.objects.filter(wedding=wedding).count()

        assert total == 4


@pytest.mark.django_db
class TestEventServiceReminders:
    """Testes de idempotência e reset de lembretes de eventos."""

    def test_notify_upcoming_events_is_idempotent_and_isolated(
        self, user: Any, mocker: Any
    ) -> None:
        """Notifica apenas uma vez eventos na janela de 24h com reminder_enabled=True."""
        mock_send = mocker.patch(
            "apps.scheduler.services.events.send_notification_async"
        )
        now = timezone.now()
        wedding = WeddingFactory(user_context=user)
        other_user = UserFactory()
        other_wedding = WeddingFactory(user_context=other_user)

        target_event = EventFactory(
            wedding=wedding,
            title="Degustação Final",
            start_time=now + timedelta(hours=4),
            reminder_enabled=True,
            reminder_sent_at=None,
        )
        EventFactory(
            wedding=wedding,
            start_time=now + timedelta(hours=4),
            reminder_enabled=False,
        )
        EventFactory(
            wedding=wedding,
            start_time=now + timedelta(hours=48),
            reminder_enabled=True,
        )
        EventFactory(
            wedding=other_wedding,
            start_time=now + timedelta(hours=4),
            reminder_enabled=True,
        )

        first_count = EventService.notify_upcoming_events(
            company=user.company, window_hours=24, now=now
        )
        second_count = EventService.notify_upcoming_events(
            company=user.company, window_hours=24, now=now
        )

        assert first_count == 1
        assert second_count == 0
        mock_send.assert_called_once()
        assert mock_send.call_args.kwargs["notification_type"] == "EVENT_REMINDER"
        assert mock_send.call_args.kwargs["target_type"] == "event"
        assert mock_send.call_args.kwargs["target_id"] == target_event.uuid
        target_event.refresh_from_db()
        assert target_event.reminder_sent_at is not None

    def test_notify_upcoming_events_without_company_uses_bypass(
        self, user: Any, mocker: Any
    ) -> None:
        """Sem company informada, varre todas as empresas ativas sob tenant_bypass."""
        mock_send = mocker.patch(
            "apps.scheduler.services.events.send_notification_async"
        )
        now = timezone.now()
        wedding_a = WeddingFactory(user_context=user)
        user_b = UserFactory()
        wedding_b = WeddingFactory(user_context=user_b)

        EventFactory(
            wedding=wedding_a,
            title="Evento A",
            start_time=now + timedelta(hours=3),
            reminder_enabled=True,
            reminder_sent_at=None,
        )
        EventFactory(
            wedding=wedding_b,
            title="Evento B",
            start_time=now + timedelta(hours=5),
            reminder_enabled=True,
            reminder_sent_at=None,
        )

        count = EventService.notify_upcoming_events(
            company=None, window_hours=24, now=now
        )
        assert count == 2
        assert mock_send.call_count == 2

    def test_reschedule_resets_reminder_sent_at(self, user: Any) -> None:
        """Alterar start_time limpa reminder_sent_at no banco."""
        wedding = WeddingFactory(user_context=user)
        new_start = timezone.now() + timedelta(days=2)
        event = EventFactory(
            wedding=wedding,
            start_time=timezone.now() + timedelta(hours=5),
            reminder_enabled=True,
            reminder_sent_at=timezone.now(),
        )

        with tenant_context(user.company):
            EventService.update(
                event,
                EventPatchIn(
                    start_time=new_start, end_time=new_start + timedelta(hours=1)
                ),
            )

        event.refresh_from_db()
        assert event.reminder_sent_at is None

    def test_update_reminder_minutes_resets_reminder_sent_at(self, user: Any) -> None:
        """Alterar reminder_minutes_before com lembrete ativo limpa reminder_sent_at."""
        wedding = WeddingFactory(user_context=user)
        event = EventFactory(
            wedding=wedding,
            start_time=timezone.now() + timedelta(hours=5),
            reminder_enabled=True,
            reminder_minutes_before=60,
            reminder_sent_at=timezone.now(),
        )

        with tenant_context(user.company):
            EventService.update(
                event,
                EventPatchIn(reminder_minutes_before=120),
            )

        event.refresh_from_db()
        assert event.reminder_sent_at is None
