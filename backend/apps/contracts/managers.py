"""
QuerySets customizados para o domínio de contratos e termos aditivos.
"""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

from django.db.models import (
    CharField,
    Count,
    DecimalField,
    F,
    OuterRef,
    Q,
    Subquery,
    Sum,
    Value,
)
from django.db.models.functions import Coalesce, Concat

from apps.tenants.managers import TenantManager, WeddingOwnedQuerySet


if TYPE_CHECKING:
    from apps.contracts.models.contract import Contract
    from apps.contracts.models.contract_addendum import (  # noqa: F401
        ContractAddendum,
    )


class ContractAddendumQuerySet(WeddingOwnedQuerySet["ContractAddendum"]):
    """QuerySet customizado para Termos Aditivos de Contrato."""

    def for_contract(
        self, contract: UUID | str | Contract | None = None
    ) -> ContractAddendumQuerySet:
        """Filtra aditivos vinculados a um contrato específico."""
        if not contract:
            return self
        if hasattr(contract, "uuid"):
            return self.filter(contract__uuid=contract.uuid)
        return self.filter(contract__uuid=contract)

    def by_status(self, status: str | None = None) -> ContractAddendumQuerySet:
        """Filtra aditivos pelo status informado."""
        if not status:
            return self
        return self.filter(status=status)

    def signed(self) -> ContractAddendumQuerySet:
        """Filtra aditivos formalmente assinados."""
        return self.filter(status="SIGNED")


class ContractQuerySet(WeddingOwnedQuerySet["Contract"]):
    """QuerySet customizado para Contratos."""

    def with_totals(self) -> ContractQuerySet:
        """Anota o contrato com informações e totais agregados de aditivos.

        Evita queries N+1 calculando montantes consolidados via Subquery.
        """
        from apps.contracts.models.contract_addendum import ContractAddendum

        addendums_signed_subquery = Subquery(
            ContractAddendum.unscoped.filter(
                company=OuterRef("company"),
                contract=OuterRef("pk"),
                status=ContractAddendum.StatusChoices.SIGNED,
            )
            .values("contract")
            .annotate(s=Sum("amount"))
            .values("s")[:1]
        )

        addendums_active_subquery = Subquery(
            ContractAddendum.unscoped.filter(
                company=OuterRef("company"),
                contract=OuterRef("pk"),
            )
            .exclude(status=ContractAddendum.StatusChoices.CANCELED)
            .values("contract")
            .annotate(cnt=Count("id"))
            .values("cnt")[:1]
        )

        addendums_pending_subquery = Subquery(
            ContractAddendum.unscoped.filter(
                company=OuterRef("company"),
                contract=OuterRef("pk"),
                status=ContractAddendum.StatusChoices.PENDING,
            )
            .values("contract")
            .annotate(s=Sum("amount"))
            .values("s")[:1]
        )

        # Resolve o modelo de parcelas via metadados ORM para evitar acoplamento direto
        # com apps.finances.models (ADR-031 / tach).
        expense_model: Any = self.model._meta.get_field("expense").related_model
        installment_model: Any = expense_model._meta.get_field(
            "installments"
        ).related_model
        paid_installments_subquery = Subquery(
            installment_model.unscoped.filter(
                company=OuterRef("company"),
                expense__contract=OuterRef("pk"),
                status="PAID",
            )
            .values("expense__contract")
            .annotate(s=Sum("amount"))
            .values("s")[:1],
            output_field=DecimalField(max_digits=12, decimal_places=2),
        )

        return self.select_related("supplier", "wedding", "expense", "client").annotate(  # type: ignore[no-redef]
            supplier_name=F("supplier__name"),
            supplier_phone=F("supplier__phone"),
            supplier_email=F("supplier__email"),
            client_name=F("client__name"),
            wedding_name=Concat(
                F("wedding__groom_name"),
                Value(" & "),
                F("wedding__bride_name"),
                output_field=CharField(),
            ),
            base_amount=F("total_amount"),
            addendums_count=Coalesce(addendums_active_subquery, 0),
            addendums_total=Coalesce(addendums_signed_subquery, Value(Decimal("0.00"))),
            addendums_pending_total=Coalesce(
                addendums_pending_subquery, Value(Decimal("0.00"))
            ),
            total_paid=Coalesce(paid_installments_subquery, Value(Decimal("0.00"))),
            effective_amount=F("total_amount")
            + Coalesce(addendums_signed_subquery, Value(Decimal("0.00"))),
        )

    def by_status(self, status: str | None = None) -> ContractQuerySet:
        """Filtra contratos pelo status especificado."""
        if not status:
            return self
        return self.filter(status=status)

    def by_type(self, contract_type: str | None = None) -> ContractQuerySet:
        """Filtra contratos pelo tipo de contrato especificado."""
        if not contract_type:
            return self
        return self.filter(contract_type=contract_type)

    def search(self, query: str | None = None) -> ContractQuerySet:
        """Filtra contratos por termo de busca textual."""
        if not query:
            return self
        return self.filter(
            Q(name__icontains=query)
            | Q(supplier__name__icontains=query)
            | Q(client__name__icontains=query)
            | Q(description__icontains=query)
            | Q(wedding__groom_name__icontains=query)
            | Q(wedding__bride_name__icontains=query)
        )


ContractAddendumManager = TenantManager.from_queryset(ContractAddendumQuerySet)
ContractManager = TenantManager.from_queryset(ContractQuerySet)
