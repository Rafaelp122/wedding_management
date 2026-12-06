# Especificação Técnica: Pipelines de Infraestrutura Terraform (IaC & OIDC)

> **Categoria:** Referência Técnica (CI/CD & DevOps)
> **Relacionados:** [Validação de PR (CI)](ci-pr-validation-spec.md) · [Módulo Terraform Cloud Run](../terraform/cloud-run-service-module.md) · [ADR-025: Arquitetura Terraform](../../architecture/adr/025-terraform-iac-architecture.md) · [ADR-027: Topologia de States](../../architecture/adr/027-terraform-state-topology.md) · [ADR-033: GitHub Flow Puro e Produção Única](../../architecture/adr/033-github-flow-single-production.md)
> **Workflow:** `.github/workflows/terraform-ci.yml`

---

## 1. Visão Geral e Autenticação Sem Chaves (GCP OIDC WIF)

Os workflows de infraestrutura gerenciam a validação sintática, planejamento de mudanças HCL e aplicação controlada do Terraform sob os dois roots desacoplados (`shared` e `production`).

A comunicação com o Google Cloud Platform e Cloudflare é **100% livre de chaves estáticas de longa duração** (Service Account Keys JSON). Em vez disso, o GitHub Actions utiliza **Workload Identity Federation (WIF)** através de tokens OIDC efêmeros restritos à branch `main`.

```mermaid
sequenceDiagram
    autonumber
    participant GHA as GitHub Actions Runner
    participant STS as GCP Security Token Service (STS)
    participant WIF as GCP Workload Identity Pool
    participant GCS as GCS Remote State Bucket

    GHA->>STS: Envia GitHub JWT assinado (repo, main, commit)
    STS->>WIF: Valida claims e mapeia para Service Account do Deployer
    WIF-->>GHA: Retorna GCP Access Token temporário (vida útil de 1h)
    GHA->>GCS: Executa terraform init & plan com lock remoto no GCS
```

---

## 2. Topologia de Workflows e Fases de Execução

```mermaid
flowchart TD
    subgraph PR_Phase["1. Pull Request (main)"]
        PR["Abertura de PR"] --> Format["terraform fmt -check -recursive"]
        Format --> Validate["terraform validate (shared, production)"]
        Validate --> UnitTest["terraform test (unit_test.tftest.hcl com mocks)"]
    end

    subgraph Prod_Phase["2. Push em main (Production Pipeline)"]
        MainPush["Merge em main"] --> WIFProd["Autentica via GCP OIDC (Production)"]
        WIFProd --> PlanProd["terraform plan (terraform/shared & terraform/production)"]
        PlanProd --> CheckApply{TERRAFORM_PRODUCTION_APPLY_ENABLED == true?}
        CheckApply -->|Sim| ApplyProd["terraform apply -input=false tfplan"]
        CheckApply -->|Não| LogPlanOnly["Plan/Apply condicionado ao opt-in"]
    end
```

---

## 3. Detalhamento do Workflow `terraform-ci.yml`

- **Em Pull Requests para `main` (`terraform-validation`):**
  - `terraform fmt -check -recursive terraform`: Garante formatação canônica HCL.
  - `terraform init -backend=false`: Inicializa módulos localmente sem consultar o storage remoto.
  - `terraform validate`: Valida tipos, variáveis obrigatórias e referências nos 2 roots (`shared` e `production`).
  - `terraform test`: Executa asserções declarativas em `tests/unit_test.tftest.hcl` usando `mock_provider` nativo (consulte [terraform-testing-spec](../testing/terraform-testing-spec.md)).
  - **Segurança:** PRs **nunca** recebem tokens OIDC da GCP e não acessam o estado remoto.

- **Em Push na branch `main` (`terraform-apply`):**
  - Condicionado a `vars.TERRAFORM_PRODUCTION_APPLY_ENABLED == 'true'`.
  - Conecta ao Workload Identity Pool do GCP via OIDC.
  - Inicializa os backends GCS em `gs://<project-id>-tfstate/terraform/shared/` e `gs://<project-id>-tfstate/terraform/production/`.
  - Gera os planos binários e executa `terraform apply -input=false tfplan` em `shared` e `production`.

---

## 4. Travas de Segurança e Isolamento

1. **State Locking Concorrente:** As operações remotas utilizam o mecanismo de locking nativo do GCS sob o grupo de concorrência GitHub Actions `concurrency: terraform-remote-state`.
2. **`prevent_destroy = true`:** Recursos críticos (serviço Cloud Run, contêineres de segredos no Secret Manager, buckets de contratos R2) possuem a diretiva `lifecycle { prevent_destroy = true }`, impedindo deleções acidentais.
3. **`ignore_changes` para o CD:** O recurso `google_cloud_run_v2_service` ignora alterações na tag de imagem `template[0].containers[0].image`, permitindo que o pipeline de CD da aplicação faça novos deploys sem intervenção do Terraform.
