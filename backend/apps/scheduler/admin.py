from django.contrib import admin

from apps.tenants.admin_mixins import UnscopedModelAdminMixin

from .models import Event


# Configuração do modelo Event no painel administrativo do Django
@admin.register(Event)
class EventAdmin(UnscopedModelAdminMixin, admin.ModelAdmin):  # type: ignore[type-arg]
    """Define como o modelo Event será exibido e filtrado no admin."""

    # Campos exibidos na listagem
    list_display = ("id", "title", "start_time", "event_type", "wedding", "company")

    # Campos pesquisáveis
    search_fields = ("title", "description", "location")

    # Filtros laterais
    list_filter = ("event_type", "wedding", "company", "start_time")

    # Exibe hierarquia de datas no topo da página
    date_hierarchy = "start_time"
