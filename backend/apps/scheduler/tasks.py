"""
Tarefas assíncronas do domínio de Agendamento e Checklist (Scheduler).
Utiliza a infraestrutura de background jobs nativa django.tasks (ADR-017 / ADR-031).
"""

from __future__ import annotations

import logging
from datetime import timedelta

from django.tasks import task
from django.utils import timezone

from apps.scheduler.services.templates import (
    DEFAULT_CHECKLIST_TEMPLATES,
    get_template_checklist_items,
)


logger = logging.getLogger(__name__)


@task()
def generate_checklist_from_template_task(
    company_id: int | str,
    wedding_uuid: str,
    template: str | None = None,
) -> None:
    """
    Gera automaticamente o checklist operacional inicial para um casamento ativado (RFC-001 / RF-18).
    Executado de forma assíncrona desacoplada via django.tasks.
    """
    from django.db import transaction

    from apps.scheduler.models import ChecklistItem
    from apps.tenants.context import tenant_context
    from apps.tenants.selectors import resolve_active_company
    from apps.weddings.models import Wedding

    company = resolve_active_company(company_id)
    if company is None:
        logger.warning(
            "Geração de checklist ignorada: empresa %s inativa ou inexistente.",
            company_id,
        )
        return

    with transaction.atomic(), tenant_context(company):
        wedding = Wedding.objects.filter(uuid=wedding_uuid).first()
        if not wedding:
            logger.warning(
                "Casamento %s não encontrado para empresa %s na geração de checklist.",
                wedding_uuid,
                company.id,
            )
            return

        # Se já existirem itens de checklist, evita duplicidade
        if ChecklistItem.objects.for_wedding(wedding).exists():
            logger.info(
                "Casamento %s já possui itens de checklist cadastrados. Pulando geração.",
                wedding.uuid,
            )
            return

        template_items = get_template_checklist_items(template)
        wedding_date = wedding.date
        today = timezone.localdate()

        items_to_create = []
        for item_data in template_items:
            due_date = None
            if wedding_date:
                offset: int = int(item_data["offset_days"])
                due_date = wedding_date - timedelta(days=offset)
                if due_date < today:
                    due_date = today + timedelta(days=7)

            items_to_create.append(
                ChecklistItem(
                    wedding=wedding,
                    title=str(item_data["title"]),
                    description=str(item_data["description"]),
                    priority=str(item_data["priority"]),
                    due_date=due_date,
                    is_completed=False,
                )
            )

        ChecklistItem.objects.bulk_create(items_to_create)
        logger.info(
            "Checklist gerado com sucesso: %d itens criados para o casamento %s (template=%s, empresa %s).",
            len(items_to_create),
            wedding.uuid,
            template or "default",
            company.id,
        )


__all__ = [
    "DEFAULT_CHECKLIST_TEMPLATES",
    "generate_checklist_from_template_task",
]
