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
