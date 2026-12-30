# Especificação Técnica: Assistente Interativo (`opencode-assistant.yml`)

> **Módulo:** CI/CD | [ci-pr-validation-spec](ci-pr-validation-spec.md) | [ci-cd-pipeline-flow](../../architecture/concepts/ci-cd-pipeline-flow.md)
> **Workflow:** `.github/workflows/opencode-assistant.yml`

---

## 1. Visão Geral

O assistente interativo presta suporte sob demanda em Pull Requests e issues do GitHub quando acionado explicitamente por colaboradores.

> A revisão automática em PRs (`ai-code-review.yml` / `Independent AI Code Review`) foi descontinuada e removida do repositório.

---

## 2. Workflow Implementado

### `opencode-assistant.yml` (Assistente Interativo)

- **Gatilho**: Disparado sob demanda quando um colaborador (`OWNER`, `MEMBER` ou `COLLABORATOR`) comenta `/oc` ou `/opencode` em um Pull Request ou issue.
- **Capacidade**: Executa diagnósticos de falhas de teste, gera sugestões de refatoração e auxilia na resolução de dúvidas de arquitetura.
- **Checkout contextual**: Em comentários de PR, realiza checkout da branch do Pull Request via `gh pr checkout` antes da execução.
