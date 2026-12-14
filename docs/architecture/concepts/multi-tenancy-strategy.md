---
title: "Estratégia de Multi-Tenancy (Isolamento por Tenant)"
domain: architecture
type: concept
source_code:
  - backend/apps/tenants/models.py
  - backend/apps/tenants/managers.py
  - backend/apps/tenants/context.py
  - backend/apps/tenants/shortcuts.py
tests:
  - backend/apps/tenants/tests/test_managers.py
  - backend/apps/tenants/tests/test_models.py
  - backend/apps/tenants/tests/test_context_and_scoping.py
  - backend/apps/tenants/tests/test_shortcuts.py
  - backend/apps/tenants/tests/test_postgres_rls.py
  - backend/apps/core/tests/test_tenant_isolation.py
---

# Estratégia de Multi-Tenancy (Isolamento por Tenant)

> **Categoria:** Conceito Arquitetural
> **Relacionados:** [ADR-009: Multi-Tenancy](../adr/009-multitenancy.md) · [ADR-016: Multi-Tenancy Pragmático](../adr/016-pragmatic-multi-tenancy.md) · [ADR-019: Validação de Ownership](../adr/019-tenant-validation-service-layer.md) · [Domínio Tenants](../domains/tenants-domain.md) · [Tenant Isolation Guard](../../reference/architecture-standards/guard-rails/tenant-isolation-guard.md) · [Padrão Query Selectors](query-selectors-pattern.md)

---

## 1. Visão Geral e Racional Arquitetural

O **Wedding Management System** adota uma estratégia de **Multi-Tenancy Pragmático com Banco e Esquema Compartilhados** (*Shared Database, Shared Schema*), combinando **escopo implícito via `ContextVar` (`tenant_context`)**, **ORM fail-closed** e **PostgreSQL `FORCE ROW LEVEL SECURITY`**. Cada assessoria, cerimonialista ou cliente individual opera dentro de uma organização lógica identificada pela entidade `Company`.

### Por que Shared Schema com Defesa em Profundidade?
1. **Zero Sobrecarga Operacional e Custo Otimizado:** Dispensa provisionamento e gerenciamento de centenas de bancos de dados PostgreSQL ou esquemas separados no banco serverless (Neon DB).
2. **Migrações Atômicas e Rápidas:** A aplicação de migrações via Django ORM roda uma única vez por deploy, garantindo schema unificado e consistente em toda a base.
3. **Defesa em Duas Barreiras:** Além da filtragem automática no `TenantManager` via `tenant_context`, o PostgreSQL aplica `FORCE ROW LEVEL SECURITY` com role `NOBYPASSRLS` em todas as 14 tabelas `TenantModel`, impedindo vazamentos mesmo em SQL cru.

---

## 2. Diagrama Fullstack do Ciclo de Isolamento Multitenant

```mermaid
sequenceDiagram
    autonumber
    actor User as Usuário / Cerimonialista
    participant Client as Frontend (React 19)
    participant RLSMW as TenantRLSTransactionMiddleware
    participant AuthMW as TenantJWTAuth (users/auth.py)
    participant Controller as API Router (api.py)
    participant Selector as Query Selector / Service
    participant Manager as TenantManager (managers.py)
    participant DB as PostgreSQL (FORCE RLS)

    User->>Client: Acessa rota autenticada (ex: Listar Despesas)
    Client->>RLSMW: HTTP GET /api/v1/finances/expenses/ (Bearer JWT)
    Note over RLSMW: Abre transaction.atomic() e limpa ContextVars no finally
    RLSMW->>AuthMW: Valida JWT e resolve request.user.company
    AuthMW->>AuthMW: Ativa tenant_context (ContextVar + set_config app.current_tenant_id)
    AuthMW->>Controller: Encaminha AuthRequest autenticado
    Controller->>Selector: Invoca selector/service sem passar company manualmente
    Selector->>Manager: Expense.objects.with_details()
    Manager->>DB: SELECT ... FROM finances_expense WHERE company_id = 42 AND ...
    Note over DB: Policy RLS valida current_setting('app.current_tenant_id')::bigint = company_id
    DB-->>Manager: Retorna apenas tuplas do tenant 42
    Manager-->>Selector: ExpenseQuerySet isolado
    Selector-->>Controller: DTOs / Schemas serializados
    Controller-->>Client: HTTP 200 OK (Payload estritamente isolado)
```

---

## 3. Pilares da Blindagem Multitenant

### A. Herança de `TenantModel` e `base_manager_name = "unscoped"`
Toda entidade de domínio pertence a uma `Company`. Todos os modelos de negócio herdam de [`TenantModel`](../../../backend/apps/tenants/models.py), que por sua vez herda de [`BaseModel`](../../../backend/apps/core/models.py):

- **Chave Estrangeira Protegida e Índice Composto:** A coluna `company` vincula o registro à empresa com índice B-Tree composto `["company", "uuid"]`.
- **Auto-preenchimento no Contexto:** `TenantModel.save()` e `TenantQuerySet.bulk_create()` preenchem `company_id` automaticamente a partir do `tenant_context` ativo quando omitido.
- **Integridade Interna:** `unscoped = models.Manager()` e `Meta.base_manager_name = "unscoped"` permitem que `ForeignKey`, `select_related` e deleções `CASCADE` operem sob `TENANCY_FAIL_CLOSED = True`.

```python
class TenantModel(BaseModel):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="%(class)s_records")
    objects = TenantManager()
    unscoped: models.Manager[Any] = models.Manager()

    class Meta:
        abstract = True
        base_manager_name = "unscoped"
        indexes = [models.Index(fields=["company", "uuid"])]
```

### B. `TenantManager` Fail-Closed e `tenant_context` Implícito
O [`TenantManager`](../../../backend/apps/tenants/managers.py) lê o tenant ativo em [`apps.tenants.context`](../../../backend/apps/tenants/context.py) (`get_current_tenant_id()`):

- **Com contexto ativo:** Toda consulta em `Model.objects.*` aplica automaticamente `.filter(company_id=active_id)`.
- **Sem contexto ativo (`TENANCY_FAIL_CLOSED = True`):** `get_queryset()` retorna `qs.none()`, bloqueando vazamentos acidentais.
- **Proibição de Escopo Manual:** Serviços e seletores regulares não recebem `company` nem invocam `.for_tenant(company)` (auditado via AST em `test_security_audit.py` e `test_interfaces_audit.py`). Filtros por casamento (`WeddingOwnedQuerySet.for_wedding(...)`) continuam explícitos.
- **Allowlist de Bypass:** Usos de `.unscoped` e `tenant_bypass()` são restritos à allowlist auditada (`apps/tenants/`, managers/reporting específicos e crons globais).

### C. Atalhos Multi-Tenant Implícitos (`apps.tenants.shortcuts`)
Para buscas por UUID e validação de posse de instâncias pré-carregadas dentro do contexto ativo, utilize [`apps.tenants.shortcuts`](../../../backend/apps/tenants/shortcuts.py):

- **`get_object_or_404_scoped(Model, uuid)`:** Executa lookup no manager padrão escopado e levanta `ObjectNotFoundError` (HTTP 404) para evitar enumeração (IDOR).
- **`resolve_tenant_resource(Model, input)`:** Aceita instância ou identificador (UUID/str) e garante posse no tenant ativo.
- **`validate_current_tenant_ownership(instance)`:** Bloqueia operações sobre instâncias de outro tenant ou fora de contexto (respeitando `tenant_bypass()` explícito).

```python
def validate_current_tenant_ownership[ModelT: models.Model](
    instance: ModelT,
    *,
    detail: str = "Recurso não encontrado ou acesso negado.",
    code: str = "not_found_or_denied",
) -> ModelT:
    if is_tenant_bypass_active():
        return instance

    active_id = get_current_tenant_id()
    if active_id is None or getattr(instance, "company_id", None) != active_id:
        raise ObjectNotFoundError(detail=detail, code=code)
    return instance
```

---

## 4. Matriz de Garantias e Guard-Rails

| Mecanismo de Defesa | Camada | Ação em Caso de Violação | Teste Automatizado |
| :--- | :--- | :--- | :--- |
| **`TenantModel` + `unscoped`** | Banco / ORM | Impede persistência sem `company_id` e garante `CASCADE` | `apps/tenants/tests/test_models.py` |
| **`TenantManager` Fail-Closed** | ContextVar / ORM | Retorna `qs.none()` fora de `tenant_context` | `apps/tenants/tests/test_context_and_scoping.py` |
| **`apps.tenants.shortcuts`** | Services / Interfaces | Lança `ObjectNotFoundError` (404 seguro) | `apps/tenants/tests/test_shortcuts.py` |
| **PostgreSQL `FORCE RLS`** | Banco de Dados | Bloqueia SQL cru cross-tenant na role `NOBYPASSRLS` | `apps/tenants/tests/test_postgres_rls.py` |
| **Auditorias AST & Isolamento** | CI / Guard-Rails | Reprova `company` manual, `.unscoped` fora da allowlist e vazamentos | `apps/core/tests/test_security_audit.py` · `test_tenant_isolation.py` |

---

## 5. Casos de Teste de Isolamento

As suítes em `backend/apps/tenants/tests/` e `backend/apps/core/tests/test_tenant_isolation.py` validam:

- **Isolamento Implícito & Fail-Closed:** Consultas fora de `tenant_context` retornam vazio (`qs.none()`); dados do Tenant A nunca vazam para o Tenant B.
- **Atalhos Scoped:** `get_object_or_404_scoped`, `resolve_tenant_resource` e `validate_current_tenant_ownership` levantam 404 fora de contexto ou em acesso cross-tenant.
- **PostgreSQL RLS Real:** Validação em PostgreSQL 17 com `wedding_app` (`NOBYPASSRLS`) garantindo bloqueio de `SELECT`/`INSERT`/`UPDATE`/`DELETE` cross-tenant e zero vazamento de GUC sob `CONN_MAX_AGE = 60`.
