from django.db.models import QuerySet
from ninja.pagination import paginate
from ninja_extra import Router
from pydantic import UUID4

from apps.core.constants import MUTATION_ERROR_RESPONSES, READ_ERROR_RESPONSES
from apps.finances.models.budget import Budget
from apps.finances.schemas import BudgetIn, BudgetOut, BudgetPatchIn
from apps.finances.selectors import (
    budget_get_for_wedding_selector,
    budget_get_selector,
    budget_list_selector,
)
from apps.finances.services.budget_service import BudgetService
from apps.users.types import AuthRequest


budgets_router = Router(tags=["Finances"])


@budgets_router.get("/", response=list[BudgetOut], operation_id="finances_budgets_list")
@paginate
def list_budgets(
    request: AuthRequest, wedding_id: UUID4 | None = None
) -> QuerySet[Budget]:
    """
    Lista as estatísticas de orçamento geral de todos os casamentos.
    """
    return budget_list_selector(wedding_id=wedding_id)


@budgets_router.get(
    "/{uuid}/",
    response={200: BudgetOut, **READ_ERROR_RESPONSES},
    operation_id="finances_budgets_read",
)
def get_budget(request: AuthRequest, uuid: UUID4) -> Budget:
    """
    Retorna os totais e os saldos remanescentes autorizados de um projeto macro.
    """
    return budget_get_selector(uuid=uuid)


@budgets_router.post(
    "/",
    response={201: BudgetOut, **MUTATION_ERROR_RESPONSES},
    operation_id="finances_budgets_create",
)
def create_budget(request: AuthRequest, payload: BudgetIn) -> tuple[int, Budget]:
    """
    Cria um novo orçamento mestre para um casamento.
    """
    created = BudgetService.create(payload)
    return 201, budget_get_selector(wedding_id=created.wedding_id)


@budgets_router.get(
    "/for-wedding/{wedding_uuid}/",
    response={200: BudgetOut, **READ_ERROR_RESPONSES},
    operation_id="finances_budgets_for_wedding",
)
def get_budget_for_wedding(request: AuthRequest, wedding_uuid: UUID4) -> Budget:
    """
    Retorna o orçamento de um casamento específico (lazy-create) com métricas BR-F06.
    """
    BudgetService.get_or_create_for_wedding(wedding_uuid)
    return budget_get_for_wedding_selector(wedding_uuid)


@budgets_router.patch(
    "/{uuid}/",
    response={200: BudgetOut, **MUTATION_ERROR_RESPONSES},
    operation_id="finances_budgets_update",
)
def update_budget(request: AuthRequest, uuid: UUID4, payload: BudgetPatchIn) -> Budget:
    """
    Atualiza métricas mestres de gasto e painéis globais.
    Contorna referências numéricas totais.
    """
    instance = budget_get_selector(uuid=uuid)
    BudgetService.update(instance, payload)
    return budget_get_selector(wedding_id=instance.wedding_id)
