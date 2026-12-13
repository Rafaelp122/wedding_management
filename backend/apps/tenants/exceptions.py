"""Exceções de invariantes do domínio multi-tenant."""

from __future__ import annotations


class TenantContextMissingError(RuntimeError):
    """Invariante violada: operação tenant-owned executada sem contexto de tenant ativo."""

    default_message = (
        "Operação tenant-owned executada sem contexto de tenant ativo "
        "(tenant_id/company ausente)."
    )

    def __init__(self, message: str | None = None) -> None:
        super().__init__(message if message is not None else self.default_message)
