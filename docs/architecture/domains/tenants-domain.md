# Domínio de Tenants (Empresas & Multi-Tenancy)

> **Categoria:** Domínios de Arquitetura (Bounded Contexts)
> **Relacionados:** [ADR-009: Multi-Tenancy](../adr/009-multitenancy.md) · [ADR-016: Multi-Tenancy Pragmático](../adr/016-pragmatic-multi-tenancy.md) · [ADR-019: Validação de Tenant na Service Layer](../adr/019-tenant-validation-service-layer.md) · [Estratégia de Multi-Tenancy](../concepts/multi-tenancy-strategy.md) · [Modelos Base & Padrões Core](../../reference/models/core-models.md) · [Core Domain](core-domain.md)

---

## 1. Visão Geral do Domínio

O domínio de **Tenants** é responsável por garantir a segregação lógica e o isolamento absoluto de dados entre as diferentes assessorias de eventos, cerimoniais e noivos (*self-service*) que utilizam a plataforma.

A arquitetura adota a estratégia de **Multi-Tenancy Pragmático** (ADR-009 / ADR-016):
- Um único banco de dados compartilhado (Neon PostgreSQL) com particionamento lógico em nível de linha (*Row-Level Isolation* via chave estrangeira `company_id`).
- Todas as entidades de negócio herdam de `TenantModel`, que injeta a chave estrangeira obrigatória para `Company`, vincula o `TenantManager` como manager padrão e define `unscoped` (`base_manager_name = "unscoped"`).
- O escopo do tenant é propagado implicitamente via `tenant_context` (`ContextVar`) na autenticação JWT (`TenantJWTAuth`), em tasks assíncronas e crons, com modo fail-closed (`TENANCY_FAIL_CLOSED = True` como padrão em produção e testes) e segunda barreira no banco via PostgreSQL `FORCE ROW LEVEL SECURITY`.
- Provisionamento automatizado do workspace com slug anti-colisão e workspace reservado para superusuários (`admin-workspace`).

---

## 2. Diagrama ERD de Relacionamento Multi-Tenant

```mermaid
erDiagram
    Company ||--o{ User : "possui (PROTECT)"
    Company ||--o{ Wedding : "gerencia (CASCADE)"
    Company ||--o{ Supplier : "cadastra (CASCADE)"
    Company ||--o{ Contract : "formaliza (CASCADE)"
    Company ||--o{ Budget : "orça (CASCADE)"
    Company ||--o{ BudgetCategory : "agrupa (CASCADE)"
    Company ||--o{ Expense : "compromete (CASCADE)"
    Company ||--o{ Installment : "parcela (CASCADE)"
    Company ||--o{ Event : "agenda (CASCADE)"
    Company ||--o{ Task : "executa (CASCADE)"
    Company ||--o{ Notification : "notifica (CASCADE)"

    Company {
        bigint id PK
        uuid uuid UK "Identificador Público"
        string name "Nome da Assessoria / Empresa"
        string slug UK "Identificador único na URL"
        boolean is_active "Status de Ativação"
        datetime created_at
        datetime updated_at
    }

    TenantModel {
        bigint id PK
        uuid uuid UK
        bigint company_id FK "Company (Tenant Owner)"
        datetime created_at
        datetime updated_at
    }
```

---

## 3. Matriz Canônica de Regras de Tenancy (SSOT)

| ID | Regra / Invariante | Descrição & Comportamento | Entidades / Camadas | Referência Canônica |
| :--- | :--- | :--- | :--- | :--- |
| **`BR-T01`** | **Isolamento Lógico Row-Level Compulsório** | Todas as entidades operacionais herdam de `TenantModel`, possuindo chave estrangeira obrigatória `company_id` com índice composto `["company", "uuid"]` para lookups $O(1)$. | `TenantModel`, `Company` | [ADR-009](../adr/009-multitenancy.md) · [ADR-016](../adr/016-pragmatic-multi-tenancy.md) |
| **`BR-T02`** | **Geração Determinística de Slug Anti-Colisão** | Slugs de empresas são gerados a partir do nome com sufixo UUID de 8 caracteres (`slugify(display_name)[:40] + '-' + uuid[:8]`), prevenindo sobreposições na rota. | `Company`, `TenantService` | [multi-tenancy-strategy.md](../concepts/multi-tenancy-strategy.md) |
| **`BR-T03`** | **Workspace Administrativo Reservado** | O slug `admin-workspace` é reservado e imutável para superusuários globais e rotinas agendadas (Cloud Scheduler crons) sem vinculação a clientes. | `Company`, `TenantService` | [ADR-005](../adr/005-oidc-scheduler.md) · [register-cron-tasks.md](../../guides/backend/register-cron-tasks.md) |
| **`BR-T04`** | **Isolamento Implícito via `tenant_context` e `TenantManager` Fail-Closed** | Operações regulares executam sob `tenant_context(company)` (`TenantJWTAuth`, tasks, crons), filtrando `company_id` automaticamente em `TenantManager.get_queryset()` (retornando `qs.none()` fora de contexto) e validando posse via `apps.tenants.shortcuts`. | `TenantManager`, `tenant_context`, `apps.tenants.shortcuts` | [ADR-016](../adr/016-pragmatic-multi-tenancy.md) · [ADR-019](../adr/019-tenant-validation-service-layer.md) |

---

## 4. Arquitetura Fullstack e Implementação no Código-Fonte

### Backend (`backend/apps/tenants/`)
- **Modelos:** `Company` (`companies`) e `TenantModel` abstrato em `models.py`, com `objects = TenantManager()`, `unscoped = models.Manager()`, `Meta.base_manager_name = "unscoped"` e `_instance_tenant_scope()`.
- **Managers de Segurança:** `TenantManager`, `TenantQuerySet` e `WeddingOwnedQuerySet` (`.for_wedding(...)` explícito) em `managers.py`, operando em modo fail-closed (`TENANCY_FAIL_CLOSED = True` por padrão em [`config/settings/base.py`](../../../backend/config/settings/base.py) e [`config/settings/test.py`](../../../backend/config/settings/test.py)).
- **Contexto, Shortcuts & Middleware:** `context.py` (`tenant_context`, `require_current_company`, `tenant_bypass`, propagação RLS `app.current_tenant_id` / `app.tenant_bypass` em PostgreSQL), `shortcuts.py` (`get_object_or_404_scoped`, `resolve_tenant_resource`, `validate_current_tenant_ownership`) e `middleware.py` (`TenantContextCleanupMiddleware`, `TenantRLSTransactionMiddleware`).
- **Migration PostgreSQL RLS:** [`0002_enable_postgres_rls.py`](../../../backend/apps/tenants/migrations/0002_enable_postgres_rls.py) habilita `ENABLE` + `FORCE ROW LEVEL SECURITY` nas 14 tabelas reais de `TenantModel` (no-op em SQLite).
- **Admin Fail-Closed:** `admin_mixins.py` com [`UnscopedModelAdminMixin`](../../../backend/apps/tenants/admin_mixins.py) e [`UnscopedInlineMixin`](../../../backend/apps/tenants/admin_mixins.py) para operação do Django Admin sem `tenant_context`.
- **Services:** `TenantService.create_company` (onboarding) e `TenantService.get_or_create_admin_workspace` sob `@transaction.atomic`.
- **Selectors CQRS:** `company_get_selector` em `selectors.py` com validação de 404 semântico.

### Operação sob `TENANCY_FAIL_CLOSED = True` e Allowlist Auditada
- **Comportamento Fail-Closed Padrão:** Tanto em produção quanto na suíte de testes (`TENANCY_FAIL_CLOSED = True`), chamadas diretas a `Model.objects.*` ou relações reversas fora de `tenant_context(company)` e sem `tenant_bypass()` retornam queryset vazio (`qs.none()`). Em domínios regulares, é proibido declarar parâmetro `company` em serviços/interfaces síncronas ou chamar `.for_tenant(company)` (auditado via AST em [`test_security_audit.py`](../../../backend/apps/core/tests/test_security_audit.py) e [`test_interfaces_audit.py`](../../../backend/apps/core/tests/test_interfaces_audit.py)), preservando `.for_wedding(...)` explícito.
- **Allowlist de `.unscoped` e `tenant_bypass()`:** O acesso direto a `.unscoped` e `tenant_bypass()` é bloqueado por auditoria AST em toda a aplicação, sendo permitido exclusivamente em `apps/tenants/`, `apps/contracts/managers.py`, `apps/finances/managers.py`, `apps/reporting/selectors/summaries/contract.py`, `apps/reporting/selectors/summaries/wedding.py`, `apps/finances/services/installment_service.py` e `apps/scheduler/services/tasks.py`.
- **Papel de `base_manager_name = "unscoped"`:** Modelos `TenantModel` (inclusive subclasses concretas que redeclaram `class Meta`) definem `base_manager_name = "unscoped"`. Dessa forma, relacionamentos `ForeignKey`, `select_related`, deleções em cascata (`CASCADE`) e rotinas internas do ORM usam `_base_manager` (`unscoped`) sem bloquear integridade referencial.
- **Django Admin (`UnscopedModelAdminMixin` / `UnscopedInlineMixin`):** Como superusuários no `/admin/` inspecionam dados de múltiplas empresas sem contexto de tenant único, os `ModelAdmin` e `InlineModelAdmin` de modelos `TenantModel` herdam `UnscopedModelAdminMixin` / `UnscopedInlineMixin`, utilizando `unscoped` para listagens/dropdowns e `tenant_bypass()` nas views e ações administrativas.
- **Segunda Barreira PostgreSQL RLS (`NOBYPASSRLS` + `is_local=true`):** Em produção/PostgreSQL, `TenantRLSTransactionMiddleware` encapsula requisições HTTP (inclusive `GET`, exceto `/api/v1/internal/cron/` e `/api/v1/health`) em `transaction.atomic()` para garantir o escopo transacional de `set_config('app.current_tenant_id', ..., true)` e `set_config('app.tenant_bypass', ..., true)` sem risco de vazamento no pool `CONN_MAX_AGE = 60`. O banco de produção/Neon deve operar com role de aplicação **sem `BYPASSRLS`** e separada da role proprietária das migrations.

### Frontend (`frontend/src/`)
- **Store de Autenticação:** `useAuthStore` armazena a empresa ativa (`Company`) do usuário logado.
- **Injeção de Header e Contexto:** O cliente Axios (`src/api/client.ts`) anexa as credenciais JWT que codificam o tenant em cada requisição.

### Trechos Canônicos de Implementação

- **Modelos de Isolamento:** [`Company`](../../../backend/apps/tenants/models.py) e [`TenantModel`](../../../backend/apps/tenants/models.py)
- **Manager e QuerySet Especializado:** [`TenantQuerySet`](../../../backend/apps/tenants/managers.py) e [`TenantManager`](../../../backend/apps/tenants/managers.py)
- **Contexto, Shortcuts, Middleware e Admin:** [`tenant_context()`](../../../backend/apps/tenants/context.py), [`shortcuts.py`](../../../backend/apps/tenants/shortcuts.py), [`TenantContextCleanupMiddleware`](../../../backend/apps/tenants/middleware.py) e [`UnscopedModelAdminMixin`](../../../backend/apps/tenants/admin_mixins.py)
- **Serviço de Provisionamento:** [`TenantService`](../../../backend/apps/tenants/services/tenant_service.py)
- **Seletor de Consulta:** [`company_get_selector()`](../../../backend/apps/tenants/selectors.py)

#### A. Definição do Modelo `Company` e `TenantModel`

```python
class Company(BaseModel):
    name = models.CharField("Nome da Empresa", max_length=255)
    is_active = models.BooleanField("Ativa", default=True)
    slug = models.SlugField(unique=True, help_text="Identificador único na URL")

    class Meta:
        db_table = "companies"

class TenantModel(BaseModel):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="%(class)s_records")
    objects = TenantManager()
    unscoped: models.Manager[Any] = models.Manager()

    class Meta:
        abstract = True
        base_manager_name = "unscoped"
        indexes = [
            models.Index(fields=["company", "uuid"]),
        ]
```

#### B. Manager e QuerySet de Isolamento (`TenantQuerySet` e `TenantManager`)

```python
class TenantQuerySet(models.QuerySet[_ModelT]):
    def for_tenant(self, company: Company) -> Self:
        return self.filter(company=company)

class TenantManager(models.Manager[_ModelT]):
    _queryset_class = TenantQuerySet

    def get_queryset(self) -> TenantQuerySet[_ModelT]:
        qs = self._raw_queryset()
        if is_tenant_bypass_active():
            return qs
        active_id = get_current_tenant_id()
        if active_id is not None:
            return qs.filter(company_id=active_id)
        if getattr(settings, "TENANCY_FAIL_CLOSED", False):
            return qs.none()
        return qs

    def for_tenant(self, company: Company) -> TenantQuerySet[_ModelT]:
        active_id = get_current_tenant_id()
        if active_id is not None and not is_tenant_bypass_active():
            if active_id != company.id:
                return self._raw_queryset().none()
            return self.get_queryset()
        return self._raw_queryset().for_tenant(company)
```

#### C. Serviço de Provisionamento de Tenants (`TenantService`)

```python
class TenantService:
    @staticmethod
    @transaction.atomic
    def create_company(display_name: str, company_name: str = "") -> Company:
        name = company_name.strip() if company_name else f"Workspace de {display_name}"
        base_slug = slugify(display_name)[:40]
        unique_slug = f"{base_slug}-{str(uuid_lib.uuid4())[:8]}"
        return Company.objects.create(name=name, slug=unique_slug, is_active=True)

    @staticmethod
    @transaction.atomic
    def get_or_create_admin_workspace() -> Company:
        company, _ = Company.objects.get_or_create(
            slug="admin-workspace", defaults={"name": "Workspace Administrativo"}
        )
        return company
```

#### D. Seletor de Busca Segura de Empresa (`company_get_selector`)

```python
def company_get_selector(*, uuid: UUID | str) -> Company:
    company = Company.objects.filter(uuid=uuid).first()
    if not company:
        raise ObjectNotFoundError(detail="Empresa não encontrada.")
    return company
```

---

## 5. Integrações & Interfaces Públicas (ADR-031)

A segregação do tenant é consumida horizontalmente por toda a aplicação através dos seguintes pontos de entrada canônicos:
- `apps.tenants.context.tenant_context`: Ativação implícita de contexto (`ContextVar` + GUC RLS em PostgreSQL) para JWT, tasks e crons.
- `apps.tenants.shortcuts`: `get_object_or_404_scoped`, `resolve_tenant_resource` e `validate_current_tenant_ownership`.
- `apps.tenants.selectors.company_get_selector`: Lookup público de empresa por UUID com validação defensiva.
- `apps.tenants.services.tenant_service.TenantService.create_company`: Ponto de entrada chamado atômica e exclusivamente durante o registro de novos assessores (`RegistrationService`).
- `apps.tenants.services.tenant_service.TenantService.get_or_create_admin_workspace`: Ponto de resolução do workspace reservado para execuções assíncronas de sistema.

---

## 6. Aprofundamento & Referências

### Decisões Arquiteturais (ADRs)
- [ADR-009: Isolamento Multi-Tenancy](../adr/009-multitenancy.md)
- [ADR-016: Multi-Tenancy Pragmático](../adr/016-pragmatic-multi-tenancy.md)
- [ADR-019: Validação de Tenant na Service Layer](../adr/019-tenant-validation-service-layer.md)

### Conceitos & Especificações
- [Estratégia de Multi-Tenancy](../concepts/multi-tenancy-strategy.md)
- [Modelos Base & Padrões Core](../../reference/models/core-models.md)
- [Domínio de Usuários](users-domain.md)
