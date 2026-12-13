"""
Modelo de Orçamento do domínio financeiro.

Responsabilidade: Gestão do orçamento mestre, definindo o teto financeiro global
do casamento.

Referência: RF03
"""

from collections.abc import Collection
from decimal import Decimal
from typing import cast

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Sum

from apps.core.mixins import WeddingOwnedMixin
from apps.finances.managers import BudgetManager
from apps.tenants.models import TenantModel


class Budget(TenantModel, WeddingOwnedMixin):
    """
    Orçamento mestre (RF03).
    Define o teto financeiro global do casamento.

    Nota de Arquitetura:
    Mantemos o OneToOneField explicitamente definido aqui, sobrescrevendo a
    ForeignKey padrão que o WeddingOwnedMixin forneceria.
    Isso é feito por dois motivos:
    1. Garantir a unicidade (ADR-003): Cada casamento deve ter exatamente UM orçamento
       mestre.
    2. Compatibilidade com o BaseViewSet: Ao herdar de WeddingOwnedMixin, o ViewSet
       continua identificando o modelo como "pertencente a um casamento" e aplica
       automaticamente os filtros de Multitenancy (Segurança por Design).
    """

    objects = BudgetManager()  # type: ignore[misc]

    wedding = models.OneToOneField(
        "weddings.Wedding",
        on_delete=models.CASCADE,
        related_name="budget",
        verbose_name="Casamento",
    )
    baseline_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Linha de Base Original",
    )
    total_estimated = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
        verbose_name="Orçamento Total Estimado",
    )
    notes = models.TextField(blank=True, verbose_name="Observações Gerais")

    class Meta:
        base_manager_name = "unscoped"
        app_label = "finances"
        verbose_name = "Orçamento"
        verbose_name_plural = "Orçamentos"
        ordering = ["-created_at"]
        indexes = [
            *TenantModel.Meta.indexes,
            models.Index(fields=["company", "wedding"]),
        ]

    def __str__(self) -> str:
        return f"Orçamento: {self.wedding} - R$ {self.total_estimated}"

    def freeze_baseline(self) -> None:
        """
        Congela a linha de base original do orçamento caso ainda não tenha sido congelada.
        Preserva o valor da primeira formalização de planejamento.
        """
        if self.baseline_amount is None:
            self.baseline_amount = self.total_estimated

    def validate_unique(self, exclude: Collection[str] | None = None) -> None:
        """Executa validação de unicidade sob escopo do tenant em modo fail-closed."""
        effective_company_id = self.company_id or (
            getattr(self.wedding, "company_id", None) if self.wedding_id else None
        )
        with self._instance_tenant_scope(effective_company_id):
            super().validate_unique(exclude=exclude)

    def clean(self) -> None:
        """Valida se o teto estimado do orçamento não é inferior ao total já alocado."""
        super().clean()
        if self.pk and self.total_estimated is not None:
            if self.total_estimated < self.total_allocated:
                raise ValidationError(
                    f"O orçamento total estimado (R${self.total_estimated}) não pode "
                    f"ser inferior ao total já alocado (R${self.total_allocated})."
                )

    @property
    def total_allocated(self) -> Decimal:
        """Retorna o total estimado já alocado nas categorias do orçamento."""
        val = getattr(self, "_total_allocated", None)
        if val is not None:
            return cast(Decimal, val)
        if (
            hasattr(self, "_prefetched_objects_cache")
            and "categories" in self._prefetched_objects_cache
        ):
            return sum(
                (
                    c.allocated_budget
                    for c in self._prefetched_objects_cache["categories"]
                ),
                Decimal("0.00"),
            )
        with self._instance_tenant_scope():
            return self.categories.aggregate(total=Sum("allocated_budget"))[
                "total"
            ] or Decimal("0.00")

    @property
    def unallocated_budget(self) -> Decimal:
        """Retorna a parcela do orçamento mestre ainda não alocada a categorias."""
        return max(Decimal("0.00"), self.total_estimated - self.total_allocated)

    @property
    def total_overall_spent(self) -> Decimal:
        """
        Retorna o total efetivamente pago em todas as categorias deste orçamento,
        somando apenas o ``amount`` das parcelas com status ``PAID``.

        .. warning::
           Esta property dispara uma query ``aggregate`` a cada acesso se não houver
           o atributo anotado ``_total_overall_spent``.
           Para múltiplas categorias, prefira
           ``Budget.objects.with_total_spent()`` que faz uma única
           query com ``annotate``.
        """
        val = getattr(self, "_total_overall_spent", None)
        if val is not None:
            return cast(Decimal, val)

        from django.db.models import Q, Sum

        from apps.finances.models.installment import Installment

        with self._instance_tenant_scope():
            return self.categories.aggregate(
                total=Sum(
                    "expenses__installments__amount",
                    filter=Q(
                        expenses__installments__status=Installment.StatusChoices.PAID
                    ),
                )
            )["total"] or Decimal("0.00")
