import os
from unittest.mock import MagicMock, patch

import pytest
import sentry_sdk

from config.settings.base import _build_redis_cache_location
from config.settings.development import _is_redis_available


class TestCacheFallbackRegression:
    """Testes de regressão para o fallback gracioso de cache Redis/LocMem."""

    @patch("socket.create_connection")
    def test_redis_available_returns_true_when_socket_connects(
        self, mock_connect: MagicMock
    ) -> None:
        """Verifica se _is_redis_available retorna True com socket online."""
        mock_connect.return_value.__enter__.return_value = MagicMock()
        assert _is_redis_available("redis://localhost:6379") is True

    @patch("socket.create_connection", side_effect=OSError("Connection refused"))
    def test_redis_available_returns_false_when_socket_fails(
        self, mock_connect: MagicMock
    ) -> None:
        """Verifica se _is_redis_available retorna False com Redis offline."""
        assert _is_redis_available("redis://localhost:6379") is False

    @pytest.mark.parametrize(
        ("redis_url", "expected"),
        [
            ("redis://localhost:6379", "redis://localhost:6379/1"),
            ("redis://localhost:6379/", "redis://localhost:6379/1"),
            ("redis://localhost:6379/0", "redis://localhost:6379/0"),
            (
                "rediss://user:pwd@upstash.io:6379?ssl_cert_reqs=none",
                "rediss://user:pwd@upstash.io:6379/1?ssl_cert_reqs=none",
            ),
        ],
    )
    def test_build_redis_cache_location_preserves_db_and_query(
        self, redis_url: str, expected: str
    ) -> None:
        """Verifica que DB existente ou query params na REDIS_URL não são corrompidos."""
        assert _build_redis_cache_location(redis_url) == expected

    def test_sentry_is_disabled_during_tests(self) -> None:
        """Garante que o ambiente de testes nunca inicializa o Sentry real."""
        assert os.environ.get("SENTRY_DSN", "") == ""
        assert not sentry_sdk.get_client().is_active()

    def test_importing_production_settings_does_not_init_sentry_in_tests(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Importar config.settings.production em testes não pode ativar o Sentry."""
        import importlib

        import config.settings.production as prod_settings

        monkeypatch.setenv(
            "SENTRY_DSN", "https://examplePublicKey@o0.ingest.sentry.io/0"
        )
        with patch("sentry_sdk.init") as mock_init:
            importlib.reload(prod_settings)
            mock_init.assert_not_called()
