"""
Fachada pública do contexto Clients para comunicação entre Bounded Contexts (ADR-031).
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from apps.tenants.context import require_current_tenant_id
from apps.tenants.shortcuts import get_object_or_404_scoped


if TYPE_CHECKING:
    from apps.clients.models import Client


def get_client_for_tenant(client_id: UUID | str) -> Client:
    """
    Recupera um cliente validando o isolamento do tenant ativo para outros contextos.

    Raises:
        ObjectNotFoundError: Se o cliente não existir, pertencer a outra empresa
            ou não houver contexto de tenant ativo.
    """
    from apps.clients.models import Client

    return get_object_or_404_scoped(Client, client_id)


def get_or_create_client_for_proposal(
    name: str,
    cpf: str = "",
    email: str = "",
    phone: str = "",
) -> Client:
    """Obtém um cliente existente por CPF, e-mail ou nome no tenant ativo, ou cria um novo cliente.

    Raises:
        TenantContextMissingError: Se não houver contexto de tenant ativo.
    """
    from apps.clients.models import Client

    require_current_tenant_id()

    clean_name = name.strip() if name else ""
    clean_cpf = cpf.strip() if cpf else ""
    clean_email = email.strip().lower() if email else ""
    clean_phone = phone.strip() if phone else ""

    client = None
    qs = Client.objects.all()
    if clean_cpf:
        client = qs.filter(cpf=clean_cpf).first()
    if not client and clean_email:
        client = qs.filter(email=clean_email).first()
    if not client and clean_name:
        client = qs.filter(name=clean_name).first()

    if not client:
        client = Client(
            name=clean_name,
            cpf=clean_cpf,
            email=clean_email,
            phone=clean_phone,
        )
        client.save()
    else:
        updated = False
        if not client.cpf and clean_cpf:
            client.cpf = clean_cpf
            updated = True
        if not client.email and clean_email:
            client.email = clean_email
            updated = True
        if not client.phone and clean_phone:
            client.phone = clean_phone
            updated = True
        if updated:
            client.save()

    return client


__all__ = [
    "get_client_for_tenant",
    "get_or_create_client_for_proposal",
]
