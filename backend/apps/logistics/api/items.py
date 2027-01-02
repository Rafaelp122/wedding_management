from django.db.models import QuerySet
from ninja.pagination import paginate
from ninja_extra import Router
from pydantic import UUID4

from apps.core.constants import MUTATION_ERROR_RESPONSES, READ_ERROR_RESPONSES
from apps.logistics.models.item import Item
from apps.logistics.schemas import (
    ItemDiscardIn,
    ItemIn,
    ItemOut,
    ItemPatchIn,
    ItemProcurementTransitionIn,
    ItemStatusTransitionIn,
    ItemSummaryOut,
)
from apps.logistics.selectors import (
    item_get_selector,
    item_list_selector,
    item_summary_selector,
)
from apps.logistics.services.item_service import ItemService
from apps.users.types import AuthRequest


items_router = Router(tags=["Logistics"])


@items_router.get("/", response=list[ItemOut], operation_id="logistics_items_list")
@paginate
def list_items(
    request: AuthRequest,
    wedding_id: UUID4 | None = None,
    status: str | None = None,
    search: str | None = None,
    contract_id: UUID4 | None = None,
    expense_id: UUID4 | None = None,
    unlinked_only: bool = False,
    scope_status: str | None = None,
    delivery_status: str | None = None,
    procurement_status: str | None = None,
) -> QuerySet[Item]:
    """
    Lista os itens e materiais logísticos gerados nas tabelas de aprovação.
    Permite filtrar por casamento, aquisição, busca, contrato, despesa avulsa,
    itens sem vínculo, escopo, entrega e cotação.
    """
    return item_list_selector(
        wedding_id=wedding_id,
        status=status,
        search=search,
        contract_id=contract_id,
        expense_id=expense_id,
        unlinked_only=unlinked_only,
        scope_status=scope_status,
        delivery_status=delivery_status,
        procurement_status=procurement_status,
    )


@items_router.get(
    "/summary/",
    response={200: ItemSummaryOut, **READ_ERROR_RESPONSES},
    operation_id="logistics_items_summary_get",
)
def get_items_summary(
    request: AuthRequest,
    wedding_id: UUID4 | None = None,
) -> dict[str, int]:
    """Retorna contadores agregados dos itens logísticos por dimensão."""
    return item_summary_selector(wedding_id=wedding_id)


@items_router.get(
    "/{uuid:uuid}/",
    response={200: ItemOut, **READ_ERROR_RESPONSES},
    operation_id="logistics_items_read",
)
def retrieve_item(request: AuthRequest, uuid: UUID4) -> Item:
    """
    Mostra os detalhes nominais de um item logístico específico.
    """
    return item_get_selector(uuid=uuid)


@items_router.post(
    "/",
    response={201: ItemOut, **MUTATION_ERROR_RESPONSES},
    operation_id="logistics_items_create",
)
def create_item(request: AuthRequest, payload: ItemIn) -> tuple[int, Item]:
    """
    Adiciona um recurso físico no painel de acompanhamento.
    Parte do planejamento logístico de um evento.
    """
    item = ItemService.create(payload=payload)
    return 201, item


@items_router.patch(
    "/{uuid:uuid}/",
    response={200: ItemOut, **MUTATION_ERROR_RESPONSES},
    operation_id="logistics_items_update",
)
def update_item(request: AuthRequest, uuid: UUID4, payload: ItemPatchIn) -> Item:
    """
    Atualiza quantidades ou informações de apoio do lote do item em questão.
    """
    item = item_get_selector(uuid=uuid)
    return ItemService.update(instance=item, payload=payload)


@items_router.delete(
    "/{uuid:uuid}/",
    response={204: None, **MUTATION_ERROR_RESPONSES},
    operation_id="logistics_items_delete",
)
def delete_item(request: AuthRequest, uuid: UUID4) -> tuple[int, None]:
    """
    Exclui permanentemente o indicativo do item.
    Remove das listas logísticas rastreadas pelo Planner.
    """
    item = item_get_selector(uuid=uuid)
    ItemService.delete(instance=item)
    return 204, None


@items_router.post(
    "/{uuid:uuid}/transition-status/",
    response={200: ItemOut, **MUTATION_ERROR_RESPONSES},
    operation_id="logistics_items_transition_status",
)
def transition_item_status(
    request: AuthRequest, uuid: UUID4, payload: ItemStatusTransitionIn
) -> Item:
    """
    Transita o status de aquisição de um item logístico (PENDING → IN_PROGRESS → DONE).
    """
    item = item_get_selector(uuid=uuid)
    return ItemService.transition_status(
        instance=item,
        new_status=payload.acquisition_status,
    )


@items_router.post(
    "/{uuid:uuid}/start/",
    response={200: ItemOut, **MUTATION_ERROR_RESPONSES},
    operation_id="logistics_items_start",
)
def start_item(request: AuthRequest, uuid: UUID4) -> Item:
    """
    Inicia a aquisição do item logístico, transitando para EM ANDAMENTO.
    """
    item = item_get_selector(uuid=uuid)
    return ItemService.start(instance=item)


@items_router.post(
    "/{uuid:uuid}/complete/",
    response={200: ItemOut, **MUTATION_ERROR_RESPONSES},
    operation_id="logistics_items_complete",
)
def complete_item(request: AuthRequest, uuid: UUID4) -> Item:
    """
    Conclui a aquisição do item logístico, transitando para CONCLUÍDO.
    """
    item = item_get_selector(uuid=uuid)
    return ItemService.complete(instance=item)


@items_router.post(
    "/{uuid:uuid}/reopen/",
    response={200: ItemOut, **MUTATION_ERROR_RESPONSES},
    operation_id="logistics_items_reopen",
)
def reopen_item(request: AuthRequest, uuid: UUID4) -> Item:
    """
    Reabre um item logístico concluído, transitando de volta para EM ANDAMENTO.
    """
    item = item_get_selector(uuid=uuid)
    return ItemService.reopen(instance=item)


@items_router.post(
    "/{uuid:uuid}/revert-to-pending/",
    response={200: ItemOut, **MUTATION_ERROR_RESPONSES},
    operation_id="logistics_items_revert_to_pending",
)
def revert_item_to_pending(request: AuthRequest, uuid: UUID4) -> Item:
    """
    Reverte o item logístico de volta para PENDENTE.
    """
    item = item_get_selector(uuid=uuid)
    return ItemService.revert_to_pending(instance=item)


@items_router.post(
    "/{uuid:uuid}/discard/",
    response={200: ItemOut, **MUTATION_ERROR_RESPONSES},
    operation_id="logistics_items_discard",
)
def discard_item(request: AuthRequest, uuid: UUID4, payload: ItemDiscardIn) -> Item:
    """
    Descarta um item do escopo registrando compulsoriamente a justificativa (RF-15).
    """
    item = item_get_selector(uuid=uuid)
    return ItemService.discard(
        instance=item,
        reason=payload.rejection_reason,
    )


@items_router.post(
    "/{uuid:uuid}/include/",
    response={200: ItemOut, **MUTATION_ERROR_RESPONSES},
    operation_id="logistics_items_include",
)
def include_item(request: AuthRequest, uuid: UUID4) -> Item:
    """
    Reintegra um item previamente descartado de volta ao escopo aprovado do evento.
    """
    item = item_get_selector(uuid=uuid)
    return ItemService.include(instance=item)


@items_router.post(
    "/{uuid:uuid}/deliver/",
    response={200: ItemOut, **MUTATION_ERROR_RESPONSES},
    operation_id="logistics_items_deliver",
)
def deliver_item(request: AuthRequest, uuid: UUID4) -> Item:
    """
    Registra a conferência física e entrega do material no local do evento (RF-15).
    """
    item = item_get_selector(uuid=uuid)
    return ItemService.deliver(instance=item)


@items_router.post(
    "/{uuid:uuid}/return/",
    response={200: ItemOut, **MUTATION_ERROR_RESPONSES},
    operation_id="logistics_items_return",
)
def return_item(request: AuthRequest, uuid: UUID4) -> Item:
    """
    Registra a devolução física do material após o término do evento.
    """
    item = item_get_selector(uuid=uuid)
    return ItemService.mark_returned(instance=item)


@items_router.post(
    "/{uuid:uuid}/transition-procurement/",
    response={200: ItemOut, **MUTATION_ERROR_RESPONSES},
    operation_id="logistics_items_transition_procurement",
)
def transition_item_procurement(
    request: AuthRequest, uuid: UUID4, payload: ItemProcurementTransitionIn
) -> Item:
    """
    Atualiza o status de cotação/contratação do item (A_COTAR, EM_NEGOCIACAO, CONTRATADO).
    """
    item = item_get_selector(uuid=uuid)
    return ItemService.transition_procurement(
        instance=item,
        procurement_status=payload.procurement_status,
    )
