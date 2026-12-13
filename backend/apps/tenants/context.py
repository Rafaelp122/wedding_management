"""Contexto implícito de isolamento multi-tenant via ContextVars e PostgreSQL RLS."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar, Token
from typing import TYPE_CHECKING

from django.db import connection


if TYPE_CHECKING:
    from apps.tenants.models import Company

_current_tenant_id: ContextVar[int | None] = ContextVar(
    "current_tenant_id", default=None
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


def is_tenant_bypass_active() -> bool:
    """Indica se o modo de bypass explícito de tenant está ativo."""
    return _tenant_bypass.get()


def set_tenant_bypass(enabled: bool) -> Token[bool]:
    """Define o modo de bypass explícito de tenant e retorna o token de restauração."""
    return _tenant_bypass.set(enabled)


def reset_tenant_bypass(token: Token[bool]) -> None:
    """Restaura o ContextVar de bypass usando o token anterior."""
    _tenant_bypass.reset(token)


def apply_postgres_rls_tenant(tenant_id: int | None) -> None:
    """Propaga app.current_tenant_id na transação PostgreSQL ativa (no-op fora de Postgres/atomic ou em rollback)."""
    if (
        connection.vendor != "postgresql"
        or not connection.in_atomic_block
        or connection.needs_rollback
    ):
        return
    value = str(tenant_id) if tenant_id is not None else ""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT set_config('app.current_tenant_id', %s, true)",
            [value],
        )


@contextmanager
def tenant_context(company_or_id: Company | int) -> Iterator[int]:
    """Executa um bloco sob o escopo explícito de um tenant via ContextVar (+ RLS em Postgres)."""
    tenant_id = company_or_id if isinstance(company_or_id, int) else company_or_id.id
    token = set_current_tenant_id(tenant_id)
    apply_postgres_rls_tenant(tenant_id)
    try:
        yield tenant_id
    finally:
        reset_current_tenant_id(token)
        apply_postgres_rls_tenant(_current_tenant_id.get())


@contextmanager
def tenant_bypass() -> Iterator[None]:
    """Desativa temporariamente o filtro implícito de tenant no ContextVar atual."""
    token = set_tenant_bypass(True)
    try:
        yield
    finally:
        reset_tenant_bypass(token)
