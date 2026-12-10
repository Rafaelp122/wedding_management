"""Middleware de limpeza de contexto multi-tenant por requisição."""

from __future__ import annotations

from collections.abc import Callable

from django.http import HttpRequest, HttpResponse

from apps.tenants.context import (
    reset_current_tenant_id,
    reset_tenant_bypass,
    set_current_tenant_id,
    set_tenant_bypass,
)


class TenantContextCleanupMiddleware:
    """Isola e limpa os ContextVars de tenant no início e no fim de cada requisição."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        tenant_token = set_current_tenant_id(None)
        bypass_token = set_tenant_bypass(False)
        try:
            return self.get_response(request)
        finally:
            reset_tenant_bypass(bypass_token)
            reset_current_tenant_id(tenant_token)
