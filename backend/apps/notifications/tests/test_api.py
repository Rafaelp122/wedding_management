from typing import Any, cast
from uuid import uuid4

import pytest

from apps.notifications.models import Notification
from apps.notifications.tests.factories import (
    NotificationFactory as _NotificationFactory,
)
from apps.users.models import User
from apps.users.tests.factories import UserFactory as _UserFactory


def NotificationFactory(*args: Any, **kwargs: Any) -> Notification:
    return cast(Notification, _NotificationFactory(*args, **kwargs))


def UserFactory(*args: Any, **kwargs: Any) -> User:
    return cast(User, _UserFactory(*args, **kwargs))


@pytest.mark.django_db
class TestNotificationsAPI:
    """Testes de integração para a API de Notificações In-App."""

    def test_list_notifications_unauthorized(self, client: Any) -> None:
        response = client.get("/api/v1/notifications/")
        assert response.status_code == 401

    def test_list_notifications_success(self, auth_client: Any, user: Any) -> None:
        target_uuid = uuid4()
        wedding_uuid = uuid4()
        n1 = NotificationFactory(
            user=user,
            is_read=False,
            target_type="installment",
            target_id=target_uuid,
            wedding_id=wedding_uuid,
        )
        n2 = NotificationFactory(user=user, is_read=True)

        other_user = UserFactory()
        NotificationFactory(user=other_user)

        response = auth_client.get("/api/v1/notifications/")
        assert response.status_code == 200
        data = response.json()
        items = data["items"] if isinstance(data, dict) and "items" in data else data
        assert len(items) == 2
        uuids = {item["uuid"] for item in items}
        assert str(n1.uuid) in uuids
        assert str(n2.uuid) in uuids

        n1_data = next(item for item in items if item["uuid"] == str(n1.uuid))
        assert n1_data["target_type"] == "installment"
        assert n1_data["target_id"] == str(target_uuid)
        assert n1_data["wedding_id"] == str(wedding_uuid)

    def test_list_notifications_filter_by_is_read(
        self, auth_client: Any, user: Any
    ) -> None:
        n1 = NotificationFactory(user=user, is_read=False)
        NotificationFactory(user=user, is_read=True)

        response = auth_client.get("/api/v1/notifications/?is_read=false")
        assert response.status_code == 200
        data = response.json()
        items = data["items"] if isinstance(data, dict) and "items" in data else data
        assert len(items) == 1
        assert items[0]["uuid"] == str(n1.uuid)

    def test_get_unread_count_success(self, auth_client: Any, user: Any) -> None:
        NotificationFactory(user=user, is_read=False)
        NotificationFactory(user=user, is_read=False)
        NotificationFactory(user=user, is_read=True)

        response = auth_client.get("/api/v1/notifications/unread-count/")
        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 2

    def test_mark_as_read_success(self, auth_client: Any, user: Any) -> None:
        notification = NotificationFactory(user=user, is_read=False)

        response = auth_client.patch(f"/api/v1/notifications/{notification.uuid}/read/")
        assert response.status_code == 200
        data = response.json()
        assert data["is_read"] is True
        assert data["read_at"] is not None

    def test_mark_as_read_not_found(self, auth_client: Any) -> None:
        response = auth_client.patch(f"/api/v1/notifications/{uuid4()}/read/")
        assert response.status_code == 404

    def test_mark_as_read_other_user_notification(
        self, auth_client: Any, user: Any
    ) -> None:
        other_user = UserFactory()
        other_note = NotificationFactory(user=other_user)

        response = auth_client.patch(f"/api/v1/notifications/{other_note.uuid}/read/")
        assert response.status_code == 404

    def test_mark_all_as_read_success(self, auth_client: Any, user: Any) -> None:
        NotificationFactory(user=user, is_read=False)
        NotificationFactory(user=user, is_read=False)
        NotificationFactory(user=user, is_read=True)

        response = auth_client.post("/api/v1/notifications/read-all/")
        assert response.status_code == 200
        data = response.json()
        assert data["marked_count"] == 2

        count_response = auth_client.get("/api/v1/notifications/unread-count/")
        assert count_response.json()["count"] == 0

    def test_delete_notification_api_success(self, auth_client: Any, user: Any) -> None:
        n = NotificationFactory(user=user)
        response = auth_client.delete(f"/api/v1/notifications/{n.uuid}/")
        assert response.status_code == 204

    def test_delete_notification_other_tenant_returns_404(
        self, auth_client: Any
    ) -> None:
        other_user = UserFactory()
        other_note = NotificationFactory(user=other_user)
        response = auth_client.delete(f"/api/v1/notifications/{other_note.uuid}/")
        assert response.status_code == 404

    def test_bulk_mark_as_read_api_success(self, auth_client: Any, user: Any) -> None:
        n1 = NotificationFactory(user=user, is_read=False)
        n2 = NotificationFactory(user=user, is_read=False)
        payload = {"notification_ids": [str(n1.uuid), str(n2.uuid)]}

        response = auth_client.post(
            "/api/v1/notifications/bulk-read/",
            data=payload,
            content_type="application/json",
        )
        assert response.status_code == 200
        assert response.json()["affected_count"] == 2

    def test_bulk_delete_api_success(self, auth_client: Any, user: Any) -> None:
        n1 = NotificationFactory(user=user)
        n2 = NotificationFactory(user=user)
        payload = {"notification_ids": [str(n1.uuid), str(n2.uuid)]}

        response = auth_client.post(
            "/api/v1/notifications/bulk-delete/",
            data=payload,
            content_type="application/json",
        )
        assert response.status_code == 200
        assert response.json()["affected_count"] == 2

    def test_clear_all_api_success(self, auth_client: Any, user: Any) -> None:
        NotificationFactory(user=user)
        NotificationFactory(user=user)

        response = auth_client.delete("/api/v1/notifications/clear-all/")
        assert response.status_code == 200
        assert response.json()["affected_count"] == 2
