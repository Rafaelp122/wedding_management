"""
Selectors para resumos e estatísticas de contratos.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from apps.contracts.models import Contract


if TYPE_CHECKING:
    from django.db.models import QuerySet

    from apps.tenants.models import Company
    from apps.weddings.models import Wedding


class ContractSummarySelector:
    """
    Camada de consulta para consolidação de resumos e estatísticas de contratos.
    """

    @staticmethod
    def pending_contracts_count(*, company: Company) -> int:
        """
        Retorna a quantidade de contratos em rascunho ou pendentes do tenant.

        Args:
            company: O tenant atual para isolamento de dados.

        Returns:
            Quantidade total de contratos nos status DRAFT ou PENDING.
        """
        return int(
            Contract.objects.for_tenant(company)
            .filter(
                status__in=[
                    Contract.StatusChoices.DRAFT,
                    Contract.StatusChoices.PENDING,
                ]
            )
            .count()
        )

    @staticmethod
    def wedding_contract_stats(
        *, company: Company, wedding: Wedding
    ) -> tuple[int, int]:
        """
        Retorna as estatísticas de contratos assinados e totais de um casamento.

        Considera apenas contratos que não foram cancelados no cômputo total.

        Args:
            company: O tenant atual para isolamento de dados.
            wedding: Instância do casamento a ser consultado.

        Returns:
            Uma tupla contendo (contratos_assinados, total_contratos_ativos).
        """
        contracts = Contract.objects.for_tenant(company).filter(wedding=wedding)
        total = int(contracts.exclude(status=Contract.StatusChoices.CANCELED).count())
        signed = int(contracts.filter(status=Contract.StatusChoices.SIGNED).count())
        return signed, total

    @staticmethod
    def annotate_financial_totals(
        qs: QuerySet[Contract],
    ) -> QuerySet[Contract]:
        """
        Anota contratos com informações financeiras agregadas (expense_id e total_paid)
        evitando queries N+1.
        """
        from decimal import Decimal

        from django.db.models import OuterRef, Subquery, Sum, Value
        from django.db.models.functions import Coalesce

        from apps.finances.models import Expense, Installment

        return qs.annotate(
            expense_id=Subquery(
                Expense.unscoped.filter(
                    company=OuterRef("company"),
                    contract=OuterRef("pk"),
                ).values("uuid")[:1]
            ),
            total_paid=Coalesce(
                Subquery(
                    Installment.unscoped.filter(
                        company=OuterRef("company"),
                        expense__contract=OuterRef("pk"),
                        status=Installment.StatusChoices.PAID,
                    )
                    .values("expense__contract")
                    .annotate(s=Sum("amount"))
                    .values("s")[:1]
                ),
                Value(Decimal("0.00")),
            ),
        )

    @staticmethod
    def pending_contracts_detail(
        *,
        company: Company,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """
        Retorna os Top N contratos pendentes ou em rascunho do tenant.

        Args:
            company: O tenant atual para isolamento de dados.
            limit: Quantidade máxima de contratos retornados (padrão: 10).

        Returns:
            Lista de dicionários contendo uuid, wedding_name, supplier_name,
            total_amount e status.
        """
        contracts = (
            Contract.objects.for_tenant(company)
            .filter(
                status__in=[
                    Contract.StatusChoices.DRAFT,
                    Contract.StatusChoices.PENDING,
                ]
            )
            .select_related("wedding", "supplier")
            .order_by("-created_at")[:limit]
        )

        return [
            {
                "uuid": c.uuid,
                "wedding_name": (
                    f"{c.wedding.bride_name} e {c.wedding.groom_name}"
                    if c.wedding
                    else ""
                ),
                "supplier_name": c.supplier.name if c.supplier else "",
                "total_amount": f"{c.total_amount:.2f}",
                "status": c.status,
            }
            for c in contracts
        ]


pending_contracts_detail = ContractSummarySelector.pending_contracts_detail
