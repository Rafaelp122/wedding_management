from typing import Any
from unittest.mock import patch

import pytest
from django.http import HttpRequest, HttpResponse

from apps.core.logging import get_request_id, mask_email
from apps.core.middleware import RequestIDMiddleware


class TestRequestIDMiddleware:
    def test_generates_request_id_when_none_provided(self) -> None:
        def get_response(request: HttpRequest) -> HttpResponse:
            return HttpResponse("ok")

        middleware = RequestIDMiddleware(get_response)
        request = HttpRequest()
        request.META = {}

        response = middleware(request)

        assert "X-Request-ID" in response
        assert response["X-Request-ID"]

    def test_uses_provided_request_id_header(self) -> None:
        def get_response(request: HttpRequest) -> HttpResponse:
            return HttpResponse("ok")

        middleware = RequestIDMiddleware(get_response)
        request = HttpRequest()
        request.META = {"HTTP_X_REQUEST_ID": "custom-id-123"}

        response = middleware(request)

        assert response["X-Request-ID"] == "custom-id-123"

    @patch("apps.core.middleware.sentry_sdk.set_context")
    def test_sets_sentry_context_with_request_id(self, mock_set_context: Any) -> None:
        def get_response(request: HttpRequest) -> HttpResponse:
            return HttpResponse("ok")

        middleware = RequestIDMiddleware(get_response)
        request = HttpRequest()
        request.META = {"HTTP_X_REQUEST_ID": "test-id-456"}

        middleware(request)

        mock_set_context.assert_called_once_with(
            "request", {"request_id": "test-id-456"}
        )

    @patch("apps.core.middleware.sentry_sdk.set_context")
    def test_sets_sentry_context_with_generated_id(self, mock_set_context: Any) -> None:
        def get_response(request: HttpRequest) -> HttpResponse:
            return HttpResponse("ok")

        middleware = RequestIDMiddleware(get_response)
        request = HttpRequest()
        request.META = {}

        middleware(request)

        mock_set_context.assert_called_once()
        call_args = mock_set_context.call_args
        assert call_args[0][0] == "request"
        assert "request_id" in call_args[0][1]

    def test_sanitizes_invalid_request_id_and_resets_context(self) -> None:
        observed_ids: list[str] = []

        def get_response(request: HttpRequest) -> HttpResponse:
            observed_ids.append(get_request_id())
            return HttpResponse("ok")

        middleware = RequestIDMiddleware(get_response)
        request = HttpRequest()
        malicious_id = "bad\nid\r\n" + ("x" * 80)
        request.META = {"HTTP_X_REQUEST_ID": malicious_id}

        response = middleware(request)

        assert response["X-Request-ID"] != malicious_id
        assert "\n" not in response["X-Request-ID"]
        assert observed_ids == [response["X-Request-ID"]]
        assert get_request_id() == "system"

    def test_resets_request_id_context_when_view_raises(self) -> None:
        def raising_response(request: HttpRequest) -> HttpResponse:
            assert get_request_id() == "temp-req-id-1"
            raise RuntimeError("Erro simulado no handler")

        middleware = RequestIDMiddleware(raising_response)
        request = HttpRequest()
        request.META = {"HTTP_X_REQUEST_ID": "temp-req-id-1"}

        with pytest.raises(RuntimeError, match="Erro simulado no handler"):
            middleware(request)

        assert get_request_id() == "system"

    @pytest.mark.parametrize(
        ("raw_email", "expected"),
        [
            ("@dominio.com", "***@dominio.com"),
            ("", "***"),
            ("sem-arroba", "***"),
            ("ab@dominio.com", "a*@dominio.com"),
            ("rafael@dominio.com", "r****l@dominio.com"),
        ],
    )
    def test_mask_email_edge_cases(self, raw_email: str, expected: str) -> None:
        assert mask_email(raw_email) == expected
