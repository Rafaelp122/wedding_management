---
name: wedding-pr-auditor
description: "Auditoria rigorosa pré-merge baseada em evidências (Evidence over Narrative) para o Wedding Management System. Executa portões de qualidade, inspeciona diff contra desvios arquiteturais, multi-tenancy implícito, fronteiras AST e emite parecer binário formal."
---

# Wedding PR Auditor: Verificação Baseada em Evidências

Este playbook estabelece o procedimento rigoroso de auditoria pré-merge para o **Wedding Management System**.

## 1. Princípio Fundamental: "Evidence over Narrative"

Nenhuma afirmação verbal ou resumo narrativo é aceito como prova sem saída real de terminal comprovando código de retorno `0`. O auditor inspeciona fatos e dados no `git diff` e na execução dos comandos.

---

## 2. Portões de Qualidade Obrigatórios

Execute os comandos aplicáveis a partir da raiz do projeto e registre os resultados observados:

```bash
# 1. Checagem estrita de fronteiras modulares e arquitetura (ADR-031)
just arch

# 2. Suíte de testes do backend com tipagem, linting e auditorias AST
just check-backend

# 3. Suíte de testes e tipos do frontend (quando aplicável)
just check-frontend

# 4. Auditoria de integridade documental e links
just check-docs
```

> **Regra de Bloqueio:** Se qualquer comando falhar (`exit != 0`), a auditoria é interrompida imediatamente com status `[REPROVADO COM PENDÊNCIAS]`.

---

## 3. Checklist de Inspeção do `git diff` (`origin/main...HEAD`)

### A. Fronteiras de Bounded Contexts (ADR-031)
- [ ] O código importa `models`, `services` ou `managers` de outro domínio diretamente? (**PROIBIDO** — validado pelo `tach check`).
- [ ] Toda comunicação síncrona transacional entre módulos passa exclusivamente por `apps.<contexto>.interfaces`?
- [ ] Efeitos secundários desacoplados utilizam `django.tasks` enfileiradas pós-commit via `transaction.on_commit`?
- [ ] Consultas analíticas compostas multi-domínio residem exclusivamente em `apps/reporting`?

### B. Multi-Tenancy Implícito, Fail-Closed & PostgreSQL RLS (ADR-009, ADR-016, ADR-019)
- [ ] Entrypoints fora de HTTP (tasks assíncronas, crons e comandos) ativam `tenant_context(company)` ou `tenant_bypass()` controlado e abrem bloco transacional no PostgreSQL quando aplicável (`test_postgres_rls.py`)?
- [ ] Serviços, seletores, APIs e interfaces síncronas de domínio **omitiram** o parâmetro manual `company` e `.for_tenant(company)` (exceções apenas para crons batch globais auditados e `company_id` na fronteira assíncrona `enqueue_*` / `*_async`)?
- [ ] Lookups individuais e validações de posse utilizam `apps.tenants.shortcuts` (`get_object_or_404_scoped`, `resolve_tenant_resource`, `validate_current_tenant_ownership`) ou `*_get_selector`?
- [ ] Escopo de casamento (`WeddingOwnedQuerySet.for_wedding(...)`) continua explicitamente passado (nunca em `ContextVar`)?
- [ ] Há uso de `.unscoped` ou `tenant_bypass` fora da allowlist auditada em `test_security_audit.py`? (**PROIBIDO**).

### C. Rich Active Record & YAGNI (ADR-006, ADR-011, ADR-030)
- [ ] Invariantes de modelo e transições de estado (`ALLOWED_TRANSITIONS`) residem no método `clean()` / ciclo de vida da entidade?
- [ ] Há lógica procedural em `services` mutando status diretamente sem passar por métodos de ciclo de vida do model? (**PROIBIDO**).
- [ ] Há métodos ou propriedades (`@property`) criados especulativamente sem consumidor de produção imediato? (**PROIBIDO**).

### D. Legibilidade, Docstrings Pragmáticas & Governança (ADR-021, `AGENTS.md`)
- [ ] Métodos públicos de domínio e serviços possuem docstrings pragmáticas em PT-BR focadas em intenção, efeitos colaterais e `Raises:` não óbvios (sem repetir tipos que pertencem ao `mypy`)?
- [ ] Nenhuma alteração aumentou `AGENTS.md` acima de 60 linhas sem aprovação explícita?
- [ ] Há zero menções a ferramentas, assistentes ou geradores de IA em comentários ou documentação? (**PROIBIDO**).

### E. Integridade de Testes, OpenAPI & Frontend (ADR-012, ADR-024)
- [ ] Há chamadas diretas a `.objects.create()` nos testes backend? (**PROIBIDO** — use factories em `apps/*/tests/factories.py`).
- [ ] Quando rotas/schemas da API mudaram, `openapi.json` e hooks do Orval estão sincronizados (zero diffs em `contract-sync`)?
- [ ] No frontend, mocks de API permanecem centralizados em `test-setup.ts` via `registerMockHook`, sem chamadas diretas a `fetch`/`axios` e sem edições em `src/components/ui/`?
- [ ] Componentes seguem separação Smart/Dumb (ADR-024) e funções de cálculo puras ficam em `utils/` / `helpers.ts`?

---

## 4. Template Canônico de Saída

```markdown
# Relatório de Auditoria Pré-Merge

- **Branch:** <nome-da-branch>
- **Target:** main
- **Data/Hora:** <YYYY-MM-DD HH:MM:SS>

## 1. Evidências dos Portões de Qualidade
- [x] `just arch`: PASS
- [x] `just check-backend`: PASS
- [x] `just check-frontend`: PASS / N/A
- [x] `just check-docs`: PASS

## 2. Auditoria do Diff
- **Arquivos Inspecionados:** <N> arquivos
- **Bounded Contexts (ADR-031):** Conforme / Violado
- **Multi-Tenancy & Allowlist AST:** Conforme / Violado
- **Rich Active Record & YAGNI:** Conforme / Violado
- **Docstrings Pragmáticas & Zero Menções:** Conforme / Violado
- **Testes, OpenAPI & Frontend:** Conforme / Violado

## 3. Parecer Final

[APROVADO PARA MERGE]
<!-- OU -->
[REPROVADO COM PENDÊNCIAS]

### Pendências Bloqueantes (se houver):
1. `<arquivo>:<linha>` — Descrição objetiva do desvio e correção necessária.
```
