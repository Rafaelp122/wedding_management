# ADR-027: Topologia e Ownership dos States Terraform

> **Categoria:** Decisões de Arquitetura (ADR)
> **Status:** 🟡 Emendada pela [ADR-033](033-github-flow-single-production.md) (Dezembro 2026)
> **Data:** Agosto 2026
> **Decisor:** Rafael
> **Relacionados:** [ADR-025: Adoção de Terraform e GitOps](025-terraform-iac-architecture.md) · [ADR-026: Estratégia GitOps de Branching e Deploy](026-gitops-branching-and-deployment-strategy.md) · [ADR-033: GitHub Flow Puro e Produção Única](033-github-flow-single-production.md) · [Guia de Onboarding Terraform](../../guides/ops-troubleshooting/terraform-service-onboarding.md)

> [!NOTE]
> **Emenda Arquitetural (Dezembro 2026 — [ADR-033](033-github-flow-single-production.md)):**
> O root e prefixo `terraform/staging` foram descomissionados com a adoção do ambiente único de produção. A topologia ativa passa a contar exclusivamente com dois roots e states independentes: `shared` (`terraform/shared`) e `production` (`terraform/production`).

---

## 1. Contexto e Problema

O root Terraform original misturava recursos globais, staging e produção no mesmo prefixo GCS. Como os arquivos `staging.tfvars` e `production.tfvars` usavam os mesmos endereços Terraform para objetos físicos diferentes, um plano de staging podia propor a substituição de recursos de produção.

Parte da infraestrutura também já existia fora do state: Cloud Run, Artifact Registry, WIF, IAM, Secret Manager, Vercel e Cloudflare R2. Aplicar antes da adoção poderia recriar ou remover recursos ativos.

---

## 2. Decisão

Adotamos três roots e prefixes independentes:

| Root | Prefixo | Ownership |
|:---|:---|:---|
| `shared` | `terraform/shared` | Bucket de state, Artifact Registry, WIF, deployer IAM e projetos Vercel |
| `staging` | `terraform/staging` | Cloud Run/IAM, secrets/IAM, R2 e variável Vercel de staging |
| `production` | `terraform/production` | Cloud Run/IAM, secrets/IAM, R2 e variável Vercel de produção |

Não usamos workspaces para representar ambientes. Cada objeto remoto pertence a um único state ativo.

### 2.1 Limite entre Terraform e CD

Terraform gerencia configuração estável: existência dos serviços, capacidade, rede, IAM, buckets, containers de secrets e projetos. O CD gerencia cada release: imagem por SHA, env vars, referências de versões, migrations, revisões, tráfego e deployments Vercel.

Valores de secrets, objetos R2, imagens, projetos Neon e connection strings permanecem externos ao Terraform. Os values do Secret Manager nunca entram no state.

### 2.2 Adoção

Os recursos existentes são importados diretamente no state proprietário. Durante a adoção:

1. o prefixo legado fica congelado;
2. cada configuração reproduz primeiro o recurso real;
3. somente planos contendo importações são aplicados;
4. qualquer `create`, `update`, `replace` ou `destroy` bloqueia a operação;
5. o apply automático continua desabilitado até os três planos convergirem.

Hardening e redução de IAM não são misturados com imports. Essas alterações ocorrem em planos posteriores e revisáveis.

---

## 3. Consequências

### Positivas
- Staging não pode alterar recursos de produção pelo compartilhamento de endereços.
- Ownership entre Terraform e CD fica explícito.
- Imports e rollback podem ser executados por domínio.
- Novos serviços permanentes, como filas Cloud Tasks, podem ser adicionados ao state correto.

### Negativas e mitigações
- Há pequena duplicação estrutural entre os roots ambientais (mitigada por módulos reutilizáveis quando aplicável).
- Mudanças compartilhadas e ambientais exigem planos separados.
- A adoção inicial requer inventário e imports manuais controlados.

---

## 4. Restrições Operacionais

- Não usar `state push -force`, `init -force-copy`, `force-unlock` ou `-lock=false`.
- Não publicar state ou planos como artifacts públicos.
- Não habilitar `TERRAFORM_PRODUCTION_APPLY_ENABLED` antes da convergência dos três states.
- Manter versionamento e soft delete no bucket GCS de state.

---

## 5. Referências

1. [ADR-025: Adoção de Terraform e GitOps para Infraestrutura Multi-Cloud](025-terraform-iac-architecture.md)
2. [ADR-026: Estratégia de Branches, Ambientes e GitOps Workflow](026-gitops-branching-and-deployment-strategy.md)
3. [Guia de Onboarding Terraform](../../guides/ops-troubleshooting/terraform-service-onboarding.md)
