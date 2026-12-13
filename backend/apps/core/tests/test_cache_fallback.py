from unittest.mock import MagicMock, patch

import pytest

from config.settings.development import (
    _build_redis_cache_location as dev_build_redis_location,
)
from config.settings.development import _is_redis_available
from config.settings.production import (
    _build_redis_cache_location as prod_build_redis_location,
)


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
        assert prod_build_redis_location(redis_url) == expected
        assert dev_build_redis_location(redis_url) == expected
