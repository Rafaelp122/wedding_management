"""
Testes de regressão para os endpoints JWT (obtain, refresh, verify).

Cobre:
- Obtenção de token com credenciais válidas (200)
- Obtenção de token com senha inválida (401)
- Obtenção de token com usuário inativo (401)
- Refresh de token bem-sucedido com rotação (200)
- Reuso de refresh token após rotação (401)
- Verificação de token válido (200)
- Verificação de token inválido (401)
"""

from typing import Any, cast

import pytest
from ninja_jwt.exceptions import AuthenticationFailed, InvalidToken
from ninja_jwt.settings import api_settings

from apps.core.exceptions import AuthenticationFailedError
from apps.core.services.social_auth.base import OAuthUserInfo
from apps.tenants.models import Company
from apps.tenants.tests.factories import CompanyFactory
from apps.users.auth import TenantJWTAuth
from apps.users.models import User
from apps.users.services.google_auth_service import GoogleAuthService
from apps.users.services.token_service import TokenService
from apps.users.tests.factories import UserFactory


pytestmark = pytest.mark.django_db


def test_obtain_token_success(auth_client: Any, user: Any) -> None:
    """POST /api/v1/auth/token/ com credenciais válidas retorna 200 com tokens."""
    response = auth_client.post(
        "/api/v1/auth/token/",
        {"email": user.email, "password": "password123"},
        content_type="application/json",
    )
    assert response.status_code == 200
    data = response.json()
    assert "access" in data
    assert "refresh" in data
    assert "user" in data
    assert data["user"]["email"] == user.email


def test_obtain_token_invalid_password(auth_client: Any, user: Any) -> None:
    """POST /api/v1/auth/token/ com senha errada retorna 401."""
    response = auth_client.post(
        "/api/v1/auth/token/",
        {"email": user.email, "password": "wrong"},
        content_type="application/json",
    )
    assert response.status_code == 401


def test_obtain_token_inactive_user(auth_client: Any, inactive_planner: Any) -> None:
    """POST /api/v1/auth/token/ com usuário inativo retorna 401."""
    response = auth_client.post(
        "/api/v1/auth/token/",
        {"email": inactive_planner.email, "password": "password123"},
        content_type="application/json",
    )
    assert response.status_code == 401


def test_refresh_token_success(auth_client: Any, user: Any) -> None:
    """POST /api/v1/auth/refresh/ com refresh válido retorna 200 com novos tokens."""
    obtain_resp = auth_client.post(
        "/api/v1/auth/token/",
        {"email": user.email, "password": "password123"},
        content_type="application/json",
    )
    tokens = obtain_resp.json()

    response = auth_client.post(
        "/api/v1/auth/refresh/",
        {"refresh": tokens["refresh"]},
        content_type="application/json",
    )
    assert response.status_code == 200
    data = response.json()
    assert "access" in data
    assert "refresh" in data
    # Com rotação ativa, o refresh deve ser diferente do original
    assert data["refresh"] != tokens["refresh"]


def test_refresh_token_reuse_after_rotation(auth_client: Any, user: Any) -> None:
    """Usar o mesmo refresh token duas vezes deve falhar na segunda (blacklist)."""
    obtain_resp = auth_client.post(
        "/api/v1/auth/token/",
        {"email": user.email, "password": "password123"},
        content_type="application/json",
    )
    tokens = obtain_resp.json()

    # Primeiro uso: sucesso
    first = auth_client.post(
        "/api/v1/auth/refresh/",
        {"refresh": tokens["refresh"]},
        content_type="application/json",
    )
    assert first.status_code == 200

    # Segundo uso do MESMO refresh: deve falhar (token na blacklist)
    second = auth_client.post(
        "/api/v1/auth/refresh/",
        {"refresh": tokens["refresh"]},
        content_type="application/json",
    )
    assert second.status_code == 401


def test_verify_token_success(auth_client: Any, user: Any) -> None:
    """POST /api/v1/auth/verify/ com access token válido retorna 200."""
    obtain_resp = auth_client.post(
        "/api/v1/auth/token/",
        {"email": user.email, "password": "password123"},
        content_type="application/json",
    )
    tokens = obtain_resp.json()

    response = auth_client.post(
        "/api/v1/auth/verify/",
        {"token": tokens["access"]},
        content_type="application/json",
    )
    assert response.status_code == 200


def test_verify_token_invalid(auth_client: Any) -> None:
    """POST /api/v1/auth/verify/ com token inválido retorna 401."""
    response = auth_client.post(
        "/api/v1/auth/verify/",
        {"token": "invalid.token.here"},
        content_type="application/json",
    )
    assert response.status_code == 401


class _FakeOAuthProvider:
    """Provedor OAuth falso para simular retorno do Google em testes."""

    def __init__(self, user_info: OAuthUserInfo) -> None:
        self._user_info = user_info

    def verify_token(self, token: str) -> OAuthUserInfo:
        """Retorna os dados de usuário configurados para o teste."""
        return self._user_info


def test_inactive_company_rejected_by_jwt_token_and_google_auth(client: Any) -> None:
    """Empresa inativa deve ser bloqueada no JWTAuth, TokenService e GoogleAuthService."""
    company = cast(Company, CompanyFactory(is_active=True))
    user = cast(
        User,
        UserFactory(
            company=company,
            email="inactive.company@example.com",
            is_active=True,
            is_email_verified=True,
        ),
    )

    tokens = TokenService.obtain(user.email, "password123")
    company.is_active = False
    company.save(update_fields=["is_active", "updated_at"])

    response = client.get(
        "/api/v1/weddings/",
        HTTP_AUTHORIZATION=f"Bearer {tokens.access}",
    )
    assert response.status_code == 401

    with pytest.raises(AuthenticationFailedError) as token_exc:
        TokenService.obtain(user.email, "password123")
    assert token_exc.value.code == "invalid_credentials"

    provider = _FakeOAuthProvider(
        OAuthUserInfo(
            email=user.email,
            email_verified=True,
            first_name=user.first_name,
            last_name=user.last_name,
            sub="google-sub-inactive",
        )
    )
    with pytest.raises(AuthenticationFailedError) as google_exc:
        GoogleAuthService.authenticate_with_google(
            "fake-google-token", provider=provider
        )
    assert google_exc.value.code == "invalid_credentials"

    refresh_resp = client.post(
        "/api/v1/auth/refresh/",
        {"refresh": tokens.refresh},
        content_type="application/json",
    )
    assert refresh_resp.status_code == 401
    assert refresh_resp.json()["code"] == "invalid_credentials"


def test_refresh_rejects_inactive_user(client: Any) -> None:
    """Refresh deve bloquear emissão de novos tokens quando user.is_active=False."""
    user = cast(
        User,
        UserFactory(
            email="inactive.refresh@example.com",
            is_active=True,
            is_email_verified=True,
        ),
    )
    tokens = TokenService.obtain(user.email, "password123")
    user.is_active = False
    user.save(update_fields=["is_active", "updated_at"])

    response = client.post(
        "/api/v1/auth/refresh/",
        {"refresh": tokens.refresh},
        content_type="application/json",
    )
    assert response.status_code == 401
    assert response.json()["code"] == "invalid_credentials"


def test_tenant_jwt_auth_get_user_error_branches() -> None:
    """Cobre validações de claim ausente, usuário inexistente e usuário inativo."""
    auth = TenantJWTAuth()

    with pytest.raises(InvalidToken):
        auth.get_user({})

    with pytest.raises(AuthenticationFailed):
        auth.get_user({api_settings.USER_ID_CLAIM: 999999999})

    inactive_user = cast(User, UserFactory(is_active=False))
    with pytest.raises(AuthenticationFailed):
        auth.get_user(
            {
                api_settings.USER_ID_CLAIM: getattr(
                    inactive_user, api_settings.USER_ID_FIELD
                )
            }
        )
