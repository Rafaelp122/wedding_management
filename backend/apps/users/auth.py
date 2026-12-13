"""Autenticação JWT multi-tenant com vínculo de contexto e validação de empresa ativa."""

from __future__ import annotations

from typing import Any

from django.contrib.auth.models import AbstractBaseUser
from django.utils.translation import gettext_lazy as _
from ninja_jwt.authentication import JWTAuth
from ninja_jwt.exceptions import AuthenticationFailed, InvalidToken
from ninja_jwt.settings import api_settings

from apps.tenants.context import (
    apply_postgres_rls_tenant,
    set_current_company,
    set_current_tenant_id,
)


class TenantJWTAuth(JWTAuth):
    """JWTAuth que valida company.is_active e ativa o ContextVar do tenant."""

    def get_user(self, validated_token: Any) -> AbstractBaseUser:
        """Recupera o usuário com select_related('company') e vincula o tenant ativo."""
        try:
            user_id = validated_token[api_settings.USER_ID_CLAIM]
        except KeyError as exc:
            raise InvalidToken(
                _("Token contained no recognizable user identification")
            ) from exc

        try:
            user = self.user_model.objects.select_related("company").get(
                **{api_settings.USER_ID_FIELD: user_id}
            )
        except self.user_model.DoesNotExist as exc:
            raise AuthenticationFailed(_("User not found")) from exc

        if not user.is_active:
            raise AuthenticationFailed(_("User is inactive"))

        company = getattr(user, "company", None)
        if company is None or not company.is_active:
            raise AuthenticationFailed("Empresa inativa ou não associada.")

        set_current_tenant_id(company.id)
        set_current_company(company)
        apply_postgres_rls_tenant(company.id)
        return user
