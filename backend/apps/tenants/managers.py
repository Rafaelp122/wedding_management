from __future__ import annotations

from collections.abc import Collection, Iterable
from typing import TYPE_CHECKING, Any, ClassVar, Self, TypeVar, cast

from django.conf import settings
from django.db import models

from apps.tenants.context import get_current_tenant_id, is_tenant_bypass_active


if TYPE_CHECKING:
    from apps.tenants.models import Company

_ModelT = TypeVar("_ModelT", bound=models.Model)


class TenantQuerySet(models.QuerySet[_ModelT]):
    """QuerySet base para isolamento de dados por Tenant (Company)."""

    def for_tenant(self, company: Company) -> Self:
        """Filtra os registros estritamente pela empresa fornecida."""
        return self.filter(company=company)

    def bulk_create(
        self,
        objs: Iterable[_ModelT],
        batch_size: int | None = None,
        ignore_conflicts: bool = False,
        update_conflicts: bool = False,
        update_fields: Collection[str] | None = None,
        unique_fields: Collection[str] | None = None,
    ) -> list[_ModelT]:
        """Preenche company_id automaticamente a partir do tenant ativo quando omitido."""
        objs_list = list(objs)
        active_id = get_current_tenant_id()
        if active_id is not None and not is_tenant_bypass_active():
            for obj in objs_list:
                if getattr(obj, "company_id", None) is None:
                    obj.company_id = active_id  # type: ignore[attr-defined]
        return super().bulk_create(
            objs_list,
            batch_size=batch_size,
            ignore_conflicts=ignore_conflicts,
            update_conflicts=update_conflicts,
            update_fields=update_fields,
            unique_fields=unique_fields,
        )


class WeddingOwnedQuerySet(TenantQuerySet[_ModelT]):
    """QuerySet base para modelos vinculados a um casamento específico."""

    def for_wedding(self, wedding: Any = None) -> Self:
        """Filtra os registros pertencentes a um casamento (instância, UUID ou ID)."""
        if not wedding:
            return self
        if hasattr(wedding, "_meta"):
            return self.filter(wedding=wedding)
        if hasattr(wedding, "uuid"):
            return self.filter(wedding__uuid=wedding.uuid)
        if isinstance(wedding, int):
            return self.filter(wedding_id=wedding)
        return self.filter(wedding__uuid=wedding)


class TenantManager(models.Manager[_ModelT]):
    """Manager padrão para modelos vinculados a um Tenant."""

    _queryset_class: ClassVar[type[TenantQuerySet[Any]]] = TenantQuerySet

    def _raw_queryset(self) -> TenantQuerySet[_ModelT]:
        return cast(TenantQuerySet[_ModelT], super().get_queryset())

    def get_queryset(self) -> TenantQuerySet[_ModelT]:
        qs = self._raw_queryset()
        if is_tenant_bypass_active():
            return qs
        active_id = get_current_tenant_id()
        if active_id is not None:
            return qs.filter(company_id=active_id)
        if getattr(settings, "TENANCY_FAIL_CLOSED", False):
            return qs.none()
        return qs

    def for_tenant(self, company: Company) -> TenantQuerySet[_ModelT]:
        active_id = get_current_tenant_id()
        if active_id is not None and not is_tenant_bypass_active():
            if active_id != company.id:
                return self._raw_queryset().none()
            return self.get_queryset()
        return self._raw_queryset().for_tenant(company)
