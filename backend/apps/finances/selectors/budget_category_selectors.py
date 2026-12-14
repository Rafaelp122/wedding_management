"""
Selectors de leitura para o domínio de Categorias Orçamentárias (BudgetCategory).
Consultas otimizadas e encapsuladas de leitura para BudgetCategory.
"""

from __future__ import annotations

from uuid import UUID

from django.core.exceptions import ValidationError

from apps.core.exceptions import ObjectNotFoundError
from apps.finances.managers import BudgetCategoryQuerySet
from apps.finances.models import BudgetCategory


def budget_category_list_selector(
    budget_id: UUID | str | None = None,
    wedding_id: UUID | str | None = None,
) -> BudgetCategoryQuerySet:
    """Lista categorias de orçamento vinculadas ao tenant ativo com filtros opcionais."""
    qs: BudgetCategoryQuerySet = (
        BudgetCategory.objects.with_total_spent().select_related("budget", "wedding")
    )
    if budget_id:
        qs = qs.for_budget(budget_id)
    if wedding_id:
        qs = qs.for_wedding(wedding_id)
    return qs


def budget_category_get_selector(
    uuid: UUID | str,
) -> BudgetCategory:
    """
    Recupera uma categoria de orçamento específica pelo UUID.

    Raises:
        ObjectNotFoundError: Se a categoria não for encontrada, não pertencer
            ao tenant ativo ou não houver contexto de tenant.
    """
    try:
        return (
            BudgetCategory.objects.with_total_spent()
            .select_related("budget", "wedding")
            .get(uuid=uuid)
        )
    except (BudgetCategory.DoesNotExist, ValueError, ValidationError) as e:
        raise ObjectNotFoundError(
            detail="Categoria de orçamento não encontrada.",
            code="budget_category_not_found_or_denied",
        ) from e
