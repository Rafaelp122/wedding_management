from datetime import timedelta
from typing import Any, cast

import pytest
from django.utils import timezone

from apps.scheduler.models import Event, Task
from apps.scheduler.tests.factories import EventFactory as _EventFactory
from apps.scheduler.tests.factories import TaskFactory as _TaskFactory
from apps.weddings.models import Wedding
from apps.weddings.tests.factories import WeddingFactory as _WeddingFactory


def EventFactory(*args: Any, **kwargs: Any) -> Event:
    return cast(Event, _EventFactory(*args, **kwargs))


def TaskFactory(*args: Any, **kwargs: Any) -> Task:
    return cast(Task, _TaskFactory(*args, **kwargs))


def WeddingFactory(*args: Any, **kwargs: Any) -> Wedding:
    return cast(Wedding, _WeddingFactory(*args, **kwargs))


@pytest.mark.django_db
class TestSchedulerEventsAPI:
    """Testes dos endpoints de Eventos do Scheduler."""

    def test_list_events_isolation(self, auth_client: Any, user: Any) -> None:
        wedding = WeddingFactory(company=user.company)
        EventFactory(wedding=wedding, title="Reunião A")
        EventFactory(title="Reunião B")

        response = auth_client.get("/api/v1/scheduler/events/")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 1
        assert data["items"][0]["title"] == "Reunião A"

    def test_list_events_unauthorized(self, client: Any) -> None:
        response = client.get("/api/v1/scheduler/events/")
        assert response.status_code == 401

    def test_create_event_success(self, auth_client: Any, user: Any) -> None:
        wedding = WeddingFactory(company=user.company)
        now = timezone.now()

        response = auth_client.post(
            "/api/v1/scheduler/events/",
            {
                "wedding": str(wedding.uuid),
                "title": "Prova de Buffet",
                "event_type": "degustacao",
                "location": "",
                "description": "",
                "start_time": (now + timedelta(days=10)).isoformat(),
                "end_time": (now + timedelta(days=10, hours=1)).isoformat(),
            },
            content_type="application/json",
        )
        assert response.status_code == 201
        data = response.json()
        assert data["title"] == "Prova de Buffet"

    def test_create_event_unauthorized(self, client: Any) -> None:
        response = client.post(
            "/api/v1/scheduler/events/", {}, content_type="application/json"
        )
        assert response.status_code == 401

    def test_create_event_invalid_end_time(self, auth_client: Any, user: Any) -> None:
        """end_time < start_time deve retornar 422."""
        wedding = WeddingFactory(company=user.company)
        now = timezone.now()

        response = auth_client.post(
            "/api/v1/scheduler/events/",
            {
                "wedding": str(wedding.uuid),
                "title": "Inválido",
                "event_type": "outro",
                "location": "",
                "description": "",
                "start_time": (now + timedelta(days=1, hours=12)).isoformat(),
                "end_time": (now + timedelta(days=1, hours=10)).isoformat(),
            },
            content_type="application/json",
        )
        assert response.status_code == 422

    def test_create_event_negative_reminder(self, auth_client: Any, user: Any) -> None:
        """reminder_minutes_before < 0 deve retornar 422."""
        wedding = WeddingFactory(company=user.company)
        now = timezone.now()

        response = auth_client.post(
            "/api/v1/scheduler/events/",
            {
                "wedding": str(wedding.uuid),
                "title": "Inválido",
                "event_type": "outro",
                "location": "",
                "description": "",
                "start_time": (now + timedelta(days=1, hours=12)).isoformat(),
                "end_time": (now + timedelta(days=1, hours=14)).isoformat(),
                "reminder_minutes_before": -10,
            },
            content_type="application/json",
        )
        assert response.status_code == 422

    def test_create_payment_event_manual_returns_422(
        self, auth_client: Any, user: Any
    ) -> None:
        """BR-S01: eventos de pagamento não podem ser criados manualmente."""
        wedding = WeddingFactory(company=user.company)
        now = timezone.now()

        response = auth_client.post(
            "/api/v1/scheduler/events/",
            {
                "wedding": str(wedding.uuid),
                "title": "Pagamento Manual",
                "event_type": "pagamento",
                "location": "",
                "description": "",
                "start_time": (now + timedelta(days=1)).isoformat(),
            },
            content_type="application/json",
        )
        assert response.status_code == 422

    def test_retrieve_event_success(self, auth_client: Any, user: Any) -> None:
        wedding = WeddingFactory(company=user.company)
        event = EventFactory(wedding=wedding, title="Prova de Vestido")

        response = auth_client.get(f"/api/v1/scheduler/events/{event.uuid}/")
        assert response.status_code == 200
        assert response.json()["title"] == "Prova de Vestido"

    def test_retrieve_event_isolation_404(self, auth_client: Any) -> None:
        other_event = EventFactory(title="Evento Alheio")

        response = auth_client.get(f"/api/v1/scheduler/events/{other_event.uuid}/")
        assert response.status_code == 404

    def test_update_event_success(self, auth_client: Any, user: Any) -> None:
        wedding = WeddingFactory(company=user.company)
        event = EventFactory(wedding=wedding, title="Antigo")

        response = auth_client.patch(
            f"/api/v1/scheduler/events/{event.uuid}/",
            {"title": "Novo Título"},
            content_type="application/json",
        )
        assert response.status_code == 200
        assert response.json()["title"] == "Novo Título"

    def test_update_event_unauthorized(self, client: Any) -> None:
        response = client.patch(
            "/api/v1/scheduler/events/00000000-0000-0000-0000-000000000001/",
            {},
            content_type="application/json",
        )
        assert response.status_code == 401

    def test_update_event_isolation_404(self, auth_client: Any) -> None:
        other_event = EventFactory()

        response = auth_client.patch(
            f"/api/v1/scheduler/events/{other_event.uuid}/",
            {"title": "Hack"},
            content_type="application/json",
        )
        assert response.status_code == 404

    def test_update_event_does_not_overwrite_recurrence_rule(
        self, auth_client: Any, user: Any
    ) -> None:
        """PATCH de evento sem recurrence_rule não deve alterar a regra existente."""
        wedding = WeddingFactory(company=user.company)
        event = EventFactory(
            wedding=wedding,
            title="Antigo",
            recurrence_rule=Event.RecurrenceChoices.WEEKLY,
        )

        response = auth_client.patch(
            f"/api/v1/scheduler/events/{event.uuid}/",
            {"title": "Novo Título"},
            content_type="application/json",
        )
        assert response.status_code == 200

        event.refresh_from_db()
        assert event.recurrence_rule == Event.RecurrenceChoices.WEEKLY

    def test_update_event_clear_recurrence_rule_explicitly_success(
        self, auth_client: Any, user: Any
    ) -> None:
        """PATCH de evento enviando "none" limpa a recorrência."""
        wedding = WeddingFactory(company=user.company)
        event = EventFactory(
            wedding=wedding,
            title="Antigo",
            recurrence_rule=Event.RecurrenceChoices.WEEKLY,
        )

        response = auth_client.patch(
            f"/api/v1/scheduler/events/{event.uuid}/",
            {"recurrence_rule": "none"},
            content_type="application/json",
        )
        assert response.status_code == 200

        event.refresh_from_db()
        assert event.recurrence_rule == Event.RecurrenceChoices.NONE

    def test_update_event_recurrence_rule_null_returns_422(
        self, auth_client: Any, user: Any
    ) -> None:
        """PATCH de evento enviando null viola validação de modelo e retorna 422."""
        wedding = WeddingFactory(company=user.company)
        event = EventFactory(
            wedding=wedding,
            title="Antigo",
            recurrence_rule=Event.RecurrenceChoices.WEEKLY,
        )

        response = auth_client.patch(
            f"/api/v1/scheduler/events/{event.uuid}/",
            {"recurrence_rule": None},
            content_type="application/json",
        )
        assert response.status_code == 422

    def test_delete_event_success(self, auth_client: Any, user: Any) -> None:
        wedding = WeddingFactory(company=user.company)
        event = EventFactory(wedding=wedding)

        response = auth_client.delete(f"/api/v1/scheduler/events/{event.uuid}/")
        assert response.status_code == 204

    def test_delete_event_unauthorized(self, client: Any) -> None:
        response = client.delete(
            "/api/v1/scheduler/events/00000000-0000-0000-0000-000000000001/"
        )
        assert response.status_code == 401

    def test_delete_event_isolation_404(self, auth_client: Any) -> None:
        other_event = EventFactory()

        response = auth_client.delete(f"/api/v1/scheduler/events/{other_event.uuid}/")
        assert response.status_code == 404

    def test_create_event_overlap_conflict_returns_422(
        self, auth_client: Any, user: Any
    ) -> None:
        """Criação com conflito de horário e force_overlap=False deve retornar 422."""
        wedding = WeddingFactory(company=user.company)
        now = timezone.now() + timedelta(days=2)
        EventFactory(
            wedding=wedding,
            start_time=now,
            end_time=now + timedelta(hours=2),
            event_type=Event.TypeChoices.MEETING,
        )

        response = auth_client.post(
            "/api/v1/scheduler/events/",
            {
                "wedding": str(wedding.uuid),
                "title": "Reunião Conflitante",
                "event_type": "reuniao",
                "start_time": (now + timedelta(hours=1)).isoformat(),
                "end_time": (now + timedelta(hours=3)).isoformat(),
                "force_overlap": False,
            },
            content_type="application/json",
        )
        assert response.status_code == 422
        data = response.json()
        assert data.get("code") == "event_schedule_conflict"

    def test_create_event_overlap_with_force_overlap_returns_201(
        self, auth_client: Any, user: Any
    ) -> None:
        """Criação com overlap e force_overlap=True deve permitir e retornar 201."""
        wedding = WeddingFactory(company=user.company)
        now = timezone.now() + timedelta(days=2)
        EventFactory(
            wedding=wedding,
            start_time=now,
            end_time=now + timedelta(hours=2),
            event_type=Event.TypeChoices.MEETING,
        )

        response = auth_client.post(
            "/api/v1/scheduler/events/",
            {
                "wedding": str(wedding.uuid),
                "title": "Reunião Concorrente Permitida",
                "event_type": "reuniao",
                "start_time": (now + timedelta(hours=1)).isoformat(),
                "end_time": (now + timedelta(hours=3)).isoformat(),
                "force_overlap": True,
            },
            content_type="application/json",
        )
        assert response.status_code == 201
        assert response.json()["title"] == "Reunião Concorrente Permitida"

    def test_update_event_overlap_conflict_returns_422(
        self, auth_client: Any, user: Any
    ) -> None:
        """Edição com overlap e force_overlap=False deve retornar 422."""
        wedding = WeddingFactory(company=user.company)
        now = timezone.now() + timedelta(days=3)
        EventFactory(
            wedding=wedding,
            start_time=now,
            end_time=now + timedelta(hours=2),
            event_type=Event.TypeChoices.MEETING,
        )
        event2 = EventFactory(
            wedding=wedding,
            start_time=now + timedelta(hours=5),
            end_time=now + timedelta(hours=7),
            event_type=Event.TypeChoices.MEETING,
        )

        response = auth_client.patch(
            f"/api/v1/scheduler/events/{event2.uuid}/",
            {
                "start_time": (now + timedelta(hours=1)).isoformat(),
                "end_time": (now + timedelta(hours=3)).isoformat(),
                "force_overlap": False,
            },
            content_type="application/json",
        )
        assert response.status_code == 422
        assert response.json().get("code") == "event_schedule_conflict"

    def test_update_event_overlap_with_force_overlap_returns_200(
        self, auth_client: Any, user: Any
    ) -> None:
        """Edição com overlap e force_overlap=True deve permitir e retornar 200."""
        wedding = WeddingFactory(company=user.company)
        now = timezone.now() + timedelta(days=3)
        EventFactory(
            wedding=wedding,
            start_time=now,
            end_time=now + timedelta(hours=2),
            event_type=Event.TypeChoices.MEETING,
        )
        event2 = EventFactory(
            wedding=wedding,
            start_time=now + timedelta(hours=5),
            end_time=now + timedelta(hours=7),
            event_type=Event.TypeChoices.MEETING,
        )

        response = auth_client.patch(
            f"/api/v1/scheduler/events/{event2.uuid}/",
            {
                "start_time": (now + timedelta(hours=1)).isoformat(),
                "end_time": (now + timedelta(hours=3)).isoformat(),
                "force_overlap": True,
            },
            content_type="application/json",
        )
        assert response.status_code == 200

    def test_event_out_resolves_wedding_name(self, auth_client: Any, user: Any) -> None:
        """Endpoint de evento serializa wedding_name com os nomes dos noivos."""
        wedding = WeddingFactory(
            company=user.company,
            bride_name="Juliana",
            groom_name="Rodrigo",
        )
        event = EventFactory(wedding=wedding, title="Cerimônia")

        response = auth_client.get(f"/api/v1/scheduler/events/{event.uuid}/")
        assert response.status_code == 200
        data = response.json()
        assert data["wedding_name"] == "Juliana e Rodrigo"

    def test_scheduler_summary_endpoint_success(
        self, auth_client: Any, user: Any
    ) -> None:
        """Endpoint de resumo do cronograma retorna métricas agregadas."""
        wedding = WeddingFactory(company=user.company)
        now = timezone.now()
        EventFactory(
            wedding=wedding,
            start_time=now + timedelta(days=1),
            reminder_enabled=True,
        )
        EventFactory(
            wedding=wedding,
            start_time=now + timedelta(days=3),
            reminder_enabled=False,
        )
        EventFactory(
            wedding=wedding,
            start_time=now + timedelta(days=10),
            reminder_enabled=True,
        )

        # Testa na rota de events (/scheduler/events/summary/)
        resp_events = auth_client.get("/api/v1/scheduler/events/summary/")
        assert resp_events.status_code == 200
        data_events = resp_events.json()
        assert data_events["total"] == 3
        assert data_events["upcoming_7_days"] == 2
        assert data_events["with_reminder"] == 2

        # Testa no alias raiz (/scheduler/summary/)
        resp_root = auth_client.get("/api/v1/scheduler/summary/")
        assert resp_root.status_code == 200
        data_root = resp_root.json()
        assert data_root["total"] == 3
        assert data_root["upcoming_7_days"] == 2
        assert data_root["with_reminder"] == 2

    def test_scheduler_summary_endpoint_unauthorized(self, client: Any) -> None:
        """Endpoints de resumo exigem autenticação."""
        assert client.get("/api/v1/scheduler/events/summary/").status_code == 401
        assert client.get("/api/v1/scheduler/summary/").status_code == 401

    def test_list_events_filter_by_wedding_id(
        self, auth_client: Any, user: Any
    ) -> None:
        """Filtro explícito por wedding_id retorna apenas eventos daquele casamento."""
        wedding1 = WeddingFactory(company=user.company)
        wedding2 = WeddingFactory(company=user.company)
        EventFactory(wedding=wedding1, title="Evento W1")
        EventFactory(wedding=wedding2, title="Evento W2")

        response = auth_client.get(
            f"/api/v1/scheduler/events/?wedding_id={wedding1.uuid}"
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 1
        assert data["items"][0]["title"] == "Evento W1"

    def test_timeline_compression_endpoint_success_and_isolation(
        self, auth_client: Any, user: Any
    ) -> None:
        """Endpoint timeline-compression retorna diagnóstico e isola cross-tenant."""
        today = timezone.localdate()
        my_wedding = WeddingFactory(
            company=user.company, date=today + timedelta(days=20)
        )
        other_wedding = WeddingFactory(date=today + timedelta(days=20))

        resp_ok = auth_client.get(
            f"/api/v1/scheduler/timeline-compression/?wedding_id={my_wedding.uuid}"
        )
        assert resp_ok.status_code == 200
        data_ok = resp_ok.json()
        assert data_ok["is_timeline_compressed"] is True
        assert data_ok["days_until_wedding"] == 20

        resp_404 = auth_client.get(
            f"/api/v1/scheduler/timeline-compression/?wedding_id={other_wedding.uuid}"
        )
        assert resp_404.status_code == 404


@pytest.mark.django_db
class TestSchedulerTasksAPI:
    """Testes dos endpoints de Tarefas do Scheduler."""

    def test_list_tasks_isolation(self, auth_client: Any, user: Any) -> None:
        wedding = WeddingFactory(company=user.company)
        TaskFactory(wedding=wedding, title="Minha Tarefa")
        TaskFactory(title="Tarefa Alheia")

        response = auth_client.get("/api/v1/scheduler/tasks/")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 1
        assert data["items"][0]["title"] == "Minha Tarefa"

    def test_list_tasks_filter_by_wedding_id(self, auth_client: Any, user: Any) -> None:
        """Filtro explícito por wedding_id retorna apenas tarefas daquele casamento."""
        wedding1 = WeddingFactory(company=user.company)
        wedding2 = WeddingFactory(company=user.company)
        TaskFactory(wedding=wedding1, title="Tarefa W1")
        TaskFactory(wedding=wedding2, title="Tarefa W2")

        response = auth_client.get(
            f"/api/v1/scheduler/tasks/?wedding_id={wedding1.uuid}"
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 1
        assert data["items"][0]["title"] == "Tarefa W1"

    def test_list_tasks_unauthorized(self, client: Any) -> None:
        response = client.get("/api/v1/scheduler/tasks/")
        assert response.status_code == 401

    def test_create_task_success(self, auth_client: Any, user: Any) -> None:
        wedding = WeddingFactory(company=user.company)

        response = auth_client.post(
            "/api/v1/scheduler/tasks/",
            {
                "wedding": str(wedding.uuid),
                "title": "Contratar Buffet",
                "description": "Pedir 3 orçamentos",
            },
            content_type="application/json",
        )
        assert response.status_code == 201
        data = response.json()
        assert data["title"] == "Contratar Buffet"

    def test_create_task_unauthorized(self, client: Any) -> None:
        response = client.post(
            "/api/v1/scheduler/tasks/", {}, content_type="application/json"
        )
        assert response.status_code == 401

    def test_update_task_success(self, auth_client: Any, user: Any) -> None:
        wedding = WeddingFactory(company=user.company)
        task = TaskFactory(wedding=wedding, title="Antigo", is_completed=False)

        response = auth_client.patch(
            f"/api/v1/scheduler/tasks/{task.uuid}/",
            {"title": "Novo", "is_completed": True},
            content_type="application/json",
        )
        assert response.status_code == 200
        data = response.json()
        assert data["title"] == "Novo"
        assert data["is_completed"] is True

    def test_update_task_unauthorized(self, client: Any) -> None:
        response = client.patch(
            "/api/v1/scheduler/tasks/00000000-0000-0000-0000-000000000001/",
            {},
            content_type="application/json",
        )
        assert response.status_code == 401

    def test_delete_task_success(self, auth_client: Any, user: Any) -> None:
        wedding = WeddingFactory(company=user.company)
        task = TaskFactory(wedding=wedding)

        response = auth_client.delete(f"/api/v1/scheduler/tasks/{task.uuid}/")
        assert response.status_code == 204

    def test_delete_task_unauthorized(self, client: Any) -> None:
        response = client.delete(
            "/api/v1/scheduler/tasks/00000000-0000-0000-0000-000000000001/"
        )
        assert response.status_code == 401

    def test_delete_task_isolation_404(self, auth_client: Any) -> None:
        other_task = TaskFactory()

        response = auth_client.delete(f"/api/v1/scheduler/tasks/{other_task.uuid}/")
        assert response.status_code == 404

    def test_complete_task_success(self, auth_client: Any, user: Any) -> None:
        wedding = WeddingFactory(company=user.company)
        task = TaskFactory(wedding=wedding, is_completed=False)

        response = auth_client.post(f"/api/v1/scheduler/tasks/{task.uuid}/complete/")
        assert response.status_code == 200
        data = response.json()
        assert data["is_completed"] is True

        task.refresh_from_db()
        assert task.is_completed is True

    def test_complete_task_isolation_404(self, auth_client: Any) -> None:
        other_task = TaskFactory(is_completed=False)

        response = auth_client.post(
            f"/api/v1/scheduler/tasks/{other_task.uuid}/complete/"
        )
        assert response.status_code == 404

    def test_complete_task_unauthorized(self, client: Any) -> None:
        response = client.post(
            "/api/v1/scheduler/tasks/00000000-0000-0000-0000-000000000001/complete/"
        )
        assert response.status_code == 401

    def test_reopen_task_success(self, auth_client: Any, user: Any) -> None:
        wedding = WeddingFactory(company=user.company)
        task = TaskFactory(wedding=wedding, is_completed=True)

        response = auth_client.post(f"/api/v1/scheduler/tasks/{task.uuid}/reopen/")
        assert response.status_code == 200
        data = response.json()
        assert data["is_completed"] is False

        task.refresh_from_db()
        assert task.is_completed is False

    def test_reopen_task_isolation_404(self, auth_client: Any) -> None:
        other_task = TaskFactory(is_completed=True)

        response = auth_client.post(
            f"/api/v1/scheduler/tasks/{other_task.uuid}/reopen/"
        )
        assert response.status_code == 404

    def test_reopen_task_unauthorized(self, client: Any) -> None:
        response = client.post(
            "/api/v1/scheduler/tasks/00000000-0000-0000-0000-000000000001/reopen/"
        )
        assert response.status_code == 401

    def test_list_tasks_pagination_and_status_filter(
        self, auth_client: Any, user: Any
    ) -> None:
        wedding = WeddingFactory(company=user.company)
        today = timezone.localdate()

        for i in range(4):
            TaskFactory(
                wedding=wedding,
                title=f"Atrasada {i}",
                is_completed=False,
                due_date=today - timedelta(days=i + 1),
            )
        TaskFactory(
            wedding=wedding,
            title="Concluída",
            is_completed=True,
            due_date=today,
        )

        res_overdue = auth_client.get(
            f"/api/v1/scheduler/tasks/?wedding_id={wedding.uuid}&status=overdue&limit=2&offset=0"
        )
        assert res_overdue.status_code == 200
        body = res_overdue.json()
        assert body["count"] == 4
        assert len(body["items"]) == 2

        res_invalid = auth_client.get(
            f"/api/v1/scheduler/tasks/?wedding_id={wedding.uuid}&status=invalid"
        )
        assert res_invalid.status_code == 422

    def test_get_task_detail_and_isolation(self, auth_client: Any, user: Any) -> None:
        wedding = WeddingFactory(company=user.company)
        task = TaskFactory(wedding=wedding, title="Tarefa Alvo")
        other_task = TaskFactory(title="Tarefa de Outro Tenant")

        res_ok = auth_client.get(f"/api/v1/scheduler/tasks/{task.uuid}/")
        assert res_ok.status_code == 200
        assert res_ok.json()["uuid"] == str(task.uuid)
        assert res_ok.json()["title"] == "Tarefa Alvo"

        res_other = auth_client.get(f"/api/v1/scheduler/tasks/{other_task.uuid}/")
        assert res_other.status_code == 404

    def test_list_events_pagination_and_event_type_filter(
        self, auth_client: Any, user: Any
    ) -> None:
        wedding = WeddingFactory(company=user.company)
        for i in range(3):
            EventFactory(
                wedding=wedding,
                title=f"Reunião {i}",
                event_type=Event.TypeChoices.MEETING,
                start_time=timezone.now() + timedelta(days=i + 1),
            )
        EventFactory(
            wedding=wedding,
            title="Pagamento 1",
            event_type=Event.TypeChoices.PAYMENT,
            start_time=timezone.now() + timedelta(days=1),
        )

        res = auth_client.get(
            f"/api/v1/scheduler/events/?wedding_id={wedding.uuid}&event_type=reuniao&limit=2&offset=0"
        )
        assert res.status_code == 200
        body = res.json()
        assert body["count"] == 3
        assert len(body["items"]) == 2
        assert all(item["event_type"] == "reuniao" for item in body["items"])

        res_invalid = auth_client.get(
            f"/api/v1/scheduler/events/?wedding_id={wedding.uuid}&event_type=invalido"
        )
        assert res_invalid.status_code == 422

    def test_planning_summary_endpoint(self, auth_client: Any, user: Any) -> None:
        wedding = WeddingFactory(company=user.company)
        other_wedding = WeddingFactory()
        today = timezone.localdate()
        now = timezone.now()

        TaskFactory(
            wedding=wedding,
            is_completed=False,
            due_date=today - timedelta(days=1),
        )
        TaskFactory(wedding=wedding, is_completed=True)
        EventFactory(wedding=wedding, start_time=now + timedelta(days=3))

        res_ok = auth_client.get(
            f"/api/v1/scheduler/planning-summary/?wedding_id={wedding.uuid}"
        )
        assert res_ok.status_code == 200
        assert res_ok.json() == {
            "tasks_total": 2,
            "tasks_pending": 1,
            "tasks_completed": 1,
            "tasks_overdue": 1,
            "events_total": 1,
            "events_upcoming": 1,
        }

        res_other = auth_client.get(
            f"/api/v1/scheduler/planning-summary/?wedding_id={other_wedding.uuid}"
        )
        assert res_other.status_code == 404
