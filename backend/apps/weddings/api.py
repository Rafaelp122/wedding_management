from collections.abc import Sequence
from typing import Any

from django.db.models import QuerySet
from ninja.pagination import paginate
from ninja_extra import Router
from pydantic import UUID4

from apps.core.constants import MUTATION_ERROR_RESPONSES, READ_ERROR_RESPONSES
from apps.reporting.selectors.summaries.wedding import WeddingSummarySelector
from apps.users.types import AuthRequest
from apps.weddings.models import Wedding, WeddingClient
from apps.weddings.schemas import (
    ConvertToPlanningIn,
    PlannerContractIn,
    PlannerContractOut,
    WeddingByMonthOut,
    WeddingIn,
    WeddingLookupOut,
    WeddingOut,
    WeddingParticipantIn,
    WeddingParticipantOut,
    WeddingPatchIn,
    WeddingProposalIn,
)
from apps.weddings.selectors import (
    wedding_count_by_month_selector,
    wedding_get_selector,
    wedding_lookup_selector,
)
from apps.weddings.services import (
    WeddingService,
    add_wedding_participant,
    remove_wedding_participant,
)


router = Router(tags=["Weddings"])


@router.get("/lookup/", response=list[WeddingLookupOut], operation_id="weddings_lookup")
def list_weddings_lookup(request: AuthRequest) -> QuerySet[Wedding]:
    """Retorna lista simplificada de casamentos para comboboxes."""
    return wedding_lookup_selector()


@router.get("/", response=list[WeddingOut], operation_id="weddings_list")
@paginate
def list_weddings(
    request: AuthRequest,
    search: str = "",
    status: str = "",
) -> QuerySet[Wedding]:
    return WeddingSummarySelector.list_weddings_with_metrics(
        search=search, status=status
    )


@router.get(
    "/by-month/",
    response=list[WeddingByMonthOut],
    operation_id="weddings_by_month",
)
def list_weddings_by_month(
    request: AuthRequest,
    year: int,
) -> Sequence[dict[str, int]]:
    """Retorna a quantidade de casamentos por mês no ano informado."""
    return wedding_count_by_month_selector(year=year)


@router.post(
    "/proposals/",
    response={201: WeddingOut, **MUTATION_ERROR_RESPONSES},
    operation_id="create_wedding_proposal",
)
def create_wedding_proposal(
    request: AuthRequest,
    payload: WeddingProposalIn,
) -> tuple[int, Wedding]:
    """Cria uma proposta de casamento com status inicial PROPOSAL."""
    wedding = WeddingService.create_proposal(payload=payload)
    return 201, wedding_get_selector(uuid=wedding.uuid)


@router.get(
    "/{uuid:uuid}/",
    response={200: WeddingOut, **READ_ERROR_RESPONSES},
    operation_id="weddings_read",
)
def retrieve_wedding(request: AuthRequest, uuid: UUID4) -> Wedding:
    return WeddingSummarySelector.get_wedding_with_metrics(uuid=uuid)


@router.post(
    "/",
    response={201: WeddingOut, **MUTATION_ERROR_RESPONSES},
    operation_id="weddings_create",
)
def create_wedding(request: AuthRequest, payload: WeddingIn) -> tuple[int, Wedding]:
    wedding = WeddingService.create(payload=payload)
    return 201, wedding_get_selector(uuid=wedding.uuid)


@router.patch(
    "/{uuid:uuid}/",
    response={200: WeddingOut, **MUTATION_ERROR_RESPONSES},
    operation_id="weddings_update",
)
def update_wedding(
    request: AuthRequest,
    uuid: UUID4,
    payload: WeddingPatchIn,
) -> Wedding:
    instance = wedding_get_selector(uuid=uuid)
    WeddingService.update(instance=instance, payload=payload)
    return wedding_get_selector(uuid=uuid)


@router.delete(
    "/{uuid:uuid}/",
    response={204: None, **MUTATION_ERROR_RESPONSES},
    operation_id="weddings_delete",
)
def delete_wedding(request: AuthRequest, uuid: UUID4) -> tuple[int, None]:
    instance = wedding_get_selector(uuid=uuid)
    WeddingService.delete(instance=instance)
    return 204, None


@router.post(
    "/{uuid:uuid}/complete/",
    response={200: WeddingOut, **MUTATION_ERROR_RESPONSES},
    operation_id="weddings_complete",
)
def complete_wedding(request: AuthRequest, uuid: UUID4) -> Wedding:
    """Caso de uso: Conclui um casamento existente garantindo data válida."""
    instance = wedding_get_selector(uuid=uuid)
    WeddingService.complete(instance=instance)
    return wedding_get_selector(uuid=uuid)


@router.post(
    "/{uuid:uuid}/cancel/",
    response={200: WeddingOut, **MUTATION_ERROR_RESPONSES},
    operation_id="weddings_cancel",
)
def cancel_wedding(request: AuthRequest, uuid: UUID4) -> Wedding:
    """Caso de uso: Cancela um casamento em andamento."""
    instance = wedding_get_selector(uuid=uuid)
    WeddingService.cancel(instance=instance)
    return wedding_get_selector(uuid=uuid)


@router.post(
    "/{uuid:uuid}/reopen/",
    response={200: WeddingOut, **MUTATION_ERROR_RESPONSES},
    operation_id="weddings_reopen",
)
def reopen_wedding(request: AuthRequest, uuid: UUID4) -> Wedding:
    """
    Caso de uso: Reabre um casamento cancelado voltando para em andamento.
    """
    instance = wedding_get_selector(uuid=uuid)
    WeddingService.reopen(instance=instance)
    return wedding_get_selector(uuid=uuid)


@router.post(
    "/{uuid:uuid}/planner-contract/",
    response={
        200: PlannerContractOut,
        201: PlannerContractOut,
        **MUTATION_ERROR_RESPONSES,
    },
    operation_id="save_planner_contract",
)
def save_planner_contract_endpoint(
    request: AuthRequest,
    uuid: UUID4,
    payload: PlannerContractIn,
) -> tuple[int, Any]:
    """Cria ou atualiza o contrato de honorários da assessoria para o casamento."""
    wedding = wedding_get_selector(uuid=uuid)
    contract, created = WeddingService.save_planner_contract(
        wedding=wedding, payload=payload
    )
    status_code = 201 if created else 200
    return status_code, contract


@router.post(
    "/{uuid:uuid}/convert-to-planning/",
    response={200: WeddingOut, **MUTATION_ERROR_RESPONSES},
    operation_id="convert_wedding_to_planning",
)
def convert_to_planning_endpoint(
    request: AuthRequest,
    uuid: UUID4,
    payload: ConvertToPlanningIn | None = None,
) -> Wedding:
    """Converte uma proposta em planejamento ativo gerando as despesas de honorários."""
    category_id = payload.category_id if payload else None
    WeddingService.convert_wedding_to_planning(
        wedding_id=uuid,
        category_id=category_id,
    )
    return wedding_get_selector(uuid=uuid)


@router.post(
    "/{uuid:uuid}/participants/",
    response={201: WeddingParticipantOut, **MUTATION_ERROR_RESPONSES},
    operation_id="add_wedding_participant",
)
def add_wedding_participant_endpoint(
    request: AuthRequest,
    uuid: UUID4,
    payload: WeddingParticipantIn,
) -> tuple[int, WeddingClient]:
    """Adiciona um cliente como participante vinculado a um casamento."""
    participant = add_wedding_participant(
        wedding_id=uuid,
        client_id=payload.client_id,
        role=payload.role,
        is_primary_signatory=payload.is_primary_signatory,
        notes=payload.notes,
    )
    return 201, participant


@router.delete(
    "/{uuid:uuid}/participants/{uuid:participant_uuid}/",
    response={204: None, **MUTATION_ERROR_RESPONSES},
    operation_id="remove_wedding_participant",
)
def remove_wedding_participant_endpoint(
    request: AuthRequest,
    uuid: UUID4,
    participant_uuid: UUID4,
) -> tuple[int, None]:
    """Remove um participante vinculado a um casamento."""
    remove_wedding_participant(
        wedding_id=uuid,
        participant_id=participant_uuid,
    )
    return 204, None
