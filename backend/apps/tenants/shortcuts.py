"""Atalhos multi-tenant implícitos baseados no contexto ativo."""

from uuid import UUID

from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import models

from apps.core.exceptions import ObjectNotFoundError
from apps.tenants.context import get_current_tenant_id, is_tenant_bypass_active


__all__ = [
    "get_object_or_404_scoped",
    "resolve_tenant_resource",
    "validate_current_tenant_ownership",
]


def _get_not_found_detail(model_cls: type[models.Model], detail: str | None) -> str:
    """Constrói mensagem de erro 404 amigável com concordância pelo modelo."""
    if detail:
        return detail

    model_name = getattr(model_cls._meta, "verbose_name", "Recurso")
    name_str = str(model_name).lower()
    suffix = (
        "encontrada"
        if name_str.endswith("a") or name_str.endswith("ão")
        else "encontrado"
    )
    return f"{model_name} não {suffix} ou acesso negado."


def _build_scoped_queryset[ModelT: models.Model](
    model_cls: type[ModelT],
    *,
    select_related: list[str] | None = None,
    prefetch_related: list[str] | None = None,
) -> models.QuerySet[ModelT]:
    """Monta queryset escopado pelo manager padrão do modelo com otimizações opcionais."""
    queryset = model_cls._default_manager.all()

    if select_related:
        queryset = queryset.select_related(*select_related)
    if prefetch_related:
        queryset = queryset.prefetch_related(*prefetch_related)

    return queryset


def _get_scoped_by_lookup[ModelT: models.Model](
    model_cls: type[ModelT],
    *,
    lookup_field: str,
    lookup_value: UUID | str,
    select_related: list[str] | None,
    prefetch_related: list[str] | None,
    detail: str | None,
    code: str,
) -> ModelT:
    """Executa consulta por campo arbitrário convertendo falhas em ObjectNotFoundError."""
    try:
        queryset = _build_scoped_queryset(
            model_cls,
            select_related=select_related,
            prefetch_related=prefetch_related,
        )
        return queryset.get(**{lookup_field: lookup_value})
    except (ObjectDoesNotExist, ValueError, ValidationError) as exc:
        raise ObjectNotFoundError(
            detail=_get_not_found_detail(model_cls, detail),
            code=code,
        ) from exc


def validate_current_tenant_ownership[ModelT: models.Model](
    instance: ModelT,
    *,
    detail: str = "Recurso não encontrado ou acesso negado.",
    code: str = "not_found_or_denied",
) -> ModelT:
    """Valida se uma instância pertence ao tenant ativo no contexto atual.

    Preserva semântica de 404 para evitar vazamento de existência de registros
    de outra empresa e respeita ``tenant_bypass()`` explícito.

    Raises:
        ObjectNotFoundError: Se não houver tenant ativo (sem bypass) ou se a
            instância pertencer a outro tenant.
    """
    if is_tenant_bypass_active():
        return instance

    active_id = get_current_tenant_id()
    if active_id is None or getattr(instance, "company_id", None) != active_id:
        raise ObjectNotFoundError(detail=detail, code=code)
    return instance


def get_object_or_404_scoped[ModelT: models.Model](
    model_cls: type[ModelT],
    uuid: UUID | str,
    *,
    select_related: list[str] | None = None,
    prefetch_related: list[str] | None = None,
    detail: str | None = None,
    code: str = "not_found_or_denied",
) -> ModelT:
    """Busca um objeto pelo UUID dentro do escopo do tenant ativo no contexto.

    Raises:
        ObjectNotFoundError: Se o objeto não existir, pertencer a outro tenant,
            estiver fora de contexto em modo fail-closed ou o UUID for inválido.
    """
    return _get_scoped_by_lookup(
        model_cls,
        lookup_field="uuid",
        lookup_value=uuid,
        select_related=select_related,
        prefetch_related=prefetch_related,
        detail=detail,
        code=code,
    )


def resolve_tenant_resource[ModelT: models.Model](
    model_cls: type[ModelT],
    resource_input: ModelT | UUID | str,
    *,
    lookup_field: str = "uuid",
    select_related: list[str] | None = None,
    prefetch_related: list[str] | None = None,
    detail: str | None = None,
    code: str = "not_found_or_denied",
) -> ModelT:
    """Resolve uma instância ou identificador garantindo isolamento pelo tenant ativo.

    Raises:
        ObjectNotFoundError: Se o recurso não existir, pertencer a outro tenant,
            estiver fora de contexto ou o tipo recebido não puder ser resolvido.
    """
    if isinstance(resource_input, model_cls):
        return validate_current_tenant_ownership(
            resource_input,
            detail=_get_not_found_detail(model_cls, detail),
            code=code,
        )

    if not isinstance(resource_input, UUID | str):
        raise ObjectNotFoundError(
            detail=_get_not_found_detail(model_cls, detail),
            code=code,
        )

    if lookup_field == "uuid":
        return get_object_or_404_scoped(
            model_cls,
            resource_input,
            select_related=select_related,
            prefetch_related=prefetch_related,
            detail=detail,
            code=code,
        )

    return _get_scoped_by_lookup(
        model_cls,
        lookup_field=lookup_field,
        lookup_value=resource_input,
        select_related=select_related,
        prefetch_related=prefetch_related,
        detail=detail,
        code=code,
    )
