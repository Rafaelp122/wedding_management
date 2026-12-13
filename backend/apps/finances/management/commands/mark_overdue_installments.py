import logging
from datetime import date
from typing import Any

from django.core.management.base import BaseCommand

from apps.finances.services.installment_service import InstallmentService
from apps.tenants.context import tenant_context
from apps.tenants.models import Company


logger = logging.getLogger(__name__)


class Command(BaseCommand):
    """Comando de verificação e atualização de parcelas vencidas."""

    help = "Marca como OVERDUE todas as parcelas PENDING com due_date < hoje"

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--company-id",
            type=int,
            default=None,
            help="ID opcional da empresa para restringir o escopo das parcelas.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        company_id = options.get("company_id")
        company: Company | None = None

        if company_id is not None:
            company = Company.objects.filter(id=company_id).first()
            if company is None:
                self.stdout.write(
                    self.style.ERROR(f"Empresa com ID {company_id} não encontrada.")
                )
                return

        today = date.today()
        if company is not None:
            with tenant_context(company):
                updated = InstallmentService.mark_overdue_installments(
                    company=company,
                    today=today,
                )
        else:
            updated = InstallmentService.mark_overdue_installments(today=today)

        if updated == 0:
            self.stdout.write(self.style.SUCCESS("Nenhuma parcela vencida encontrada."))
            return

        self.stdout.write(
            self.style.WARNING(
                f"{updated} parcela(s) marcada(s) como OVERDUE "
                f"(vencidas antes de {today})."
            )
        )
        logger.info(
            "mark_overdue_installments: %d parcela(s) marcada(s) como OVERDUE.",
            updated,
        )
