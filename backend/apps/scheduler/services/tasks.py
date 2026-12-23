from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import TYPE_CHECKING

from django.db import transaction
from django.utils import timezone

from apps.notifications.interfaces import send_notification_async
from apps.scheduler.models import Task
from apps.scheduler.schemas import TaskIn, TaskPatchIn
from apps.tenants.context import (
    get_current_tenant_id,
    require_current_tenant_id,
    tenant_bypass,
    tenant_context,
)
from apps.tenants.shortcuts import (
    resolve_tenant_resource,
    validate_current_tenant_ownership,
)
from apps.weddings.models import Wedding


if TYPE_CHECKING:
    from apps.tenants.models import Company

logger = logging.getLogger(__name__)


class TaskService:
    """
    Camada de serviço para gestão de tarefas (checklist).
    Garante isolamento total (Multitenancy), lógicas de negócio e integridade.

    Regras de Negócio e SSOT:
    - Hub do Domínio do Cronograma:
      docs/architecture/domains/scheduler-domain.md
    - Notificações de Vencimento de Tarefas:
      docs/architecture/business-rules/notifications/in-app-notifications-rules.md
    """

    @staticmethod
    @transaction.atomic
    def create(payload: TaskIn) -> Task:
        """Cria uma nova tarefa para o tenant ativo no contexto.

        Raises:
            TenantContextMissingError: Se não houver contexto de tenant ativo.
            ObjectNotFoundError: Se o casamento associado não for encontrado ou
                pertencer a outro tenant.
        """
        tenant_id = require_current_tenant_id()
        logger.info(f"Iniciando criação de Tarefa para company_id={tenant_id}")

        data = payload.model_dump(exclude_unset=True)
        wedding_input = data.pop("wedding", None)
        data.pop("company", None)

        wedding = resolve_tenant_resource(
            Wedding,
            wedding_input,
            code="wedding_not_found_or_denied",
            detail="Acesso negado ao casamento.",
        )

        task = Task(wedding=wedding, **data)
        task.save()

        logger.info(
            f"Tarefa criada com sucesso: uuid={task.uuid} no casamento "
            f"uuid={wedding.uuid}"
        )
        return task

    @staticmethod
    @transaction.atomic
    def update(instance: Task, payload: TaskPatchIn) -> Task:
        """Atualiza as informações de uma tarefa existente.

        Raises:
            ObjectNotFoundError: Se a tarefa pertencer a outro tenant ou não houver
                contexto de tenant ativo.
        """
        validate_current_tenant_ownership(
            instance,
            detail="Tarefa não encontrada ou acesso negado.",
            code="task_not_found_or_denied",
        )
        tenant_id = get_current_tenant_id() or instance.company_id
        logger.info(
            f"Atualizando Tarefa uuid={instance.uuid} por company_id={tenant_id}"
        )

        data = payload.model_dump(exclude_unset=True)
        data.pop("wedding", None)
        data.pop("company", None)

        updated_fields: set[str] = set()

        if "is_completed" in data:
            is_completed = data.pop("is_completed")
            if is_completed is True:
                instance.complete()
            elif is_completed is False:
                instance.reopen()
            updated_fields.update({"is_completed", "completed_at"})

        details_kwargs = {}
        for field in ("title", "description", "due_date", "priority"):
            if field in data:
                details_kwargs[field] = data.pop(field)
                updated_fields.add(field)

        if details_kwargs:
            instance.update_details(**details_kwargs)

        for field, value in data.items():
            setattr(instance, field, value)
            updated_fields.add(field)

        if updated_fields:
            updated_fields.add("updated_at")
            instance.save(update_fields=list(updated_fields))

        logger.info(f"Tarefa uuid={instance.uuid} atualizada com sucesso.")
        return instance

    @staticmethod
    @transaction.atomic
    def complete(instance: Task) -> Task:
        """Marca a tarefa como concluída no contexto do tenant ativo.

        Raises:
            ObjectNotFoundError: Se a tarefa pertencer a outro tenant ou não houver
                contexto de tenant ativo.
        """
        validate_current_tenant_ownership(
            instance,
            detail="Tarefa não encontrada ou acesso negado.",
            code="task_not_found_or_denied",
        )
        instance.complete()
        instance.save(update_fields=["is_completed", "completed_at", "updated_at"])
        logger.info(f"Tarefa uuid={instance.uuid} concluída com sucesso.")
        return instance

    @staticmethod
    @transaction.atomic
    def reopen(instance: Task) -> Task:
        """Reabre uma tarefa concluída no contexto do tenant ativo.

        Raises:
            ObjectNotFoundError: Se a tarefa pertencer a outro tenant ou não houver
                contexto de tenant ativo.
        """
        validate_current_tenant_ownership(
            instance,
            detail="Tarefa não encontrada ou acesso negado.",
            code="task_not_found_or_denied",
        )
        instance.reopen()
        instance.save(update_fields=["is_completed", "completed_at", "updated_at"])
        logger.info(f"Tarefa uuid={instance.uuid} reaberta com sucesso.")
        return instance

    @staticmethod
    @transaction.atomic
    def delete(instance: Task) -> None:
        """Exclui uma tarefa existente.

        Raises:
            ObjectNotFoundError: Se a tarefa pertencer a outro tenant ou não houver
                contexto de tenant ativo.
        """
        validate_current_tenant_ownership(
            instance,
            detail="Tarefa não encontrada ou acesso negado.",
            code="task_not_found_or_denied",
        )
        tenant_id = get_current_tenant_id() or instance.company_id
        logger.info(
            f"Tentativa de deleção da Tarefa uuid={instance.uuid} por "
            f"company_id={tenant_id}"
        )

        instance.delete()
        logger.warning(
            f"Tarefa uuid={instance.uuid} DESTRUÍDO por company_id={tenant_id}"
        )

    @staticmethod
    def notify_due_tasks(
        company: Company | None = None,
        days_threshold: int = 3,
        today: date | None = None,
    ) -> int:
        """Notifica usuários ativos sobre tarefas atrasadas ou próximas do prazo.

        Busca tarefas não concluídas com data de vencimento definida e enfileira
        notificações para os usuários ativos da empresa proprietária. Tarefas
        já vencidas geram notificações de checklist atrasado (CHECKLIST_ITEM_OVERDUE),
        enquanto tarefas com prazo dentro da janela de antecedência geram alertas
        de prazo próximo (TASK_DEADLINE).
        """
        local_today = timezone.localdate()
        if today is None:
            today = local_today

        threshold_date = today + timedelta(days=days_threshold)
        task_list: list[Task]
        if company is not None:
            if not company.is_active:
                return 0
            # Abre transação em Postgres para efetivar o GUC RLS na consulta inicial.
            with transaction.atomic(), tenant_context(company):
                task_list = list(
                    Task.objects.filter(
                        is_completed=False,
                        due_date__isnull=False,
                        due_date__lte=threshold_date,
                    )
                    .select_related("company", "wedding")
                    .prefetch_related("company__users")
                )
        else:
            # Garante transação ativa em Postgres para propagar app.tenant_bypass via set_config(..., true).
            with transaction.atomic(), tenant_bypass():
                task_list = list(
                    Task.unscoped.filter(
                        company__is_active=True,
                        is_completed=False,
                        due_date__isnull=False,
                        due_date__lte=threshold_date,
                    )
                    .select_related("company", "wedding")
                    .prefetch_related("company__users")
                )

        notified_tasks_count = 0

        for task in task_list:
            if task.due_date is None:
                continue

            is_overdue = (
                task.is_overdue if today == local_today else task.due_date < today
            )
            if is_overdue:
                title = "Item de Checklist Vencido"
                notification_type = "CHECKLIST_ITEM_OVERDUE"
                message = (
                    f"A tarefa '{task.title}' está atrasada "
                    f"(vencimento em {task.due_date.strftime('%d/%m/%Y')})."
                )
            elif today <= task.due_date <= threshold_date:
                title = "Prazo de Tarefa Próximo"
                notification_type = "TASK_DEADLINE"
                message = (
                    f"A tarefa '{task.title}' vence em "
                    f"{task.due_date.strftime('%d/%m/%Y')}."
                )
            else:
                continue

            # Mantém tenant_context ativo após o commit para callbacks
            # síncronos (ImmediateBackend) rodarem sob o contexto do tenant.
            with tenant_context(task.company):
                with transaction.atomic():
                    # Reaplica após abrir a transação para propagar o GUC RLS.
                    with tenant_context(task.company):
                        active_users = [
                            u for u in task.company.users.all() if u.is_active
                        ]
                        if not active_users:
                            continue

                        wedding_id = task.wedding.uuid if task.wedding else None
                        wedding_name = task.wedding.display_name if task.wedding else ""
                        link = (
                            f"/weddings/{task.wedding.uuid}?tab=planning&task_id={task.uuid}"
                            if task.wedding
                            else ""
                        )

                        for user in active_users:
                            send_notification_async(
                                company_id=task.company.id,
                                user_id=user.id,
                                title=title,
                                message=message,
                                notification_type=notification_type,
                                link=link,
                                target_type="task",
                                target_id=task.uuid,
                                wedding_id=wedding_id,
                                wedding_name=wedding_name,
                            )

                        notified_tasks_count += 1

        return notified_tasks_count
