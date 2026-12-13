import re
import uuid
from collections.abc import Callable
from typing import Any, cast

import sentry_sdk
from django.http import HttpRequest, HttpResponse

from .logging import reset_request_id, set_request_id


_VALID_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


class RequestIDMiddleware:
    """
    Injeta um ID único em cada requisição para permitir o rastreio de logs.
    Sem isto, debugar problemas em concorrência é apenas adivinhação.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]):
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        # 1. Valida X-Request-ID do proxy ou gera um novo UUID seguro
        raw_id = request.headers.get("X-Request-ID", "")
        request_id = (
            raw_id if _VALID_REQUEST_ID_RE.fullmatch(raw_id) else str(uuid.uuid4())
        )

        # 2. Armazena no ContextVar para correlação async/thread-safe nos logs
        token = set_request_id(request_id)

        try:
            # 3. Adiciona ao objeto request caso necessário numa View ou Service
            cast(Any, request).request_id = request_id

            # 4. Propaga para o Sentry como contexto estruturado
            sentry_sdk.set_context("request", {"request_id": request_id})

            # Passa o controlo para a próxima camada (View/Service)
            response = self.get_response(request)

            # 5. Devolve o ID no Header da resposta.
            response["X-Request-ID"] = request_id
            return response
        finally:
            reset_request_id(token)
