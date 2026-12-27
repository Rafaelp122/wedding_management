---
title: "Regras de Negócio de Notificações In-App"
domain: notifications
type: business-rule
source_code:
  - backend/apps/notifications/services.py
  - backend/apps/notifications/models.py
  - backend/apps/notifications/tasks.py
  - backend/apps/notifications/selectors.py
tests:
  - backend/apps/notifications/tests/test_services.py
  - backend/apps/notifications/tests/test_tasks.py
  - backend/apps/notifications/tests/test_selectors.py
---

# Regras de Negócio de Notificações In-App

> **Categoria:** Regra de Negócio (Domínio de Notificações)
> **Relacionados:** [Catálogo de Regras](../index.md) · [Lógica de Parcelas Vencidas](../finances/installment-overdue-logic.md) · [Integração de Pagamentos com Agenda](../finances/payment-schedule-integration.md) · [Domínio de Notificações](../../domains/notifications-domain.md)

---

## 1. Contexto e Invariantes do Domínio

O subsistema de **Notificações In-App** fornece avisos e alertas operacionais em tempo real e em segundo plano para assessores e noivos, assegurando que prazos contratuais, parcelas financeiras e tarefas críticas não sejam perdidos.

### Invariantes Fundamentais (RN-NOTIF):
1. **Isolamento Estrito por Tenant e Destinatário (RN-NOTIF-01):** Toda notificação é criada vinculada obrigatoriamente a uma empresa (`Company`) e a um usuário (`User`). Consultas de contagem e listagem operam sob `tenant_context` implícito aplicando `Notification.objects.for_user(user)`.
2. **Resolução Flexível de Identificadores (RN-NOTIF-02):** O serviço aceita parâmetros como instâncias de modelo (`User`), inteiros (`pk`) ou strings/UUIDs, resolvendo a entidade dentro do tenant ativo no contexto (`require_current_tenant_id()`).
3. **Disparo Assíncrono sem Bloqueio de Requisição (RN-NOTIF-03):** Rotinas em lote (ex.: cron de parcelas vencidas `mark_overdue_installments`) utilizam `create_async_notification` / `send_notification_async`, enfileirando tarefas via `django.tasks` com `company_id` sem degradar a latência das rotinas síncronas.
4. **Ancoragem Polimórfica a Recursos ERP (RN-NOTIF-04):** Notificações suportam metadados de destino (`target_type`, `target_id`, `wedding_id`, `link`), permitindo que a interface frontend redirecione o usuário diretamente para o recurso afetado.
5. **Máquina de Estados de Leitura e Auditoria (RN-NOTIF-05):** Notificações iniciam com `is_read = False` e `read_at = None`. A marcação de leitura define `is_read = True` e carimba `read_at = timezone.now()`. A operação é idempotente.
6. **Operações em Lote e Exclusão Total Segura (RN-NOTIF-06 & RN-NOTIF-07):** Suporta marcação em lote (`bulk_mark_as_read`), exclusão em lote (`bulk_delete`) e limpeza completa (`clear_all`), sempre com filtro estrito do tenant ativo e usuário.

---

## 2. Diagrama de Sequência e Disparo Assíncrono

```mermaid
sequenceDiagram
    autonumber
    participant Cron as Cron Job / Serviço Externo
    participant NS as NotificationService
    participant Queue as Fila de Tarefas (django.tasks)
    participant Worker as Task Worker
    participant DB as Banco de Dados
    participant UI as Interface In-App (Frontend)

    Cron->>NS: create_async_notification(user, title, msg, target)
    activate NS
    NS->>Queue: dispatch_async_notification_task.enqueue(company_id=..., ...)
    NS-->>Cron: Retorno Imediato (Non-blocking)
    deactivate NS

    Queue->>Worker: Executar dispatch_async_notification_task (with tenant_context(company_id))
    activate Worker
    Worker->>NS: create_notification(user=user_id, ...)
    NS->>DB: Notification.save(is_read=False)
    Worker-->>Queue: Tarefa Concluída
    deactivate Worker

    UI->>DB: notification_unread_count_selector(user)
    DB-->>UI: Retorna contagem de pendências (badge atualizado)

    UI->>NS: mark_as_read(user, notification_id)
    activate NS
    NS->>DB: UPDATE notifications SET is_read=True, read_at=NOW()
    NS-->>UI: Notificação Atualizada
    deactivate NS
```

---

## 3. Matriz de Regras e Casos de Borda

| Código | Regra de Negócio | Gatilho / Condição | Exceção Lançada | Ação do Sistema |
| :--- | :--- | :--- | :--- | :--- |
| **RN-NOTIF-01** | **Validação de Tenant e Usuário** | `user.company_id != active_id`. | `BusinessRuleViolation` | Bloqueia envio de notificação para usuário de outra empresa. |
| **RN-NOTIF-02** | **Leitura Cross-Tenant/User** | Usuário tenta marcar/ler notificação de outro usuário. | `ObjectNotFoundError` | Impede vazamento ou alteração de notificações de terceiros. |
| **RN-NOTIF-03** | **Idempotência de Leitura** | Notificação já lida submetida a `mark_as_read()`. | Nenhuma | Mantém `is_read = True` e preserva o `read_at` original. |
| **RN-NOTIF-04** | **Enfileiramento Assíncrono** | Chamada de `create_async_notification`. | Nenhuma | Despacha para `django.tasks` garantindo resposta rápida da API. |
| **RN-NOTIF-05** | **Limpeza Total Segura** | Execução de `clear_all(user)`. | Nenhuma | Deleta atomicamente apenas as notificações pertencentes ao usuário logado no tenant ativo. |

---

## 4. Implementação no Código-Fonte Real

O subsistema de notificações encapsula regras de isolamento, idempotência e auditoria nos seguintes módulos:

### A. Tipos e Entidade Rica de Notificação (`Notification`)
Implementado em [`Notification`](../../../../backend/apps/notifications/models.py):
- `NotificationType`: `OVERDUE_INSTALLMENT`, `UPCOMING_INSTALLMENT`, `EXPIRING_CONTRACT`, `TASK_DEADLINE`, `CHECKLIST_ITEM_OVERDUE`, `EVENT_REMINDER`, `ADDENDUM_SIGNED` e `GENERAL`.
- `NotificationTargetType`: `installment`, `expense`, `task`, `event`, `contract`, `wedding` e `general`.
- Deep linking para `target_type="event"` redireciona para `/weddings/{wedding_id}?tab=planning`.
- Deep links em `apps/notifications/interfaces.py`:
  - `notify_installment_overdue`: gera `/weddings/{wedding_uuid}?tab=finances&expense_id={expense_uuid}` (quando `expense_uuid` informado) e preserva `target_id=installment_uuid`.
  - `notify_contract_addendum_signed`: gera link apontando para o contrato principal (`target_id=contract_uuid`) em vez do UUID do aditivo.
- Invariantes no `clean()`: Garante isolamento estrito (`user.company_id == company_id`) e integridade temporal entre `is_read` e `read_at`.
- Métodos de ciclo de vida: `mark_as_read(read_at=...)`.

### B. Criação Síncrona e Validação de Tenant (`NotificationService.create_notification`)
Implementado em [`NotificationService.create_notification`](../../../../backend/apps/notifications/services.py):
Valida permissão multi-tenant e cria a notificação vinculada atomicamente ao destinatário.

### C. Criação Assíncrona via Background Task (`NotificationService.create_async_notification`)
Implementado em [`NotificationService.create_async_notification`](../../../../backend/apps/notifications/services.py):
Enfileira a criação via `dispatch_async_notification_task` usando o motor do `django.tasks` sem bloquear a requisição HTTP.

### D. Gestão de Leitura e Auditoria Temporal (`NotificationService.mark_as_read`)
Implementado em [`NotificationService.mark_as_read`](../../../../backend/apps/notifications/services.py):
Invoca o método semântico `notification.mark_as_read()` e persiste cirurgicamente com `update_fields=["is_read", "read_at", "updated_at"]`.

---

## 5. Casos de Teste Automatizados (Pytest)

A suíte de testes unitários em `apps/notifications/tests/test_services.py` valida 100% das regras do domínio de notificações:

- `test_create_notification_success`: Valida persistência de notificação com status não lido.
- `test_create_notification_failure_user_company_mismatch`: Valida rejeição quando usuário não pertence à empresa informada.
- `test_create_async_notification_success`: Valida enfileiramento correto via `django.tasks`.
- `test_mark_as_read_success`: Valida alteração de status e registro de timestamp `read_at`.
- `test_mark_as_read_already_read_idempotent`: Valida idempotência preservando o timestamp inicial.
- `test_mark_all_as_read_multitenancy_isolated`: Valida isolamento impedindo leitura de dados de outro usuário.
- `test_bulk_delete_success` e `test_clear_all_success`: Valida operações em lote e limpeza de notificações.
