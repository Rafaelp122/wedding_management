---
title: "Arquitetura e Fluxo da Pipeline GitOps (CI/CD & IaC)"
domain: architecture
type: concept
source_code:
  - justfile
  - .github/workflows/ci-pr-validation.yml
  - .github/workflows/cd-deploy.yml
  - terraform/shared/main.tf
  - terraform/production/main.tf
tests:
  - backend/apps/core/tests/
  - terraform/
---

# Arquitetura e Fluxo da Pipeline GitOps (CI/CD & IaC)

> **Categoria:** Conceito Arquitetural
> **Relacionados:** [ADR-025: Terraform e GitOps Multi-Cloud](../adr/025-terraform-iac-architecture.md) · [ADR-027: Topologia de States do Terraform](../adr/027-terraform-state-topology.md) · [ADR-029: Modern Task Runner (Just)](../adr/029-modern-task-runner-just.md) · [ADR-033: GitHub Flow Puro e Produção Única](../adr/033-github-flow-single-production.md) · [Validação de PRs (CI)](../../reference/ci-cd/ci-pr-validation-spec.md) · [Suíte de Testes Backend](../../reference/testing/backend-testing-spec.md)

---

## 1. Visão Geral e Princípios GitOps

O **Wedding Management System** implementa uma arquitetura automatizada de **GitOps e CI/CD** baseada em **GitHub Flow puro** ([ADR-033](../adr/033-github-flow-single-production.md)), onde `main` é a única fonte da verdade (*Single Source of Truth*) para código-fonte e infraestrutura em nuvem.

### Quatro Pilares de Separação de Responsabilidade:
1. **CI (Validação Estrita em PRs):** Executada de forma hermética e isolada em PRs para `main`, sem credenciais de nuvem com privilégios de escrita nem acesso aos backends remotos de produção.
2. **CD (Entrega Contínua da Aplicação):** Publica imagens de container no Google Artifact Registry, roda migrações de banco no Neon DB e atualiza Cloud Run e Vercel apenas após merge na branch protegida `main`.
3. **IaC (Infraestrutura Declarativa com Terraform):** Gerencia 2 roots totalmente isolados (`shared` e `production`), com arquivos de estado (*statefiles*) separados por prefixo no bucket GCS para blindar o raio de impacto (*blast radius*).
4. **Paridade Local/Remota:** O comando local `just check-ci` executa exatamente os mesmos linters, checagens estáticas e testes que rodam no GitHub Actions.

---

## 2. Diagrama Fullstack do Fluxo GitOps & Deploy

```mermaid
flowchart TD
    subgraph DEV_FLOW["1. Desenvolvimento & PR"]
        DEV_LOCAL["Desenvolvedor (just check-ci)"] -->|Git Push| PR["Pull Request (main)"]
        PR --> CI_GATE["GitHub Actions: ci-pr-validation.yml"]
        CI_GATE --> LINT["Lint & Mypy (Ruff/Types/Tach)"]
        CI_GATE --> TESTS["Testes (Pytest + Vitest + E2E)"]
        CI_GATE --> DOCS["Docs Check (just check-docs)"]
        CI_GATE --> TF_CHECK["Terraform (fmt, validate, tftest)"]
    end

    subgraph PROD_DEPLOY["2. Produção (Branch main)"]
        MERGE_MAIN["Merge em main"] --> CD_PROD["cd-deploy.yml (Production)"]
        CD_PROD --> DOCKER_PROD["Build & Push Docker (Artifact Registry)"]
        DOCKER_PROD --> MIGRATE_PROD["Aplica Migrations (Neon DB Main)"]
        MIGRATE_PROD --> CLOUD_RUN_PROD["Deploy Cloud Run (wedding-backend)"]
        CLOUD_RUN_PROD --> VERCEL_PROD["Deploy Frontend & Landing Production (Vercel)"]
        MERGE_MAIN --> TF_PLAN_PROD["Terraform Plan (shared + production)"]
        TF_PLAN_PROD -->|Aprovação Explícita (opt-in)| TF_APPLY_PROD["Terraform Apply"]
    end

    CI_GATE -->|Todos os Gates Aprovados| MERGE_MAIN
```

---

## 3. Topologia de States do Terraform (ADR-027 / ADR-033)

Para proteger recursos compartilhados contra alterações ambientais acidentais, o repositório divide a infraestrutura em **2 roots independentes**:

```text
terraform/
├── shared/       # Artefatos globais (Bucket TFState, Artifact Registry, WIF, IAM base, Projetos Vercel)
└── production/   # Ambiente produtivo (Cloud Run Prod, Cloud Scheduler Prod, Secret Manager, R2 Prod)
```

- Cada root possui seu próprio prefixo no bucket GCS de state (`backend "gcs"`).
- Recursos globais pertencem exclusivamente a `shared`; o root `production` consome apenas outputs via `terraform_remote_state`.

---

## 4. Gates de Qualidade no `justfile`

O [`justfile`](../../../justfile) centraliza todos os comandos de validação local para assegurar paridade absoluta entre o ambiente de desenvolvimento e as etapas de CI:

```just
# Gate completo de CI local (Docs, Backend, Frontend e Landing)
[group('Qualidade & CI')]
check-ci: check-docs check-backend check-frontend check-landing
    @echo "✅ Todos os gates de qualidade passaram com sucesso!"
```

- **`check-docs`**: Valida links Diátaxis (`validate_docs_links.py`), snippets e tags (`validate_docs_snippets.py`), conformidade visual do `DESIGN.md` e compilação estrita do MkDocs (`mkdocs build --strict`).
- **`check-backend`**: Executa linter (`ruff`), formatação, checagem de tipos estritos (`mypy`), `tach` e testes automatizados (`pytest`).
- **`check-frontend`**: Valida ESLint/Oxlint, TypeScript (`tsc --noEmit`), Vitest e build de produção.

---

## 5. Matriz Técnica de Workflows do GitHub Actions

| Workflow | Foco Principal | Gatilho | Especificação Técnica |
| :--- | :--- | :--- | :--- |
| **`ci-pr-validation.yml`** | Lint, tipos, Pytest, Vitest, Docker smoke, contratos, E2E | Pull Requests e pushes em `main` | [ci-pr-validation-spec](../../reference/ci-cd/ci-pr-validation-spec.md) |
| **`cd-deploy.yml`** | Docker Build, Neon Migrations, Cloud Run, Vercel | Invocado após CI em `main` ou manual | [cd-deploy-spec](../../reference/ci-cd/cd-deploy-spec.md) |
| **`terraform-ci.yml`** | Validação estática, `terraform test` e plan/apply em `main` | Alterações em `terraform/**` | [terraform-pipelines-spec](../../reference/ci-cd/terraform-pipelines-spec.md) |
| **`e2e-tests.yml`** | Testes ponta-a-ponta distribuídos em 2 shards | Invocado por `ci-pr-validation.yml` | [e2e-testing-spec](../../reference/testing/e2e-testing-spec.md) |
| **`ai-code-review.yml`** | Auditoria automática de conformidade arquitetural | Pull Requests para `main` | [ai-code-review-spec](../../reference/ci-cd/ai-code-review-spec.md) |
