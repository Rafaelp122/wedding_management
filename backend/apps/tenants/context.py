"""Contexto implícito de isolamento multi-tenant via ContextVars e PostgreSQL RLS."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar, Token
from typing import TYPE_CHECKING

from django.db import connection

from apps.tenants.exceptions import TenantContextMissingError


if TYPE_CHECKING:
    from apps.tenants.models import Company

_current_tenant_id: ContextVar[int | None] = ContextVar(
    "current_tenant_id", default=None
)
_current_company: ContextVar[Company | None] = ContextVar(
    "current_company", default=None
)
_tenant_bypass: ContextVar[bool] = ContextVar("tenant_bypass", default=False)


def get_current_tenant_id() -> int | None:
    """Retorna o ID do tenant ativo no contexto atual ou None."""
    return _current_tenant_id.get()


def set_current_tenant_id(tenant_id: int | None) -> Token[int | None]:
    """Define o ID do tenant ativo no ContextVar e retorna o token de restauração."""
    return _current_tenant_id.set(tenant_id)


def reset_current_tenant_id(token: Token[int | None]) -> None:
    """Restaura o ContextVar de tenant usando o token anterior."""
    _current_tenant_id.reset(token)


def get_current_company() -> Company | None:
    """Retorna a instância de Company em cache no contexto atual ou None."""
    return _current_company.get()


def set_current_company(company: Company | None) -> Token[Company | None]:
    """Define a instância de Company no ContextVar e retorna o token de restauração."""
    return _current_company.set(company)


def reset_current_company(token: Token[Company | None]) -> None:
    """Restaura o ContextVar de Company usando o token anterior."""
    _current_company.reset(token)


def require_current_tenant_id() -> int:
    """Retorna o ID do tenant ativo ou falha ruidosamente quando ausente.

    Raises:
        TenantContextMissingError: Se nenhum tenant estiver ativo no contexto atual.
    """
    tenant_id = _current_tenant_id.get()
    if tenant_id is None:
        raise TenantContextMissingError()
    return tenant_id


def require_current_company() -> Company:
    """Retorna a Company ativa do contexto usando cache local para evitar queries extras.

    Raises:
        TenantContextMissingError: Se não houver tenant ativo ou se a empresa
            não existir no banco de dados.
    """
    active_id = require_current_tenant_id()
    cached_company = _current_company.get()
    if cached_company is not None and cached_company.id == active_id:
        return cached_company

    # Import tardio evita ciclo entre context.py e models.py durante inicialização.
    from apps.tenants.models import Company

    try:
        company = Company.objects.get(pk=active_id)
    except Company.DoesNotExist as exc:
        raise TenantContextMissingError(
            f"Empresa do contexto ativo (id={active_id}) não encontrada."
        ) from exc

    _current_company.set(company)
    return company


def is_tenant_bypass_active() -> bool:
    """Indica se o modo de bypass explícito de tenant está ativo."""
    return _tenant_bypass.get()


def set_tenant_bypass(enabled: bool) -> Token[bool]:
    """Define o modo de bypass explícito de tenant e retorna o token de restauração."""
    return _tenant_bypass.set(enabled)


def reset_tenant_bypass(token: Token[bool]) -> None:
    """Restaura o ContextVar de bypass usando o token anterior."""
    _tenant_bypass.reset(token)


def _execute_postgres_rls_config(sql: str, value: str) -> None:
    """Executa set_config local na transação PostgreSQL ativa quando seguro."""
    if (
        connection.vendor != "postgresql"
        or not connection.in_atomic_block
        or connection.needs_rollback
    ):
        return
    with connection.cursor() as cursor:
        cursor.execute(sql, [value])


def apply_postgres_rls_tenant(tenant_id: int | None) -> None:
    """Propaga app.current_tenant_id na transação PostgreSQL ativa (no-op fora de Postgres/atomic ou em rollback)."""
    value = str(tenant_id) if tenant_id is not None else ""
    _execute_postgres_rls_config(
        "SELECT set_config('app.current_tenant_id', %s, true)",
        value,
    )


def apply_postgres_rls_bypass(enabled: bool) -> None:
    """Propaga app.tenant_bypass na transação PostgreSQL ativa (no-op fora de Postgres/atomic ou em rollback)."""
    value = "true" if enabled else ""
    _execute_postgres_rls_config(
        "SELECT set_config('app.tenant_bypass', %s, true)",
        value,
    )


@contextmanager
def tenant_context(company_or_id: Company | int) -> Iterator[int]:
    """Executa um bloco sob o escopo explícito de um tenant via ContextVar (+ RLS em Postgres)."""
    if isinstance(company_or_id, int):
        tenant_id = company_or_id
        current_company = _current_company.get()
        company_to_set: Company | None = (
            current_company
            if current_company is not None and current_company.id == tenant_id
            else None
        )
    else:
        tenant_id = company_or_id.id
        company_to_set = company_or_id

    tenant_token = set_current_tenant_id(tenant_id)
    company_token = set_current_company(company_to_set)
    try:
        apply_postgres_rls_tenant(tenant_id)
        yield tenant_id
    finally:
        reset_current_company(company_token)
        reset_current_tenant_id(tenant_token)
        apply_postgres_rls_tenant(_current_tenant_id.get())


@contextmanager
def tenant_bypass() -> Iterator[None]:
    """Desativa temporariamente o filtro implícito de tenant no ContextVar e no RLS."""
    token = set_tenant_bypass(True)
    try:
        apply_postgres_rls_bypass(True)
        yield
    finally:
        reset_tenant_bypass(token)
        apply_postgres_rls_bypass(_tenant_bypass.get())
