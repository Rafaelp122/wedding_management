# ADR-019: Validação de Tenant na Camada de Serviço

> **Categoria:** Decisões de Arquitetura (ADR)
> **Status:** 🟡 Consolidada na [ADR-016: Multi-tenancy Pragmático](016-pragmatic-multi-tenancy.md)
> **Data:** Fevereiro 2026
> **Decisor:** Rafael
> **Relacionados:** [ADR-016: Multi-tenancy Pragmático](016-pragmatic-multi-tenancy.md) · [Guard-Rail de Isolação Multitenant](../../reference/architecture-standards/guard-rails/tenant-isolation-guard.md)

> [!NOTE]
> **Consolidação e Evolução Arquitetural:**
> O helper defensivo introduzido originalmente como `validate_tenant_ownership(company, instance)` foi incorporado como o **Pilar 4** da [ADR-016: Multi-tenancy Pragmático](016-pragmatic-multi-tenancy.md) e evoluiu para [`validate_current_tenant_ownership(instance)`](../../../backend/apps/tenants/shortcuts.py) com o escopo implícito via `tenant_context`.

---

## 1. Contexto e Problema (Decisão Original — Fevereiro 2026)

Na arquitetura inicial de multi-tenancy, o isolamento de dados por `Company` dependia da passagem explícita `.for_tenant(company)` nas consultas ao banco de dados. Diversos métodos da camada de serviço (`update()`, `delete()`, `mark_as_paid()`, etc.) recebiam uma instância do modelo já carregada — seja pela API (que faz `get()` antes de chamar o service) ou por chamadas internas entre services.

Nesses métodos, o parâmetro `company` era recebido mas nem sempre validado contra a instância. Embora chamadas diretas da API estivessem protegidas pelo filtro no lookup inicial, chamadas internas entre serviços ou falhas na camada de apresentação poderiam operar inadvertidamente sobre dados de outra empresa.

---

## 2. Decisão

Criar um helper centralizado e defensivo na camada de atalhos de tenant que verifica se a instância manipulada pertence à empresa ativa, levantando `ObjectNotFoundError` (HTTP 404) em caso de divergência.

### Racional da Resposta HTTP 404 vs 403
Retornar HTTP 403 (*Forbidden*) revelaria a um atacante que o recurso de fato existe em outro tenant (ataque de enumeração IDOR). Retornar HTTP 404 torna os cenários "recurso inexistente" e "recurso pertencente a outra empresa" completamente indistinguíveis para o cliente externo, seguindo a boa prática de segurança em SaaS multi-tenant.

### Evolução da Assinatura: Explícito $\to$ Implícito (`apps.tenants.shortcuts`)
- **Forma original (histórica):** `validate_tenant_ownership(company, instance, *, detail, code)` validava `instance.company_id != company.id`.
- **Forma vigente (escopo implícito):** [`validate_current_tenant_ownership(instance, *, detail, code)`](../../../backend/apps/tenants/shortcuts.py) lê `get_current_tenant_id()` do `ContextVar` ativo (e respeita `is_tenant_bypass_active()` quando ativado explicitamente), mantendo exatamente a mesma semântica HTTP 404 sem exigir parâmetro manual `company`.

```python
def validate_current_tenant_ownership[ModelT: models.Model](
    instance: ModelT,
    *,
    detail: str = "Recurso não encontrado ou acesso negado.",
    code: str = "not_found_or_denied",
) -> ModelT:
    """Valida se uma instância pertence ao tenant ativo no contexto atual."""
    if is_tenant_bypass_active():
        return instance

    active_id = get_current_tenant_id()
    if active_id is None or getattr(instance, "company_id", None) != active_id:
        raise ObjectNotFoundError(detail=detail, code=code)
    return instance
```

---

## 3. Consequências

### Positivas :material-check-circle:
- **Proteção Contra IDOR:** Impossibilita acesso silencioso entre empresas em qualquer método de mutação na camada de serviço.
- **Defesa em Profundidade:** Mesmo em invocações internas entre serviços ou interfaces onde uma instância pré-carregada é repassada, o pertencimento ao tenant ativo é verificado.
- **Centralização e Ergonomia:** Comportamento padronizado em [`apps/tenants/shortcuts.py`](../../../backend/apps/tenants/shortcuts.py) sem propagação manual de `company`.

### Negativas / Trade-offs :material-close-circle:
- **Contexto Ativo Obrigatório:** A validação falha com `ObjectNotFoundError` caso seja chamada fora de `tenant_context(company)` sem `tenant_bypass()`.
- **Sobrecarga Mínima:** Comparação trivial em memória (`instance.company_id != active_id`).

---

## 4. Referências

- [ADR-016: Multi-tenancy Pragmático e Orientado a Organização](016-pragmatic-multi-tenancy.md)
- [Guard-Rail de Isolação Multitenant](../../reference/architecture-standards/guard-rails/tenant-isolation-guard.md)
