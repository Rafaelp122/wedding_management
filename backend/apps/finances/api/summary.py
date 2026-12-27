from typing import Any

from ninja_extra import Router
from pydantic import UUID4

from apps.core.constants import READ_ERROR_RESPONSES
from apps.finances.schemas import FinancesSummaryOut
from apps.finances.selectors import finances_summary_selector
from apps.users.types import AuthRequest


finances_summary_router = Router(tags=["Finances"])


@finances_summary_router.get(
    "/summary/",
    response={200: FinancesSummaryOut, **READ_ERROR_RESPONSES},
    operation_id="finances_summary_read",
)
def get_finances_summary(
    request: AuthRequest,
    wedding_id: UUID4 | None = None,
) -> dict[str, Any]:
    """
    Retorna KPIs financeiros consolidados do casamento informado ou do tenant ativo.
    """
    return finances_summary_selector(wedding_id=wedding_id)
