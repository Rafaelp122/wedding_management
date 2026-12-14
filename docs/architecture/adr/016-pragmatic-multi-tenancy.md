# ADR-016: Multi-tenancy Pragmático e Orientado a Organização

> **Categoria:** Decisões de Arquitetura (ADR)
> **Status:** 🟢 Vigente
> **Data:** Fevereiro 2026
> **Decisor:** Rafael
> **Relacionados:** [ADR-009: Multitenancy Base](009-multitenancy.md) · [ADR-019: Tenant Validation no Service Layer](019-tenant-validation-service-layer.md) · [ADR-030: Rich Domain Model e Service Layer](030-rich-domain-model-service-layer.md) · [Guard-Rail de Isolação Multitenant](../../reference/architecture-standards/guard-rails/tenant-isolation-guard.md)

---

## 1. Contexto e Problema

Originalmente, o sistema utilizava um modelo de isolamento de dados baseado diretamente no usuário (`PlannerOwnedMixin`), onde cada recurso (casamento, orçamento, fornecedor, tarefas) pertencia a um `User` individual.

Essa abordagem inicial gerou limitações arquiteturais e vulnerabilidades críticas:
1. **Inviabilidade de Colaboração em Time:** Impossibilidade de múltiplos assessores da mesma agência compartilharem acesso aos mesmos casamentos sem expor credenciais.
2. **Modelo de Negócio SaaS e Quotas:** Dificuldade em vincular assinaturas de planos Stripe/Asaas e limites de armazenamento a uma entidade corporativa (Empresa) em vez de contas individuais.
3. **Risco de Vazamento Cross-Tenant (IDOR):** Consultas diretas ao ORM sem filtro de tenant explícito (`Model.objects.get(id=...)` ou `filter()`) permitiam que usuários maliciosos manipulassem UUIDs de outras empresas.
4. **Complexidade de Mixins ("Mixin Soup"):** O acúmulo de múltiplos mixins gerava sobreposição de métodos e opacidade no ciclo de vida dos modelos.

```mermaid
flowchart TD
    subgraph MultiTenantHierarchy["Topologia de Multi-Tenancy"]
        Company["Empresa / Agência (Tenant Model)"]
        User1["Assessor 1 (User)"] --> Company
        User2["Assessor 2 (User)"] --> Company

        Company --> Wedding1["Casamento A (Wedding)"]
        Company --> Wedding2["Casamento B (Wedding)"]

        Wedding1 --> Budget1["Orçamento"]
        Wedding1 --> Expense1["Despesas"]
        Wedding1 --> Contract1["Contratos"]
        Wedding1 --> Event1["Cronograma"]
    end
```

---

## 2. Decisão

Implementar uma arquitetura de **Multi-tenancy Pragmático** baseado em **Organizações (`Company`)** com isolamento no nível de linha (*Row-Level Security* lógico no ORM) e validação obrigatória na camada de serviços.

### 2.1 Pilares da Implementação
1. **Domínio `tenants`:** Aplicação dedicada ao gerenciamento de `Company`, contexto implícito (`ContextVar`), atalhos multi-tenant e configurações corporativas.
2. **`TenantModel` Abstrato:** Substitui os mixins legados. Todo modelo de domínio herda de `TenantModel`, possuindo uma Foreign Key mandatória para `Company`, `unscoped = models.Manager()` e `Meta.base_manager_name = "unscoped"`.
3. **`TenantManager`, `tenant_context` e `TenantQuerySet`:** Centraliza o isolamento implícito via `ContextVar` (`tenant_context`) em modo fail-closed, garantindo consultas isoladas e indexadas por `(company, uuid)`, preservando `.for_wedding(...)` explícito em `WeddingOwnedQuerySet`.
4. **Validação de Posse (`apps.tenants.shortcuts`):** `validate_current_tenant_ownership`, `get_object_or_404_scoped` e `resolve_tenant_resource` bloqueiam acessos cross-tenant e vinculação de entidades de empresas distintas no contexto ativo.
5. **Provisionamento Automático (Single-Player UX):** Signal Django no cadastro de `User` dispara o `TenantService`, criando silenciosamente a `Company` padrão do assessor.

### 2.2 Modo Fail-Closed (`TENANCY_FAIL_CLOSED = True`), `unscoped` e Django Admin
- **Padrão em Produção e Testes:** `TENANCY_FAIL_CLOSED = True` é o padrão em [`config/settings/base.py`](../../../backend/config/settings/base.py) (configurável por variável de ambiente, habilitado por padrão) e em [`config/settings/test.py`](../../../backend/config/settings/test.py). Quando não há `tenant_context(company)` ativo nem `tenant_bypass()`, `TenantManager.get_queryset()` retorna `qs.none()` (fail-closed), bloqueando vazamentos por consultas globais acidentais fora de escopo.
- **Propagação de Contexto:** Em requisições HTTP autenticadas, [`TenantJWTAuth`](../../../backend/apps/users/auth.py) ativa o contexto do tenant (`_current_tenant_id`, `_current_company` e `apply_postgres_rls_tenant`) e [`TenantContextCleanupMiddleware`](../../../backend/apps/tenants/middleware.py) garante a limpeza dos `ContextVar`s no início e fim do ciclo HTTP. Tarefas assíncronas, crons, comandos de gerenciamento e testes que acessam `Model.objects.*` ou relações reversas devem executar explicitamente dentro de `with tenant_context(company):` (ou `with tenant_bypass():` em rotinas cross-tenant controladas).
- **Integridade Interna com `base_manager_name = "unscoped"`:** Modelos que herdam de [`TenantModel`](../../../backend/apps/tenants/models.py) declaram `unscoped = models.Manager()` e `Meta.base_manager_name = "unscoped"` (mantido também no `Meta` dos modelos concretos que definem `class Meta`). Isso assegura que o `_base_manager` usado pelo Django em `ForeignKey`, `select_related`, deleções em cascata (`ON DELETE CASCADE`) e coleta de integridade funcione sob `TENANCY_FAIL_CLOSED = True` sem expor dados via manager padrão `objects`. Validações e propriedades internas de instância (como `clean()`, `validate_unique()` e relações reversas em modelos/schemas) utilizam `self._instance_tenant_scope()`.
- **Django Admin (`UnscopedModelAdminMixin`):** O painel administrativo opera sem contexto de tenant único. Todos os `ModelAdmin` e `InlineModelAdmin` de modelos `TenantModel` utilizam [`UnscopedModelAdminMixin`](../../../backend/apps/tenants/admin_mixins.py) e [`UnscopedInlineMixin`](../../../backend/apps/tenants/admin_mixins.py), consultando registros via `unscoped` e executando views, filtros, buscas, formsets e persistência sob `tenant_bypass()`.

### 2.3 Segunda Barreira no Banco: PostgreSQL Row-Level Security (RLS)
- **Políticas em Todas as 14 Tabelas `TenantModel`:** A migration [`0002_enable_postgres_rls`](../../../backend/apps/tenants/migrations/0002_enable_postgres_rls.py) habilita `ENABLE ROW LEVEL SECURITY` e `FORCE ROW LEVEL SECURITY` (no-op em SQLite) com a política `tenant_isolation_policy` (`USING` e `WITH CHECK`):
  `current_setting('app.tenant_bypass', true) = 'true' OR company_id = NULLIF(current_setting('app.current_tenant_id', true), '')::bigint`.
- **Transações em `GET` e Pool `CONN_MAX_AGE = 60`:** [`TenantRLSTransactionMiddleware`](../../../backend/apps/tenants/middleware.py) abre `transaction.atomic()` no PostgreSQL em requisições HTTP (incluindo leituras `GET`, excluindo apenas `/api/v1/internal/cron/` e `/api/v1/health`), permitindo propagar `app.current_tenant_id` e `app.tenant_bypass` exclusivamente com `set_config(..., is_local=true)`. Uso de `is_local=false` é proibido para impedir contaminação entre requisições no pool (`CONN_MAX_AGE = 60`).
- **Segregação de Roles no Neon / PostgreSQL de Produção:** A role utilizada em runtime pela aplicação Django **não** pode ser `SUPERUSER`, **não** pode possuir privilégio `BYPASSRLS` e **não** deve ser owner DDL das tabelas (`CREATE TABLE` / migrations rodam com role administrativa separada). Em produção/Neon, conceder à role da aplicação apenas privilégios DML (`SELECT, INSERT, UPDATE, DELETE`) e `USAGE` em schema/sequences.

---

## 3. Comparativo de Código: Vulnerável vs Seguro

### 3.1 Consultas de Leitura (ORM & Selectors)

#### Inseguro (Sem Isolamento ou com QuerySet Global)
```python
# VULNERÁVEL: Permite vazamento de dados entre empresas distintas (IDOR)
from apps.finances.models import Expense

def get_expense_unsafe(expense_id: str) -> Expense:
    # ❌ NUNCA FAÇA ISSO: Não verifica a qual tenant o registro pertence
    return Expense.objects.get(uuid=expense_id)

def list_expenses_unsafe(user):
    # ❌ Inconsistente: Vincula ao usuário em vez da empresa
    return Expense.objects.filter(wedding__planner=user)
```

#### Seguro (`TenantManager` Implícito + `get_object_or_404_scoped`)
```python
# SEGURO: apps/finances/selectors/expense_selectors.py
from django.db.models import QuerySet
from pydantic import UUID4
from apps.finances.models import Expense
from apps.tenants.shortcuts import get_object_or_404_scoped

def expense_list_selector(wedding_id: UUID4 | None = None) -> QuerySet[Expense]:
    """Retorna despesas filtradas automaticamente pelo tenant ativo no contexto."""
    qs = Expense.objects.select_related("category", "wedding")
    if wedding_id:
        qs = qs.for_wedding(wedding_id)
    return qs

def expense_get_selector(uuid: UUID4) -> Expense:
    """Busca despesa isolada pelo tenant ativo ou levanta ObjectNotFoundError (HTTP 404)."""
    return get_object_or_404_scoped(Expense, uuid)
```

---

### 3.2 Validação de Relacionamentos Cruzados no Service Layer

#### Proteção com `validate_current_tenant_ownership` e `resolve_tenant_resource`
```python
# apps/finances/services/expense_service.py
from django.db import transaction
from apps.finances.models import BudgetCategory, Expense
from apps.finances.schemas import ExpenseIn
from apps.tenants.context import require_current_tenant_id
from apps.tenants.shortcuts import resolve_tenant_resource, validate_current_tenant_ownership

class ExpenseService:
    @staticmethod
    @transaction.atomic
    def create(payload: ExpenseIn) -> Expense:
        """Cria uma despesa garantindo a integridade relacional no tenant ativo.

        Raises:
            TenantContextMissingError: Se não houver contexto de tenant ativo.
            ObjectNotFoundError: Se a categoria pertencer a outra empresa.
        """
        require_current_tenant_id()

        # 1. Resolve a categoria garantindo que pertence ao tenant ativo
        category = resolve_tenant_resource(BudgetCategory, payload.category)

        # 2. Valida explicitamente a posse da categoria pelo tenant ativo
        validate_current_tenant_ownership(category)

        # 3. Cria a despesa (company_id preenchido automaticamente pelo TenantModel)
        expense = Expense(
            wedding=category.wedding,
            category=category,
            name=payload.name,
            estimated_amount=payload.estimated_amount,
            actual_amount=payload.actual_amount,
        )
        expense.save()
        return expense
```

---

## 4. Guard-Rails e Auditoria Automatizada

A integridade do isolamento multitenant é auditada continuamente no pipeline de testes:

1. **`test_tenant_isolation.py`:** Testa parametrizadamente todos os 14 modelos concretos de `TenantModel` com duas empresas (`Company A` e `Company B`), validando via `assert_scoped_tenant_isolation()` o comportamento fail-closed fora de contexto, a filtragem automática de `Model.objects.*`, `get_object_or_404_scoped()` e `resolve_tenant_resource()`.
2. **`test_security_audit.py`:** Analisa via AST todas as funções públicas de serviços de domínio para proibir parâmetro manual `company` (com isenções apenas para auth/infra e os crons globais `mark_overdue_installments` e `notify_due_tasks`), banir `django.shortcuts.get_object_or_404`, restringir `.unscoped` e `tenant_bypass` exclusivamente à allowlist auditada e validar `base_manager_name = "unscoped"`, `TenantManager` e `models.Manager` em todos os `TenantModel`s.
3. **`test_interfaces_audit.py`:** Valida via AST que fachadas síncronas em `interfaces.py` operam com escopo implícito (sem `company`) e que interfaces assíncronas (`enqueue_*` / `*_async`) propagam `company_id`.
4. **`test_context_and_scoping.py`:** Valida `TENANCY_FAIL_CLOSED = True`, `tenant_context`, `tenant_bypass`, `unscoped`, `CASCADE` via `base_manager_name = "unscoped"`, limpeza de middleware e rejeição de empresas inativas.
5. **`test_admin.py`:** Audita os `ModelAdmin` (`UnscopedModelAdminMixin`) e `InlineModelAdmin` (`UnscopedInlineMixin`) de `TenantModel` operando sem `tenant_context` sob `TENANCY_FAIL_CLOSED = True`.
6. **`test_postgres_rls.py` (Job CI `postgres-rls-tests`):** Valida no PostgreSQL 17 real (conectado como role `NOBYPASSRLS`) o enforcement de `ENABLE` + `FORCE ROW LEVEL SECURITY` nas 14 tabelas, bloqueio de leitura/escrita cross-tenant em SQL cru, bypass transacional via `app.tenant_bypass`, execução de `transaction.on_commit` pós-commit sob RLS e ausência de vazamento de GUC sob `CONN_MAX_AGE = 60`.

---

## 5. Consequências

### Positivas
- **Blindagem Contra IDOR:** Impossibilidade de recuperar ou alterar dados de outros clientes por enumeração de UUID.
- **Ergonomia e Segurança por Padrão:** Eliminação do parâmetro repetitivo `company` em serviços e seletores de domínio, com proteção dupla (ORM fail-closed + PostgreSQL `FORCE RLS`).
- **Performance Otimizada:** Criação de índices compostos `(company_id, uuid)` e `(company_id, created_at)` que aceleram as consultas de tenant.

### Negativas e mitigações
- **Dependência de Contexto Ativo:** Rotinas fora do ciclo HTTP autenticado (tasks `django.tasks`, crons, management commands e testes) precisam abrir explicitamente `with tenant_context(company):` (ou `with tenant_bypass():` na allowlist auditada); caso contrário, o ORM falha fechado retornando `qs.none()` / HTTP 404.
- **Proibição de Métodos Globais:** O uso de `django.shortcuts.get_object_or_404`, `.for_tenant(company)` em domínios regulares ou `.unscoped`/`tenant_bypass` fora da allowlist é bloqueado automaticamente pela suíte AST no CI.

---

## 6. Referências

1. [ADR-009: Arquitetura de Multitenancy (Base Histórica)](009-multitenancy.md)
2. [ADR-019: Validação Explícita de Tenant Ownership no Service Layer](019-tenant-validation-service-layer.md)
3. [ADR-030: Rich Domain Model e Service Layer](030-rich-domain-model-service-layer.md)
4. [Guard-Rail de Isolação Multitenant](../../reference/architecture-standards/guard-rails/tenant-isolation-guard.md)
