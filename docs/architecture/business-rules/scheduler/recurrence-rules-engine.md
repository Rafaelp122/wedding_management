---
title: "Motor de Regras de Recorrência e Agendamentos (BR-S02)"
domain: scheduler
type: business-rule
source_code:
  - backend/apps/scheduler/models/event.py
  - backend/apps/scheduler/models/task.py
  - backend/apps/scheduler/services/events.py
  - backend/apps/scheduler/services/tasks.py
tests:
  - backend/apps/scheduler/tests/appointments/test_models.py
  - backend/apps/scheduler/tests/appointments/test_services.py
  - backend/apps/scheduler/tests/tasks/test_services.py
---

# Motor de Regras de Recorrência e Agendamentos

> **Categoria:** Regra de Negócio (Domínio de Cronograma e Tarefas)
> **Relacionados:** [Catálogo de Regras](../index.md) · [Detecção e Validação de Conflito de Agenda](schedule-conflict-validation.md) · [Proteção Somente-Leitura de Pagamentos](payment-event-readonly-guard.md) · [Templates de Cronograma](../weddings/wedding-schedule-templates.md) · [Integração de Pagamentos com Agenda](../finances/payment-schedule-integration.md) · [Domínio de Scheduler](../../domains/scheduler-domain.md)

---

## 1. Contexto e Invariantes do Domínio

O motor do módulo `scheduler` orquestra dois pilares fundamentais da assessoria de casamentos: **Compromissos de Calendário** (`Event`) e o **Checklist Operacional de Tarefas** (`ChecklistItem`). O motor garante consistência temporal, parametrização de recorrência periódica e configuração de lembretes preventivos.

### Invariantes Fundamentais:
1. **Regras de Recorrência Parametrizadas (`RecurrenceChoices`) e Materialização:** Eventos suportam frequência definida em português:
   - `none`: Não recorrente (pontual).
   - `semanal`: Recorrência a cada 7 dias (\(\Delta t = 7\text{ dias}\)).
   - `quinzenal`: Recorrência a cada 14 dias (\(\Delta t = 14\text{ dias}\)).
   - `mensal`: Recorrência a cada 30 dias (\(\Delta t = 30\text{ dias}\)).
   - Na criação via `EventIn`, o campo `recurrence_count` (`1..12`, forçado para `1` quando `recurrence_rule == "none"`) materializa ocorrências independentes via `event.save()` individual dentro da mesma transação atômica (`@transaction.atomic`), retornando o evento base (HTTP 201 `EventOut`). Se qualquer ocorrência gerar conflito sem `force_overlap=True`, toda a série sofre rollback. O campo `recurrence_count` não é exposto em `EventPatchIn`.
2. **Invariante de Data Futura na Criação Manual (BR-VAL02):** A data/hora de início (`start_time`) não pode ser anterior à data corrente (`timezone.localdate()`) na criação manual via API (`EventService.create`), disparando `BusinessRuleViolation('event_start_time_in_past')`.
3. **Exceção de Marcos Retroativos (`_allow_historical_start=True`):** Apenas o provisionamento automatizado de templates de casamento (`WeddingService`) pode persistir eventos com datas relativas retroativas.
4. **Motor de Lembretes em Lote Diário (ADR-017 / ADR-005):** Eventos suportam ativação booleana (`reminder_enabled = True`) e o campo histórico `reminder_minutes_before`. Em alinhamento com a infraestrutura serverless de cron único diário (`POST /api/v1/internal/cron/daily-batch/`), os alertas são processados por `EventService.notify_upcoming_events` (registrado em `apps/scheduler/cron.py`) para eventos com `reminder_enabled=True` e `reminder_sent_at__isnull=True` na janela futura configurável (`window_hours=24`). O timestamp `reminder_sent_at` garante idempotência e é resetado automaticamente ao alterar `start_time`, desativar/reativar o lembrete ou alterar `reminder_minutes_before`.
5. **Checklist e Prazos de Tarefas (`ChecklistItem`):** Os itens do checklist possuem controle atômico de conclusão (`is_completed = True/False`) com persistência obrigatória de `completed_at` via `update_fields` e ordenação canônica por pendência e vencimento: `ordering = ["is_completed", "due_date", "created_at"]`.

### Fórmulas Matemáticas de Recorrência e Janela Diária:
Para um evento base agendado no instante $t_0$ com `recurrence_count` = $N \in [1, 12]$ e janela diária de lembretes $W = 24\text{ h}$:

\[
t_k = t_0 + k \cdot \Delta t_{\text{frequência}}, \quad k \in \{0, 1, \dots, N-1\}, \quad \Delta t \in \{7, 14, 30\}\text{ dias}
\]
\[
\text{Elegível para lembrete} \iff \text{reminder\_enabled} \land (\text{reminder\_sent\_at} = \varnothing) \land (t_{\text{now}} \le t_0 \le t_{\text{now}} + W)
\]

---

## 2. Diagrama de Fluxo e Validação de Agendamento

```mermaid
graph TD
    A["Início: EventService.create"] --> B["1. Validar Tenant & Ownership (ADR-009)"]
    B --> C{"_allow_historical_start == True?"}

    C -->|Sim (Template Engine)| D["Pular checagem de data passada"]
    C -->|Não (Criação Manual)| E{"timezone.localdate(start_time) < timezone.localdate()?"}

    E -->|Sim (Passado)| ERR1["Raise BusinessRuleViolation<br/>('event_start_time_in_past')"]
    E -->|Não| D

    D --> F{"event_type == 'pagamento' e _caller_internal == False?"}
    F -->|Sim (Tentativa Manual)| ERR2["Raise BusinessRuleViolation<br/>('payment_event_readonly')"]
    F -->|Não| G["2. Salvar Evento (full_clean)"]

    G --> H{"recurrence_rule != 'none' e recurrence_count > 1?"}
    H -->|Sim| R["Materializar ocorrências futuras (event.save())<br/>com rollback atômico em conflito"]
    H -->|Não| I["Lote diário (notify_upcoming_events, 24h)<br/>notifica eventos com reminder_enabled=True<br/>e carimba reminder_sent_at"]
    R --> I
    I --> J["Agendamento Concluído"]
```

---

## 3. Matriz de Regras e Casos de Borda

| Código | Regra de Negócio | Gatilho / Condição | Exceção Lançada | Comportamento do Sistema |
| :--- | :--- | :--- | :--- | :--- |
| **BR-S02-A** | **Data Inicial no Futuro** | `start_time` no passado com `_allow_historical_start=False`. | `BusinessRuleViolation` (`event_start_time_in_past`) | Bloqueia agendamento de eventos retroativos na criação manual. |
| **BR-S02-B** | **Edição com Data Passada** | Atualização parcial via `EventService.update` para ajuste histórico. | Nenhuma (Permitido) | Permite reprogramação e correções cadastrais de eventos passados. |
| **BR-S02-C** | **Recorrência Canônica** | Seleção de `recurrence_rule`. | `ValidationError` se fora dos choices | Aplica intervalos padronizados (`semanal`, `quinzenal`, `mensal`). |
| **BR-S02-D** | **Ordenação de Tarefas do Checklist** | Consulta via `ChecklistItemQuerySet` (ou `TaskQuerySet`). | Nenhuma | Prioriza tarefas não concluídas (`is_completed=False`) e mais próximas do vencimento. |

---

## 4. Implementação no Código-Fonte Real

A parametrização de recorrência, prazos e integridade temporal está encapsulada nos modelos e serviços do módulo `scheduler`:

### A. Definição do Modelo e Choices de Recorrência (`Event`)
Implementado em [`Event`](../../../../backend/apps/scheduler/models/event.py):
- `RecurrenceChoices`: Suporta intervalos canônicos (`none`, `semanal`, `quinzenal`, `mensal`).
- `TypeChoices`: Classificação de eventos (`reuniao`, `pagamento`, `visita`, `degustacao`, `outro`).
- Invariante de horário em `clean()`: Garante que `end_time >= start_time` e protege eventos do tipo `pagamento` contra mutação indevida.
- Propriedade semântica de domínio: `is_payment_event` (avalia se `event_type == TypeChoices.PAYMENT`).
- Campo de idempotência: `reminder_sent_at` (carimbado via `mark_reminder_sent()`).
- Métodos de domínio: `reschedule(start_time, end_time)`, `enable_reminder(minutes_before)`, `disable_reminder()`, `mark_reminder_sent()`.

### B. Validação Cronológica no Serviço de Eventos (`EventService.create`)
Implementado em [`EventService.create`](../../../../backend/apps/scheduler/services/events.py):
```python
if (
    not _allow_historical_start
    and timezone.localdate(data["start_time"]) < timezone.localdate()
):
    raise BusinessRuleViolation(
        detail="A data e hora de início do evento não pode estar no passado.",
        code="event_start_time_in_past",
    )
```

### C. Modelo de Tarefas do Checklist (`ChecklistItem`)
Implementado em [`ChecklistItem`](../../../../backend/apps/scheduler/models/task.py) (alias legado `Task` mantido):
- Ordenação canônica: `ordering = ["is_completed", "due_date", "created_at"]`.
- Métodos semânticos de ciclo de vida: `complete()`, `reopen()`.
- Propriedades temporais: `is_overdue`, `days_overdue`.

---

## 5. Casos de Teste Automatizados (Pytest)

A suíte de testes unitários em `apps/scheduler/tests/appointments/test_models.py`, `apps/scheduler/tests/appointments/test_services.py` e `apps/scheduler/tests/tasks/test_services.py` cobre as regras de recorrência e prazos:

- `test_event_recurrence_rule_choices`: Valida os valores canônicos em PT-BR para `RecurrenceChoices` (`none`, `semanal`, `quinzenal`, `mensal`).
- `test_create_event_rejects_past_start_time`: Valida o bloqueio de início retroativo na criação manual.
- `test_create_historical_template_event_allowed`: Valida permissão de eventos retroativos quando `_allow_historical_start=True`.
- `test_update_event_allows_past_start_time`: Valida permissão de alteração de datas passadas em updates para histórico.
- `test_update_task_toggle_completed`: Valida a transição de estado da tarefa no checklist.
