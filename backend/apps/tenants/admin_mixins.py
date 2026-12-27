"""Mixins para habilitar o Django Admin sem contexto de tenant sob TENANCY_FAIL_CLOSED."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any, cast

from django.contrib import admin
from django.contrib.admin.exceptions import NotRegistered
from django.db import connection, models, transaction
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.template.response import SimpleTemplateResponse

from apps.tenants.context import tenant_bypass


if TYPE_CHECKING:  # pragma: no cover
    from django.contrib.admin.options import BaseModelAdmin, InlineModelAdmin
    from django.contrib.admin.views.main import ChangeList
    from django.db.models.fields.related import RelatedField

    from apps.tenants.models import TenantModel

    _BaseAdminTyping = BaseModelAdmin[Any]
    _ModelAdminTyping = admin.ModelAdmin[Any]
    _InlineAdminTyping = InlineModelAdmin[Any, Any]
else:
    _BaseAdminTyping = object
    _ModelAdminTyping = object
    _InlineAdminTyping = object


@contextmanager
def _admin_tenant_bypass() -> Iterator[None]:
    """Ativa tenant_bypass garantindo bloco transacional em Postgres fora de HTTP."""
    if connection.vendor == "postgresql" and not connection.in_atomic_block:
        with transaction.atomic(), tenant_bypass():
            yield
        return
    with tenant_bypass():
        yield


def _wrap_template_response_render(response: HttpResponse) -> HttpResponse:
    """Garante que a renderização tardia do TemplateResponse ocorra sob tenant_bypass."""
    if isinstance(response, SimpleTemplateResponse) and not response.is_rendered:
        original_render = response.render

        def _render_with_bypass() -> SimpleTemplateResponse:
            # TemplateResponse só é renderizado após o retorno da view no ciclo HTTP.
            with _admin_tenant_bypass():
                return original_render()

        response.render = _render_with_bypass  # type: ignore[method-assign]
    return response


class _UnscopedAdminBaseMixin(_BaseAdminTyping):
    """Base compartilhada para querysets e dropdowns de FK/M2M sem escopo de tenant."""

    def _get_unscoped_queryset(self, request: HttpRequest) -> QuerySet[Any]:
        """Retorna o queryset base utilizando o manager unscoped e ordenação do Admin."""
        if hasattr(self.model, "unscoped"):
            qs = cast("type[TenantModel]", self.model).unscoped.all()
        else:
            qs = cast("QuerySet[Any]", self.model._default_manager.all())
        ordering: Sequence[Any] = self.get_ordering(request)
        if ordering:
            qs = qs.order_by(*ordering)
        return cast("QuerySet[Any]", qs)

    def get_field_queryset(
        self,
        db: str | None,
        db_field: RelatedField[Any, Any],
        request: HttpRequest,
    ) -> QuerySet[Any] | None:
        """Usa o manager unscoped ao ordenar dropdowns de campos relacionados no Admin."""
        with _admin_tenant_bypass():
            related_model = db_field.remote_field.model
            try:
                related_admin = self.admin_site.get_model_admin(related_model)
            except NotRegistered:
                return None
            ordering = related_admin.get_ordering(request)
            if ordering:
                if hasattr(related_model, "unscoped"):
                    return cast(
                        "QuerySet[Any]",
                        cast("type[TenantModel]", related_model)
                        .unscoped.using(db)
                        .order_by(*ordering),
                    )
                return cast(
                    "QuerySet[Any]",
                    related_model._default_manager.using(db).order_by(*ordering),
                )
            return None

    def _apply_unscoped_relation_queryset(
        self,
        db_field: RelatedField[Any, Any],
        request: HttpRequest,
        kwargs: dict[str, Any],
    ) -> None:
        """Injeta queryset unscoped quando nenhum queryset explícito foi fornecido."""
        if "queryset" in kwargs:
            return
        db = kwargs.get("using")
        queryset = self.get_field_queryset(db, db_field, request)
        if queryset is not None:
            kwargs["queryset"] = queryset
        elif hasattr(db_field.remote_field.model, "unscoped"):
            kwargs["queryset"] = (
                cast("type[TenantModel]", db_field.remote_field.model)
                .unscoped.using(db)
                .all()
            )

    def formfield_for_foreignkey(
        self,
        db_field: models.ForeignKey[Any, Any],
        request: HttpRequest,
        **kwargs: Any,
    ) -> Any:
        """Fornece queryset unscoped para seletores de ForeignKey no Admin."""
        with _admin_tenant_bypass():
            self._apply_unscoped_relation_queryset(db_field, request, kwargs)
            return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def formfield_for_manytomany(
        self,
        db_field: models.ManyToManyField[Any, Any],
        request: HttpRequest,
        **kwargs: Any,
    ) -> Any:
        """Fornece queryset unscoped para seletores ManyToMany no Admin."""
        with _admin_tenant_bypass():
            self._apply_unscoped_relation_queryset(db_field, request, kwargs)
            return super().formfield_for_manytomany(db_field, request, **kwargs)


class UnscopedModelAdminMixin(_UnscopedAdminBaseMixin, _ModelAdminTyping):
    """Mixin para ModelAdmins de TenantModel operarem com TENANCY_FAIL_CLOSED=True."""

    def get_queryset(self, request: HttpRequest) -> QuerySet[Any]:
        """Retorna todos os registros do modelo via manager unscoped."""
        return self._get_unscoped_queryset(request)

    def get_object(
        self,
        request: HttpRequest,
        object_id: str,
        from_field: str | None = None,
    ) -> Any:
        """Recupera um objeto específico do modelo no Admin sob tenant_bypass."""
        with _admin_tenant_bypass():
            return super().get_object(request, object_id, from_field=from_field)

    def get_changelist_instance(self, request: HttpRequest) -> ChangeList:
        """Instancia a ChangeList com bypass ativo para filtros e facetas de FK."""
        with _admin_tenant_bypass():
            return super().get_changelist_instance(request)

    def get_search_results(
        self,
        request: HttpRequest,
        queryset: QuerySet[Any],
        search_term: str,
    ) -> tuple[QuerySet[Any], bool]:
        """Executa busca textual e autocomplete sob bypass de tenant."""
        with _admin_tenant_bypass():
            return super().get_search_results(request, queryset, search_term)

    def changelist_view(
        self,
        request: HttpRequest,
        extra_context: dict[str, Any] | None = None,
    ) -> HttpResponse:
        """Executa a listagem do Admin sob tenant_bypass."""
        with _admin_tenant_bypass():
            response = super().changelist_view(request, extra_context=extra_context)
        return _wrap_template_response_render(response)

    def changeform_view(
        self,
        request: HttpRequest,
        object_id: str | None = None,
        form_url: str = "",
        extra_context: dict[str, Any] | None = None,
    ) -> HttpResponse:
        """Executa visualização e submissão de formulário (com inlines) sob tenant_bypass."""
        with _admin_tenant_bypass():
            response = super().changeform_view(
                request,
                object_id=object_id,
                form_url=form_url,
                extra_context=extra_context,
            )
        return _wrap_template_response_render(response)

    def delete_view(
        self,
        request: HttpRequest,
        object_id: str,
        extra_context: dict[str, Any] | None = None,
    ) -> HttpResponse:
        """Executa confirmação e remoção no Admin sob tenant_bypass."""
        with _admin_tenant_bypass():
            response = super().delete_view(
                request, object_id=object_id, extra_context=extra_context
            )
        return _wrap_template_response_render(response)

    def history_view(
        self,
        request: HttpRequest,
        object_id: str,
        extra_context: dict[str, Any] | None = None,
    ) -> HttpResponse:
        """Executa visualização de histórico no Admin sob tenant_bypass."""
        with _admin_tenant_bypass():
            response = super().history_view(
                request, object_id=object_id, extra_context=extra_context
            )
        return _wrap_template_response_render(response)

    def save_model(
        self,
        request: HttpRequest,
        obj: Any,
        form: Any,
        change: Any,
    ) -> None:
        """Persiste o modelo no Admin sob tenant_bypass."""
        with _admin_tenant_bypass():
            super().save_model(request, obj, form, change)

    def delete_model(self, request: HttpRequest, obj: Any) -> None:
        """Remove o modelo no Admin sob tenant_bypass."""
        with _admin_tenant_bypass():
            super().delete_model(request, obj)

    def delete_queryset(self, request: HttpRequest, queryset: QuerySet[Any]) -> None:
        """Remove queryset em massa no Admin sob tenant_bypass."""
        with _admin_tenant_bypass():
            super().delete_queryset(request, queryset)

    def save_formset(
        self,
        request: HttpRequest,
        form: Any,
        formset: Any,
        change: Any,
    ) -> None:
        """Persiste inline formsets no Admin sob tenant_bypass."""
        with _admin_tenant_bypass():
            super().save_formset(request, form, formset, change)


class UnscopedInlineMixin(_UnscopedAdminBaseMixin, _InlineAdminTyping):
    """Mixin para InlineModelAdmins de TenantModel operarem com TENANCY_FAIL_CLOSED=True."""

    def get_queryset(self, request: HttpRequest) -> QuerySet[Any]:
        """Retorna registros do inline via manager unscoped preservando permissões."""
        qs = self._get_unscoped_queryset(request)
        if not self.has_view_or_change_permission(request):
            qs = qs.none()
        return qs

    def get_formset(
        self,
        request: HttpRequest,
        obj: Any = None,
        **kwargs: Any,
    ) -> Any:
        """Constrói o formset do inline sob tenant_bypass."""
        with _admin_tenant_bypass():
            return super().get_formset(request, obj=obj, **kwargs)
