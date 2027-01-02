"""
Selectors para o Dashboard consolidado e visão geral de casamento no app Reporting.
"""

from __future__ import annotations

import logging
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from apps.logistics.interfaces import get_wedding_items_summary
from apps.reporting.selectors.summaries import (
    ContractSummarySelector,
    FinancialSummarySelector,
    TaskSummarySelector,
    WeddingSummarySelector,
)
from apps.tenants.context import get_current_tenant_id
from apps.weddings.selectors import wedding_get_selector


logger = logging.getLogger(__name__)


def dashboard_summary_selector() -> dict[str, Any]:
    """
    Gera um resumo consolidado de indicadores importantes para o dashboard da empresa.

    Busca estatísticas financeiras gerais (parcelas a vencer e atrasadas),
    quantidade de tarefas urgentes, contratos pendentes, listas de detalhamento
    e uma listagem de casamentos críticos ocorrendo nos próximos 90 dias com pendências.
    """
    tenant_id = get_current_tenant_id()
    logger.info(f"Computando resumo do dashboard para company_id={tenant_id}")
    today = date.today()

    pending_7d = FinancialSummarySelector.pending_installments_7d(today=today)
    overdue_amount, overdue_count = FinancialSummarySelector.overdue_installments(
        today=today
    )
    urgent_tasks_count = TaskSummarySelector.urgent_tasks_count(today=today)
    pending_contracts_count = ContractSummarySelector.pending_contracts_count()

    critical_qs = WeddingSummarySelector.critical_weddings(today=today, limit=5)

    critical_weddings = []
    for w in critical_qs:
        days_until = w.get_days_until(today)
        critical_weddings.append(
            {
                "uuid": w.uuid,
                "groom_name": w.groom_name,
                "bride_name": w.bride_name,
                "days_until": days_until,
                "incomplete_tasks": getattr(w, "incomplete_tasks", 0),
                "pending_installments": getattr(w, "pending_installments", 0),
                "overdue_tasks": getattr(w, "overdue_tasks", 0),
                "overdue_installments": getattr(w, "overdue_installments", 0),
            }
        )

    upcoming_installments = FinancialSummarySelector.upcoming_installments_detail(
        today=today, limit=10
    )
    overdue_installments = FinancialSummarySelector.overdue_installments_detail(
        today=today, limit=10
    )
    urgent_tasks = TaskSummarySelector.urgent_tasks_detail(today=today, limit=10)
    pending_contracts = ContractSummarySelector.pending_contracts_detail(limit=10)

    logger.info(
        f"Dashboard resumo computado: company_id={tenant_id}, "
        f"critical_weddings={len(critical_weddings)}"
    )
    return {
        "pending_installments_7d": f"{pending_7d:.2f}",
        "urgent_tasks_count": urgent_tasks_count,
        "overdue_installments_amount": f"{overdue_amount:.2f}",
        "overdue_installments_count": overdue_count,
        "pending_contracts_count": pending_contracts_count,
        "critical_weddings": critical_weddings,
        "upcoming_installments": upcoming_installments,
        "overdue_installments": overdue_installments,
        "urgent_tasks": urgent_tasks,
        "pending_contracts": pending_contracts,
    }


def wedding_overview_selector(
    *,
    wedding_uuid: UUID | str,
) -> dict[str, Any]:
    """
    Computa uma visão geral detalhada de indicadores de um casamento específico.

    Reúne métricas de contagem regressiva, uso do orçamento, progresso de tarefas,
    assinatura de contratos, parcelas financeiras a vencer, tarefas urgentes,
    resumo por categorias de despesa e totais orçados/gastos consolidados.

    Raises:
        ObjectNotFoundError: Se o casamento não for encontrado, acesso negado
            ou não houver contexto de tenant ativo.
    """
    wedding = wedding_get_selector(uuid=wedding_uuid)
    logger.info(
        f"Computando visão geral do casamento uuid={wedding_uuid} "
        f"para company_id={get_current_tenant_id()}"
    )
    today = date.today()
    days_until = wedding.get_days_until(today)

    budget_pct = FinancialSummarySelector.budget_percentage_used(wedding=wedding)
    overdue_installments_count = FinancialSummarySelector.overdue_installments_count(
        wedding=wedding, today=today
    )
    tasks_completed, tasks_total = TaskSummarySelector.wedding_task_stats(
        wedding=wedding
    )
    contracts_signed, contracts_total = ContractSummarySelector.wedding_contract_stats(
        wedding=wedding
    )
    items_agg = get_wedding_items_summary(wedding_uuid=wedding.uuid)
    logistics_summary = {
        "total": items_agg.get("total") or 0,
        "included": items_agg.get("scope_included") or 0,
        "delivered": items_agg.get("delivery_delivered") or 0,
        "to_quote": items_agg.get("procurement_a_cotar") or 0,
    }
    upcoming_installments = FinancialSummarySelector.upcoming_installments(
        wedding=wedding, today=today
    )
    urgent_tasks = TaskSummarySelector.urgent_tasks(wedding=wedding, today=today)
    upcoming_events = TaskSummarySelector.upcoming_events(wedding=wedding, limit=3)
    categories_summary = FinancialSummarySelector.categories_summary(wedding=wedding)

    total_allocated = sum(
        (Decimal(c["allocated"]) for c in categories_summary),
        Decimal("0.00"),
    )
    total_spent = sum(
        (Decimal(c["spent"]) for c in categories_summary),
        Decimal("0.00"),
    )

    logger.info(
        f"Visão geral do casamento uuid={wedding_uuid} computada: "
        f"days_until={days_until}, budget_pct={budget_pct}"
    )
    return {
        "days_until_wedding": days_until,
        "budget_percentage_used": budget_pct,
        "overdue_installments_count": overdue_installments_count,
        "tasks_completed": tasks_completed,
        "tasks_total": tasks_total,
        "contracts_signed": contracts_signed,
        "contracts_total": contracts_total,
        "logistics_summary": logistics_summary,
        "upcoming_installments": upcoming_installments,
        "urgent_tasks": urgent_tasks,
        "upcoming_events": upcoming_events,
        "categories_summary": categories_summary,
        "total_allocated": f"{total_allocated:.2f}",
        "total_spent": f"{total_spent:.2f}",
    }


def dashboard_operations_selector() -> dict[str, Any]:
    """
    Retorna os indicadores operacionais consolidados da empresa (Top 5 de cada):
    próximos casamentos, tarefas urgentes e contratos pendentes.
    """
    logger.info(
        f"Computando painel de operações para company_id={get_current_tenant_id()}"
    )
    today = date.today()

    upcoming_weddings = WeddingSummarySelector.upcoming_weddings_detail(
        today=today, limit=5
    )
    urgent_tasks = TaskSummarySelector.urgent_tasks_detail(today=today, limit=5)
    pending_contracts = ContractSummarySelector.pending_contracts_detail(limit=5)

    return {
        "upcoming_weddings": upcoming_weddings,
        "urgent_tasks": urgent_tasks,
        "pending_contracts": pending_contracts,
    }
