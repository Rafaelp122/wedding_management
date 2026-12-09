# ADR-033: GitHub Flow Puro e Ambiente Único de Produção

> **Categoria:** Decisões de Arquitetura (ADR)
> **Status:** 🟢 Vigente
> **Data:** Dezembro 2026
> **Decisor:** Rafael
> **Relacionados:** [ADR-002: Neon PostgreSQL](002-why-neon.md) · [ADR-025: Adoção de Terraform e GitOps](025-terraform-iac-architecture.md) · [ADR-026: Estratégia de Branches e Staging (Superada)](026-gitops-branching-and-deployment-strategy.md) · [ADR-027: Topologia de States Terraform](027-terraform-state-topology.md) · [Fluxo de CI/CD](../concepts/ci-cd-pipeline-flow.md)

---

## 1. Contexto e Problema

A [ADR-026](026-gitops-branching-and-deployment-strategy.md) instituiu um modelo com duas branches permanentes (`develop` e `main`) e um ambiente persistente de homologação (`staging`), espelhado nos roots Terraform (`shared`, `staging`, `production`) definidos pelas [ADR-025](025-terraform-iac-architecture.md) e [ADR-027](027-terraform-state-topology.md).

Com a maturação das integrações externas (domínios estáveis, OAuth, Cloudflare R2 e Secret Manager) e o amadurecimento dos gates automatizados locais e de Pull Request (`just check-ci`, Ruff, Mypy, Tach, Pytest, Vitest, verificação OpenAPI/Orval, build Docker com smoke test e Playwright E2E com `seed_e2e`), o fluxo em duas etapas trouxe sobrecarga desproporcional para um projeto mantido por um único desenvolvedor:

1. **Dupla execução de CI/E2E:** Cada mudança passava pela esteira completa ao entrar em `develop` e novamente na promoção de `develop` para `main`.
2. **Duplicação de infraestrutura e segredos:** Manter Cloud Run `wedding-backend-staging`, 3 secrets dedicados no Secret Manager, bucket R2 de staging, branch fixa no Neon, aliases `*-staging.vercel.app` e Environment `Preview` no GitHub exigia sincronização manual constante, gerando risco de *env drift*.
3. **Burocracia de sincronização:** Correções urgentes em `main` (`hotfix/*`) exigiam *back-merge* manual em `develop`, e o workflow `staging-pipeline.yml` acabou reduzido na prática a uma validação estática redundante com `terraform-ci.yml`.

---

## 2. Decisão

Adotamos **GitHub Flow puro** com **ambiente único persistente de nuvem (`Production`)**:

| Branch | Papel | Resultado após Merge |
| :--- | :--- | :--- |
| `main` | Branch principal única e sempre implantável | CI aprovada executa CD direto para **Production** (Cloud Run `wedding-backend`, Vercel Production, Neon `main`) e `terraform-apply` (`plan` + `apply` em `shared` e `production` condicionado a `TERRAFORM_PRODUCTION_APPLY_ENABLED == 'true'`). |
| `feature/*`, `fix/*`, `docs/*`, `hotfix/*` | Branches curtas criadas a partir de `main` | Validação completa em Pull Request para `main` (sem credenciais OIDC e sem deploy). |

### 2.1 Infraestrutura Terraform (`shared` + `production`)

- O root/state `terraform/staging` e o workflow `staging-pipeline.yml` são descontinuados após descomissionamento seguro dos recursos de staging na nuvem.
- Permanecem ativos exclusivamente os dois roots/states remotos descritos nas emendas das [ADR-025](025-terraform-iac-architecture.md) e [ADR-027](027-terraform-state-topology.md):
  - `shared` (`terraform/shared`): Artifact Registry, WIF (restrito a `refs/heads/main`), IAM base, bucket de state e projetos Vercel.
  - `production` (`terraform/production`): Cloud Run `wedding-backend`, Cloud Scheduler, secrets/IAM, bucket R2 `wedding-management-prod` e `VITE_API_URL` de produção na Vercel.

### 2.2 Validação de Migrações Arriscadas (Neon Branching Sob Demanda)

Para proteger o banco de produção sem manter um ambiente de staging fixo 24/7:

- **Regra padrão:** Migrações incrementais e retrocompatíveis (*expand-and-contract*) são validadas localmente (`just check-ci` + `makemigrations --check`) e aplicadas no deploy de `main`.
- **Migrações destrutivas ou complexas:** Utiliza-se o recurso de **Database Branching efêmero do Neon** ([ADR-002](002-why-neon.md)), criando uma branch temporária copy-on-write a partir de `main`, executando `migrate` localmente contra ela para validar lock/tempo/dados e descartando-a em seguida.

---

## 3. Consequências

### Positivas

- **Ciclo de entrega mais rápido:** Elimina o pedágio duplo de PR (`feature` → `develop` → `main`) e remove a necessidade de manter paridade manual entre dois ambientes na nuvem.
- **Menor superfície de falha e custo:** Menos segredos, buckets, serviços Cloud Run e minutos gastos em GitHub Actions duplicados.
- **Alinhamento entre documentação e pipelines reais:** Todos os workflows (CI, CD, E2E, CodeQL, Dependabot, Revisão por IA e Terraform) convergem para uma única fonte de verdade (`main`).

### Negativas e Mitigações

- **Ausência de URL fixa de homologação na nuvem:** Alterações chegam diretamente à produção após o merge em `main`.
  - *Mitigação:* Suíte de CI/E2E rigorosa em todo PR (`just check-ci`), smoke test obrigatório do container Docker de produção, revisão automatizada de código no PR e rollback rápido via revisões imutáveis do Cloud Run.
- **Migrações rodam diretamente antes do novo container em `cd-deploy.yml`:**
  - *Mitigação:* Uso de Neon branching efêmero em alterações arriscadas de schema e preferência por migrações retrocompatíveis antes de remover colunas/tabelas.

---

## 4. Referências

- [ADR-002: Por que Neon PostgreSQL?](002-why-neon.md)
- [ADR-025: Adoção de Terraform e GitOps](025-terraform-iac-architecture.md)
- [ADR-026: Estratégia de Branches, Ambientes e GitOps Workflow (Superada)](026-gitops-branching-and-deployment-strategy.md)
- [ADR-027: Topologia e Ownership dos States Terraform](027-terraform-state-topology.md)
- [Fluxo de CI/CD](../concepts/ci-cd-pipeline-flow.md)
