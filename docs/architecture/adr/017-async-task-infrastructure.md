# ADR-017: Infraestrutura de Tarefas Assíncronas e Agendamentos com Django Tasks e Valkey

> **Categoria:** Decisões de Arquitetura (ADR)
> **Status:** 🟢 Vigente
> **Data:** Fevereiro 2026
> **Decisor:** Rafael
> **Relacionados:** [ADR-001: Cloud Run para Hospedagem Serverless](001-why-cloud-run.md) · [ADR-005: Cloud Scheduler + OIDC para Tarefas Agendadas](005-oidc-scheduler.md)

---

## 1. Contexto e Problema

O sistema necessitava de uma solução para processamento de tarefas em segundo plano (notificações, eventos entre domínios) e agendamento de tarefas periódicas (como a atualização diária de parcelas vencidas e manutenção).

Requisitos fundamentais definidos para a infraestrutura:
1. **Zero Lock-In:** A aplicação não deve estar fortemente acoplada a nenhuma biblioteca de worker ou provedor de nuvem específico.
2. **Zero Custo Ocioso 24/7 em Produção:** O ambiente de produção no Google Cloud Run opera em modo Serverless (escala até zero). Não devem existir containers de worker rodando 24 horas por dia sem tráfego.
3. **Simplicidade Operacional (`--min-instances=0`):** A execução assíncrona via `django.tasks` deve funcionar de forma uniforme em desenvolvimento, testes e produção sem dependência obrigatória de workers externos.

---

## 2. Decisão

Adotaremos a **API nativa `django.tasks` do Django 6.0 (DEP 0014)** com **`ImmediateBackend`** para despacho pós-commit desacoplado, **Valkey 8** dedicado exclusivamente ao cache do Django e uma **Arquitetura On-Demand (Serverless)** em produção com **GCP Cloud Scheduler Batch (OIDC)**.

*(Nota histórica: a versão inicial previa `huey` como worker local em container dedicado; a dependência e o serviço `worker` foram removidos para eliminar infraestrutura ociosa e manter paridade total com `ImmediateBackend` no Cloud Run.)*

### Componentes Arquiteturais

1. **Camada de Aplicação (`django.tasks` - Django 6.0):**
   - A lógica da aplicação utiliza **exclusivamente** a API nativa do Django 6.0 (`from django.tasks import task` e `my_task.enqueue()`), sempre disparada via `transaction.on_commit(...)`.
   - A troca de engine/executor pode ser feita futuramente apenas via configuração (`TASKS["default"]` no `settings.py`).

2. **Ambiente de Desenvolvimento Local:**
   - **Engine de Tasks:** `django.tasks.backends.immediate.ImmediateBackend`.
   - **Cache & Lockout:** **Valkey 8** (`valkey/valkey:8-alpine`, `DB 1`) em `CACHES["default"]` via `RedisCache`, com fallback automático para `LocMemCache`.

3. **Ambiente de Testes Automatizados (`pytest`):**
   - Backend `django.tasks.backends.immediate.ImmediateBackend`. Nenhuma dependência externa de container ou worker nos testes unitários.

4. **Ambiente de Produção (GCP Cloud Run):**
   - **Tarefas sob Demanda:** `django.tasks.backends.immediate.ImmediateBackend` (com possibilidade futura de migrar para `DatabaseTasksBackend` ou `CloudTasksBackend` via configuração sem alterar os domínios).
   - **Tarefas Agendadas (Crons / Batch Diário):** Um único agendador no **GCP Cloud Scheduler** faz uma requisição HTTP POST diária autenticada via **OIDC** (conforme [ADR-005](005-oidc-scheduler.md)) para a rota `/api/v1/internal/cron/daily-batch/`. O Cloud Run processa em lote em milissegundos e escala de volta para zero.

### Estrutura no Docker Compose (`docker-compose.yml`)

```yaml
  valkey:
    image: valkey/valkey:8-alpine
    container_name: wedding_redis
    restart: unless-stopped
    ports:
      - "6379:6379"
    networks:
      - wedding_network
```

---

## 3. Consequências

### Positivas
- **Zero Lock-In:** O código do projeto usa apenas a interface padrão do Django 6.0 (`django.tasks`).
- **Zero Custo Ocioso e Paridade Dev/Prod:** Produção no Cloud Run e desenvolvimento local utilizam a mesma semântica de execução sem manter workers dedicados 24/7.
- **Economia no GCP:** Cloud Scheduler Batch dispara apenas 1 requisição diária segura por OIDC.

### Negativas e mitigações
- Necessidade de manter o token OIDC validado no endpoint de cron diário em produção (mitigado por middleware/decorator centralizado de autenticação OIDC).

---

## 4. Referências

1. [ADR-001: Cloud Run para Hospedagem Serverless](001-why-cloud-run.md)
2. [ADR-005: Cloud Scheduler + OIDC para Tarefas Agendadas](005-oidc-scheduler.md)
