# Padrões de Comentários e Docstrings

> **Módulo:** Padrões de Arquitetura | [system-overview](../../architecture/concepts/system-overview.md)
> **Escopo:** Backend Python/Django e Frontend React/TypeScript

---

## 1. Idioma Padrão

* **Explicações de Lógica e Negócio:** Devem ser escritas em **Português (PT-BR)**, alinhadas com as definições de regras de negócio do produto.
* **Termos Técnicos e de Bibliotecas:** Mantêm-se no idioma original em **Inglês** (ex: *QuerySet*, *OneToOne*, *middleware*, *fallback*, *payload*).

---

## 2. Docstrings de Classe e Método

### Docstrings de Classe
Devem descrever de forma concisa a responsabilidade do módulo ou classe no domínio do sistema, mencionando regras de negócio ou ADRs relevantes.

```python
class SupplierService:
    """
    Camada de serviço para gestão de fornecedores.
    Centraliza a lógica de catálogo transversal à Company (RF09).
    """
```

### Docstrings de Método (Pragmáticas em PT-BR)
Em serviços públicos e fluxos complexos, escreva docstrings concisas focadas em **intenção, efeitos colaterais e `Raises:` não óbvios**. Não repita em `Args:` ou `Returns:` o que o nome do parâmetro e a assinatura `mypy` já deixam explícitos.

```python
def auto_generate_installments(
    company: Company,
    expense: Expense,
    num_installments: int,
    first_due_date: date,
) -> list[Installment]:
    """
    Gera as parcelas de uma despesa ajustando a última para manter tolerância zero.

    Raises:
        BusinessRuleViolation: Se a despesa já possuir parcelas ou valor inválido.
    """
```

Só inclua `Args:`/`Returns:` quando houver semântica que o tipo não comunica (ex: unidades de medida, formato esperado de string não validado por schema, comportamento especial de `None`).

---

## 3. Comentários Inline (Código)

* **Foco no "Porquê" (*Why*), não no "O quê" (*What*):**
  Evite descrever o que uma linha de código autoexplicativa faz. Use comentários para documentar decisões de design, restrições de banco de dados, contornos de bugs (*workarounds*) ou otimizações.
* **Marcação de Sequência:**
  Em fluxos lineares complexos (como transações atômicas com múltiplas etapas), use comentários numerados para guiar o leitor.

```python
# BOM:
# O Django não valida a senha por padrão no create_user, executamos a validação preventivamente.
validate_password(password)

# RUIM (Redundante):
# Salva o usuário no banco de dados
user.save()
```

---

## 4. Restrições e Proibições

### Sem Referências a Ferramentas Externas ou IAs
É terminantemente **proibido** incluir referências a assistentes de codificação, ferramentas de geração ou termos de ambientes de terceiros nos comentários de produção.
* **Exemplos proibidos:** `# Bolt Optimization`, `# jules fix`, `# Copilot Review Fix`, `# gerado por IA`.
* **Substitutos adequados:** `# Otimização de performance: ...`, `# Correção de segurança: ...`, `# Ajuste preventivo: ...`.

### Sem Metadados Temporários
Evite incluir números de Pull Requests, nomes de branches ou nomes de desenvolvedores nos comentários. Esse histórico pertence ao Git.

---

## 5. Documentando Padrões de Arquitetura Implícitos

Quando uma classe utilizar padrões estruturais menos comuns (como Injeção de Dependência manual para desacoplar infraestrutura de storage em testes), documente claramente a finalidade do atributo e seus métodos acessores.

```python
# Injeção de dependência para desacoplar a infraestrutura de Storage.
# Permite que testes unitários injetem mocks para evitar chamadas reais à rede.
_storage_service: StorageService | None = None
```

---

## 6. Padrões por Camada da Aplicação

Cada camada arquitetural do Django Ninja possui necessidades diferentes de documentação:

| Camada | Padrão de Documentação Recomendado | Finalidade Principal |
| :--- | :--- | :--- |
| **API / Views (`api.py`)** | Docstring descritiva simples (1 a 2 linhas). Sem `Args:` ou `Returns:`. | Alimentar automaticamente a descrição da rota no Swagger / OpenAPI do Django Ninja. |
| **Services (`services/`)** | Docstring concisa (intenção, invariantes e efeitos pós-commit) + `Raises:` relevantes. Omitir `Args`/`Returns` redundantes com `mypy`. | Documentar regras de orquestração e contratos de erro sem duplicar tipos. |
| **Models (`models.py`)** | Docstring de classe simples + resumo curto em métodos de ciclo de vida e *Managers*/*QuerySets*. | Explicar o papel da entidade no domínio e transições de estado. |
| **Schemas (`schemas.py`)** | Sem docstrings obrigatórias nas classes. Apenas comentários inline quando houver resolvedores ou validadores (`@model_validator`) complexos. | Manter a camada de transporte limpa (tipos Pydantic são autoexplicativos). |

---

## 7. Rastreabilidade (*Code $\leftrightarrow$ Docs*)

### 7.1 Do Código para a Documentação (*Code $\to$ Docs*)
Não carimbe `BR-XXX` ou `ADR-XXX` mecanicamente em todo método. Cite uma nota em `docs/` somente quando o método implementa uma regra não óbvia ou algoritmo de domínio cuja leitura completa ajude quem mantém o código:

```python
def create_contract(
    company: Company,
    payload: ContractCreateIn,
) -> Contract:
    """
    Cria um contrato e dispara a geração inicial de obrigações financeiras.

    Regra de Negócio:
        docs/architecture/business-rules/logistics/contract-parent-child-hierarchy.md
    """
```

> [!NOTE]
> Quando existir um caminho `docs/...` explícito em docstring ou comentário, `scripts/validate_docs_links.py` valida no CI se o arquivo referenciado existe.

### 7.2 Da Documentação para o Código (*Docs $\to$ Code*)
As notas atômicas em `docs/` devem apontar diretamente para os símbolos semânticos e arquivos do backend/frontend utilizando links Markdown relativos, dispensando citações de números de linha que sofrem drift com facilidade:
```markdown
- **Serviço de Negócio**: [`ContractService.create_contract()`](../../backend/apps/logistics/services/contract_service.py)
- **Validador de Domínio**: [`Contract.clean()`](../../backend/apps/logistics/models/contract.py)
- **Teste de Regra**: [`test_contract_hierarchy_depth`](../../backend/apps/logistics/tests/test_services.py)
```
