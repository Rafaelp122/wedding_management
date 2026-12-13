"""Middlewares de limpeza de contexto e escopo transacional RLS multi-tenant."""

from __future__ import annotations

from collections.abc import Callable

from django.db import connection, transaction
from django.http import HttpRequest, HttpResponse

from apps.tenants.context import (
    reset_current_company,
    reset_current_tenant_id,
    reset_tenant_bypass,
    set_current_company,
    set_current_tenant_id,
    set_tenant_bypass,
)


_RLS_TRANSACTION_EXEMPT_PREFIXES = (
    "/api/v1/internal/cron/",
    "/api/v1/health",
)


class TenantContextCleanupMiddleware:
    """Isola e limpa os ContextVars de tenant no início e no fim de cada requisição."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        tenant_token = set_current_tenant_id(None)
        company_token = set_current_company(None)
        bypass_token = set_tenant_bypass(False)
        try:
            return self.get_response(request)
        finally:
            reset_tenant_bypass(bypass_token)
            reset_current_company(company_token)
            reset_current_tenant_id(tenant_token)


class TenantRLSTransactionMiddleware:
    """Envolve requisições HTTP em transação PostgreSQL para GUCs RLS (is_local=true).

    Garante que inclusive leituras GET operem dentro de um bloco atômico para que
    ``set_config(..., is_local=true)`` tenha efeito e seja descartado no fim da
    transação sem vazar entre conexões reutilizadas (``CONN_MAX_AGE``).
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        # Rotas de cron gerenciam transações próprias por tarefa/empresa; health não acessa dados tenant-owned.
        if (
            connection.vendor == "postgresql"
            and not connection.in_atomic_block
            and not request.path.startswith(_RLS_TRANSACTION_EXEMPT_PREFIXES)
        ):
            with transaction.atomic():
                return self.get_response(request)
        return self.get_response(request)
