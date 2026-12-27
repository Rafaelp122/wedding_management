"""
Modelo de Itens do domínio logístico.

Responsabilidade: Gestão de itens de logística, representando necessidades físicas e
serviços contratados.

Referências: RF07-RF08
"""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING, ClassVar

from django.core.exceptions import ValidationError
from django.db import models

from apps.core.exceptions import BusinessRuleViolation, DomainIntegrityError
from apps.core.mixins import WeddingOwnedMixin
from apps.logistics.managers import ItemManager
from apps.tenants.models import TenantModel


if TYPE_CHECKING:
    from apps.contracts.models import Contract
    from apps.finances.models import Expense


class SupplyItem(TenantModel, WeddingOwnedMixin):
    """
    Item de suprimento e logística (RF-15 / RFC-001).
    Representa a necessidade física ou o serviço contratado sob 3 dimensões:
    escopo (desejado vs descartado com justificativa), cotação/contratação e entrega física.
    """

    objects = ItemManager()  # type: ignore[misc]

    ALLOWED_TRANSITIONS: ClassVar[dict[str, list[str]]] = {
        "PENDING": ["IN_PROGRESS"],
        "IN_PROGRESS": ["DONE", "PENDING"],
        "DONE": ["IN_PROGRESS"],
    }

    class ScopeStatus(models.TextChoices):
        DESIRED = "DESIRED", "Desejado"
        INCLUDED = "INCLUDED", "Incluído"
        DISCARDED = "DISCARDED", "Descartado"

    class ProcurementStatus(models.TextChoices):
        A_COTAR = "A_COTAR", "A Cotar"
        EM_NEGOCIACAO = "EM_NEGOCIACAO", "Em Negociação"
        CONTRATADO = "CONTRATADO", "Contratado"

    class DeliveryStatus(models.TextChoices):
        PENDING = "PENDING", "Pendente"
        DELIVERED = "DELIVERED", "Entregue"
        RETURNED = "RETURNED", "Devolvido"

    class AcquisitionStatus(models.TextChoices):
        PENDING = "PENDING", "Pendente"
        IN_PROGRESS = "IN_PROGRESS", "Em Andamento"
        DONE = "DONE", "Concluído"

    # Relação N:1 - Muitos itens podem pertencer ao mesmo contrato
    contract = models.ForeignKey(
        "contracts.Contract",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="items",
        verbose_name="Contrato",
        help_text="Contrato associado a este item",
    )
    # Relação N:1 - Muitos itens avulsos podem apontar para a mesma despesa
    expense = models.ForeignKey(
        "finances.Expense",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="items",
        verbose_name="Despesa",
        help_text="Despesa avulsa associada (mutuamente exclusiva com contrato)",
    )
    supplier = models.ForeignKey(
        "suppliers.Supplier",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="supply_items",
        verbose_name="Fornecedor",
        help_text="Fornecedor para itens sem contrato (quando há contrato, prevalece o do contrato)",
    )

    name = models.CharField(max_length=255, verbose_name="Nome do Item")
    description = models.TextField(blank=True, verbose_name="Descrição/Especificações")
    quantity = models.PositiveIntegerField(default=1, verbose_name="Quantidade")
    estimated_unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name="Preço Unitário Estimado",
        help_text="Valor de referência para cotação (não alimenta o realizado financeiro)",
    )

    scope_status = models.CharField(
        max_length=20,
        choices=ScopeStatus.choices,
        default=ScopeStatus.INCLUDED,
        verbose_name="Status de Escopo",
    )
    rejection_reason = models.TextField(
        blank=True,
        default="",
        verbose_name="Motivo do Descarte",
    )
    procurement_status = models.CharField(
        max_length=20,
        choices=ProcurementStatus.choices,
        default=ProcurementStatus.CONTRATADO,
        verbose_name="Status de Cotação",
    )
    delivery_status = models.CharField(
        max_length=20,
        choices=DeliveryStatus.choices,
        default=DeliveryStatus.PENDING,
        verbose_name="Status de Entrega Física",
    )

    acquisition_status = models.CharField(
        max_length=20,
        choices=AcquisitionStatus.choices,
        default=AcquisitionStatus.PENDING,
        verbose_name="Status de Entrega/Logística",
    )

    class Meta:
        base_manager_name = "unscoped"
        app_label = "logistics"
        db_table = "logistics_item"
        verbose_name = "Item de Suprimento"
        verbose_name_plural = "Itens de Suprimento"
        ordering = ["-created_at"]
        indexes = [
            *TenantModel.Meta.indexes,
            models.Index(fields=["company", "wedding"]),
            models.Index(fields=["acquisition_status"]),
            models.Index(fields=["company", "scope_status"]),
            models.Index(fields=["company", "delivery_status"]),
            models.Index(fields=["company", "procurement_status"]),
            models.Index(fields=["expense"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(contract__isnull=False, expense__isnull=False),
                name="chk_item_single_financial_parent",
            ),
            models.CheckConstraint(
                condition=models.Q(estimated_unit_price__isnull=True)
                | models.Q(estimated_unit_price__gte=0),
                name="chk_item_non_negative_est_unit_price",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.quantity}x)"

    def clean(self) -> None:
        super().clean()
        if self.quantity is not None and self.quantity < 1:
            raise ValidationError(
                {"quantity": "A quantidade deve ser de no mínimo 1 unidade."}
            )
        if (
            self.estimated_unit_price is not None
            and self.estimated_unit_price < Decimal("0.00")
        ):
            raise ValidationError(
                {
                    "estimated_unit_price": (
                        "O preço unitário estimado não pode ser negativo."
                    )
                }
            )
        if self.contract_id is not None and self.expense_id is not None:
            raise ValidationError(
                {
                    "expense": (
                        "Um item não pode estar vinculado simultaneamente a um "
                        "contrato e a uma despesa."
                    )
                }
            )
        if (
            self.contract
            and self.wedding_id
            and self.contract.wedding_id != self.wedding_id
        ):
            raise ValidationError(
                {
                    "contract": (
                        "O contrato informado não pertence ao casamento deste item."
                    )
                }
            )
        if (
            self.expense
            and self.wedding_id
            and self.expense.wedding_id != self.wedding_id
        ):
            raise ValidationError(
                {
                    "expense": (
                        "A despesa informada não pertence ao casamento deste item."
                    )
                }
            )
        if self.scope_status == self.ScopeStatus.DISCARDED and not (
            self.rejection_reason and self.rejection_reason.strip()
        ):
            raise ValidationError(
                {
                    "rejection_reason": (
                        "O motivo do descarte é obrigatório ao marcar o item como descartado."
                    )
                }
            )
        if self.pk:
            with self._instance_tenant_scope():
                orig = (
                    SupplyItem.objects.filter(pk=self.pk)
                    .values("acquisition_status")
                    .first()
                )
            if orig and orig["acquisition_status"] != self.acquisition_status:
                allowed = self.ALLOWED_TRANSITIONS.get(orig["acquisition_status"], [])
                if self.acquisition_status not in allowed:
                    raise ValidationError(
                        f"Não é permitido transitar de "
                        f"'{orig['acquisition_status']}' para "
                        f"'{self.acquisition_status}'."
                    )

    # ── Métodos de Domínio e Ciclo de Vida da Entidade ──────────────────

    def discard(self, reason: str) -> None:
        """Descarta o item do escopo registrando compulsoriamente a justificativa (RF-15)."""
        if not reason or not reason.strip():
            raise BusinessRuleViolation(
                detail="O motivo do descarte é obrigatório ao marcar o item como descartado.",
                code="supply_item_rejection_reason_required",
            )
        self.scope_status = self.ScopeStatus.DISCARDED
        self.rejection_reason = reason.strip()

    def include(self) -> None:
        """Reintegra o item ao escopo aprovado do evento."""
        self.scope_status = self.ScopeStatus.INCLUDED
        self.rejection_reason = ""

    def mark_as_delivered(self) -> None:
        """Registra a conferência física e entrega do material no local (RF-15).

        Raises:
            BusinessRuleViolation: Se o item estiver descartado do escopo.
        """
        if self.scope_status == self.ScopeStatus.DISCARDED:
            raise BusinessRuleViolation(
                detail="Não é permitido registrar entrega de item descartado do escopo.",
                code="supply_item_discarded",
            )
        self.delivery_status = self.DeliveryStatus.DELIVERED

    def mark_as_returned(self) -> None:
        """Registra a devolução física do material após o evento.

        Raises:
            BusinessRuleViolation: Se o item estiver descartado ou ainda não tiver sido entregue.
        """
        if self.scope_status == self.ScopeStatus.DISCARDED:
            raise BusinessRuleViolation(
                detail="Não é permitido registrar devolução de item descartado do escopo.",
                code="supply_item_discarded",
            )
        if self.delivery_status == self.DeliveryStatus.PENDING:
            raise BusinessRuleViolation(
                detail="Não é possível devolver um item que ainda não foi entregue.",
                code="supply_item_not_delivered",
            )
        self.delivery_status = self.DeliveryStatus.RETURNED

    def transition_procurement(self, target_status: str | ProcurementStatus) -> None:
        """Atualiza o estágio de cotação/contratação validando escolhas e escopo.

        Raises:
            BusinessRuleViolation: Se o item estiver descartado ou o status for inválido.
        """
        if self.scope_status == self.ScopeStatus.DISCARDED:
            raise BusinessRuleViolation(
                detail="Não é permitido alterar cotação de item descartado do escopo.",
                code="supply_item_discarded",
            )
        target = str(target_status)
        if target not in self.ProcurementStatus.values:
            raise BusinessRuleViolation(
                detail=f"Status de cotação inválido: '{target}'.",
                code="supply_item_invalid_procurement_status",
            )
        self.procurement_status = target

    def assign_contract(self, contract: Contract) -> None:
        """Associa o item a um contrato garantindo exclusividade e casamento único.

        Raises:
            DomainIntegrityError: Se o contrato pertencer a outro casamento.
            BusinessRuleViolation: Se o item já estiver vinculado a uma despesa avulsa.
        """
        if self.wedding_id and contract.wedding_id != self.wedding_id:
            raise DomainIntegrityError(
                detail="O contrato informado não pertence ao casamento deste item.",
                code="item_contract_wedding_mismatch",
            )
        if self.expense_id is not None:
            raise BusinessRuleViolation(
                detail=(
                    f"O item '{self.name}' já está vinculado a uma despesa avulsa. "
                    "Desvincule a despesa antes de associar um contrato."
                ),
                code="item_already_linked_to_expense",
            )
        self.contract = contract
        # Canonicidade: quando há contrato, o fornecedor oficial é contract.supplier
        self.supplier = None

    def detach_contract(self) -> None:
        """Remove o vínculo do item com seu contrato."""
        self.contract = None

    def assign_expense(self, expense: Expense) -> None:
        """Associa o item a uma despesa avulsa garantindo exclusividade e casamento único.

        Raises:
            DomainIntegrityError: Se a despesa pertencer a outro casamento.
            BusinessRuleViolation: Se o item já estiver vinculado a um contrato.
        """
        if self.wedding_id and expense.wedding_id != self.wedding_id:
            raise DomainIntegrityError(
                detail="A despesa informada não pertence ao casamento deste item.",
                code="item_expense_wedding_mismatch",
            )
        if self.contract_id is not None:
            raise BusinessRuleViolation(
                detail=(
                    f"O item '{self.name}' já está vinculado a um contrato. "
                    "Desvincule o contrato antes de associar uma despesa avulsa."
                ),
                code="item_already_linked_to_contract",
            )
        self.expense = expense

    def detach_expense(self) -> None:
        """Remove o vínculo do item com sua despesa avulsa."""
        self.expense = None

    def can_transition_to(self, target_status: str | AcquisitionStatus) -> bool:
        """Verifica se a transição para o status de aquisição informado é válida."""
        target = str(target_status)
        if self.acquisition_status == target:
            return True
        allowed = self.ALLOWED_TRANSITIONS.get(self.acquisition_status, [])
        return target in allowed

    def transition_to(self, target_status: str | AcquisitionStatus) -> None:
        """Executa a transição de status de aquisição validando as regras do domínio."""
        target = str(target_status)
        if self.acquisition_status == target:
            return
        if self.scope_status == self.ScopeStatus.DISCARDED:
            raise BusinessRuleViolation(
                detail="Não é permitido alterar aquisição de item descartado do escopo.",
                code="supply_item_discarded",
            )

        if not self.can_transition_to(target):
            raise BusinessRuleViolation(
                detail=(
                    f"Não é permitido transitar de '{self.acquisition_status}' "
                    f"para '{target}'."
                ),
                code="item_invalid_status_transition",
            )

        self.acquisition_status = str(target_status)

    def start(self) -> None:
        """Inicia a aquisição/execução do item, transitando para EM ANDAMENTO."""
        self.transition_to(self.AcquisitionStatus.IN_PROGRESS)

    def complete(self) -> None:
        """Conclui a aquisição do item, transitando para CONCLUÍDO."""
        self.transition_to(self.AcquisitionStatus.DONE)

    def reopen(self) -> None:
        """Reabre item concluído, transitando de DONE para IN_PROGRESS."""
        self.transition_to(self.AcquisitionStatus.IN_PROGRESS)

    def revert_to_pending(self) -> None:
        """Reverte o item em andamento de volta para PENDENTE."""
        self.transition_to(self.AcquisitionStatus.PENDING)


# Alias canônico para manter retrocompatibilidade com importações anteriores (ADR-031 / RFC-001)
Item = SupplyItem
