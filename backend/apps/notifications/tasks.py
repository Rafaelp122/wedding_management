"""Tarefas assíncronas do domínio de Notificações (apps.notifications)."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING
from uuid import UUID

from django.core.exceptions import ValidationError
from django.tasks import task


if TYPE_CHECKING:
    from apps.tenants.models import Company
    from apps.users.models import User


logger = logging.getLogger(__name__)


def _resolve_active_user(company: Company, user_id: int | str | UUID) -> User | None:
    """Resolve um usuário ativo pertencente à empresa por PK ou UUID."""
    from apps.users.models import User

    base_qs = User.objects.filter(company=company, is_active=True)

    if isinstance(user_id, int) and not isinstance(user_id, bool):
        return base_qs.filter(pk=user_id).first()
    if isinstance(user_id, UUID):
        return base_qs.filter(uuid=user_id).first()
    if isinstance(user_id, str):
        raw = user_id.strip()
        try:
            parsed_uuid = UUID(raw)
        except ValueError:
            if raw.isdigit():
                return base_qs.filter(pk=int(raw)).first()
            return None
        try:
            return base_qs.filter(uuid=parsed_uuid).first()
        except (ValidationError, ValueError):
            return None
    return None


@task()
def dispatch_async_notification_task(
    company_id: int | str,
    user_id: int | str,
    title: str,
    message: str,
    notification_type: str = "GENERAL",
    link: str = "",
    target_type: str = "",
    target_id: str | None = None,
    wedding_id: str | None = None,
    wedding_name: str | None = None,
) -> None:
    """Tarefa assíncrona para despacho de notificações in-app."""
    from django.db import transaction

    from apps.notifications.services import NotificationService
    from apps.tenants.context import tenant_context
    from apps.tenants.selectors import resolve_active_company

    company = resolve_active_company(company_id)
    if company is None:
        logger.warning(
            "Notificação assíncrona ignorada: empresa %s inativa ou inexistente.",
            company_id,
        )
        return

    with transaction.atomic(), tenant_context(company):
        user = _resolve_active_user(company, user_id)
        if user is None:
            logger.warning(
                "Notificação assíncrona ignorada: usuário %s inativo, inexistente ou fora da empresa %s.",
                user_id,
                company.id,
            )
            return

        NotificationService.create_notification(
            company=company,
            user=user,
            title=title,
            message=message,
            notification_type=notification_type,
            link=link,
            target_type=target_type,
            target_id=target_id,
            wedding_id=wedding_id,
            wedding_name=wedding_name,
        )
