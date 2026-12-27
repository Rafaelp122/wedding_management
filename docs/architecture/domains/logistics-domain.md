# Domínio de Logística & Suprimentos (Logistics)

> **Categoria:** Domínios de Arquitetura (Bounded Contexts)
> **Relacionados:** [Domínio de Contratos](contracts-domain.md) · [Domínio de Fornecedores](suppliers-domain.md) · [Catálogo Canônico de Regras de Negócio](../business-rules/index.md) · [ADR-030: Rich Domain Model](../adr/030-rich-domain-model-service-layer.md) · [ADR-031: Comunicação Entre Módulos](../adr/031-inter-module-communication.md)

O **Domínio de Logística (`apps.logistics`)** centraliza exclusivamente o rastreamento operacional de **`SupplyItem`** (materiais, equipamentos e entregáveis do casamento) em quatro dimensões: escopo, cotação, aquisição e entrega física. Fornecedores vivem em **`apps.suppliers`** e contratos/aditivos vivem em **`apps.contracts`**.

---

## 1. Visão de Negócio & Capacidades Operacionais

A aba **`?tab=logistics`** (`WeddingLogisticsTab`) acompanha apenas **`SupplyItem`**, com paginação server-side (`10`/página), `TabSummaryBar` e filtros por dimensão:
- **Escopo (`scope_status`):** `INCLUDED`, `DESIRED`, `DISCARDED` (descarte exige `rejection_reason` obrigatório no `clean()`).
- **Cotação (`procurement_status`):** `A_COTAR`, `EM_NEGOCIACAO`, `CONTRATADO` (com índice `["company", "procurement_status"]`, filtro em `GET /api/v1/logistics/items/` e endpoint `POST /api/v1/logistics/items/{uuid}/transition-procurement/`).
- **Aquisição (`acquisition_status`):** `PENDING` $\leftrightarrow$ `IN_PROGRESS` $\leftrightarrow$ `DONE`.
- **Entrega Física (`delivery_status`):** `PENDING` $\to$ `DELIVERED` $\to$ `RETURNED` (bloqueado devolver item `PENDING` e bloqueado alterar aquisição/cotação/entrega de item `DISCARDED`).

Para upload/download de PDFs (máx. **10 MB**, extensões `pdf`/`png`/`jpg`/`jpeg`), consulte [Domínio de Contratos](contracts-domain.md) e [contract-pdf-upload-r2-flow.md](../concepts/contract-pdf-upload-r2-flow.md). Para validação de CNPJ, consulte [Domínio de Fornecedores](suppliers-domain.md) e [cnpj-validation-rules.md](../business-rules/logistics/cnpj-validation-rules.md).

---

## 2. Modelo de Dados & Diagrama ERD

```mermaid
erDiagram
    Company ||--o{ SupplyItem : "isola no tenant (CASCADE)"
    Wedding ||--o{ SupplyItem : "demanda (CASCADE)"
    Contract ||--o{ SupplyItem : "contempla opcionalmente (0..1:N / SET_NULL)"
    Expense ||--o{ SupplyItem : "cobre avulso opcionalmente (0..1:N / SET_NULL)"
    Supplier ||--o{ SupplyItem : "fornece avulso opcionalmente (0..1:N / SET_NULL)"

    SupplyItem {
        bigint id PK
        uuid uuid UK "Identificador Público"
        bigint company_id FK "Company (Tenant)"
        bigint wedding_id FK "Wedding"
        bigint contract_id FK "Contract (SET_NULL, exclusivo com expense)"
        bigint expense_id FK "Expense (SET_NULL, exclusivo com contract)"
        bigint supplier_id FK "Supplier (SET_NULL, NULL quando há contrato)"
        string name "Nome do Item / Serviço"
        text description "Descrição / Especificações"
        integer quantity "Quantidade (>= 1)"
        decimal estimated_unit_price "Preço unitário estimado (>= 0, opcional, não-contábil)"
        string scope_status "DESIRED | INCLUDED | DISCARDED"
        text rejection_reason "Motivo do Descarte (Obrigatório se DISCARDED)"
        string procurement_status "A_COTAR | EM_NEGOCIACAO | CONTRATADO"
        string delivery_status "PENDING | DELIVERED | RETURNED"
        string acquisition_status "PENDING | IN_PROGRESS | DONE"
    }
```

### Tabela de Entidades e Invariantes de Persistência

| Entidade | Papel & Relações | Campos & Tipos | Invariantes de Persistência & Regras Logísticas |
| :--- | :--- | :--- | :--- |
| **`SupplyItem`** | Item / Suprimento Logístico (N:1 com `Wedding`, 0..1:N com `Contract` **ou** `Expense`) | `contract` (FK, `SET_NULL`, nullable), `expense` (FK, `SET_NULL`, nullable, exclusivo com `contract`), `supplier` (FK, `SET_NULL`, nullable — limpo automaticamente quando há contrato), `name`, `description`, `quantity` (Int $\ge 1$), `estimated_unit_price` (`Decimal(12,2)`, nullable, $\ge 0$, referência não-contábil), `scope_status`, `rejection_reason`, `procurement_status`, `delivery_status`, `acquisition_status` | **Exclusividade Financeira (`chk_item_single_financial_parent`):** proibido preencher `contract` e `expense` simultaneamente.<br/>**Canonicidade de Fornecedor:** quando `contract` está preenchido, `supplier` fica `NULL` e o nome/UUID exibido vem de `contract.supplier`.<br/>**Preço Estimado:** apenas referência de cotação/sugestão; **não** altera `Budget` nem `Expense`.<br/>**Escopo (`BR-L06`):** se `DISCARDED`, exige `rejection_reason` e bloqueia entrega, devolução, aquisição e mudança de cotação.<br/>**Entrega:** proibido marcar como `RETURNED` um item ainda `PENDING`. |

---

## 3. Matriz Consolidada de Regras de Negócio (SSOT)

| Código Canônico | Regra / Especificação | Escopo / Responsabilidade | Entidades Envolvidas | Nota Detalhada |
| :--- | :--- | :--- | :--- | :--- |
| **`BR-L04`** | **Desacoplamento de Suprimentos e Pagamentos** | O ciclo operacional do suprimento (`SupplyItem`) é desacoplado do cronograma financeiro de quitação. | `SupplyItem`, `Contract` | [contract-state-machine.md](../business-rules/logistics/contract-state-machine.md) |
| **`BR-L06`** | **Motivo Obrigatório ao Descartar Item** | Ao marcar `scope_status = DISCARDED`, `rejection_reason` é obrigatório no `clean()` e ações operacionais ficam bloqueadas. | `SupplyItem` | [contract-state-machine.md](../business-rules/logistics/contract-state-machine.md) |

### Matriz de Integração e Relações Cruzadas
- **Com `apps.contracts`:** Itens são criados/vinculados a partir de contratos via `apps.logistics.interfaces` (`create_item_for_contract` e `link_existing_items_to_contract`). Itens já vinculados a despesa avulsa não podem ser vinculados a contrato sem desvinculação prévia (`item_already_linked_to_expense`).
- **Com `apps.finances`:** `SupplyItem.expense` usa FK por string `"finances.Expense"` e resolução lazy no `ItemService` para evitar ciclo `finances -> contracts -> logistics` no Tach. O vínculo é estritamente para rastreabilidade de compras avulsas (sem contrato), nunca recalcula valores financeiros.
- **Com `apps.suppliers`:** Via `apps.suppliers.interfaces.get_supplier_for_company` (ADR-031) para itens sem contrato; quando há contrato, `contract.supplier` tem precedência canônica.

---

## 4. Arquitetura Fullstack do Módulo

### Backend (`backend/apps/logistics/`)
- **Modelo Rico (`models/item.py`):** `SupplyItem` com índice composto `["company", "procurement_status"]` e métodos `discard()`, `include()`, `mark_as_delivered()`, `mark_as_returned()`, `transition_procurement()`, `start()`, `complete()`, `reopen()`, `revert_to_pending()`.
- **Service Layer (`services/item_service.py`):** `ItemService` converte violações de `ValidationError` em `BusinessRuleViolation` e aplica `update_fields`.
- **Seletores CQRS (`selectors/item_selectors.py`):** `item_list_selector` (filtros `wedding_id`, `status`, `search` em nome+descrição, `contract_id`, `scope_status`, `delivery_status`, `procurement_status`), `item_get_selector` e `item_summary_selector` (`GET /api/v1/logistics/items/summary/`).
- **Schemas (`schemas/item.py`):** `ItemIn`, `ItemPatchIn` (`description: str | None = None`), `ItemOut` (`contract_name`, `supplier_name`), `ItemSummaryOut`, `ItemProcurementTransitionIn`.

### Frontend (`frontend/src/features/logistics/`)
- **Aba `?tab=logistics` (`WeddingLogisticsTab`):** Focada exclusivamente em `SupplyItem`, com paginação server-side (`10`/página), `TabSummaryBar`, `FilterChips` de escopo, selects de cotação/aquisição/entrega, busca server-side e cards mobile (`SupplyItemsTableView`).
- **Fornecedores (`/suppliers`):** Consome `useSuppliersList` (movimentação física para `features/suppliers/` planejada em etapa posterior).

---

## 5. Aprofundamento & Referências

- [Domínio de Contratos](contracts-domain.md)
- [Domínio de Fornecedores](suppliers-domain.md)
- [Máquina de Estados de Contratos e Itens Logísticos](../business-rules/logistics/contract-state-machine.md)
- [ADR-030: Rich Domain Model e Casos de Uso](../adr/030-rich-domain-model-service-layer.md)
- [ADR-031: Comunicação Entre Módulos](../adr/031-inter-module-communication.md)
