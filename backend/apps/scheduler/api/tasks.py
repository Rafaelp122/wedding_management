from typing import Literal

from django.db.models import QuerySet
from ninja.pagination import paginate
from ninja_extra import Router
from pydantic import UUID4

from apps.core.constants import MUTATION_ERROR_RESPONSES, READ_ERROR_RESPONSES
from apps.scheduler.models import Task
from apps.scheduler.schemas import TaskIn, TaskOut, TaskPatchIn
from apps.scheduler.selectors import task_get_selector, task_list_selector
from apps.scheduler.services import TaskService
from apps.users.types import AuthRequest


tasks_router = Router(tags=["Scheduler"])


@tasks_router.get("/", response=list[TaskOut], operation_id="scheduler_tasks_list")
@paginate
def list_tasks(
    request: AuthRequest,
    wedding_id: UUID4 | None = None,
    status: Literal["pending", "overdue", "completed"] | None = None,
) -> QuerySet[Task]:
    """
    Lista tarefas e checklist com suporte a paginação e filtro por status.
    """
    return task_list_selector(wedding_id=wedding_id, status=status)


@tasks_router.get(
    "/{uuid}/",
    response={200: TaskOut, **READ_ERROR_RESPONSES},
    operation_id="scheduler_tasks_read",
)
def get_task(request: AuthRequest, uuid: UUID4) -> Task:
    """
    Retorna os detalhes de uma tarefa específica do checklist pelo UUID.
    """
    return task_get_selector(uuid=uuid)


@tasks_router.post(
    "/",
    response={201: TaskOut, **MUTATION_ERROR_RESPONSES},
    operation_id="scheduler_tasks_create",
)
def create_task(request: AuthRequest, payload: TaskIn) -> tuple[int, Task]:
    """
    Cria uma nova tarefa no checklist.
    """
    created = TaskService.create(payload)
    return 201, task_get_selector(uuid=created.uuid)


@tasks_router.patch(
    "/{uuid}/",
    response={200: TaskOut, **MUTATION_ERROR_RESPONSES},
    operation_id="scheduler_tasks_update",
)
def update_task(request: AuthRequest, uuid: UUID4, payload: TaskPatchIn) -> Task:
    """
    Atualiza uma tarefa (incluindo marcação de conclusão se `is_completed` for passado).
    """
    instance = task_get_selector(uuid=uuid)
    updated = TaskService.update(instance, payload)
    return task_get_selector(uuid=updated.uuid)


@tasks_router.post(
    "/{uuid}/complete/",
    response={200: TaskOut, **MUTATION_ERROR_RESPONSES},
    operation_id="scheduler_tasks_complete",
)
def complete_task(request: AuthRequest, uuid: UUID4) -> Task:
    """
    Marca uma tarefa do checklist como concluída.
    """
    instance = task_get_selector(uuid=uuid)
    completed = TaskService.complete(instance)
    return task_get_selector(uuid=completed.uuid)


@tasks_router.post(
    "/{uuid}/reopen/",
    response={200: TaskOut, **MUTATION_ERROR_RESPONSES},
    operation_id="scheduler_tasks_reopen",
)
def reopen_task(request: AuthRequest, uuid: UUID4) -> Task:
    """
    Reabre uma tarefa concluída do checklist.
    """
    instance = task_get_selector(uuid=uuid)
    reopened = TaskService.reopen(instance)
    return task_get_selector(uuid=reopened.uuid)


@tasks_router.delete(
    "/{uuid}/",
    response={204: None, **MUTATION_ERROR_RESPONSES},
    operation_id="scheduler_tasks_delete",
)
def delete_task(request: AuthRequest, uuid: UUID4) -> tuple[int, None]:
    """
    Remove uma tarefa permanentemente.
    """
    instance = task_get_selector(uuid=uuid)
    TaskService.delete(instance)
    return 204, None
