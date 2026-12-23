from datetime import timedelta
from decimal import Decimal
from typing import Any, cast
from unittest.mock import patch

import pytest
from django.utils import timezone

from apps.clients.models import Client
from apps.clients.tests.factories import ClientFactory
from apps.core.exceptions import (
    BusinessRuleViolation,
    DomainIntegrityError,
    ObjectNotFoundError,
)
from apps.finances.models import Budget, BudgetCategory
from apps.finances.tests.factories import (
    BudgetFactory,
)
from apps.logistics.tests.factories import ContractFactory
from apps.scheduler.models import Event
from apps.tenants.context import tenant_context
from apps.tenants.exceptions import TenantContextMissingError
from apps.tenants.models import Company
from apps.users.models import User
from apps.users.tests.factories import UserFactory as _UserFactory
from apps.weddings.models import Wedding, WeddingClient
from apps.weddings.schemas import (
    PlannerContractIn,
    WeddingIn,
    WeddingPatchIn,
    WeddingProposalIn,
)
from apps.weddings.services import (
    WeddingService,
    add_wedding_participant,
    remove_wedding_participant,
)
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def UserFactory(*args: Any, **kwargs: Any) -> User:
    return cast(User, _UserFactory(*args, **kwargs))


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


@pytest.mark.django_db
class TestWeddingService:
    """Testes de mutação do WeddingService (create, update, delete)."""

    def test_update_wedding_with_premature_completion_raises_business_rule_violation(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """update() tentando concluir casamento futuro levanta BusinessRuleViolation."""
        future_date = timezone.now().date() + timedelta(days=30)
        wedding = WeddingFactory(company=user.company, date=future_date)

        with pytest.raises(
            BusinessRuleViolation, match="Não pode marcar como CONCLUÍDO antes da data"
        ):
            WeddingService.update(
                instance=wedding,
                payload=WeddingPatchIn.model_validate(
                    {"status": Wedding.StatusChoices.COMPLETED}
                ),
            )

    def test_update_wedding_delegates_valid_status_transition(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """update() delega transição de status válida para a entidade."""
        wedding = WeddingFactory(company=user.company)

        updated = WeddingService.update(
            instance=wedding,
            payload=WeddingPatchIn.model_validate(
                {"status": Wedding.StatusChoices.CANCELED}
            ),
        )

        assert updated.status == Wedding.StatusChoices.CANCELED

    def test_create_wedding_does_not_create_financial_data_eagerly(
        self, user: Any, wedding_payload: dict[str, Any], tenant_ctx: Company
    ) -> None:
        """
        Com lazy loading ativo, criar casamento NÃO deve criar Budget/Categorias.
        """
        # Setup: inclui campo legado para garantir que seja ignorado com segurança
        wedding_payload["total_estimated"] = Decimal("75000.50")

        # Execução
        wedding = WeddingService.create(payload=WeddingIn(**wedding_payload))

        # Asserções: Wedding criado
        assert Wedding.objects.count() == 1
        assert wedding.company == user.company
        assert wedding.bride_name == wedding_payload["bride_name"]
        assert wedding.status == Wedding.StatusChoices.IN_PROGRESS

        # Asserções: camada financeira fica vazia até chamada lazy
        assert Budget.objects.count() == 0
        assert BudgetCategory.objects.count() == 0

    def test_create_wedding_without_context_raises(
        self, wedding_payload: dict[str, Any]
    ) -> None:
        """create() fora de tenant_context falha ruidosamente."""
        with pytest.raises(TenantContextMissingError):
            WeddingService.create(payload=WeddingIn(**wedding_payload))

    def test_update_wedding_ignores_budget_field(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """
        ADR-006: Garante que o update do casamento é isolado e não
        tenta (ou falha) ao receber campos financeiros.
        """
        wedding = WeddingFactory(company=user.company, bride_name="Antiga")
        initial_value = Decimal("50000.00")
        BudgetFactory(wedding=wedding, total_estimated=initial_value)

        update_data = {
            "bride_name": "Nova Maria",
            "total_estimated": Decimal("999999.99"),  # Campo "intruso"
        }

        # Execução
        updated_wedding = WeddingService.update(
            instance=wedding,
            payload=WeddingPatchIn.model_validate(update_data),
        )

        # Asserção
        assert updated_wedding.bride_name == "Nova Maria"

        budget = Budget.objects.get(wedding=updated_wedding)
        assert budget.total_estimated == initial_value

    def test_update_wedding_cross_tenant(self, user: Any, tenant_ctx: Company) -> None:
        """Casamento de outro tenant não pode ser atualizado."""
        other_user = UserFactory()
        other_wedding = WeddingFactory(company=other_user.company)

        with pytest.raises(ObjectNotFoundError):
            WeddingService.update(
                instance=other_wedding,
                payload=WeddingPatchIn.model_validate({"bride_name": "Hack"}),
            )

    def test_update_wedding_without_context_raises_404(self, user: Any) -> None:
        """update() fora de tenant_context falha fechado com ObjectNotFoundError."""
        wedding = WeddingFactory(company=user.company)

        with pytest.raises(ObjectNotFoundError):
            WeddingService.update(
                instance=wedding,
                payload=WeddingPatchIn.model_validate({"bride_name": "Sem Contexto"}),
            )

    def test_update_wedding_status_canceled_enqueues_task(
        self, user: Any, tenant_ctx: Company, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Atualizar status para CANCELED via update() enfileira tarefa."""
        from unittest.mock import MagicMock

        wedding = WeddingFactory(
            company=user.company, status=Wedding.StatusChoices.IN_PROGRESS
        )
        mock_task = MagicMock()
        monkeypatch.setattr("apps.weddings.tasks.on_wedding_canceled_task", mock_task)
        monkeypatch.setattr("django.db.transaction.on_commit", lambda fn: fn())

        updated = WeddingService.update(
            instance=wedding,
            payload=WeddingPatchIn.model_validate(
                {"status": Wedding.StatusChoices.CANCELED}
            ),
        )

        assert updated.status == Wedding.StatusChoices.CANCELED
        mock_task.enqueue.assert_called_once_with(user.company.id, str(wedding.uuid))

    def test_create_wedding_fail_fast_schema_validation_error(
        self, user: Any, wedding_payload: dict[str, Any], tenant_ctx: Company
    ) -> None:
        """
        Nível 1 (Pydantic Fail Fast): Garante que dados sintáticos inválidos são
        rejeitados na instanciação do Schema antes de tocar no Service ou banco.
        """
        from pydantic import ValidationError as PydanticValidationError

        wedding_payload["bride_name"] = ""

        with pytest.raises(PydanticValidationError):
            WeddingIn(**wedding_payload)

        assert Wedding.objects.count() == 0
        assert Budget.objects.count() == 0
        assert BudgetCategory.objects.count() == 0

    def test_wedding_service_complete_success(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """Caso de uso: complete() conclui casamento que já ocorreu ou ocorre hoje."""
        today = timezone.now().date()
        wedding = WeddingFactory(company=user.company, date=today)

        completed = WeddingService.complete(instance=wedding)

        assert completed.status == Wedding.StatusChoices.COMPLETED
        assert completed.is_completed is True

    def test_wedding_service_complete_premature_fails(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """Caso de uso: complete() rejeita conclusão precoce
        com BusinessRuleViolation.
        """
        future_date = timezone.now().date() + timedelta(days=10)
        wedding = WeddingFactory(company=user.company, date=future_date)

        with pytest.raises(
            BusinessRuleViolation, match="Não pode marcar como CONCLUÍDO antes da data"
        ):
            WeddingService.complete(instance=wedding)

    def test_wedding_service_complete_without_context_raises_404(
        self, user: Any
    ) -> None:
        """complete() fora de tenant_context falha fechado com ObjectNotFoundError."""
        wedding = WeddingFactory(company=user.company, date=timezone.now().date())

        with pytest.raises(ObjectNotFoundError):
            WeddingService.complete(instance=wedding)

    def test_wedding_service_cancel_success(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """Caso de uso: cancel() cancela casamento em andamento."""
        wedding = WeddingFactory(company=user.company)

        canceled = WeddingService.cancel(instance=wedding)

        assert canceled.status == Wedding.StatusChoices.CANCELED

    def test_wedding_service_cancel_without_context_raises_404(self, user: Any) -> None:
        """cancel() fora de tenant_context falha fechado com ObjectNotFoundError."""
        wedding = WeddingFactory(company=user.company)

        with pytest.raises(ObjectNotFoundError):
            WeddingService.cancel(instance=wedding)

    def test_wedding_service_cancel_validation_error(
        self, user: Any, tenant_ctx: Company, mocker: Any
    ) -> None:
        """cancel() propagando DjangoValidationError como BusinessRuleViolation."""
        from django.core.exceptions import ValidationError as DjangoValidationError

        wedding = WeddingFactory(company=user.company)
        mocker.patch.object(
            wedding, "save", side_effect=DjangoValidationError("Simulated cancel error")
        )
        with pytest.raises(BusinessRuleViolation) as exc_info:
            WeddingService.cancel(instance=wedding)
        assert exc_info.value.code == "wedding_validation_error"

    def test_wedding_service_reopen_success(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """
        Caso de uso: reopen() reabre casamento cancelado voltando a IN_PROGRESS.
        """
        wedding = WeddingFactory(
            company=user.company, status=Wedding.StatusChoices.CANCELED
        )

        reopened = WeddingService.reopen(instance=wedding)

        assert reopened.status == Wedding.StatusChoices.IN_PROGRESS

    def test_wedding_service_reopen_invalid_status_raises(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """Caso de uso: reopen() rejeita reabrir casamento concluído."""
        wedding = WeddingFactory(
            company=user.company,
            date=timezone.now().date(),
            status=Wedding.StatusChoices.COMPLETED,
        )

        with pytest.raises(BusinessRuleViolation) as exc_info:
            WeddingService.reopen(instance=wedding)
        assert exc_info.value.code == "wedding_invalid_status_transition"

    def test_wedding_service_reopen_cross_tenant_raises(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """
        reopen() com casamento de outro tenant levanta ObjectNotFoundError.
        """
        other_user = UserFactory()
        other_wedding = WeddingFactory(
            company=other_user.company, status=Wedding.StatusChoices.CANCELED
        )

        with pytest.raises(ObjectNotFoundError):
            WeddingService.reopen(instance=other_wedding)

    def test_wedding_service_reopen_without_context_raises_404(self, user: Any) -> None:
        """reopen() fora de tenant_context falha fechado com ObjectNotFoundError."""
        wedding = WeddingFactory(
            company=user.company, status=Wedding.StatusChoices.CANCELED
        )

        with pytest.raises(ObjectNotFoundError):
            WeddingService.reopen(instance=wedding)

    def test_wedding_service_reopen_validation_error(
        self, user: Any, tenant_ctx: Company, mocker: Any
    ) -> None:
        """reopen() propagando DjangoValidationError como BusinessRuleViolation."""
        from django.core.exceptions import ValidationError as DjangoValidationError

        wedding = WeddingFactory(
            company=user.company, status=Wedding.StatusChoices.CANCELED
        )
        mocker.patch.object(
            wedding, "save", side_effect=DjangoValidationError("Simulated reopen error")
        )
        with pytest.raises(BusinessRuleViolation) as exc_info:
            WeddingService.reopen(instance=wedding)
        assert exc_info.value.code == "wedding_validation_error"

    def test_wedding_service_update_validation_error(
        self, user: Any, tenant_ctx: Company, mocker: Any
    ) -> None:
        """update() propagando DjangoValidationError como BusinessRuleViolation."""
        from django.core.exceptions import ValidationError as DjangoValidationError

        wedding = WeddingFactory(company=user.company)
        mocker.patch.object(
            wedding, "save", side_effect=DjangoValidationError("Simulated update error")
        )
        with pytest.raises(BusinessRuleViolation) as exc_info:
            WeddingService.update(
                instance=wedding,
                payload=WeddingPatchIn.model_validate({"location": "Novo Local"}),
            )
        assert exc_info.value.code == "wedding_validation_error"

    def test_on_wedding_canceled_task_success(self, user: Any) -> None:
        """Valida execução da task assíncrona pós-cancelamento."""
        from apps.weddings.tasks import on_wedding_canceled_task

        wedding = WeddingFactory(company=user.company)
        on_wedding_canceled_task.func(user.company.id, str(wedding.uuid))
        on_wedding_canceled_task.func(
            user.company.id, "00000000-0000-0000-0000-000000000000"
        )

    def test_create_wedding_fail_with_invalid_date(
        self, user: Any, wedding_payload: dict[str, Any], tenant_ctx: Company
    ) -> None:
        """
        Cenário 2.1: Garante que uma data passada ou inválida também trava a criação.
        """
        wedding_payload["date"] = timezone.now().date() - timedelta(days=1)

        with pytest.raises(BusinessRuleViolation, match="não pode ser no passado"):
            WeddingService.create(payload=WeddingIn(**wedding_payload))

        assert Wedding.objects.count() == 0

    def test_create_wedding_does_not_call_budget_service(
        self, user: Any, wedding_payload: dict[str, Any], tenant_ctx: Company
    ) -> None:
        """Com lazy loading, create de Wedding não deve acionar BudgetService."""
        with patch(
            "apps.finances.services.budget_service.BudgetService.create"
        ) as mock_budget:
            wedding = WeddingService.create(payload=WeddingIn(**wedding_payload))

        assert wedding.uuid is not None
        assert Wedding.objects.count() == 1
        mock_budget.assert_not_called()
        assert Budget.objects.count() == 0
        assert BudgetCategory.objects.count() == 0

    def test_wedding_service_multitenancy_isolation(
        self, user: Any, wedding_payload: dict[str, Any]
    ) -> None:
        """
        Cenário 4: Garante que dados de diferentes usuários fiquem isolados.
        """
        planner_a = user
        planner_b = UserFactory()

        payload_a = {
            **wedding_payload,
            "bride_name": "Noiva A",
            "total_estimated": 10000,
        }
        payload_b = {
            **wedding_payload,
            "bride_name": "Noiva B",
            "total_estimated": 20000,
        }

        with tenant_context(planner_a.company):
            wedding_a = WeddingService.create(payload=WeddingIn(**payload_a))
        with tenant_context(planner_b.company):
            wedding_b = WeddingService.create(payload=WeddingIn(**payload_b))

        assert wedding_a.company == planner_a.company
        with tenant_context(planner_a.company):
            assert Wedding.objects.count() == 1
            assert Wedding.objects.filter(uuid=wedding_b.uuid).exists() is False
        with tenant_context(planner_b.company):
            assert Wedding.objects.count() == 1

    def test_delete_wedding_protected_by_contracts(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """
        Cenário 6: Impede a deleção de um casamento que possui contratos vinculados.
        """
        wedding = WeddingFactory(company=user.company)
        BudgetFactory(wedding=wedding)
        ContractFactory(wedding=wedding)

        with pytest.raises(
            DomainIntegrityError, match="Não é possível apagar este casamento"
        ):
            WeddingService.delete(instance=wedding)

        assert Wedding.objects.filter(uuid=wedding.uuid).exists()

    def test_delete_wedding_full_clean_cascade(
        self, user: Any, wedding_payload: dict[str, Any], tenant_ctx: Company
    ) -> None:
        """
        Cenário 7: Deleção total (Hard Delete) funciona quando não há travas.
        """
        payload = {**wedding_payload, "total_estimated": Decimal("50000.00")}

        wedding = WeddingService.create(payload=WeddingIn(**payload))

        WeddingService.delete(instance=wedding)

        assert Wedding.objects.count() == 0
        assert Budget.objects.count() == 0
        assert BudgetCategory.objects.count() == 0

    def test_delete_wedding_cross_tenant(self, user: Any, tenant_ctx: Company) -> None:
        """Casamento de outro tenant não pode ser deletado."""
        other_user = UserFactory()
        other_wedding = WeddingFactory(company=other_user.company)

        with pytest.raises(ObjectNotFoundError):
            WeddingService.delete(instance=other_wedding)

    def test_delete_wedding_without_context_raises_404(self, user: Any) -> None:
        """delete() fora de tenant_context falha fechado com ObjectNotFoundError."""
        wedding = WeddingFactory(company=user.company)

        with pytest.raises(ObjectNotFoundError):
            WeddingService.delete(instance=wedding)


@pytest.mark.django_db
class TestWeddingTemplateApplication:
    """Testes de aplicação de templates de cronograma na criação do casamento."""

    def test_create_wedding_with_religious_12m_template(
        self, user: Any, wedding_payload: dict[str, Any], tenant_ctx: Company
    ) -> None:
        """Template 'religious_12m' gera eventos com offset antes da data."""
        wedding_payload["template"] = "religious_12m"

        wedding = WeddingService.create(payload=WeddingIn(**wedding_payload))

        events = Event.objects.for_wedding(wedding).order_by("start_time")
        assert len(events) == 10

        first_event = events.first()
        assert first_event is not None
        assert first_event.title == "Definir local da cerimônia"
        assert first_event.event_type == Event.TypeChoices.MEETING
        assert first_event.start_time.date() == wedding.date - timedelta(days=365)

        last_event = events.last()
        assert last_event is not None
        assert last_event.title == "Reunião final com fornecedores"
        assert last_event.start_time.date() == wedding.date - timedelta(days=7)

    def test_create_wedding_with_beach_6m_template(
        self, user: Any, wedding_payload: dict[str, Any], tenant_ctx: Company
    ) -> None:
        """Template 'beach_6m' gera eventos corretamente."""
        wedding_payload["template"] = "beach_6m"

        wedding = WeddingService.create(payload=WeddingIn(**wedding_payload))

        events = Event.objects.for_wedding(wedding)
        assert len(events) == 8
        assert all(e.company == user.company for e in events)
        assert all(e.wedding == wedding for e in events)

    def test_create_wedding_with_civil_buffet_3m_template(
        self, user: Any, wedding_payload: dict[str, Any], tenant_ctx: Company
    ) -> None:
        """Template 'civil_buffet_3m' gera eventos corretamente."""
        wedding_payload["template"] = "civil_buffet_3m"

        wedding = WeddingService.create(payload=WeddingIn(**wedding_payload))

        events = Event.objects.for_wedding(wedding)
        assert len(events) == 7

    def test_create_wedding_with_no_template(
        self, user: Any, wedding_payload: dict[str, Any], tenant_ctx: Company
    ) -> None:
        """Sem template, nenhum evento é criado."""
        wedding_payload.pop("template", None)

        wedding = WeddingService.create(payload=WeddingIn(**wedding_payload))

        events = Event.objects.for_wedding(wedding)
        assert events.count() == 0

    def test_create_wedding_with_none_template_value(
        self, user: Any, wedding_payload: dict[str, Any], tenant_ctx: Company
    ) -> None:
        """Template=None não gera eventos."""
        wedding_payload["template"] = None

        wedding = WeddingService.create(payload=WeddingIn(**wedding_payload))

        events = Event.objects.for_wedding(wedding)
        assert events.count() == 0

    def test_create_wedding_with_invalid_template_raises(
        self, user: Any, wedding_payload: dict[str, Any], tenant_ctx: Company
    ) -> None:
        """Template inválido levanta BusinessRuleViolation."""
        wedding_payload["template"] = "nonexistent_template"

        with pytest.raises(BusinessRuleViolation) as exc_info:
            WeddingService.create(payload=WeddingIn(**wedding_payload))

        assert "nonexistent_template" in str(exc_info.value.detail)
        assert exc_info.value.code == "template_not_found"
        assert Wedding.objects.count() == 0

    def test_create_wedding_enqueues_checklist_generation(
        self,
        user: Any,
        wedding_payload: dict[str, Any],
        django_capture_on_commit_callbacks: Any,
        tenant_ctx: Company,
    ) -> None:
        """WeddingService.create enfileira geração de checklist pós-commit."""
        from apps.scheduler.models import ChecklistItem
        from apps.scheduler.services.templates import CHECKLIST_TEMPLATES

        wedding_payload["template"] = "beach_6m"

        with django_capture_on_commit_callbacks(execute=True):
            wedding = WeddingService.create(payload=WeddingIn(**wedding_payload))

        assert ChecklistItem.objects.filter(wedding=wedding).count() == len(
            CHECKLIST_TEMPLATES["beach_6m"]
        )

    def test_template_events_are_correctly_offset(
        self, user: Any, wedding_payload: dict[str, Any], tenant_ctx: Company
    ) -> None:
        """Cada evento tem offset_days correto em relação à data do casamento."""
        wedding_payload["date"] = timezone.now().date() + timedelta(days=200)
        wedding_payload["template"] = "religious_12m"

        wedding = WeddingService.create(payload=WeddingIn(**wedding_payload))

        events = Event.objects.for_wedding(wedding).order_by("start_time")
        offsets = [365, 330, 300, 270, 240, 180, 150, 90, 30, 7]

        for event, offset in zip(events, offsets, strict=True):
            expected_date = wedding.date - timedelta(days=offset)
            assert event.start_time.date() == expected_date

    def test_template_does_not_mutate_shared_data(
        self, user: Any, wedding_payload: dict[str, Any], tenant_ctx: Company
    ) -> None:
        """Aplicar o mesmo template duas vezes não corrompe os dados."""
        wedding_payload["template"] = "beach_6m"

        wedding1 = WeddingService.create(payload=WeddingIn(**wedding_payload))
        wedding2 = WeddingService.create(payload=WeddingIn(**wedding_payload))

        events1 = Event.objects.for_wedding(wedding1).count()
        events2 = Event.objects.for_wedding(wedding2).count()

        assert events1 == 8
        assert events2 == 8


@pytest.mark.django_db
class TestWeddingProposalAndPlanningLifecycle:
    """Testes de ciclo de vida de propostas, clientes e conversão para planejamento."""

    def test_create_wedding_proposal_creates_client_and_wedding_client(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        future_date = timezone.now().date() + timedelta(days=120)
        payload = WeddingProposalIn(
            groom_name="Rodrigo",
            bride_name="Juliana",
            date=future_date,
            location="Espaço Villa",
            expected_guests=150,
            client_name="Rodrigo Silva",
            client_cpf="123.456.789-10",
            client_email="rodrigo@example.com",
            client_phone="11977778888",
        )

        wedding = WeddingService.create_wedding_proposal(payload=payload)
        assert wedding.status == Wedding.StatusChoices.PROPOSAL

        client = Client.objects.filter(cpf="123.456.789-10").first()
        assert client is not None
        assert client.name == "Rodrigo Silva"

        participant = WeddingClient.objects.filter(
            wedding=wedding, client=client
        ).first()
        assert participant is not None
        assert participant.is_primary_signatory is True
        assert participant.role == WeddingClient.RoleChoices.FINANCIAL_PAYER
        assert wedding.primary_signatory_client == client

    def test_create_wedding_proposal_without_context_raises(self) -> None:
        """create_proposal() fora de tenant_context falha ruidosamente."""
        future_date = timezone.now().date() + timedelta(days=120)
        payload = WeddingProposalIn(
            groom_name="Rodrigo",
            bride_name="Juliana",
            date=future_date,
            location="Espaço Villa",
        )

        with pytest.raises(TenantContextMissingError):
            WeddingService.create_wedding_proposal(payload=payload)

    def test_convert_wedding_to_planning_success(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        future_date = timezone.now().date() + timedelta(days=180)
        proposal_payload = WeddingProposalIn(
            groom_name="Lucas",
            bride_name="Beatriz",
            date=future_date,
            location="Praia de Toque-Toque",
            expected_guests=100,
        )
        wedding = WeddingService.create_wedding_proposal(payload=proposal_payload)

        contract_payload = PlannerContractIn(
            service_tier="COMPLETA",
            effective_amount=Decimal("12000.00"),
            installments_count=3,
        )
        WeddingService.save_planner_contract(
            wedding=wedding,
            payload=contract_payload,
        )

        activated_wedding = WeddingService.convert_wedding_to_planning(
            wedding_id=wedding.uuid,
        )

        assert activated_wedding.status == Wedding.StatusChoices.PLANNING
        budget = Budget.objects.get(wedding=wedding)
        assert budget.baseline_amount == Decimal("12000.00")

    def test_convert_wedding_to_planning_without_context_raises_404(
        self, user: Any
    ) -> None:
        """convert_wedding_to_planning() fora de contexto falha fechado com 404."""
        wedding = WeddingFactory(
            company=user.company, status=Wedding.StatusChoices.PROPOSAL
        )

        with pytest.raises(ObjectNotFoundError):
            WeddingService.convert_wedding_to_planning(wedding_id=wedding.uuid)

    def test_save_planner_contract_without_context_raises_404(self, user: Any) -> None:
        """save_planner_contract() fora de contexto falha fechado com 404."""
        wedding = WeddingFactory(
            company=user.company, status=Wedding.StatusChoices.PROPOSAL
        )
        payload = PlannerContractIn(
            service_tier="COMPLETA",
            effective_amount=Decimal("5000.00"),
        )

        with pytest.raises(ObjectNotFoundError):
            WeddingService.save_planner_contract(wedding=wedding, payload=payload)

    def test_add_and_remove_wedding_participant_success(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """Vincula e remove participante usando apenas o contexto ativo."""
        wedding = WeddingFactory(company=user.company)
        client = cast(Client, ClientFactory(company=user.company))

        participant = add_wedding_participant(
            wedding_id=wedding.uuid,
            client_id=client.uuid,
            role=WeddingClient.RoleChoices.BRIDE,
            is_primary_signatory=True,
        )
        assert participant.company == user.company
        assert WeddingClient.objects.filter(pk=participant.pk).exists()

        remove_wedding_participant(
            wedding_id=wedding.uuid,
            participant_id=participant.uuid,
        )
        assert not WeddingClient.objects.filter(pk=participant.pk).exists()

    def test_add_wedding_participant_cross_tenant_raises_404(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """Rejeita cliente de outro tenant ao vincular participante."""
        other_user = UserFactory()
        wedding = WeddingFactory(company=user.company)
        other_client = cast(Client, ClientFactory(company=other_user.company))

        with pytest.raises(ObjectNotFoundError):
            add_wedding_participant(
                wedding_id=wedding.uuid,
                client_id=other_client.uuid,
                role=WeddingClient.RoleChoices.GROOM,
            )

    def test_add_wedding_participant_without_context_raises_404(
        self, user: Any
    ) -> None:
        """add_wedding_participant() fora de contexto falha fechado com 404."""
        wedding = WeddingFactory(company=user.company)
        client = cast(Client, ClientFactory(company=user.company))

        with pytest.raises(ObjectNotFoundError):
            add_wedding_participant(
                wedding_id=wedding.uuid,
                client_id=client.uuid,
                role=WeddingClient.RoleChoices.BRIDE,
            )
