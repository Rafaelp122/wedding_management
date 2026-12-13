import hashlib
import logging
from typing import cast

from django.contrib.auth import authenticate
from ninja_jwt.exceptions import InvalidToken, TokenError
from ninja_jwt.schema import (
    TokenRefreshInputSchema,
    TokenRefreshOutputSchema,
    TokenVerifyInputSchema,
)
from ninja_jwt.settings import api_settings
from ninja_jwt.tokens import RefreshToken

from apps.core.exceptions import AccountLockedError, AuthenticationFailedError
from apps.core.logging import mask_email
from apps.users.schemas import TokenOut, UserDataOut, VerifyTokenOut
from apps.users.services.lockout_service import LockoutService


logger = logging.getLogger(__name__)


class TokenService:
    """
    Serviço de orquestração para autenticação e geração de tokens JWT.

    Centraliza a lógica de validação de credenciais, criação de tokens
    e montagem da resposta com dados do usuário autenticado.

    Regras de Negócio e SSOT:
    - Hub do Domínio de Usuários (BR-U01..08): docs/architecture/domains/users-domain.md
    - Fluxo de Autenticação JWT: docs/architecture/concepts/auth-jwt-flow.md
    """

    @staticmethod
    def obtain(email: str, password: str) -> TokenOut:
        """
        Autentica o usuário por e-mail e senha, gerando os tokens JWT correspondentes.

        Args:
            email: O endereço de e-mail do usuário para autenticação.
            password: A senha em texto puro fornecida pelo usuário.

        Returns:
            TokenOut contendo o token de acesso (access), o token de atualização
            (refresh) e os dados básicos do usuário autenticado.

        Raises:
            AuthenticationFailedError: Caso credenciais sejam inválidas ou inativas.
            AccountLockedError: Caso a conta esteja bloqueada por força bruta.
        """
        masked = mask_email(email)
        logger.info(f"Tentativa de obtenção de token para email={masked}")

        # 1. Verifica se a conta está sob bloqueio temporário (Account Lockout)
        if LockoutService.is_locked(email):
            remaining = LockoutService.get_remaining_lockout_seconds(email)
            logger.warning(
                f"Bloqueio ativo para email={masked}. Restante: {remaining}s"
            )
            raise AccountLockedError(
                "Muitas tentativas com erro. Tente novamente mais tarde.",
                code="account_locked",
            )

        user = authenticate(request=None, username=email, password=password)

        if user is None:
            from apps.users.models import User

            potential_user = User.objects.filter(email=email).first()

            if potential_user is not None:
                password_valid = potential_user.check_password(password)
            else:
                # Mitigação de Timing Attack: executa hash dummy em tempo constante
                dummy_user = User()
                dummy_user.set_password("dummy_password_timing_defense")
                dummy_user.check_password(password)
                password_valid = False

            if (
                potential_user
                and password_valid
                and not potential_user.is_email_verified
            ):
                raise AuthenticationFailedError(
                    "Sua conta ainda não foi ativada. "
                    "Verifique sua caixa de entrada para confirmar seu e-mail.",
                    code="email_not_verified",
                )

            # Registra falha para controle de força bruta (ativa lockout)
            LockoutService.record_failure(email)
            logger.warning(f"Falha de autenticação para email={masked}")
            raise AuthenticationFailedError(
                "Credenciais inválidas ou conta desativada.",
                code="invalid_credentials",
            )

        company = getattr(user, "company", None)
        if company is None or not company.is_active:
            logger.warning(f"Tentativa de login em empresa inativa para email={masked}")
            raise AuthenticationFailedError(
                "Credenciais inválidas ou conta desativada.",
                code="invalid_credentials",
            )

        # Sucesso: limpa contador de falhas acumuladas
        LockoutService.reset_failures(email)

        # ninja_jwt v5.4.5 alterou a assinatura de for_user
        refresh = RefreshToken.for_user(user)  # type: ignore[misc]
        token_out = TokenOut(
            access=str(refresh.access_token),
            refresh=str(refresh),
            user=UserDataOut(
                id=user.id,
                uuid=user.uuid,
                email=user.email,
                first_name=user.first_name,
                last_name=user.last_name,
                is_email_verified=user.is_email_verified,
            ),
        )

        logger.info(f"Token gerado com sucesso para user uuid={user.uuid}")
        return token_out

    @staticmethod
    def logout(refresh_token: str) -> None:
        """
        Invalida o refresh token no servidor adicionando-o à blacklist do ninja_jwt.

        Args:
            refresh_token: O refresh token enviado para revogação.
        """
        token_fp = hashlib.sha256(refresh_token.encode()).hexdigest()[:12]
        logger.info(f"Tentativa de revogação/logout de token (fp={token_fp})")
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
            logger.info(f"Token adicionado à blacklist com sucesso (fp={token_fp})")
        except Exception as e:
            logger.warning(f"Falha ao invalidar token no logout (fp={token_fp}): {e}")

    @staticmethod
    def refresh(refresh_token: str) -> TokenRefreshOutputSchema:
        """
        Gera um novo par de tokens a partir de um token de atualização (refresh token).

        Se a rotação de tokens estiver ativa (padrão do ninja_jwt), o token antigo
        será invalidado e adicionado à blacklist, emitindo-se um novo refresh.

        Args:
            refresh_token: O refresh token atual recebido na requisição.

        Returns:
            TokenRefreshOutputSchema contendo o novo token de acesso e,
            opcionalmente, o novo refresh token.

        Raises:
            HttpError: Se o refresh token for inválido, estiver expirado ou
                constar na blacklist.
            AuthenticationFailedError: Se o usuário ou a empresa estiverem inativos.
        """
        token_fp = hashlib.sha256(refresh_token.encode()).hexdigest()[:12]
        logger.info(f"Tentativa de refresh de token (fp={token_fp})")

        try:
            parsed_refresh = RefreshToken(refresh_token)
        except TokenError as exc:
            raise InvalidToken(str(exc)) from exc

        from apps.users.models import User

        user_id = parsed_refresh.get(api_settings.USER_ID_CLAIM)
        user = (
            User.objects.select_related("company")
            .filter(**{api_settings.USER_ID_FIELD: user_id})
            .first()
        )
        company = getattr(user, "company", None) if user is not None else None
        if (
            user is None
            or not user.is_active
            or company is None
            or not company.is_active
        ):
            logger.warning(
                f"Tentativa de refresh bloqueada para usuário/empresa inativa (fp={token_fp})"
            )
            raise AuthenticationFailedError(
                "Credenciais inválidas ou conta desativada.",
                code="invalid_credentials",
            )

        schema = TokenRefreshInputSchema(refresh=refresh_token)
        result = schema.to_response_schema()  # type: ignore[no-untyped-call]
        logger.info(f"Token refresh bem-sucedido (fp={token_fp})")
        return cast(TokenRefreshOutputSchema, result)

    @staticmethod
    def verify(token: str) -> VerifyTokenOut:
        """
        Verifica a integridade e a validade temporal de um token JWT.

        Args:
            token: O token JWT (geralmente o access token) a ser validado.

        Returns:
            VerifyTokenOut indicando sucesso caso o token seja válido.

        Raises:
            HttpError: Se o token for inválido, estiver corrompido ou expirado.
        """
        token_fp = hashlib.sha256(token.encode()).hexdigest()[:12]
        logger.info(f"Tentativa de verificação de token (fp={token_fp})")
        schema = TokenVerifyInputSchema(token=token)
        # O método levanta HttpError(401) caso o token seja inválido.
        schema.to_response_schema()  # type: ignore[no-untyped-call]
        logger.info(f"Token verificado com sucesso (fp={token_fp})")
        return VerifyTokenOut()
