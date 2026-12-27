"""Interfaces públicas para o Bounded Context de Casamentos (apps.weddings).

Seguindo a ADR-031, este arquivo expõe exclusivamente os contratos de consulta
e mutação que outros domínios podem consumir, preservando o encapsulamento interno.
"""

from __future__ import annotations

from uuid import UUID

from apps.tenants.shortcuts import resolve_tenant_resource
from apps.weddings.models import Wedding


def get_wedding_for_company(
    *,
    wedding_uuid_or_id: UUID | str | Wedding,
) -> Wedding:
    """Recupera um casamento validando a posse pelo tenant ativo.

    Raises:
        ObjectNotFoundError: Se o casamento não existir, pertencer a outra empresa
            ou não houver contexto de tenant ativo.
    """
    return resolve_tenant_resource(
        Wedding,
        wedding_uuid_or_id,
        detail="Casamento não encontrado ou acesso negado.",
        code="wedding_not_found_or_denied",
    )


def get_wedding_display_name(
    wedding_uuid: UUID | str,
) -> str | None:
    """Recupera o nome formatado de exibição do casamento no tenant ativo."""
    wedding = (
        Wedding.objects.filter(uuid=wedding_uuid)
        .only("bride_name", "groom_name")
        .first()
    )
    if not wedding:
        return None
    return wedding.display_name


__all__ = [
    "get_wedding_display_name",
    "get_wedding_for_company",
]
