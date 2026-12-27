# Domínio de Contratações & Instrumentos Jurídicos (Contracts)

> **Categoria:** Domínios de Arquitetura (Bounded Contexts)
> **Relacionados:** [Catálogo Canônico de Regras](../business-rules/index.md) · [Máquina de Estados de Contratos](../business-rules/logistics/contract-state-machine.md) · [Hierarquia e Aditivos](../business-rules/logistics/contract-parent-child-hierarchy.md) · [Domínio de Fornecedores](suppliers-domain.md) · [Domínio de Clientes](clients-domain.md) · [Domínio Financeiro](finances-domain.md) · [ADR-003: Storage Cloudflare R2](../adr/003-why-r2.md) · [ADR-004: Presigned URLs](../adr/004-presigned-urls.md) · [ADR-030: Rich Domain Model](../adr/030-rich-domain-model-service-layer.md) · [ADR-031: Comunicação Entre Módulos](../adr/031-inter-module-communication.md)

O **Domínio de Contratações (`apps.contracts`)** centraliza a gestão jurídica, formalização documental e acompanhamento de aditivos de todos os acordos comerciais vinculados aos casamentos. Desacoplado da logística física de suprimentos (`apps.logistics`), este Bounded Context unifica sob um único modelo a governança dos contratos de fornecedores externos e dos honorários da própria assessoria cerimonial.

---

## 1. Visão de Negócio & Capacidades Operacionais

A organização de um casamento exige segurança jurídica estrita entre três partes: os noivos (contratantes), a assessoria cerimonial (prestadora de consultoria) e dezenas de fornecedores terceirizados. Historicamente, minutas em papel ou PDFs dispersos em e-mails e aplicativos de mensagem provocavam disputas sobre reajustes de valores, extensão de horários e escopo de entregas.

### Principais Capacidades Operacionais
- **Unificação de Contratos (`contract_type`):** Um modelo consistente para gerenciar tanto os honorários da assessoria cerimonial (`PLANNER`) quanto os contratos com prestadores logísticos externos (`SUPPLIER`).
- **Ciclo de Vida Formal (`DRAFT` $\to$ `PENDING` $\to$ `SIGNED` $\to$ `CANCELED`):** Para `SUPPLIER`, apenas contratos com anexo PDF/PNG/JPEG, data de assinatura e valor positivo transitam para `SIGNED`. Contratos `PLANNER` permitem `DRAFT -> SIGNED` direto e dispensam PDF. A criação da despesa financeira ocorre de forma explícita via `create_expense=True` em `POST /api/v1/contracts/full/` (ou em `apps.finances` / conversão do casamento), não automaticamente dentro de `contract.sign()`.
- **Entidade Dedicada de Aditivos (`ContractAddendum`):** Reajustes de preço e acréscimos de escopo são registrados como aditivos filhos (`PENDING` $\to$ `SIGNED` | `CANCELED`; `SIGNED` é imutável) vinculados em relação 1:N estrita, eliminando auto-relacionamentos recursivos legados (`parent`/`parent_id`/`is_addendum` removidos).
- **Custódia Digital no Cloudflare R2 via Presigned URLs (ADR-004):** Upload e leitura segura (`GET /api/v1/contracts/{uuid}/download-url/`) de arquivos PDF/PNG/JPEG (máx. 10 MB) diretamente com o bucket R2 via URLs pré-assinadas de 15 minutos.

---

## 2. Modelo de Dados & Diagrama ERD

```mermaid
erDiagram
    Company ||--o{ Contract : "formaliza no tenant (CASCADE)"
    Wedding ||--o{ Contract : "vincula ao evento (PROTECT)"
    Client ||--o{ Contract : "assina como contratante (SET_NULL)"
    Supplier ||--o{ Contract : "presta servico opcional (PROTECT)"
    Contract ||--o{ ContractAddendum : "possui aditivos (1:N / CASCADE)"
    Contract ||--o{ SupplyItem : "atende formalmente (0..1:N / SET_NULL)"
    Contract |o--o| Expense : "ancora despesa (0..1:1 / SET_NULL)"

    Contract {
        bigint id PK
        uuid uuid UK "Identificador Público"
        bigint company_id FK "Company (Tenant)"
        bigint wedding_id FK "Wedding (PROTECT)"
        bigint client_id FK "Client (SET_NULL, Opcional)"
        bigint supplier_id FK "Supplier (PROTECT, Opcional)"
        string contract_type "PLANNER | SUPPLIER"
        string service_tier "COMPLETA | PARCIAL | FINAL (Obrigatório para PLANNER)"
        string name "Título do Contrato"
        string description "Descrição do Objeto"
        decimal total_amount "Valor de Face (R$)"
        string status "DRAFT | PENDING | SIGNED | CANCELED"
        date expiration_date "Data de Validade"
        int alert_days_before "Dias de Alerta Prévio (padrão 30)"
        date signed_date "Data Efetiva da Assinatura"
        string pdf_file "Chave do Objeto no R2"
        datetime created_at
        datetime updated_at
    }

    ContractAddendum {
        bigint id PK
        uuid uuid UK "Identificador Público"
        bigint company_id FK "Company (Tenant)"
        bigint wedding_id FK "Wedding (CASCADE)"
        bigint contract_id FK "Contract (CASCADE)"
        decimal amount "Valor do Aditivo (R$)"
        string status "PENDING | SIGNED | CANCELED"
        string justification "Justificativa da Alteração"
        date signed_date "Data da Assinatura do Aditivo"
        string pdf_file "Chave do PDF do Aditivo no R2"
        datetime created_at
        datetime updated_at
    }
```

### Invariantes de Persistência & Integridade

| Entidade / Campo | Regra de Domínio | Comportamento e Validação |
| :--- | :--- | :--- |
| **`Contract`** | **Tipagem (`contract_type`)** | `PLANNER` exige `service_tier`, não aceita `supplier` e permite `DRAFT -> SIGNED` sem PDF. `SUPPLIER` exige um `supplier` ativo do tenant (`on_delete=PROTECT`). |
| **`Contract.status`** | **Guarda de Assinatura** | A transição para `SIGNED` (`contract.sign()`) exige `total_amount > 0` e `signed_date`. Para `SUPPLIER`, exige também `pdf_file` anexado. |
| **`ContractAddendum`** | **Relação 1:N Acíclica** | Nasce em `PENDING`; somente `SIGNED` compõe `effective_amount`. `SIGNED` é imutável (bloqueado para cancelamento e exclusão). |
| **`effective_amount`** | **Cálculo Cumulativo** | O contrato calcula dinamicamente: \(V_{\text{efetivo}} = V_{\text{base}} + \sum_{\text{SIGNED}} V_{\text{aditivos}}\). |

---

## 3. Matriz Consolidada de Regras de Negócio (SSOT)

| Código Canônico | Regra / Especificação | Escopo / Responsabilidade | Entidades Envolvidas | Nota Detalhada |
| :--- | :--- | :--- | :--- | :--- |
| **`BR-L01`** | **Máquina de Estados de Contratos** | Ciclo de vida (`DRAFT` $\to$ `PENDING` $\to$ `SIGNED` $\to$ `CANCELED`). `SUPPLIER` exige PDF; `PLANNER` permite `DRAFT -> SIGNED` sem PDF. | `Contract` | [contract-state-machine.md](../business-rules/logistics/contract-state-machine.md) |
| **`BR-L02`** | **Hierarquia e Termos Aditivos** | Aditivos em entidade dedicada 1:N (`PENDING`, `SIGNED`, `CANCELED`), com soma SIGNED-only no valor efetivo e `addendums_pending_total` separado. | `ContractAddendum`, `Contract` | [contract-parent-child-hierarchy.md](../business-rules/logistics/contract-parent-child-hierarchy.md) |
| **`BR-F02`** | **Conformidade Financeira com Contrato** | Despesa criada a partir de contrato usa `effective_amount` e `total_amount` de `SIGNED` só muda via aditivo. | `Contract`, `Expense` | [financial-integrity-rules.md](../business-rules/finances/financial-integrity-rules.md) |
| **`BR-C04`** | **Limite Defensivo de Upload R2** | Anexos limitados a 10 MB, extensões permitidas `pdf`, `png`, `jpg`, `jpeg`, e expiração de URL pré-assinada em 15 minutos. | `Contract`, `StorageService` | [core-domain.md](core-domain.md) |

---

## 4. Arquitetura Fullstack do Módulo

O módulo segue rigorosamente a **ADR-030** e **ADR-031**:

### Backend (`backend/apps/contracts/`)
- **Modelos Ricos (`models/`):**
  - `Contract`: Herda `TenantModel`, `WeddingOwnedMixin` e `SignableDocumentMixin`. Encapsula `sign()`, `send_to_pending()`, `revert_to_draft()`, `cancel()`, `attach_file()` e `detach_file()`.
  - `ContractAddendum`: Entidade dedicada de termos aditivos com ciclo de vida (`PENDING`, `SIGNED`, `CANCELED`).
- **Service Layer (`services/`):**
  - `ContractService`: Orquestra criação (`create`, `create_full_from_payload` com despesa/itens opcionais), validação de fornecedor ativo, upload/download presigned no Cloudflare R2, limpeza pós-commit no storage e formalização de assinatura.
  - `ContractAddendumService`: Orquestra emissão, assinatura (ajuste financeiro síncrono + task pós-commit `on_contract_addendum_signed_task`), cancelamento (somente `PENDING`) e exclusão.
- **Seletores CQRS (`selectors/`):**
  - `contract_list_selector`: Consultas paginadas com filtros (`wedding_id`, `status`, `contract_type`, `supplier_id`, `client_id`, `search`) e anotações (`wedding_name`, `total_paid`, `addendums_pending_total`, `effective_amount`).
  - `contract_summary_selector`: Métricas consolidadas (`GET /api/v1/contracts/summary/`).
  - `contract_get_selector` / `contract_detail_aggregate_selector`: Lookup unitário e detalhe agregado (contrato, itens e aditivos).
  - `contract_addendum_list_selector`: Listagem paginada em `GET /api/v1/contracts/{uuid}/addendums/`.
- **Schemas Pydantic (`schemas/`):**
  - `ContractIn`, `ContractPatchIn` (`description: str | None = None`), `ContractFullCreateIn` (`items: list[ItemIn]`), `ContractOut` (`wedding_name`, `total_paid`, `addendums_pending_total`, `progress_percent`), `ContractSummaryOut`, `ContractDownloadUrlOut`.

### Frontend (`frontend/src/features/contracts/`)
- **Aba dedicada `?tab=contracts` (`WeddingContractsTab`):** Paginação server-side (`10`/página), `TabSummaryBar`, `FilterChips` (`Todos | Fornecedores | Assessoria` + status), busca server-side, cards mobile + tabela shadcn.
- **Carteira global `/contracts` (`ContractsGlobalPage`):** Paginação server-side (`10`/página), `wedding_name` direto da API e métricas via `useContractsSummaryGet`.
- **Modais:** `ContractUploadDialog` (criação de contratos novos, `.pdf,.png,.jpg,.jpeg`), `ContractDetailDialog` (inclui `Editar` via `EditContractDialog`, abertura segura via `GET /download-url/`, upload inline na assinatura e `CreateAddendumDialog` com upload/cancelar/excluir aditivos).

---

## 5. Integrações & Interfaces Públicas (ADR-031)

Toda a interação transacional com outros contextos opera exclusivamente por interfaces formais:

```mermaid
flowchart LR
    subgraph ContractsContext["apps.contracts"]
        CS["ContractService"]
        CAS["ContractAddendumService"]
    end

    subgraph ExternalInterfaces["apps.finances.interfaces"]
        CEFC["create_expense_from_contract()"]
        AEEA["add_expense_adjustment_from_addendum()"]
    end

    CS -->|"create_expense=True (/full/)"| CEFC
    CAS -->|"Ao assinar aditivo"| AEEA
```

- `apps.finances.interfaces.create_expense_from_contract(payload, contract_uuid)`: Executada opcionalmente durante `POST /api/v1/contracts/full/` quando `create_expense=True`.
- `apps.finances.interfaces.add_expense_adjustment_from_addendum(contract_uuid, addendum_amount)`: Incrementa a despesa e gera parcela adicional ao assinar um termo aditivo (`amount > 0`).
- `apps.contracts.interfaces.get_contract_for_company(contract_uuid_or_id)`: Interface pública para consulta de dados contratuais no tenant ativo.

---

## 6. Aprofundamento e Referências

- [Máquina de Estados de Contratos](../business-rules/logistics/contract-state-machine.md)
- [Hierarquia e Termos Aditivos](../business-rules/logistics/contract-parent-child-hierarchy.md)
- [Fluxo de Upload de Contratos no Cloudflare R2](../concepts/contract-pdf-upload-r2-flow.md)
- [ADR-004: Presigned URLs no Cloudflare R2](../adr/004-presigned-urls.md)
- [ADR-030: Rich Domain Model](../adr/030-rich-domain-model-service-layer.md)
- [ADR-031: Comunicação Entre Módulos](../adr/031-inter-module-communication.md)
