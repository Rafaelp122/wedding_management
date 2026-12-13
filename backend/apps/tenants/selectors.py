"""
Seletores de leitura para o domínio de Tenants (Empresas).
"""

from __future__ import annotations

from uuid import UUID

from django.core.exceptions import ValidationError

from apps.core.exceptions import ObjectNotFoundError
from apps.tenants.models import Company


def company_get_selector(*, uuid: UUID | str) -> Company:
    """Recupera uma empresa (tenant) pelo seu identificador público UUID.

    Raises:
        ObjectNotFoundError: Se nenhuma empresa for encontrada com o UUID fornecido.
    """
    company = Company.objects.filter(uuid=uuid).first()
    if not company:
        raise ObjectNotFoundError(detail="Empresa não encontrada.")
    return company


def resolve_active_company(company_id: int | str | UUID) -> Company | None:
    """Resolve uma empresa ativa por PK ou UUID, retornando None se inativa/inexistente."""
    if isinstance(company_id, int) and not isinstance(company_id, bool):
        company = Company.objects.filter(pk=company_id).first()
    elif isinstance(company_id, UUID):
        company = Company.objects.filter(uuid=company_id).first()
    elif isinstance(company_id, str):
        raw = company_id.strip()
        try:
            parsed_uuid = UUID(raw)
        except ValueError:
            if raw.isdigit():
                company = Company.objects.filter(pk=int(raw)).first()
            else:
                return None
        else:
            try:
                company = Company.objects.filter(uuid=parsed_uuid).first()
            except (ValidationError, ValueError):
                return None
    else:
        return None

    if company is None or not company.is_active:
        return None
    return company
