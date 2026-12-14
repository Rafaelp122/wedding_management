# Especificação Técnica: Guard-Rail de Isolação Multitenant

> **Categoria:** Referência Técnica (Guard-Rails & Integridade)
> **Relacionados:** [Suíte de Guard-Rails](../../../architecture/concepts/architectural-guard-rails-suite.md) · [ADR-016: Multi-tenancy Pragmático](../../../architecture/adr/016-pragmatic-multi-tenancy.md)
> **Implementação:** `backend/apps/core/tests/test_tenant_isolation.py`, `backend/apps/core/tests/base.py` e `backend/apps/tenants/tests/test_postgres_rls.py`

---

## 1. Visão Geral e Objetivo

O guard-rail **`test_tenant_isolation.py`** é a salvaguarda central contra vazamento de dados entre clientes (*cross-tenant data leak* / vulnerabilidades IDOR).

Ele valida parametrizadamente que todo modelo de domínio vinculado a uma organização (`TenantModel`) respeita o isolamento implícito via `ContextVar` (`tenant_context`), modo fail-closed (`TENANCY_FAIL_CLOSED = True`), manager padrão (`Model.objects.*`) e atalhos scoped de `apps.tenants.shortcuts` (`get_object_or_404_scoped` e `resolve_tenant_resource`).

```mermaid
sequenceDiagram
    autonumber
    actor Atacante as Assessor da Empresa B
    participant Auth as TenantJWTAuth
    participant API as Django Ninja Router
    participant Guard as get_object_or_404_scoped
    participant DB as PostgreSQL (FORCE RLS)

    Atacante->>Auth: GET /api/v1/weddings/{uuid_da_empresa_a}/ (JWT da Empresa B)
    Auth->>API: Ativa tenant_context(Empresa B) + GUC app.current_tenant_id
    API->>Guard: get_object_or_404_scoped(Wedding, uuid_da_empresa_a)
    Guard->>DB: SELECT ... WHERE uuid = ... AND company_id = Empresa B
    DB-->>Guard: Nenhum registro encontrado (0 rows)
    Guard-->>API: Levanta ObjectNotFoundError(code="not_found_or_denied")
    API-->>Atacante: HTTP 404 Not Found (Zero vazamento de existência ou dados)
```

---

## 2. Modelos Auditados pela Suíte

A suíte cobre parametrizadamente todos os 14 modelos concretos de `TenantModel` do sistema:

| Domínio | Modelo Django | Factory Associada | Validação Relacional |
| :--- | :--- | :--- | :--- |
| **Clients** | `Client` | `ClientFactory` | Isolamento direto por `company`. |
| **Weddings** | `Wedding` | `WeddingFactory` | Isolamento direto por `company`. |
| **Weddings** | `WeddingClient` | `WeddingClientFactory` | Participantes do casamento na mesma empresa. |
| **Finances** | `Budget` | `BudgetFactory` | Isolamento por `company` e `wedding`. |
| **Finances** | `BudgetCategory` | `BudgetCategoryFactory` | Isolamento por `company` e `wedding`. |
| **Finances** | `Expense` | `ExpenseFactory` | Isolamento com `category` e `wedding` na mesma empresa. |
| **Finances** | `Installment` | `InstallmentFactory` | Isolamento com `expense` e `wedding` vinculados. |
| **Suppliers** | `Supplier` | `SupplierFactory` | Isolamento direto de fornecedores por `company`. |
| **Contracts** | `Contract` | `ContractFactory` | Contrato com `supplier`/`client` e `wedding`. |
| **Contracts** | `ContractAddendum` | `ContractAddendumFactory` | Termo aditivo vinculado ao contrato e casamento. |
| **Logistics** | `Item` | `ItemFactory` | Itens de suprimento vinculados a contrato e casamento. |
| **Scheduler** | `Event` | `EventFactory` | Eventos do cronograma do casamento. |
| **Scheduler** | `Task` | `TaskFactory` | Tarefas e checklist operacional. |
| **Notifications** | `Notification` | `NotificationFactory` | Notificações in-app por `company` e `user`. |

---

## 3. Asserção Unificada (`BaseTenantIsolationTest`)

A classe base em `apps/core/tests/base.py` expõe `assert_tenant_isolation`, que delega diretamente para **`assert_scoped_tenant_isolation`**:

1. **Falha Fechada Fora de Contexto (`TENANCY_FAIL_CLOSED=True`):**
   ```python
   assert list(model_cls.objects.all()) == []
   with pytest.raises(ObjectNotFoundError):
       get_object_or_404_scoped(model_cls, obj_a.uuid)
   with pytest.raises(ObjectNotFoundError):
       resolve_tenant_resource(model_cls, obj_a.uuid)
   with pytest.raises(ObjectNotFoundError):
       resolve_tenant_resource(model_cls, obj_a)
   ```
2. **Isolamento Implícito sob `tenant_context(company_a)` e `tenant_context(company_b)`:**
   - `model_cls.objects.all()` retorna apenas os objetos da empresa ativa.
   - `get_object_or_404_scoped(model_cls, obj_b.uuid)` sob `tenant_context(company_a)` levanta `ObjectNotFoundError(code="not_found_or_denied")`.
   - `resolve_tenant_resource(model_cls, obj_b.uuid)` e `resolve_tenant_resource(model_cls, obj_b)` são bloqueados com `ObjectNotFoundError`.

---

## 4. Como Executar e Resolver Falhas

### Comando de Execução
```bash
# Executa a suíte de isolamento de tenant e escopo implícito
pytest backend/apps/core/tests/test_tenant_isolation.py backend/apps/tenants/tests/test_context_and_scoping.py -v
```

### Guia de Resolução de Falhas
1. **Falha em `assert_scoped_tenant_isolation`:** Verifique se o modelo herda de `TenantModel`, define `Meta.base_manager_name = "unscoped"` e se o seu `objects` é instância de `TenantManager`.
2. **Falha por `IntegrityError` de Foreign Key:** Certifique-se de que as entidades filhas (ex: `wedding`, `category`) foram instanciadas com a mesma `company` da entidade pai na factory.
3. **Novo Modelo Criado:** Adicione a migration correspondente de `FORCE ROW LEVEL SECURITY` em `apps/tenants/migrations/` e inclua a tupla `(NovoModelo, NovoModeloFactory)` em `test_tenant_isolation.py`.
