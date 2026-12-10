"""
Fábricas de Casamentos (Wedding Factories).

Este ficheiro define os blueprints para geração de Casamentos (Tenants).
É fundamental para testar o isolamento de dados (Multitenancy) e as regras
de ciclo de vida do evento.

Destaques Técnicos:
- Planner Automático: Vincula cada casamento a um novo User (Planner) via SubFactory.
- Regra BR-W01: A factory padrão gera datas futuras para garantir que o status
  'IN_PROGRESS' seja válido.
- Faker pt_BR: Utiliza nomes e endereços brasileiros reais.
"""

import factory

from apps.users.tests.factories import UserFactory
from apps.weddings.models import Wedding, WeddingClient


class WeddingFactory(factory.django.DjangoModelFactory):
    """
    Fábrica para o modelo Wedding.
    Garante que cada casamento tenha uma empresa (Tenant) associada.
    """

    class Meta:
        model = Wedding
        exclude = ("user_context",)

    # Vincula à empresa do usuário. Como o Signal de User cria uma empresa
    # automaticamente, pegamos a empresa do usuário criado.
    company = factory.LazyAttribute(lambda o: o.user_context.company)

    # Campo auxiliar para facilitar o setup de testes que passam o usuário
    user_context = factory.SubFactory(UserFactory)

    # Dados gerados pelo Faker (pt_BR conforme definido no conftest global)
    groom_name = factory.Faker("first_name_male")
    bride_name = factory.Faker("first_name_female")

    # Define uma data no futuro para evitar erro na regra BR-W01
    date = factory.Faker("date_between", start_date="+30d", end_date="+365d")
    location = factory.Faker("address")
    expected_guests = factory.Iterator([50, 100, 150, 200])

    # Status inicial padrão conforme o modelo
    status = Wedding.StatusChoices.IN_PROGRESS
    template = None


class CompletedWeddingFactory(WeddingFactory):
    """Sub-fábrica para testar casamentos já realizados (respeita a regra BR-W01)."""

    date = factory.Faker("past_date")
    status = Wedding.StatusChoices.COMPLETED


class WeddingClientFactory(factory.django.DjangoModelFactory):
    """Fábrica para participação de clientes em casamentos (WeddingClient)."""

    class Meta:
        model = WeddingClient

    wedding = factory.SubFactory(WeddingFactory)
    company = factory.SelfAttribute("wedding.company")
    client = factory.SubFactory(
        "apps.clients.tests.factories.ClientFactory",
        company=factory.SelfAttribute("..company"),
    )
    role = WeddingClient.RoleChoices.BRIDE
    is_primary_signatory = False
    notes = ""
