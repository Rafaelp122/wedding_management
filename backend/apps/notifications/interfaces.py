"""Interfaces públicas para o Bounded Context de Notificações (apps.notifications).

Seguindo a ADR-031, este arquivo expõe exclusivamente os contratos de despacho
e criação de notificações para outros domínios, preservando o encapsulamento interno
e garantindo execução em segundo plano pós-commit (transaction.on_commit).
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

from django.db import transaction

from apps.notifications.tasks import dispatch_async_notification_task
from apps.tenants.context import require_current_company


if TYPE_CHECKING:
    from apps.notifications.models import Notification
    from apps.users.models import User


def _format_due_date(due_date: date | str) -> str:
    """Formata a data de vencimento no padrão brasileiro dd/mm/aaaa."""
    if isinstance(due_date, date):
        return due_date.strftime("%d/%m/%Y")
    try:
        return date.fromisoformat(due_date).strftime("%d/%m/%Y")
    except ValueError:
        return due_date


def notify_installment_overdue(
    *,
    installment_uuid: UUID | str,
    expense_uuid: UUID | str | None = None,
    expense_name: str,
    installment_number: int,
    amount: Decimal | str,
    due_date: date | str,
    wedding_uuid: UUID | str | None = None,
    wedding_name: str | None = None,
    users: Sequence[Any],
) -> None:
    """Enfileira notificações de parcela vencida para os usuários do tenant ativo.

    Registra o despacho assíncrono exclusivamente após a confirmação da transação
    (transaction.on_commit) para mitigar envio de notificações em caso de rollback.
    """
    company = require_current_company()
    if not users:
        return

    resolved_wedding_name = wedding_name or ""
    formatted_date = _format_due_date(due_date)
    if wedding_uuid:
        link = (
            f"/weddings/{wedding_uuid}?tab=finances&expense_id={expense_uuid}"
            if expense_uuid
            else f"/weddings/{wedding_uuid}?tab=finances"
        )
    else:
        link = "/weddings"
    message = (
        f"A parcela {installment_number} de '{expense_name}' "
        f"no valor de R$ {amount} venceu em {formatted_date}."
    )

    user_ids = [u.id for u in users if u.is_active]
    for user_id in user_ids:
        send_notification_async(
            company_id=company.id,
            user_id=user_id,
            title="Parcela Vencida",
            message=message,
            notification_type="OVERDUE_INSTALLMENT",
            link=link,
            target_type="installment",
            target_id=installment_uuid,
            wedding_id=wedding_uuid,
            wedding_name=resolved_wedding_name,
        )


def notify_contract_addendum_signed(
    *,
    contract_name: str,
    addendum_amount: Decimal | str,
    addendum_uuid: UUID | str,
    contract_uuid: UUID | str | None = None,
    wedding_uuid: UUID | str | None = None,
    wedding_name: str | None = None,
    users: Sequence[Any],
) -> None:
    """Enfileira notificações de termo aditivo assinado para os usuários do tenant ativo.

    Registra o despacho assíncrono exclusivamente após a confirmação da transação
    (transaction.on_commit) para mitigar envio de notificações em caso de rollback.
    """
    company = require_current_company()
    if not users:
        return

    resolved_wedding_name = wedding_name or ""
    target_contract_uuid = contract_uuid or addendum_uuid
    link = (
        f"/weddings/{wedding_uuid}?tab=logistics&contract_id={target_contract_uuid}"
        if wedding_uuid and contract_uuid
        else "/contracts"
    )
    message = (
        f"Termo aditivo de R$ {addendum_amount} assinado no contrato '{contract_name}'."
    )

    user_ids = [u.id for u in users if u.is_active]
    for user_id in user_ids:
        send_notification_async(
            company_id=company.id,
            user_id=user_id,
            title="Termo Aditivo Assinado",
            message=message,
            notification_type="ADDENDUM_SIGNED",
            link=link,
            target_type="contract",
            target_id=target_contract_uuid,
            wedding_id=wedding_uuid,
            wedding_name=resolved_wedding_name,
        )


def send_notification_async(
    *,
    company_id: int | str,
    user_id: int | str,
    title: str,
    message: str,
    notification_type: str = "GENERAL",
    link: str = "",
    target_type: str = "",
    target_id: UUID | str | None = None,
    wedding_id: UUID | str | None = None,
    wedding_name: str = "",
) -> None:
    """Enfileira o envio assíncrono de notificação genérica pós-commit."""
    target_id_str = str(target_id) if target_id else None
    wedding_id_str = str(wedding_id) if wedding_id else None

    def _enqueue() -> None:
        dispatch_async_notification_task.enqueue(
            company_id=company_id,
            user_id=user_id,
            title=title,
            message=message,
            notification_type=notification_type,
            link=link,
            target_type=target_type,
            target_id=target_id_str,
            wedding_id=wedding_id_str,
            wedding_name=wedding_name,
        )

    transaction.on_commit(_enqueue)


def create_notification(
    *,
    user: User | UUID | str | int,
    title: str,
    message: str,
    notification_type: str = "GENERAL",
    link: str = "",
    target_type: str = "",
    target_id: UUID | str | None = None,
    wedding_id: UUID | str | None = None,
    wedding_name: str | None = None,
) -> Notification:
    """Cria e persiste uma notificação diretamente no domínio de notificações."""
    from apps.notifications.services import NotificationService

    return NotificationService.create_notification(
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
