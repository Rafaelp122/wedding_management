import logging
from typing import cast

from django.conf import settings

from apps.core.exceptions import AuthenticationFailedError

from .base import GoogleIDTokenClaims, OAuthUserInfo


logger = logging.getLogger(__name__)


class GoogleOAuthProvider:
    """
    Provedor de autenticação OAuth2 do Google.

    Verifica tokens de identidade do Google e extrai os dados do usuário.
    """

    def verify_token(self, token: str) -> OAuthUserInfo:
        """
        Verifica o token do Google e extrai as informações do usuário.

        Raises:
            AuthenticationFailedError: Se a configuração estiver ausente, token
                for inválido/expirado, e-mail não estiver verificado ou ausente.
        """
        client_id = getattr(settings, "GOOGLE_CLIENT_ID", "")
        if not client_id:
            logger.warning("Configuração GOOGLE_CLIENT_ID ausente no servidor.")
            raise AuthenticationFailedError(
                "Configuração do Google OAuth ausente no servidor.",
                code="google_oauth_not_configured",
            )

        from google.auth.transport import requests
        from google.oauth2 import id_token as google_id_token

        try:
            id_info = cast(
                GoogleIDTokenClaims,
                google_id_token.verify_oauth2_token(  # type: ignore[no-untyped-call]
                    token,
                    requests.Request(),
                    client_id,
                ),
            )
        except Exception as e:
            logger.warning(f"Falha ao validar token do Google: {e}")
            raise AuthenticationFailedError(
                "Token do Google inválido ou expirado.",
                code="invalid_google_token",
            ) from e

        email_verified = id_info.get("email_verified")
        if email_verified is not True:
            logger.warning("Tentativa de login com e-mail do Google não verificado.")
            raise AuthenticationFailedError(
                "E-mail do Google não verificado.",
                code="google_email_not_verified",
            )

        email = id_info.get("email")
        if not email:
            logger.warning("Token do Google válido mas sem campo e-mail.")
            raise AuthenticationFailedError(
                "E-mail não fornecido pelo Google.",
                code="google_email_missing",
            )

        first_name = id_info.get("given_name", "")[:150]
        last_name = id_info.get("family_name", "")[:150]
        sub = id_info.get("sub", "")

        return OAuthUserInfo(
            email=email,
            email_verified=True,
            first_name=first_name,
            last_name=last_name,
            sub=sub,
        )
