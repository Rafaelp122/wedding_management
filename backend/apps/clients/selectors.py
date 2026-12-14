"""
Selectors de leitura para o domínio de clientes (CQRS).
"""

from __future__ import annotations

from uuid import UUID

from django.db.models import QuerySet

from apps.clients.models import Client
from apps.tenants.shortcuts import get_object_or_404_scoped


def client_list_selector(
    q: str = "",
) -> QuerySet[Client]:
    """Retorna a listagem de clientes do tenant ativo com suporte a busca textual."""
    qs = Client.objects.search(q) if q else Client.objects.all()
    return qs.order_by("name")


def client_get_selector(
    uuid: UUID | str,
) -> Client:
    """
    Recupera um cliente específico pelo identificador público (UUID).

    Raises:
        ObjectNotFoundError: Se o cliente não existir, pertencer a outro tenant
            ou não houver contexto de tenant ativo.
    """
    return get_object_or_404_scoped(Client, uuid)
