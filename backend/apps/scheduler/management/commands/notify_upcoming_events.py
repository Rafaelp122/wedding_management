"""Comando para verificar eventos próximos com lembrete ativo e enviar notificações."""

import logging
from typing import Any

from django.core.management.base import BaseCommand

from apps.scheduler.services.events import EventService
from apps.tenants.context import tenant_context
from apps.tenants.models import Company


logger = logging.getLogger(__name__)


class Command(BaseCommand):
    """Comando de envio diário de lembretes para eventos próximos."""

    help = (
        "Verifica eventos futuros com lembrete habilitado dentro da janela configurada "
        "e dispara notificações assíncronas idempotentes aos usuários da empresa."
    )

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--window-hours",
            type=int,
            default=24,
            help="Janela futura em horas para disparo de lembretes (padrão: 24).",
        )
        parser.add_argument(
            "--company-id",
            type=int,
            default=None,
            help="ID opcional da empresa para restringir o escopo dos lembretes.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        window_hours = options.get("window_hours", 24)
        company_id = options.get("company_id")
        company: Company | None = None

        if company_id is not None:
            company = Company.objects.filter(id=company_id).first()
            if company is None:
                self.stdout.write(
                    self.style.ERROR(f"Empresa com ID {company_id} não encontrada.")
                )
                return

        logger.info(
            "Iniciando verificação de lembretes de eventos (window=%dh)...",
            window_hours,
        )

        if company is not None:
            with tenant_context(company):
                total_notified = EventService.notify_upcoming_events(
                    company=company,
                    window_hours=window_hours,
                )
        else:
            total_notified = EventService.notify_upcoming_events(
                company=None,
                window_hours=window_hours,
            )

        if total_notified == 0:
            self.stdout.write(
                self.style.SUCCESS("Nenhum lembrete de evento necessário.")
            )
            return

        self.stdout.write(
            self.style.SUCCESS(
                f"{total_notified} evento(s) geraram lembretes com sucesso."
            )
        )
        logger.info(
            "Verificação de lembretes concluída: %d evento(s) notificados.",
            total_notified,
        )
