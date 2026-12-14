"""
Selectors de agregação de dados para relatórios consolidados do casamento.
"""

import logging
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from apps.contracts.models import Contract
from apps.finances.models import BudgetCategory, Installment
from apps.reporting.selectors.dashboard_selectors import (
    wedding_overview_selector,
)
from apps.scheduler.models import Task
from apps.tenants.context import get_current_tenant_id
from apps.weddings.models import Wedding
from apps.weddings.selectors import wedding_get_selector


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class WeddingReportDataDTO:
    """DTO imutável contendo os dados agregados para geração de relatórios."""

    wedding: Wedding
    overview: dict[str, Any]
    categories: list[BudgetCategory]
    installments: list[Installment]
    contracts: list[Contract]
    tasks: list[Task]


def wedding_report_data_selector(
    *,
    wedding_uuid: UUID | str,
) -> WeddingReportDataDTO:
    """Agrega todos os conjuntos de dados necessários para a geração de relatórios."""
    uuid_obj = (
        UUID(str(wedding_uuid)) if not isinstance(wedding_uuid, UUID) else wedding_uuid
    )
    wedding = wedding_get_selector(uuid=uuid_obj)
    overview = wedding_overview_selector(wedding_uuid=uuid_obj)

    logger.info(
        "Agregando dados de relatório para casamento uuid=%s, company_id=%s",
        wedding.uuid,
        get_current_tenant_id(),
    )

    categories = list(
        BudgetCategory.objects.with_total_spent()
        .filter(budget__wedding=wedding)
        .order_by("name")
    )
    installments = list(
        Installment.objects.filter(wedding=wedding)
        .select_related("expense")
        .order_by("due_date")
    )
    contracts = list(
        Contract.objects.filter(wedding=wedding)
        .select_related("supplier")
        .order_by("created_at")
    )
    tasks = list(
        Task.objects.filter(wedding=wedding).order_by("is_completed", "due_date")
    )

    return WeddingReportDataDTO(
        wedding=wedding,
        overview=overview,
        categories=categories,
        installments=installments,
        contracts=contracts,
        tasks=tasks,
    )
