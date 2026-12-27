from typing import Any, cast, no_type_check
from uuid import uuid4

import pytest
from django.test import override_settings

from apps.core.exceptions import ObjectNotFoundError
from apps.scheduler.models import Task
from apps.scheduler.schemas import TaskIn, TaskPatchIn
from apps.scheduler.services.tasks import TaskService
from apps.scheduler.tests.factories import TaskFactory as _TaskFactory
from apps.tenants.context import tenant_context
from apps.tenants.exceptions import TenantContextMissingError
from apps.users.models import User
from apps.users.tests.factories import UserFactory as _UserFactory
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def TaskFactory(*args: Any, **kwargs: Any) -> Task:
    return cast(Task, _TaskFactory(*args, **kwargs))


def UserFactory(*args: Any, **kwargs: Any) -> User:
    return cast(User, _UserFactory(*args, **kwargs))


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


@pytest.mark.django_db
class TestTaskServiceCreate:
    """Testes de criação de tarefas via TaskService."""

    def test_create_task_success(self, user: Any) -> None:
        """Criação de tarefa vinculada ao casamento."""
        wedding = WeddingFactory(user_context=user)

        data: dict[str, Any] = {
            "wedding": wedding.uuid,
            "title": "Contratar Buffet",
            "description": "Fazer orçamento com 3 fornecedores",
        }

        with tenant_context(user.company):
            task = TaskService.create(TaskIn(**data))

        assert task.wedding == wedding
        assert task.company == user.company
        assert task.title == "Contratar Buffet"
        assert task.is_completed is False

    def test_create_task_with_wedding_instance(self, user: Any) -> None:
        """create() aceita UUID do Wedding."""
        wedding = WeddingFactory(user_context=user)

        data: dict[str, Any] = {
            "wedding": wedding.uuid,
            "title": "Enviar Convites",
        }

        with tenant_context(user.company):
            task = TaskService.create(TaskIn(**data))
        assert task.wedding == wedding

    def test_create_task_wedding_not_found(self, user: Any) -> None:
        """UUID de wedding inexistente levanta ObjectNotFoundError."""
        data: dict[str, Any] = {
            "wedding": uuid4(),
            "title": "Tarefa Fantasma",
        }

        with tenant_context(user.company):
            with pytest.raises(ObjectNotFoundError) as exc_info:
                TaskService.create(TaskIn(**data))

        assert "wedding_not_found_or_denied" in str(exc_info.value.code)

    def test_create_task_multitenancy(self) -> None:
        """Usuário A não pode criar tarefa com wedding do Usuário B."""
        user_a = UserFactory()
        user_b = UserFactory()
        wedding_b = WeddingFactory(user_context=user_b)

        data: dict[str, Any] = {
            "wedding": wedding_b.uuid,
            "title": "Invasão",
        }

        with tenant_context(user_a.company):
            with pytest.raises(ObjectNotFoundError) as exc_info:
                TaskService.create(TaskIn(**data))

        assert "wedding_not_found_or_denied" in str(exc_info.value.code)

    @no_type_check
    def test_create_task_rejects_wedding_instance_from_other_tenant(self) -> None:
        """Instância de Wedding pré-carregada também passa por validação tenant."""
        user_a = UserFactory()
        user_b = UserFactory()
        wedding_b = WeddingFactory(user_context=user_b)
        payload = TaskIn.model_construct(
            wedding=wedding_b,
            title="Invasão por instância",
            description="",
            due_date=None,
            is_completed=False,
        )

        with tenant_context(user_a.company):
            with pytest.raises(ObjectNotFoundError) as exc_info:
                TaskService.create(payload)

        assert exc_info.value.code == "wedding_not_found_or_denied"

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_create_task_fails_without_context(self, user: Any) -> None:
        """Fora de tenant_context, create() falha ruidosamente."""
        wedding = WeddingFactory(user_context=user)
        payload = TaskIn(wedding=wedding.uuid, title="Sem Contexto")

        with pytest.raises(TenantContextMissingError):
            TaskService.create(payload)


@pytest.mark.django_db
class TestTaskServiceUpdate:
    """Testes de atualização de tarefas via TaskService."""

    def test_update_task_title(self, user: Any) -> None:
        """Atualização de título é permitida."""
        wedding = WeddingFactory(user_context=user)
        task = TaskFactory(wedding=wedding, title="Título Antigo")

        with tenant_context(user.company):
            updated = TaskService.update(
                task, TaskPatchIn.model_construct(title="Título Novo")
            )

        assert updated.title == "Título Novo"

    def test_update_task_toggle_completed(self, user: Any) -> None:
        """Toggle de is_completed é permitido (ação principal do checklist)."""
        wedding = WeddingFactory(user_context=user)
        task = TaskFactory(wedding=wedding, is_completed=False)

        with tenant_context(user.company):
            updated = TaskService.update(
                task, TaskPatchIn.model_construct(is_completed=True)
            )

        assert updated.is_completed is True

    def test_update_task_cannot_change_wedding(self, user: Any) -> None:
        """Wedding é bloqueado no update."""
        wedding1 = WeddingFactory(user_context=user)
        wedding2 = WeddingFactory(user_context=user)
        task = TaskFactory(wedding=wedding1)

        with tenant_context(user.company):
            updated = TaskService.update(
                task, TaskPatchIn.model_construct(wedding=wedding2.uuid)
            )

        assert updated.wedding == wedding1

    def test_update_task_cross_tenant(self, user: Any) -> None:
        """Tarefa de outro tenant não pode ser atualizada."""
        other_user = UserFactory()
        other_wedding = WeddingFactory(user_context=other_user)
        other_task = TaskFactory(wedding=other_wedding)

        with tenant_context(user.company):
            with pytest.raises(ObjectNotFoundError):
                TaskService.update(
                    other_task,
                    TaskPatchIn.model_construct(title="Hack"),
                )

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_update_task_fails_without_context(self, user: Any) -> None:
        """Fora de tenant_context, update() levanta ObjectNotFoundError."""
        wedding = WeddingFactory(user_context=user)
        task = TaskFactory(wedding=wedding)

        with pytest.raises(ObjectNotFoundError):
            TaskService.update(task, TaskPatchIn.model_construct(title="Sem Contexto"))

    def test_update_task_persists_with_update_fields(
        self, user: Any, mocker: Any
    ) -> None:
        """Verifica que update() persiste cirurgicamente apenas campos alterados."""
        wedding = WeddingFactory(user_context=user)
        task = TaskFactory(wedding=wedding, title="Título Inicial", description="Desc")
        spy_save = mocker.spy(task, "save")

        with tenant_context(user.company):
            updated = TaskService.update(
                task,
                TaskPatchIn(title="Título Atualizado", is_completed=True),
            )

        assert updated.title == "Título Atualizado"
        assert updated.is_completed is True
        assert updated.completed_at is not None
        spy_save.assert_called_once()
        _, kwargs = spy_save.call_args
        assert "update_fields" in kwargs
        assert set(kwargs["update_fields"]) == {
            "title",
            "is_completed",
            "completed_at",
            "updated_at",
        }
        updated.refresh_from_db()
        assert updated.completed_at is not None

    def test_update_task_reopen_via_update(self, user: Any) -> None:
        """Verifica que update com is_completed=False chama reopen() e limpa completed_at."""
        wedding = WeddingFactory(user_context=user)
        task = TaskFactory(wedding=wedding, is_completed=True)

        with tenant_context(user.company):
            updated = TaskService.update(
                task,
                TaskPatchIn(is_completed=False),
            )

        assert updated.is_completed is False
        updated.refresh_from_db()
        assert updated.completed_at is None


@pytest.mark.django_db
class TestTaskServiceLifecycle:
    """Testes dos métodos semânticos de ciclo de vida (complete e reopen)."""

    def test_complete_task_success(self, user: Any, mocker: Any) -> None:
        """complete() marca tarefa como concluída e persiste completed_at."""
        wedding = WeddingFactory(user_context=user)
        task = TaskFactory(wedding=wedding, is_completed=False)
        spy_save = mocker.spy(task, "save")

        with tenant_context(user.company):
            completed = TaskService.complete(task)

        assert completed.is_completed is True
        assert completed.completed_at is not None
        spy_save.assert_called_once()
        _, kwargs = spy_save.call_args
        assert "update_fields" in kwargs
        assert set(kwargs["update_fields"]) == {
            "is_completed",
            "completed_at",
            "updated_at",
        }
        completed.refresh_from_db()
        assert completed.completed_at is not None

    def test_complete_task_cross_tenant(self, user: Any) -> None:
        """complete() em tarefa de outro tenant levanta ObjectNotFoundError."""
        other_user = UserFactory()
        other_wedding = WeddingFactory(user_context=other_user)
        other_task = TaskFactory(wedding=other_wedding, is_completed=False)

        with tenant_context(user.company):
            with pytest.raises(ObjectNotFoundError):
                TaskService.complete(other_task)

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_complete_task_fails_without_context(self, user: Any) -> None:
        """complete() fora de tenant_context levanta ObjectNotFoundError."""
        wedding = WeddingFactory(user_context=user)
        task = TaskFactory(wedding=wedding, is_completed=False)

        with pytest.raises(ObjectNotFoundError):
            TaskService.complete(task)

    def test_reopen_task_success(self, user: Any, mocker: Any) -> None:
        """reopen() reabre tarefa concluída e limpa completed_at no banco."""
        wedding = WeddingFactory(user_context=user)
        task = TaskFactory(wedding=wedding, is_completed=True)
        spy_save = mocker.spy(task, "save")

        with tenant_context(user.company):
            reopened = TaskService.reopen(task)

        assert reopened.is_completed is False
        assert reopened.completed_at is None
        spy_save.assert_called_once()
        _, kwargs = spy_save.call_args
        assert "update_fields" in kwargs
        assert set(kwargs["update_fields"]) == {
            "is_completed",
            "completed_at",
            "updated_at",
        }
        reopened.refresh_from_db()
        assert reopened.completed_at is None

    def test_reopen_task_cross_tenant(self, user: Any) -> None:
        """reopen() em tarefa de outro tenant levanta ObjectNotFoundError."""
        other_user = UserFactory()
        other_wedding = WeddingFactory(user_context=other_user)
        other_task = TaskFactory(wedding=other_wedding, is_completed=True)

        with tenant_context(user.company):
            with pytest.raises(ObjectNotFoundError):
                TaskService.reopen(other_task)

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_reopen_task_fails_without_context(self, user: Any) -> None:
        """reopen() fora de tenant_context levanta ObjectNotFoundError."""
        wedding = WeddingFactory(user_context=user)
        task = TaskFactory(wedding=wedding, is_completed=True)

        with pytest.raises(ObjectNotFoundError):
            TaskService.reopen(task)


@pytest.mark.django_db
class TestTaskServiceDelete:
    """Testes de deleção de tarefas via TaskService."""

    def test_delete_task_success(self, user: Any) -> None:
        """Deleção de tarefa é permitida."""
        wedding = WeddingFactory(user_context=user)
        task = TaskFactory(wedding=wedding)

        with tenant_context(user.company):
            TaskService.delete(instance=task)
            assert Task.objects.filter(uuid=task.uuid).count() == 0

    def test_delete_task_cross_tenant(self, user: Any) -> None:
        """Tarefa de outro tenant não pode ser deletada."""
        other_user = UserFactory()
        other_wedding = WeddingFactory(user_context=other_user)
        other_task = TaskFactory(wedding=other_wedding)

        with tenant_context(user.company):
            with pytest.raises(ObjectNotFoundError):
                TaskService.delete(instance=other_task)

    @override_settings(TENANCY_FAIL_CLOSED=True)
    def test_delete_task_fails_without_context(self, user: Any) -> None:
        """Fora de tenant_context, delete() levanta ObjectNotFoundError."""
        wedding = WeddingFactory(user_context=user)
        task = TaskFactory(wedding=wedding)

        with pytest.raises(ObjectNotFoundError):
            TaskService.delete(instance=task)
