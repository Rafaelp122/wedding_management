from contextlib import AbstractContextManager, nullcontext
from typing import Any

from django.db import models

from apps.core.models import BaseModel
from apps.tenants.context import (
    get_current_tenant_id,
    is_tenant_bypass_active,
    tenant_context,
)
from apps.tenants.managers import TenantManager


class Company(BaseModel):
    """
    Representa o Tenant (Empresa) do sistema.
    A empresa de cerimonial, assessoria ou o próprio casal em modo self-service.
    """

    name = models.CharField("Nome da Empresa", max_length=255)
    is_active = models.BooleanField("Ativa", default=True)
    slug = models.SlugField(unique=True, help_text="Identificador único na URL")

    class Meta:
        verbose_name = "Empresa"
        verbose_name_plural = "Empresas"
        ordering = ["name"]
        db_table = "companies"

    def clean(self) -> None:
        """Sanitiza o slug para garantir consistência e evitar problemas de URL."""
        super().clean()
        if self.slug:
            self.slug = self.slug.strip().lower()

    def __str__(self) -> str:
        return self.name


class TenantModel(BaseModel):
    """
    Classe base abstrata para todos os modelos que pertencem a um Tenant.
    Garante isolamento automático de dados.
    """

    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        related_name="%(class)s_records",
        verbose_name="Empresa",
    )

    objects = TenantManager()
    unscoped: models.Manager[Any] = models.Manager()

    class Meta:
        abstract = True
        base_manager_name = "unscoped"
        indexes = [
            # Índice composto para otimizar buscas por tenant (para performance)
            models.Index(fields=["company", "uuid"]),
        ]

    def _instance_tenant_scope(
        self, company_id: int | None = None
    ) -> AbstractContextManager[Any]:
        """Ativa o contexto do tenant da instância quando não há contexto ativo."""
        target_id = (
            company_id if company_id is not None else getattr(self, "company_id", None)
        )
        if (
            target_id is not None
            and get_current_tenant_id() is None
            and not is_tenant_bypass_active()
        ):
            return tenant_context(target_id)
        return nullcontext()

    def save(self, *args: Any, skip_clean: bool = False, **kwargs: Any) -> None:
        """Preenche company_id a partir do tenant ativo antes da validação."""
        if (
            getattr(self, "company_id", None) is None
            and not is_tenant_bypass_active()
            and (active_id := get_current_tenant_id()) is not None
        ):
            self.company_id = active_id
        super().save(*args, skip_clean=skip_clean, **kwargs)
