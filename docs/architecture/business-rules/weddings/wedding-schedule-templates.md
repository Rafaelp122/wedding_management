---
title: "Aplicação de Templates de Cronograma de Casamento"
domain: weddings
type: business-rule
source_code:
  - backend/apps/weddings/services.py
  - backend/apps/scheduler/services/templates.py
  - backend/apps/scheduler/services/events.py
tests:
  - backend/apps/weddings/tests/test_services.py
  - backend/apps/scheduler/tests/appointments/test_templates.py
---

# Aplicação de Templates de Cronograma de Casamento

> **Categoria:** Regra de Negócio (Domínio de Casamentos & Cronograma)
> **Relacionados:** [Catálogo de Regras](../index.md) · [ADR-031: Comunicação Entre Módulos](../../adr/031-inter-module-communication.md) · [Ciclo de Vida do Casamento](wedding-status-lifecycle.md) · [ADR-030: Rich Domain Model](../../adr/030-rich-domain-model-service-layer.md) · [Motor de Recorrência](../scheduler/recurrence-rules-engine.md) · [Proteção Somente-Leitura de Pagamentos](../scheduler/payment-event-readonly-guard.md) · [Domínio de Casamentos](../../domains/weddings-domain.md) · [Domínio de Scheduler](../../domains/scheduler-domain.md)

---

## 1. Contexto e Invariantes do Domínio

Ao cadastrar um novo casamento via `WeddingService.create()` ou converter uma proposta via `WeddingService.convert_wedding_to_planning()`, o assessor pode selecionar um **Template de Cronograma Canônico** (`religious_12m`, `beach_6m` ou `civil_buffet_3m`). O motor de templates calcula e agenda automaticamente marcos essenciais relativos à data do evento e dispara em background (`transaction.on_commit` → `on_wedding_activated_task` → `generate_checklist_from_template_task`) a criação dos itens de **checklist específicos do template** (ou o conjunto padrão quando nenhum template é selecionado).

### Invariantes Fundamentais:
1. **Templates Canônicos Registrados (`TEMPLATES` e `CHECKLIST_TEMPLATES`):**
   - `religious_12m` (12 Meses Religioso): 10 eventos e 10 itens de checklist distribuídos entre 365 e 7 dias antes do casamento.
   - `beach_6m` (6 Meses Praia): 8 eventos e 8 itens de checklist distribuídos entre 180 e 7 dias antes do casamento.
   - `civil_buffet_3m` (3 Meses Civil + Buffet): 7 eventos e 7 itens de checklist distribuídos entre 90 e 3 dias antes do casamento.
   - Sem template (`None` / vazio): nenhum evento de template é criado, e o checklist padrão de 9 itens (`DEFAULT_CHECKLIST_TEMPLATES`) é gerado assincronamente.
   - `get_template_checklist_items(template_name)` segue a mesma validação estrita de `get_template_events`: se `template_name` for inválido, lança `BusinessRuleViolation("template_not_found")`.
2. **Cálculo Relativo por Offset (`offset_days`):** Cada marco define um deslocamento em dias antes da data do casamento ($d_{\text{wedding}}$). O evento é fixado canonicamente às 09:00:00 AM no fuso horário configurado. Nos itens de checklist, prazos que resultem em data anterior a hoje são ajustados para `hoje + 7 dias`.
3. **Transacionalidade Atômica e Rollback Total:** A criação do casamento e a geração de todos os eventos do template ocorrem sob `@transaction.atomic`. Se qualquer evento falhar, todo o processo é revertido. A geração do checklist só é enfileirada após o commit (`transaction.on_commit`) e é idempotente (não duplica itens se o casamento já possuir checklist).
4. **Bypass de Início Histórico (`_allow_historical_start=True`):** Se a data do casamento estiver muito próxima e alguns marcos ficarem matematicamente no passado, a flag interna permite o salvamento dos marcos históricos sem disparar a trava de data no passado.

### Fórmulas Matemáticas de Agendamento:
Para um casamento com data $d_{\text{wedding}}$ e um evento de template com deslocamento $\Delta d_{\text{offset}}$:

$$d_{\text{evento}} = d_{\text{wedding}} - \Delta d_{\text{offset}}$$

$$t_{\text{start}} = \text{combine}\left(d_{\text{evento}}, \text{09:00:00}\right)_{\text{aware}}$$

$$\text{Exemplo: } d_{\text{wedding}} = \text{2026-12-15}, \; \Delta d = 180\text{ dias} \implies d_{\text{evento}} = \text{2026-06-18 às 09:00:00}$$

---

## 2. Diagrama de Fluxo e Aplicação de Templates

```mermaid
graph TD
    A["Início: WeddingService.create(payload)"] --> B["1. Instanciar e Salvar Wedding (full_clean)"]
    B --> C{"payload.template informado?"}

    C -->|Não / None| D["Fim: Casamento criado sem template"]
    C -->|Sim| E["2. get_template_events(template_name)"]

    E --> F{"Template existe no Registry?"}
    F -->|Não| ERR["Raise BusinessRuleViolation<br/>('template_not_found')<br/>(Rollback Completo)"]
    F -->|Sim| G["3. Iterar sobre lista de eventos pré-configurados"]

    G --> H["Calcular: event_date = wedding.date - offset_days"]
    H --> I["Criar Event via EventService.create(_allow_historical_start=True)"]
    I --> J{"Mais eventos no template?"}
    J -->|Sim| G
    J -->|Não| K["Fim: Casamento e Cronograma gerados atomicamente"]
```

---

## 3. Matriz de Regras e Casos de Borda

| Código | Regra de Negócio | Gatilho / Condição | Exceção Lançada | Ação do Sistema |
| :--- | :--- | :--- | :--- | :--- |
| **BR-W-TMPL-01** | **Template Inexistente** | `template` informado não consta no `TEMPLATES` registry. | `BusinessRuleViolation` (`template_not_found`) | Aborta a transação e impede a criação de casamento corrompido. |
| **BR-W-TMPL-02** | **Offset Relativo Exato** | Criação com template válido. | Sucesso na criação dos eventos | Aplica o cálculo $d_{\text{wedding}} - \text{offset}$ para cada marco. |
| **BR-W-TMPL-03** | **Marcos Históricos** | Casamento criado com data menor que o offset do evento. | Nenhuma (`_allow_historical_start=True`) | Registra o marco como histórico sem falhar a validação. |
| **BR-W-TMPL-04** | **Isolamento de Templates** | Múltiplas aplicações do mesmo template em casamentos diferentes. | Nenhuma | Garante que dicionários de templates não sofram mutações em memória. |

---

## 4. Contratos de Código e Implementação

As implementações de código-fonte seguem as diretrizes da [ADR-030](../../adr/030-rich-domain-model-service-layer.md) e [ADR-023](../../adr/023-desacoplamento-modulos-scheduler-finances-weddings.md):

### A. Catálogo e Registro de Templates
O catálogo de templates e a função [`get_template_events`](../../../../backend/apps/scheduler/services/templates.py) residem no domínio `scheduler`, definindo a lista imutável de eventos e offsets por template:

```python
# scheduler/services/templates.py (Contrato Canônico)
def get_template_events(template_name: str) -> list[dict[str, Any]]:
    """Retorna cópias profundas dos eventos pré-configurados para o template.

    Lança:
        BusinessRuleViolation: Se template_name não existir no registry TEMPLATES.
    """
    if template_name not in TEMPLATES:
        raise BusinessRuleViolation(
            code="template_not_found",
            message=f"Template '{template_name}' não encontrado.",
        )
    return copy.deepcopy(TEMPLATES[template_name])
```

### B. Orquestração no Serviço de Casamentos via Fachada Pública ([ADR-031](../../adr/031-inter-module-communication.md))
Em conformidade com a [ADR-031](../../adr/031-inter-module-communication.md), o domínio de casamentos **não importa models ou services do scheduler diretamente**. A função auxiliar `_apply_template_events` delega a geração para a fachada pública [`apps/scheduler/interfaces.py`](../../../../backend/apps/scheduler/interfaces.py):

```python
# weddings/services.py (Delegação à Fachada Pública)
def _apply_template_events(*, company: Company, wedding: Wedding, template_name: str) -> None:
    """Aplica eventos de template ao cronograma do casamento via interface pública."""
    from apps.scheduler.interfaces import apply_wedding_schedule_template

    apply_wedding_schedule_template(
        company=company,
        wedding=wedding,
        template_name=template_name,
    )
```

---

## 5. Casos de Teste Automatizados (Pytest)

A suíte de testes unitários em `apps/weddings/tests/test_services.py` valida a aplicação de templates:

- `test_create_wedding_with_religious_12m_template`: Valida criação dos 10 eventos com offsets exatos.
- `test_create_wedding_with_beach_6m_template`: Valida template de 6 meses de praia gerando 8 eventos.
- `test_create_wedding_with_civil_buffet_3m_template`: Valida template de 3 meses civil gerando 7 eventos.
- `test_create_wedding_with_invalid_template_raises`: Valida erro `template_not_found` e rollback total do casamento.
- `test_template_events_are_correctly_offset`: Valida o cálculo matemático dos offsets de cada evento.
- `test_template_does_not_mutate_shared_data`: Valida imutabilidade de templates compartilhados em memória.
