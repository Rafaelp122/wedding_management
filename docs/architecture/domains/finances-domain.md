# Domínio Financeiro & Gestão Orçamentária (Finances)

> **Categoria:** Domínios de Arquitetura (Bounded Contexts)
> **Relacionados:** [Catálogo Canônico de Regras de Negócio](../business-rules/index.md) · [ADR-006: Service Layer](../adr/006-service-layer.md) · [ADR-010: Tolerância Zero](../adr/010-tolerance-zero.md) · [ADR-011: BaseModel save com full_clean](../adr/011-basemodel-save-full-clean.md) · [ADR-023: Desacoplamento de Módulos](../adr/023-desacoplamento-modulos-scheduler-finances-weddings.md) · [ADR-030: Rich Domain Model](../adr/030-rich-domain-model-service-layer.md) · [ADR-031: Comunicação Entre Módulos](../adr/031-inter-module-communication.md)

O **Módulo Financeiro (`finances`)** é o núcleo de controle orçamentário e contábil do *Wedding Management System*. Ele permite que assessores de eventos e casais definam o teto de gastos do casamento, distribuam verbas entre centros de custo, registrem compromissos financeiros e acompanhem o fluxo de desembolsos em parcelas com precisão matemática rigorosa.

---

## 1. Visão de Negócio & Capacidades Operacionais

O planejamento orçamentário de um casamento envolve dezenas de contratos, fornecedores distintos e múltiplos prazos de pagamento. Para eliminar ambiguidades no fluxo de caixa e prevenir divergências em auditorias, o módulo opera sob confiabilidade contábil absoluta.

### Principais Capacidades Operacionais
- **Orçamento Mestre Unificado:** Definição do teto orçamentário global por casamento (relação 1:1).
- **Categorização Estruturada:** Distribuição proporcional do orçamento em centros de custo temáticos (Buffet, Espaço, Decoração, Fotografia, Música).
- **Contratos & Despesas:** Registro detalhado de compromissos vinculados a fornecedores homologados ou contratações diretas.
- **Plano de Parcelamento Flexível:** Divisão de despesas em parcelas com controle de datas de vencimento, formas de pagamento e status em tempo real.
- **Detecção Automatizada de Atrasos:** Rotina diária de auditoria temporal que identifica parcelas expiradas e atualiza o estado financeiro do evento.
- **Monitoramento em Tempo Real:** Consolidação instantânea de teto total, valor comprometido, valor efetivamente pago e saldo remanescente.

### Tolerância Zero & Integridade Contábil
No planejamento de casamentos, frações de centavos acumuladas em dezenas de fornecedores geram distorções financeiras. Por essa razão, a plataforma adota o princípio de **Tolerância Zero Centesimal (ADR-010 / BR-F01)**:
- **Precisão Decimal Estrita:** Todos os cálculos monetários utilizam o tipo `Decimal` do Python, com `DecimalField(max_digits=12, decimal_places=2)` em `Budget` e `DecimalField(max_digits=10, decimal_places=2)` em `BudgetCategory`, `Expense` e `Installment` no PostgreSQL.
- **Prevenção de Drift Contábil:** A soma exata das parcelas nominais de uma despesa DEVE ser rigorosamente idêntica ao valor fechado da despesa (\(\sum \text{Installments.amount} \equiv \text{Expense.actual\_amount}\)). Discrepâncias de até R$ 0,01 são sumariamente rejeitadas pelo Service Layer com `DomainIntegrityError`.
- **Integridade Referencial com Proteção:** Categorias vinculadas a despesas ativas utilizam `on_delete=models.PROTECT`, impedindo deleções acidentais em cascata que destruam o histórico orçamentário.

### Ciclo de Vida da Parcela & Máquina de Estados
Cada despesa pode ser quitada à vista ou parcelada. O ciclo de vida de uma parcela é gerenciado por uma máquina de estados finita:
- **`PENDING` (Pendente):** Parcela cadastrada cujo prazo de vencimento ainda não expirou (`due_date >= hoje`).
- **`PAID` (Paga):** Parcela liquidada e confirmada pelo assessor ou casal, com data de quitação (`paid_date`) e comprovante registrados.
- **`OVERDUE` (Em Atraso):** Parcela não quitada cuja data de vencimento é estritamente anterior à data atual (`due_date < hoje`).

```mermaid
stateDiagram-v2
    [*] --> PENDING: Criação da Parcela (InstallmentService)
    PENDING --> PAID: Registrar Pagamento (mark_as_paid)
    PAID --> PENDING: Reverter Pagamento (unmark_as_paid)
    PENDING --> OVERDUE: Vencimento Expirado (Cron Diário mark_overdue_installments)
    OVERDUE --> PAID: Quitação com Regularização
    PAID --> [*]
```

---

## 2. Modelo de Dados & Diagrama ERD

```mermaid
erDiagram
    Wedding ||--|| Budget : "possui (1:1 / CASCADE)"
    Budget ||--o{ BudgetCategory : "aloca (1:N / CASCADE)"
    BudgetCategory ||--o{ Expense : "classifica (1:N / PROTECT)"
    Contract |o--o| Expense : "origina (0..1:1 / SET_NULL)"
    Supplier |o--o{ Expense : "recebe avulso (0..1:N / SET_NULL)"
    Expense |o--o{ SupplyItem : "cobre avulso (0..1:N / SET_NULL)"
    Expense ||--|{ Installment : "divide em (1:N / CASCADE)"
    Installment |o--o{ Event : "projeta na agenda (0..1:N / SET_NULL)"

    Budget {
        bigint id PK
        uuid uuid UK "Identificador Público"
        bigint company_id FK "Company (Tenant)"
        bigint wedding_id FK "Wedding (OneToOne)"
        decimal total_estimated "Teto Global Estimado"
        text notes "Observações"
        datetime created_at
    }

    BudgetCategory {
        bigint id PK
        uuid uuid UK
        bigint company_id FK "Company (Tenant)"
        bigint wedding_id FK "Wedding"
        bigint budget_id FK "Budget (CASCADE)"
        string name "Nome da Categoria (Buffet, Som)"
        decimal allocated_budget "Verba Planejada"
        text description
    }

    Expense {
        bigint id PK
        uuid uuid UK
        bigint company_id FK "Company (Tenant)"
        bigint wedding_id FK "Wedding"
        bigint category_id FK "BudgetCategory (PROTECT)"
        bigint contract_id FK "Contract (OneToOne, SET_NULL, Opcional — BR-F02)"
        bigint supplier_id FK "Supplier (SET_NULL, NULL quando há contrato)"
        string name "Nome do Gasto"
        decimal estimated_amount "Valor Previsto"
        decimal actual_amount "Valor Fechado (Zero-Tolerance)"
    }

    Installment {
        bigint id PK
        uuid uuid UK
        bigint company_id FK "Company (Tenant)"
        bigint wedding_id FK "Wedding"
        bigint expense_id FK "Expense (CASCADE)"
        integer installment_number "Número da Parcela (1..N)"
        decimal amount "Valor Centesimal"
        date due_date "Vencimento"
        date paid_date "Data Efetiva de Pagamento"
        string status "PENDING | PAID | OVERDUE"
    }
```

### Tabela de Entidades e Invariantes de Persistência

| Entidade | Papel & Relações | Campos & Tipos | Invariantes de Persistência & Regras Contábeis |
| :--- | :--- | :--- | :--- |
| **`Budget`** | Orçamento Mestre (1:1 com `Wedding`) | `wedding` (`OneToOneField`, `CASCADE`), `total_estimated` (Decimal $\ge 0.00$), `notes` | **Unicidade:** Cada casamento possui exatamente 1 orçamento global.<br/>**Propriedade `total_overall_spent`:** Retorna a soma de todas as parcelas `PAID` associadas às categorias do orçamento. |
| **`BudgetCategory`** | Alocação Temática (N:1 com `Budget`) | `budget` (`ForeignKey`, `CASCADE`), `name` (max 100), `allocated_budget` (Decimal $\ge 0.00$) | **Unicidade de Nome:** `unique_together = [["budget", "name"]]`.<br/>**Propriedade `total_spent`:** Soma das parcelas `PAID` pertencentes às despesas desta categoria.<br/>**Regra de Proteção:** `on_delete=models.PROTECT` em `Expense.category` impede deleção da categoria se houver despesas. |
| **`Expense`** | Compromisso Financeiro (N:1 com `Category`) | `category` (`ForeignKey`, `PROTECT`), `contract` (`OneToOneField`, `SET_NULL`, nullable), `name`, `estimated_amount`, `actual_amount` | **Tolerância Zero (BR-F01):** Para despesas persistidas, \(\sum \text{installments.amount} \equiv \text{actual\_amount}\).<br/>**Conformidade Contratual (BR-F02):** Na criação vinculada a contrato, `actual_amount == contract.total_amount`. |
| **`Installment`** | Parcela Financeira (N:1 com `Expense`) | `expense` (`ForeignKey`, `CASCADE`), `installment_number` (Int $\ge 1$), `amount` (Decimal $\ge 0.00$), `due_date`, `paid_date`, `status` (`PENDING`, `PAID`, `OVERDUE`) | **Unicidade Sequencial:** `unique_together = [["expense", "installment_number"]]`.<br/>**Consistência de Pagamento:** Se `paid_date` preenchida, `status == PAID`. Se `status == PAID`, `paid_date` é obrigatória.<br/>**Integração com Agenda (BR-S01):** Cada parcela projeta um evento de pagamento no Scheduler. |

---

## 3. Matriz Consolidada de Regras de Negócio (SSOT)

| Código Canônico | Regra / Especificação | Escopo / Responsabilidade | Entidades Envolvidas | Nota Detalhada |
| :--- | :--- | :--- | :--- | :--- |
| **`BR-F01`** | **Tolerância Zero Centesimal** | Conservação estrita na soma das parcelas (\(\sum \text{parcelas} \equiv \text{actual\_amount}\)), sem arredondamento cumulativo e imutabilidade de parcelas quitadas. | `Expense`, `Installment` | [financial-integrity-rules.md](../business-rules/finances/financial-integrity-rules.md) |
| **`BR-F02`** | **Conformidade Contratual** | Quando vinculada a contrato de logística, o `actual_amount` inicial deve corresponder ao `total_amount` do contrato. | `Expense`, `Contract` | [financial-integrity-rules.md](../business-rules/finances/financial-integrity-rules.md) |
| **`BR-F03`** | **Fronteira Multi-Casamento** | Casamento, categoria, despesa e contrato devem pertencer compulsoriamente ao mesmo `company` e mesmo `wedding`. | Todas | [financial-integrity-rules.md](../business-rules/finances/financial-integrity-rules.md) |
| **`BR-F04-A..D`** | **Distribuição Orçamentária** | Conservação do teto orçamentário (\(\sum A_k \le T_{\text{estimated}}\)), trava pessimista (*select_for_update*) anti-TOCTOU e proteção contra deleção de categoria ativa. | `Budget`, `BudgetCategory` | [budget-category-distribution.md](../business-rules/finances/budget-category-distribution.md) |
| **`BR-F05`** | **Máquina de Estados de Parcelas** | Transições de status de parcelas (`PENDING` $\to$ `PAID` / `OVERDUE`), quitação com data e reconciliação automática via cron OIDC. | `Installment`, `Notification` | [installment-overdue-logic.md](../business-rules/finances/installment-overdue-logic.md) |
| **`BR-F06`** | **Benchmark por Assessoria** | Cálculo analítico em tempo de leitura da média orçamentária da assessoria (\(\mu_{\text{tenant}}\)) e variação percentual relativa (\(\Delta\%\)). | `Budget`, `Company` | [tenant-budget-benchmark.md](../business-rules/finances/tenant-budget-benchmark.md) |

### Matriz de Integração e Relações Cruzadas
- **Com o Módulo de Logística:** Despesas podem ser associadas a contratos de fornecedores, exigindo paridade de valores e pertencimento ao mesmo casamento. Veja [Domínio de Logística](logistics-domain.md).
- **Com o Módulo de Cronograma:** Toda parcela gerada reflete atômica e automaticamente como um evento no calendário protegido por *read-only guard*. Veja [Domínio de Cronograma](scheduler-domain.md) e [Regra BR-S01](../business-rules/scheduler/payment-event-readonly-guard.md).
- **Com o Módulo de Notificações:** Parcelas que atingem a data de vencimento sem liquidação disparam alertas operacionais in-app para a assessoria. Veja [Domínio de Notificações](notifications-domain.md) e [Regras In-App](../business-rules/notifications/in-app-notifications-rules.md).

---

## 4. Arquitetura Fullstack do Módulo

O módulo segue rigorosamente a **ADR-030** (Rich Domain Model & Service Layer) estruturado em três níveis formais de validação:

### Backend (`backend/apps/finances/`)
- **Modelos Ricos (Nível 2 - Domínio):**
  - `Installment`: Encapsula a máquina de estados finitos (`PENDING`, `PAID`, `OVERDUE`), métodos semânticos de ciclo de vida (`mark_as_paid()`, `unmark_as_paid()`, `mark_as_overdue()`, `validate_chronology()`), invariantes em `clean()` e propriedade `is_late`.
  - `Expense`: Encapsula propriedades reais consumidas em produção (`has_paid_installments`, `first_due_date`, `status` incluindo `OVERDUE`, `payment_progress_percent`), `calculate_installment_splits()` e a regra de Tolerância Zero (ADR-010 / BR-F01) no `clean()`.
  - `BudgetCategory`: Encapsula `total_spent`, `budget_utilization_percent` e `expenses_count`.
  - `Budget`: Encapsula `total_allocated`, `unallocated_budget` e `total_overall_spent`, garantindo a relação 1:1 com `Wedding`.
- **Casos de Uso e Serviços (Nível 3 - Orquestração):**
  - `InstallmentService`: Orquestra geração inicial de parcelas com ajuste centesimal na última cota, reversão atômica, ajuste individual (`adjust`) sincronizando eventos `PAYMENT` via `apps.scheduler.interfaces` e varredura diária de atrasos (`mark_overdue_installments`).
  - `ExpenseService`: Coordena criação de despesas, validação com `contract.effective_amount` (BR-F02), renegociação (`renegotiate_installments`), exclusão segura limpando eventos `PAYMENT` e importação via `ExpenseService.from_document()`.
  - `BudgetCategoryService`: Gerencia alocações sob trava pessimista (`select_for_update`) prevenindo estouro concorrente (TOCTOU).
  - `BudgetService`: Controla o orçamento mestre por tenant (criação lazy em `get_or_create_for_wedding`).
- **Seletores de Leitura CQRS:**
  - `finances_summary_selector` (`GET /api/v1/finances/summary/`): Consolida 12 KPIs operacionais (`total_estimated`, `total_allocated`, `unallocated_budget`, `total_committed`, `total_paid`, `total_pending`, `total_overdue`, `overdue_count`, `upcoming_7d_count`, `upcoming_7d_amount`, `expenses_count`, `categories_count`).
  - `expense_list_selector`, `expense_get_selector`: Consultas otimizadas via `ExpenseQuerySet.with_details()` com anotações em SQL (`installments_count`, `paid_installments_count`, `overdue_installments_count`, `_next_due_date`, `_first_due_date`, `total_paid`, `total_pending`) e filtros (`wedding_id`, `category_id`, `status`, `search`, `has_contract`, `ordering`).
  - `budget_selectors.py`: Consultas do orçamento com `_attach_tenant_budget_metrics()`, anotando `tenant_average_budget` e `comparison_percentage` (filtro opcional `wedding_id`).
  - `budget_category_selectors.py` (`wedding_id`, `budget_id`) e `installment_selectors.py` (`wedding_id`, `expense_id`, `category_id`, `status`, `search`, `overdue_only`, `ordering`, `due_date_gte`, `due_date_lte`, `exclude_paid`).
- **Validação de Entrada (Nível 1 - Pydantic):**
  - Schemas modulares em `apps/finances/schemas/` (`budget.py`, `budget_category.py`, `expense.py`, `installment.py`) com sanitização `str_strip_whitespace=True`, limite máximo de 24 parcelas (`le=24`, RF-09) em `ExpenseIn` e `ExpenseRenegotiateIn` e lookup paginado em `GET /api/v1/finances/expenses/contracts-lookup/`.
- **Rotinas e Comandos:**
  - `POST /api/v1/internal/cron/daily-batch/`: Dispara diariamente a rotina `mark_overdue_installments` via Cloud Scheduler com autenticação OIDC.

### Frontend (`frontend/src/features/finances/`)
- **Padrão Smart/Dumb (ADR-024):**
  - **Smart Containers/Hooks:** `useFinancesView` (KPIs consolidados, filtros server-side, busca e paginação de 10 despesas/página), `useWeddingBudget` (edição do teto global sem waterfall nas categorias) e `ExpenseDetailSheet` (pagamento, estorno, renegociação e ajuste individual de parcelas).
  - **Dumb Components (Presenters):** `TabSummaryBar` operacional, `EditBudgetCapDialog`, `WeddingExpensesTable` (tabela desktop + cards mobile), `ExpenseDetailSheetPresenter` (com slot para `ExpenseRedistributeForm`), `ExpenseInstallmentRow` (formatação `formatDateBR` + ajuste inline) e `FinancesGroupsSummary` (shadcn `Progress` e ícones `lucide-react`).
  - **Visualização Analítica:** `FinancesDistributionChart` movido para seção recolhível no rodapé (fechada por padrão), usando tokens CSS compatíveis com dark mode, truncamento no eixo X e tooltip em `R$`.
  - **Formulários e Mutações:** Integração com `react-hook-form` + Zod e invalidação centralizada via `invalidateWeddingFinanceQueries`.

---

## 5. Integrações & Interfaces Públicas (ADR-031)

Em estrita conformidade com a arquitetura de isolamento de Bounded Contexts:
1. **Consumo de Contratos:** `ExpenseService` não importa models de contratos diretamente; consome `apps.contracts.interfaces.get_contract_for_company` e `apps.contracts.interfaces.list_contracts_for_wedding`.
2. **Projeção no Scheduler:** A criação, ajuste e remoção de eventos `PAYMENT` delegam exclusivamente para `apps.scheduler.interfaces` (`create_payment_events_for_installments`, `update_payment_event_for_installment`, `delete_payment_events_for_expense`).
3. **Disparo de Notificações:** Parcelas atrasadas emitem alertas através de `apps.notifications.interfaces.notify_installment_overdue` com deep link `?tab=finances&expense_id=<uuid>`.

---

## 6. Aprofundamento & Referências

### Regras de Negócio Detalhadas (Fórmulas & Algoritmos)
- [Regras de Integridade Contábil & Tolerância Zero (`BR-F01` a `BR-F03`)](../business-rules/finances/financial-integrity-rules.md)
- [Distribuição e Alocação de Orçamento por Categoria (`BR-F04-A..D`)](../business-rules/finances/budget-category-distribution.md)
- [Lógica de Vencimento e Máquina de Estados de Parcelas (`BR-F05`)](../business-rules/finances/installment-overdue-logic.md)
- [Integração de Pagamentos com Agenda de Compromissos (`BR-S01-SYNC`)](../business-rules/finances/payment-schedule-integration.md)
- [Benchmark e Média Orçamentária por Assessoria (`BR-F06`)](../business-rules/finances/tenant-budget-benchmark.md)

### Decisões de Arquitetura (ADRs)
- [ADR-006: Service Layer Pattern](../adr/006-service-layer.md)
- [ADR-010: Tolerância Zero Financeira](../adr/010-tolerance-zero.md)
- [ADR-011: BaseModel save com full_clean](../adr/011-basemodel-save-full-clean.md)
- [ADR-023: Desacoplamento entre Scheduler, Finances e Weddings](../adr/023-desacoplamento-modulos-scheduler-finances-weddings.md)
- [ADR-030: Rich Domain Model e Casos de Uso](../adr/030-rich-domain-model-service-layer.md)
- [ADR-031: Comunicação Entre Módulos](../adr/031-inter-module-communication.md)
