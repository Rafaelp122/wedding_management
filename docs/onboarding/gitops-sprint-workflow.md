# Tutorial: Fluxo GitOps, GitHub Flow e Deploy Contínuo

> **Módulo:** Onboarding & Tutoriais | [onboarding-quickstart](onboarding-quickstart.md)
> **Relacionados:** [onboarding-quickstart](onboarding-quickstart.md) | [ci-cd-pipeline-flow](../architecture/concepts/ci-cd-pipeline-flow.md) | [ADR-025](../architecture/adr/025-terraform-iac-architecture.md) | [ADR-033](../architecture/adr/033-github-flow-single-production.md)

---

## 1. Entenda as Branches e o Ambiente Único

O projeto adota **GitHub Flow puro** ([ADR-033](../architecture/adr/033-github-flow-single-production.md)), com apenas uma branch permanente (`main`) conectada diretamente ao ambiente de **Production**:

| Branch | Uso | Resultado após o merge |
| :--- | :--- | :--- |
| `main` | Branch principal única e sempre implantável | CI aprovada aciona o CD no Environment `Production` (`wedding-backend`, Vercel Production, Neon `main`); mudanças em `terraform/**` executam `plan` + `apply` em `shared` e `production` apenas quando `TERRAFORM_PRODUCTION_APPLY_ENABLED == 'true'`. |
| `feature/*`, `fix/*`, `docs/*`, `hotfix/*` | Trabalho diário ou correções urgentes, criadas a partir de `main` | Validação completa no Pull Request; nenhum deploy nem acesso a state remoto. |

O Environment `Production` armazena somente identificadores e versões de secrets do GCP, além das configurações de destino. Os valores de `DATABASE_URL`, `SECRET_KEY` e `EMAIL_HOST_PASSWORD` permanecem no Secret Manager.

---

## 2. Crie sua Branch e Abra um PR para `main`

Crie a branch da tarefa sempre a partir da `main` atualizada:

```bash
git switch main
git pull origin main
git switch -c feat/nome-da-funcionalidade
```

Antes de abrir o Pull Request, valide localmente com `just check-ci`. Em seguida, crie commits no padrão [Conventional Commits](../reference/architecture-standards/commit-convention-spec.md) e publique a branch:

```bash
git push -u origin feat/nome-da-funcionalidade
```

O PR para `main` executa, conforme os caminhos alterados:

- Ruff format/lint, mypy, Tach, checks Django, verificação de migrations e Pytest no backend;
- lint, type-check, Vitest e `pnpm build` no frontend;
- `astro check` e build da landing;
- sincronização OpenAPI/Orval;
- build da imagem Docker de produção (sem push) seguido de smoke test do container;
- E2E em duas shards Playwright (Chromium);
- revisão automatizada de código a cada novo SHA;
- para mudanças Terraform, `fmt -check`, `init -backend=false`, `validate` e `terraform test`.

O PR não autentica no GCP, não acessa o state remoto, não comenta um plano Terraform e não faz deploy. Corrija todos os checks antes do merge.

---

## 3. Validação de Migrações Arriscadas (Neon Branching Sob Demanda)

Como não existe ambiente fixo de staging, o deploy em `main` aplica `python manage.py migrate --noinput` diretamente contra o banco Neon de produção antes de atualizar a revisão do Cloud Run.

- **Migrações aditivas/retrocompatíveis:** podem seguir o fluxo normal via `just check-ci` + PR em `main`.
- **Migrações destrutivas ou de alto risco (rename/drop de coluna, backfills pesados):** crie uma branch efêmera no Neon a partir de `main` ([ADR-002](../architecture/adr/002-why-neon.md)), execute `migrate` localmente contra ela para validar duração e integridade, e apague a branch temporária após a validação.

---

## 4. Merge em `main` (Deploy Contínuo em Produção)

Após aprovação e merge em `main`:

1. A CI (`ci-pr-validation.yml`) valida o commit resultante e chama o workflow reutilizável `cd-deploy.yml` no Environment `Production`.
2. Os componentes alterados são implantados: o backend publica a imagem `wedding-api` no Artifact Registry, executa migrations e atualiza o serviço `wedding-backend` no Cloud Run; frontend e landing seguem para a Vercel Production.
3. Quando `terraform/**` ou `.github/workflows/terraform-ci.yml` mudarem, `terraform-ci.yml` executa `terraform-validation` e aciona o job `terraform-apply` (`plan` + `apply` em `shared` e `production`) somente quando `TERRAFORM_PRODUCTION_APPLY_ENABLED == 'true'`.
4. Atualizações de documentação disparam `docs-ci.yml` para publicar no GitHub Pages (`gh-pages`).

As operações Terraform remotas são serializadas pelo grupo `terraform-remote-state`; os states permanecem separados por prefixo (`shared` e `production`).

---

## 5. Execute um Deploy Manual de Recuperação

Use `workflow_dispatch` de `cd-deploy.yml` apenas para recuperação operacional em `main`. A execução manual implanta backend, frontend e landing usando os secrets e configurações do Environment `Production`.
