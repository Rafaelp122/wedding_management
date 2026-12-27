import logging

from django.core.management import call_command

from apps.core.cron import cron_registry


logger = logging.getLogger(__name__)


@cron_registry.register(
    "notify_due_tasks",
    description="Verifica tarefas próximas do prazo ou atrasadas e envia notificações.",
)
def run_notify_due_tasks() -> str:
    """Executa a verificação de prazos de tarefas e dispara notificações."""
    call_command("notify_due_tasks")
    return "Notificações de prazos de tarefas verificadas e processadas com sucesso."


@cron_registry.register(
    "notify_upcoming_events",
    description="Notifica usuários sobre eventos próximos com lembrete ativo.",
)
def run_notify_upcoming_events() -> str:
    """Executa a verificação e notificação de lembretes de eventos."""
    call_command("notify_upcoming_events")
    return "Lembretes de eventos processados com sucesso."
