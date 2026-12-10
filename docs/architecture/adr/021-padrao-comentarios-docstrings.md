# ADR-021: Padrão de Comentários e Docstrings (Google Style PT-BR)

> **Categoria:** Decisões de Arquitetura (ADR)
> **Status:** 🟢 Vigente
> **Data:** Julho 2026
> **Decisor:** Rafael
> **Relacionados:** [Padrão de Comentários e Docstrings](../../reference/architecture-standards/commenting-standards.md) · [ADR-006: Service Layer Pattern](006-service-layer.md) · [ADR-030: Rich Domain Model e Service Layer](030-rich-domain-model-service-layer.md) · [Convenção de Commits](../../reference/architecture-standards/commit-convention-spec.md)

---

## 1. Contexto e Problema

Com o crescimento do repositório, identificamos inconsistências na documentação do código-fonte:
1. **Mistura de Idiomas e Formatos:** Convivência caótica de docstrings em inglês e português, alternando entre estilos reStructuredText (Sphinx), JSDoc e texto não formatado.
2. **Poluição por Marcadores de Ferramentas:** Presença de comentários com referências explícitas a geradores ou assistentes, gerando ruído e sensação de código descartável.
3. **Ausência de Explicação do "Porquê":** Comentários redundantes que apenas narravam a sintaxe do código (`# itera na lista`), sem esclarecer a regra de negócio subjacente ou a decisão arquitetural.
4. **Falta de Especificação de Exceções e Parâmetros:** Métodos complexos de orquestração financeira sem documentação das exceções lançadas (`Raises:`), dificultando o tratamento de erros nos roteadores.

---

## 2. Decisão

1. **Docstrings Pragmáticas em Português (PT-BR):** Resumo claro da intenção, efeitos colaterais e `Raises:` relevantes nos métodos públicos de `services/`, `selectors/`, `managers.py` e `models/`. Não duplicar em `Args:`/`Returns:` informações já cobertas pelos tipos `mypy`.
2. **Docstrings Curtas em Endpoints (`api.py`):** O Django Ninja extrai a primeira linha da docstring para o `summary` do OpenAPI/Swagger.
3. **Banimento Estrito de Menções a Ferramentas de IA:** Proibido referenciar nomes de assistentes ou modelos em comentários, docstrings e commits (verificado em `test_commenting_standards.py`).
4. **Foco no "Porquê" (Design Intent):** Comentários inline documentam decisões não óbvias, limites de transação ou invariantes de domínio (nunca narração de sintaxe).

```mermaid
flowchart LR
    SourceCode["Código Python (services / selectors / api)"] --> PragmaticDoc["Docstrings Pragmáticas (PT-BR)"]
    SourceCode --> MypyTypes["Assinaturas Tipadas (mypy)"]
    PragmaticDoc --> DevOnboarding["Onboarding & Manutenção Humana"]
    PragmaticDoc --> NinjaOpenAPI["OpenAPI 3.1 & Swagger UI"]
    SourceCode --> AIBlockAudit["Guarda Anti-Menção IA (pytest)"]
```

---

## 3. Exemplos Reais de Implementação

### 3.1 Método de Domínio na Service Layer (Pragmático)

```python
# apps/finances/services/installment_service.py
from datetime import date
from decimal import Decimal
from django.db import transaction
from apps.core.exceptions import BusinessRuleViolation
from apps.finances.models import Installment
from apps.logistics.models import Contract
from apps.tenants.models import Company

class InstallmentService:
    @staticmethod
    @transaction.atomic
    def create_installment(
        company: Company,
        contract: Contract,
        number: int,
        value: Decimal,
        due_date: date,
    ) -> Installment:
        """
        Cria uma parcela de contrato logístico validando tolerância zero e posse do tenant.

        Raises:
            BusinessRuleViolation: Se o valor exceder o saldo restante ou for inválido.
            ObjectNotFoundError: Se o contrato não pertencer ao tenant fornecido.
        """
        ...
```

---

### 3.2 Query Selector

```python
# apps/logistics/selectors/contract_selectors.py
from django.db.models import QuerySet
from pydantic import UUID4
from apps.logistics.models import Contract
from apps.tenants.models import Company

def contract_list_selector(
    company: Company,
    wedding_id: UUID4 | None = None,
    status: str | None = None,
) -> QuerySet[Contract]:
    """Retorna queryset chainable de contratos com select_related para fornecedor e casamento."""
    qs = Contract.objects.for_tenant(company).select_related("supplier", "wedding")
    if wedding_id:
        qs = qs.filter(wedding__uuid=wedding_id)
    if status:
        qs = qs.filter(status=status)
    return qs
```

---

### 3.3 Endpoint Django Ninja (`api.py`)

```python
# apps/logistics/api/contracts.py
@contracts_router.post(
    "/upload-url/",
    response={200: ContractUploadUrlOut, **MUTATION_ERROR_RESPONSES},
    operation_id="logistics_contracts_upload_url",
)
def generate_upload_url(
    request: AuthRequest, payload: ContractUploadUrlIn
) -> ContractUploadUrlOut:
    """Gera uma URL pré-assinada para upload direto de arquivo PDF/imagem para o R2/S3."""
    user = request.user
    res = ContractService.generate_upload_url(
        company=user.company,
        filename=payload.filename,
        wedding_id=payload.wedding_id,
    )
    return ContractUploadUrlOut(**res)
```

---

### 3.4 Rastreabilidade Bidirecional (*Code $\leftrightarrow$ Docs*)

Para assegurar alinhamento perpétuo entre o código-fonte e o repositório de conhecimento sem acoplamento a linhas de arquivo:

1. **Do Código para a Documentação (*Code $\to$ Docs*):**
   Somente quando um método implementa regra não óbvia ou algoritmo de domínio cuja especificação ajude na manutenção, cite o caminho em `docs/`:
   ```python
   def auto_generate_installments(
       company: Company,
       expense: Expense,
       num_installments: int,
       first_due_date: date,
   ) -> list[Installment]:
       """
       Gera automaticamente as parcelas de uma despesa com ajuste na última parcela.

       Regra de Negócio:
           docs/architecture/business-rules/finances/financial-integrity-rules.md
       """
       ...
   ```
   *Guard-Rail:* O script `scripts/validate_docs_links.py` valida caminhos `docs/...` explícitos para evitar referências quebradas.

2. **Da Documentação para o Código (*Docs $\to$ Code*):**
   A documentação técnica e as notas de regras de negócio (`BR-XXX`) apontam diretamente para os símbolos canônicos de classes, métodos e testes correspondentes via links Markdown navegáveis:
   ```markdown
   - Implementação: [`InstallmentService.auto_generate_installments()`](../../backend/apps/finances/services/installment_service.py)
   - Teste Automatizado: [`test_installment_tolerance_zero`](../../backend/apps/finances/tests/test_services.py)
   ```

---

## 4. Guia Rápido: Comentários Bons vs Ruins

| Tipo | ❌ Proibido | 🟢 Padronizado |
| :--- | :--- | :--- |
| **Menção a Assistentes** | `# Assistente fix: corrigindo erro de null pointer` | `# Trata caso de borda quando o casamento não possui orçamento cadastrado` |
| **Narração Óbvia** | `# Incrementa a variável i em 1` | `# Avança o ponteiro do cursor para a próxima página de resultados` |
| **Docstrings de Rota** | `"""Endpoint que recebe um post request e salva."""` | `"""Cria contrato logístico e gera despesa vinculada atomicamente."""` |
| **Idioma** | `"""Creates an installment for the tenant."""` | `"""Cria parcela financeira com validação de tolerância zero."""` |

---

## 5. Consequências

### Positivas
- **Documentação OpenAPI Auto-Explicativa:** O Swagger UI reflete fielmente as regras de negócio em português.
- **Auditoria Automatizada no CI:** O teste `backend/apps/core/tests/test_commenting_standards.py` audita o repositório contra palavras-chave proibidas.
- **Redução da Carga Cognitiva:** Novos desenvolvedores entendem imediatamente os parâmetros e exceções esperadas em cada serviço.

### Negativas e mitigações
- **Disciplina Contínua de Code Review:** Exige que revisores e esteiras de lint rejeitem PRs com docstrings incompletas ou fora do padrão.

---

## 6. Referências

1. [Padrão de Comentários e Docstrings](../../reference/architecture-standards/commenting-standards.md)
2. [ADR-006: Service Layer Pattern](006-service-layer.md)
3. [ADR-030: Rich Domain Model e Service Layer](030-rich-domain-model-service-layer.md)
4. [Convenção de Commits](../../reference/architecture-standards/commit-convention-spec.md)
