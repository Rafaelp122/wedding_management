from datetime import date, timedelta
from typing import Any, cast

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.core.exceptions import BusinessRuleViolation
from apps.tenants.context import tenant_context
from apps.tenants.models import Company
from apps.weddings.models import Wedding, WeddingClient
from apps.weddings.tests.factories import WeddingClientFactory, WeddingFactory


@pytest.mark.django_db
class TestWeddingModelMetadata:
    """
    Testes de representação e metadados do modelo Wedding.
    """

    def test_wedding_str_representation(self) -> None:
        """
        RF: O método __str__ deve retornar 'Groom & Bride'.
        """
        # 1. Setup com nomes fixos
        wedding = Wedding(groom_name="Diogo", bride_name="Laura")

        # 2. Asserção do método mágico __str__
        assert str(wedding) == "Diogo & Laura"

    def test_wedding_ordering_by_date_descending(self, user: Any) -> None:
        """
        RF: A ordenação padrão deve ser pela data mais futura primeiro (-date).
        """
        # 1. Setup: Criar casamentos em datas diferentes
        today = date.today()

        # Casamento mais distante (deve ser o 1º da lista)
        w_future = WeddingFactory(company=user.company, date=today + timedelta(days=60))

        # Casamento intermediário (deve ser o 2º)
        w_mid = WeddingFactory(company=user.company, date=today + timedelta(days=30))

        # Casamento mais próximo (deve ser o 3º)
        w_soon = WeddingFactory(company=user.company, date=today + timedelta(days=5))

        # 2. Execução: Buscar todos no contexto do tenant
        with tenant_context(user.company):
            queryset = list(Wedding.objects.all())

        # 3. Asserção da ordem lógica
        assert queryset == [
            cast(Wedding, w_future),
            cast(Wedding, w_mid),
            cast(Wedding, w_soon),
        ]

        # Verificação matemática da ordem: date_i >= date_{i+1}
        for i in range(len(queryset) - 1):
            assert queryset[i].date >= queryset[i + 1].date


@pytest.mark.django_db
class TestWeddingDateValidator:
    """
    Testes específicos para o validador de data.
    Usamos .build() + .full_clean() para isolar o validador do banco de dados.
    """

    def test_wedding_date_future_passes(self, user: Any) -> None:
        """Garante que data no futuro passa."""
        future_date = timezone.now().date() + timedelta(days=30)
        wedding = Wedding(
            company=user.company,
            date=future_date,
            groom_name="Noivo Teste",
            bride_name="Noiva Teste",
            location="Local Teste",
        )
        wedding.full_clean()  # Se não levantar erro, passou!

    def test_wedding_date_today_passes(self, user: Any) -> None:
        """Garante que data de hoje passa."""
        today = timezone.now().date()
        wedding = WeddingFactory.build(company=user.company, date=today)
        wedding.full_clean()

    def test_wedding_date_past_fails(self, user: Any) -> None:
        """
        Garante que datas passadas disparam ValidationError.
        Este é o teste que estava falhando.
        """
        yesterday = timezone.now().date() - timedelta(days=1)
        wedding = WeddingFactory.build(company=user.company, date=yesterday)

        # Agora chamamos o full_clean explicitamente dentro do raises
        with pytest.raises(ValidationError) as excinfo:
            wedding.full_clean()

        # Verificamos se o erro está especificamente no campo 'date'
        assert "date" in excinfo.value.message_dict
        assert "A data do casamento não pode ser no passado." in str(excinfo.value)


@pytest.mark.django_db
class TestWeddingBusinessRules:
    """
    Testes para as regras de negócio implementadas no método clean().
    Focamos apenas na lógica do status vs data.
    """

    def test_status_completed_valid_past_date(self, user: Any) -> None:
        """
        Garante que um casamento que já aconteceu pode ser marcado como CONCLUÍDO.
        """
        # Ontem
        past_date = timezone.now().date() - timedelta(days=1)

        # Usamos .build(company=user.company) para que o objeto tenha um planner
        # caso a lógica do clean() ou do Mixin venha a precisar dele.
        wedding = WeddingFactory.build(
            company=user.company, date=past_date, status=Wedding.StatusChoices.COMPLETED
        )

        # Não deve lançar erro
        wedding.clean()

    def test_status_completed_invalid_future_date(self, user: Any) -> None:
        """
        Garante que NÃO se pode concluir um casamento que ainda não aconteceu (Precoce).
        """
        # Daqui a um ano
        future_date = timezone.now().date() + timedelta(days=365)
        wedding = Wedding(
            company=user.company,
            date=future_date,
            status=Wedding.StatusChoices.COMPLETED,
            groom_name="X",
            bride_name="Y",
            location="Z",
        )

        with pytest.raises(ValidationError) as excinfo:
            wedding.clean()

        assert "Não pode marcar como CONCLUÍDO antes da data do casamento" in str(
            excinfo.value
        )

    def test_other_statuses_work_with_future_dates(self, user: Any) -> None:
        """
        Garante que as travas do status COMPLETED não afetam outros status.
        """
        future_date = timezone.now().date() + timedelta(days=30)

        # Testando IN_PROGRESS
        wedding_progress = WeddingFactory.build(
            company=user.company,
            date=future_date,
            status=Wedding.StatusChoices.IN_PROGRESS,
        )
        wedding_progress.clean()  # Deve passar

        # Testando CANCELED
        wedding_canceled = WeddingFactory.build(
            company=user.company,
            date=future_date,
            status=Wedding.StatusChoices.CANCELED,
        )
        wedding_canceled.clean()  # Deve passar


@pytest.mark.django_db
class TestWeddingTemplateField:
    """
    Testes de validação para o campo 'template' do modelo Wedding.
    """

    def test_template_null_passes(self, user: Any) -> None:
        """
        Garante que o campo template pode ser nulo.
        """
        wedding = WeddingFactory.build(company=user.company, template=None)
        wedding.full_clean()

    def test_template_blank_passes(self, user: Any) -> None:
        """
        Garante que o campo template pode ser em branco (vazio).
        """
        wedding = WeddingFactory.build(company=user.company, template="")
        wedding.full_clean()

    def test_template_max_length_exceeded_fails(self, user: Any) -> None:
        """
        Garante que o campo template falha na validação se exceder 50 caracteres.
        """
        invalid_template = "x" * 51
        wedding = WeddingFactory.build(company=user.company, template=invalid_template)

        with pytest.raises(ValidationError) as excinfo:
            wedding.full_clean()

        assert "template" in excinfo.value.message_dict


@pytest.mark.django_db
class TestWeddingDomainMethodsAndProperties:
    """Testes dos métodos de domínio e propriedades calculadas da entidade Wedding."""

    def test_domain_properties_in_progress_future(self, user: Any) -> None:
        future_date = timezone.now().date() + timedelta(days=45)
        wedding = Wedding(
            company=user.company,
            date=future_date,
            status=Wedding.StatusChoices.IN_PROGRESS,
        )

        assert wedding.status == Wedding.StatusChoices.IN_PROGRESS
        assert wedding.is_completed is False
        assert wedding.get_days_until() == 45

    def test_domain_properties_completed_past(self, user: Any) -> None:
        past_date = timezone.now().date() - timedelta(days=5)
        wedding = Wedding(
            company=user.company,
            date=past_date,
            status=Wedding.StatusChoices.COMPLETED,
        )

        assert wedding.status == Wedding.StatusChoices.COMPLETED
        assert wedding.is_completed is True
        assert wedding.get_days_until() == 0

    def test_domain_properties_get_days_until_none_and_reference(
        self, user: Any
    ) -> None:
        today = timezone.now().date()
        wedding_no_date = Wedding(company=user.company)
        wedding_no_date.date = None  # type: ignore[assignment]
        assert wedding_no_date.get_days_until() == 0

        wedding_future = Wedding(company=user.company, date=today + timedelta(days=50))
        ref_date = today + timedelta(days=20)
        assert wedding_future.get_days_until(reference_date=ref_date) == 30

    def test_domain_properties_canceled(self, user: Any) -> None:
        future_date = timezone.now().date() + timedelta(days=10)
        wedding = Wedding(
            company=user.company,
            date=future_date,
            status=Wedding.StatusChoices.CANCELED,
        )

        assert wedding.status == Wedding.StatusChoices.CANCELED
        assert wedding.is_completed is False

    def test_complete_success_on_wedding_day(self, user: Any) -> None:
        today = timezone.now().date()
        wedding = Wedding(
            company=user.company,
            date=today,
            status=Wedding.StatusChoices.IN_PROGRESS,
        )

        wedding.complete()

        assert wedding.status == Wedding.StatusChoices.COMPLETED
        assert wedding.is_completed is True

    def test_complete_fails_when_date_is_future(self, user: Any) -> None:
        future_date = timezone.now().date() + timedelta(days=1)
        wedding = Wedding(
            company=user.company,
            date=future_date,
            status=Wedding.StatusChoices.IN_PROGRESS,
        )

        with pytest.raises(BusinessRuleViolation) as excinfo:
            wedding.complete()

        assert "Não pode marcar como CONCLUÍDO antes da data do casamento" in str(
            excinfo.value.detail
        )

    def test_cancel_success_from_in_progress(self, user: Any) -> None:
        future_date = timezone.now().date() + timedelta(days=30)
        wedding = Wedding(
            company=user.company,
            date=future_date,
            status=Wedding.StatusChoices.IN_PROGRESS,
        )

        wedding.cancel()

        assert wedding.status == Wedding.StatusChoices.CANCELED

    def test_reopen_success_from_canceled(self, user: Any) -> None:
        future_date = timezone.now().date() + timedelta(days=30)
        wedding = Wedding(
            company=user.company,
            date=future_date,
            status=Wedding.StatusChoices.CANCELED,
        )

        wedding.reopen()

        assert wedding.status == Wedding.StatusChoices.IN_PROGRESS

    def test_can_transition_to_matrix(self, user: Any) -> None:
        today = timezone.now().date()
        w_in_progress = Wedding(
            company=user.company,
            date=today,
            status=Wedding.StatusChoices.IN_PROGRESS,
        )
        assert w_in_progress.can_transition_to(Wedding.StatusChoices.COMPLETED) is True
        assert w_in_progress.can_transition_to(Wedding.StatusChoices.CANCELED) is True
        assert (
            w_in_progress.can_transition_to(Wedding.StatusChoices.IN_PROGRESS) is True
        )

        w_canceled = Wedding(
            company=user.company,
            date=today,
            status=Wedding.StatusChoices.CANCELED,
        )
        assert w_canceled.can_transition_to(Wedding.StatusChoices.IN_PROGRESS) is True
        assert w_canceled.can_transition_to(Wedding.StatusChoices.COMPLETED) is False

        w_completed = Wedding(
            company=user.company,
            date=today,
            status=Wedding.StatusChoices.COMPLETED,
        )
        assert w_completed.can_transition_to(Wedding.StatusChoices.CANCELED) is False
        assert w_completed.can_transition_to(Wedding.StatusChoices.IN_PROGRESS) is False


@pytest.mark.django_db
class TestWeddingStateTransitions:
    """Testes de invariantes de transição de estado da entidade."""

    def test_transition_to_blocks_completed_to_canceled(self, user: Any) -> None:
        today = timezone.now().date()
        wedding = cast(
            Wedding,
            WeddingFactory(
                company=user.company,
                date=today,
                status=Wedding.StatusChoices.COMPLETED,
            ),
        )

        with pytest.raises(BusinessRuleViolation) as excinfo:
            wedding.transition_to(Wedding.StatusChoices.CANCELED)

        assert "Não é permitido transitar de 'COMPLETED' para 'CANCELED'" in str(
            excinfo.value.detail
        )

    def test_transition_to_blocks_canceled_to_completed(self, user: Any) -> None:
        today = timezone.now().date()
        wedding = cast(
            Wedding,
            WeddingFactory(
                company=user.company,
                date=today,
                status=Wedding.StatusChoices.CANCELED,
            ),
        )

        with pytest.raises(BusinessRuleViolation) as excinfo:
            wedding.transition_to(Wedding.StatusChoices.COMPLETED)

        assert "Não é permitido transitar de 'CANCELED' para 'COMPLETED'" in str(
            excinfo.value.detail
        )


@pytest.mark.django_db
class TestWeddingRichOperations:
    """Testes de operações ricas e propriedades de domínio em Wedding (ADR-030)."""

    def test_wedding_display_name_property(self, user: Any) -> None:
        """display_name deve retornar formato canônico."""
        wedding = Wedding(
            company=user.company,
            bride_name="Juliana",
            groom_name="Marcos",
            date=timezone.now().date(),
        )
        assert wedding.display_name == "Casamento de Juliana e Marcos"

    def test_reschedule_success(self, user: Any) -> None:
        """reschedule() atualiza data futura válida."""
        today = timezone.now().date()
        wedding = cast(
            Wedding,
            WeddingFactory(company=user.company, date=today + timedelta(days=10)),
        )
        new_date = today + timedelta(days=45)

        wedding.reschedule(new_date)
        assert wedding.date == new_date

    def test_reschedule_raises_when_date_in_past(self, user: Any) -> None:
        """reschedule() rejeita data retroativa com BusinessRuleViolation."""
        today = timezone.now().date()
        wedding = cast(
            Wedding,
            WeddingFactory(company=user.company, date=today + timedelta(days=10)),
        )
        past_date = today - timedelta(days=1)

        with pytest.raises(BusinessRuleViolation) as excinfo:
            wedding.reschedule(past_date)
        assert "A nova data do casamento não pode ser no passado." in str(
            excinfo.value.detail
        )

    def test_reschedule_raises_when_already_completed(self, user: Any) -> None:
        """reschedule() rejeita alteração de data em casamento já concluído."""
        today = timezone.now().date()
        wedding = cast(
            Wedding,
            WeddingFactory(
                company=user.company,
                date=today,
                status=Wedding.StatusChoices.COMPLETED,
            ),
        )

        with pytest.raises(BusinessRuleViolation) as excinfo:
            wedding.reschedule(today + timedelta(days=10))
        assert "Não é possível reagendar um casamento já concluído." in str(
            excinfo.value.detail
        )

    def test_update_details(self, user: Any) -> None:
        """update_details() atualiza campos cadastrais descritivos."""
        wedding = cast(
            Wedding,
            WeddingFactory(
                company=user.company,
                groom_name="Antigo Noivo",
                bride_name="Antiga Noiva",
                location="Salão A",
                expected_guests=100,
            ),
        )

        wedding.update_details(
            groom_name="Novo Noivo",
            bride_name="Nova Noiva",
            location="Salão B",
            expected_guests=250,
        )

        assert wedding.groom_name == "Novo Noivo"
        assert wedding.bride_name == "Nova Noiva"
        assert wedding.location == "Salão B"
        assert wedding.expected_guests == 250

        # Permite limpar a quantidade de convidados passando None
        wedding.update_details(expected_guests=None)
        assert wedding.expected_guests is None

        # Chamada sem argumentos mantém os dados existentes
        wedding.update_details()
        assert wedding.groom_name == "Novo Noivo"
        assert wedding.bride_name == "Nova Noiva"
        assert wedding.location == "Salão B"
        assert wedding.expected_guests is None

    def test_clean_raises_when_updating_date_to_past(self, user: Any) -> None:
        """clean() rejeita atualização de data para o passado em casamento existente."""
        today = timezone.now().date()
        wedding = cast(
            Wedding,
            WeddingFactory(company=user.company, date=today + timedelta(days=10)),
        )
        wedding.date = today - timedelta(days=1)
        with pytest.raises(ValidationError) as excinfo:
            wedding.clean()
        assert "A nova data do casamento não pode ser no passado." in str(excinfo.value)

    def test_clean_allows_existing_past_date_when_unchanged(self, user: Any) -> None:
        """clean() permite casamentos antigos se a data não foi alterada."""
        today = timezone.now().date()
        past = today - timedelta(days=10)
        wedding = cast(
            Wedding,
            WeddingFactory.build(
                company=user.company,
                date=past,
                status=Wedding.StatusChoices.IN_PROGRESS,
            ),
        )
        with tenant_context(user.company):
            Wedding.objects.bulk_create([wedding])
            wedding.refresh_from_db()
            wedding.clean()  # Não deve levantar ValidationError

    def test_primary_signatory_client_property(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """primary_signatory_client retorna o Client marcado como is_primary_signatory=True."""
        from apps.clients.models import Client
        from apps.clients.tests.factories import ClientFactory

        wedding = cast(Wedding, WeddingFactory(company=user.company))
        assert wedding.primary_signatory_client is None

        client1 = cast(Client, ClientFactory(company=user.company, name="Noiva"))
        client2 = cast(Client, ClientFactory(company=user.company, name="Pagador"))

        WeddingClientFactory(
            company=user.company,
            wedding=wedding,
            client=client1,
            role=WeddingClient.RoleChoices.BRIDE,
            is_primary_signatory=False,
        )
        assert wedding.primary_signatory_client is None

        WeddingClientFactory(
            company=user.company,
            wedding=wedding,
            client=client2,
            role=WeddingClient.RoleChoices.FINANCIAL_PAYER,
            is_primary_signatory=True,
        )
        assert wedding.primary_signatory_client == client2

    def test_convert_to_planning_transitions_to_planning_status(
        self, user: Any
    ) -> None:
        """convert_to_planning deve transitar para StatusChoices.PLANNING."""
        future_date = timezone.now().date() + timedelta(days=60)
        wedding = cast(
            Wedding,
            WeddingFactory(
                company=user.company,
                date=future_date,
                status=Wedding.StatusChoices.PROPOSAL,
            ),
        )
        wedding.convert_to_planning()
        assert wedding.status == Wedding.StatusChoices.PLANNING

    def test_planner_contract_property_without_prefetch(
        self, user: Any, tenant_ctx: Company
    ) -> None:
        """planner_contract resolve o contrato PLANNER via interface sem prefetch."""
        from apps.contracts.tests.factories import PlannerContractFactory

        wedding = cast(Wedding, WeddingFactory(company=user.company))
        assert wedding.planner_contract is None

        # Limpa cache da propriedade para consultar após criação do contrato.
        wedding.__dict__.pop("_planner_contract_cache", None)
        contract = PlannerContractFactory(wedding=wedding, company=user.company)

        assert wedding.planner_contract == contract
