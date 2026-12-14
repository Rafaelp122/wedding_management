# Especificação Técnica: Guard-Rail de Segurança, Permissões e Prevenção de Vazamentos

> **Categoria:** Referência Técnica (Guard-Rails & Integridade)
> **Relacionados:** [Suíte de Guard-Rails](../../../architecture/concepts/architectural-guard-rails-suite.md) · [Fluxo de Autenticação JWT](../../../architecture/concepts/auth-jwt-flow.md)
> **Implementação:** `backend/apps/core/tests/test_security_audit.py`, `test_interfaces_audit.py`, `test_sensitive_data_leak.py` e `test_api_architecture.py`

---

## 1. Visão Geral e Arquitetura de Defesa

Os guard-rails de segurança atuam como uma barreira preventiva contra três das principais vulnerabilidades em aplicações web (OWASP Top 10):
1. **Broken Object Level Authorization (BOLA/IDOR):** Garantido pelo contexto implícito fail-closed (`tenant_context`), atalhos scoped (`apps.tenants.shortcuts`), allowlist auditada de `.unscoped`/`tenant_bypass` e PostgreSQL `FORCE ROW LEVEL SECURITY`.
2. **Broken Authentication & Missing Function Level Access Control:** Garantido pela verificação de retorno HTTP 401 em todas as rotas privadas sem token JWT.
3. **Sensitive Data Exposure:** Garantido pela inspeção reflexiva de todos os DTOs Pydantic de resposta.

```mermaid
flowchart TD
    subgraph SecurityChecks["Pilares do Guard-Rail de Segurança"]
        C1["1. Auditoria de Rotas Protegidas
        (test_api_architecture.py)"] -->|Testa 401 sem JWT| API["Endpoints Ninja (/api/v1/)"]

        C2["2. Auditoria de Schemas DTO
        (test_sensitive_data_leak.py)"] -->|Bloqueia senhas & hashes| Schemas["DTOs (*Out / *Response)"]

        C3["3. Auditoria AST de Serviços & Bypass
        (test_security_audit.py)"] -->|Proíbe company manual, get_object_or_404 global e bypass fora da allowlist| Services["apps/*/services/ & apps/*/"]

        C4["4. Auditoria AST de Interfaces
        (test_interfaces_audit.py)"] -->|Síncronas sem company; assíncronas com company_id| Interfaces["apps/*/interfaces.py"]
    end
```

---

## 2. Detalhamento das Verificações

### 2.1 Auditoria de Rotas Protegidas (Retorno HTTP 401)
Localizado em `backend/apps/core/tests/test_api_architecture.py`:
- Inspeciona todas as rotas registradas na instância `config.api.api._routers`.
- Filtra rotas públicas de infraestrutura (`/health`) e de autenticação inicial (`/auth/login`, `/auth/register`, `/auth/refresh`).
- Dispara requisições HTTP anônimas para cada rota privada e assere `response.status_code == 401`.

---

### 2.2 Prevenção contra Vazamento de Segredos em Schemas DTO
Localizado em `backend/apps/core/tests/test_sensitive_data_leak.py`:
- Realiza descoberta dinâmica de todas as classes de schema que terminam com `Out` ou contêm `Response` em `apps/*/schemas.py`.
- Percorre recursivamente todos os campos dos modelos Pydantic verificando contra a lista proibida (`password`, `password_hash`, `raw_password`, `secret_key`, `private_key`, `auth_token`, `reset_token`).

---

### 2.3 Auditoria Estática AST de Segurança Multi-Tenant (`test_security_audit.py`)
Localizado em `backend/apps/core/tests/test_security_audit.py`:
1. **`test_services_do_not_use_django_get_object_or_404`:** Varre a árvore sintática de todos os arquivos em `services/`. Se encontrar `django.shortcuts.get_object_or_404`, reprova exigindo o uso de `get_object_or_404_scoped` de `apps.tenants.shortcuts`.
2. **`test_domain_services_do_not_declare_manual_company_parameter`:** Garante via AST que nenhuma função ou método público (sem prefixo `_`) em serviços de domínio declara o parâmetro manual `company`.
   - **Isenções de auth/infraestrutura sem escopo de tenant:** `apps/users/services/`, `apps/tenants/services/`, `apps/core/services/`.
   - **Exceções pontuais por `(arquivo, função)` para crons batch globais:** `("apps/finances/services/installment_service.py", "mark_overdue_installments")` e `("apps/scheduler/services/tasks.py", "notify_due_tasks")` (demais métodos desses arquivos seguem auditados).
3. **`test_unscoped_and_tenant_bypass_restricted_to_allowlist`:** Varre via AST todos os `.py` sob `backend/apps/` (ignorando `tests`, `migrations` e `__pycache__`), bloqueando usos de `.unscoped` ou do símbolo exato `tenant_bypass` (sem sinalizar `is_tenant_bypass_active`, `set_tenant_bypass` ou `reset_tenant_bypass`) fora da allowlist auditada:
   - qualquer arquivo sob `apps/tenants/`
   - `apps/contracts/managers.py`
   - `apps/finances/managers.py`
   - `apps/reporting/selectors/summaries/contract.py`
   - `apps/reporting/selectors/summaries/wedding.py`
   - `apps/finances/services/installment_service.py`
   - `apps/scheduler/services/tasks.py`
4. **`test_all_tenant_models_enforce_unscoped_base_manager`:** Valida no registro Django (`apps.get_models()`) que toda subclasse concreta de `TenantModel` define `base_manager_name == "unscoped"`, `isinstance(model.objects, TenantManager)` e `type(model.unscoped) is models.Manager`.

### 2.4 Auditoria Estática AST de Interfaces Públicas (`test_interfaces_audit.py`)
Localizado em `backend/apps/core/tests/test_interfaces_audit.py`:
- **`test_interfaces_respect_implicit_tenant_boundary`:** Funções públicas síncronas no topo de `interfaces.py` não podem declarar parâmetro `company` (operam sob `tenant_context` implícito), enquanto funções assíncronas de fronteira (`enqueue_*` ou `*_async`) devem declarar `company_id` (e não `company`).
- **`test_interfaces_do_not_import_presentation_layer`** e **`test_interfaces_do_not_import_other_domain_models_at_runtime`:** Garantem isolamento entre Bounded Contexts (ADR-031).

---

## 3. Como Executar e Remediar Violações

### Comandos de Execução
```bash
# Executa a suíte de auditoria de segurança, interfaces e permissões
pytest backend/apps/core/tests/test_security_audit.py backend/apps/core/tests/test_interfaces_audit.py backend/apps/core/tests/test_sensitive_data_leak.py backend/apps/core/tests/test_api_architecture.py -v
```

### Guia de Resolução de Falhas
- **Falha em `test_protected_routes_return_401`:** Certifique-se de não adicionar `auth=None` indevidamente em routers privados no arquivo `config/api.py`.
- **Falha em `test_no_public_response_schemas_contain_sensitive_fields`:** Crie um schema de saída restrito (ex: `UserOut`) sem campos de senha ou utilize `exclude={"password"}` no DTO.
- **Falha em `test_domain_services_do_not_declare_manual_company_parameter`:** Remova o parâmetro `company` da assinatura do serviço de domínio e obtenha o tenant via `require_current_tenant_id()` / `require_current_company()` ou atalhos de `apps.tenants.shortcuts`.
- **Falha em `test_unscoped_and_tenant_bypass_restricted_to_allowlist`:** Remova o uso de `.unscoped` ou `tenant_bypass` e opere sob `tenant_context`; se for um ponto legítimo de infraestrutura/cron/subquery correlacionada, justifique e revise a allowlist auditada.
- **Falha em `test_interfaces_respect_implicit_tenant_boundary`:** Remova `company` das interfaces síncronas e garanta `company_id` nas funções `enqueue_*` / `*_async`.
