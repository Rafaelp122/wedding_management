"""Habilita PostgreSQL Row-Level Security (RLS) nas 14 tabelas de TenantModel."""

from __future__ import annotations

from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor
from django.db.migrations.state import StateApps


TENANT_TABLES: tuple[str, ...] = (
    "clients",
    "contracts",
    "contract_addendums",
    "finances_budget",
    "finances_budgetcategory",
    "finances_expense",
    "finances_installment",
    "logistics_item",
    "notifications",
    "scheduler_event",
    "scheduler_task",
    "logistics_supplier",
    "weddings_wedding",
    "wedding_participants",
)


def enable_rls(apps: StateApps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    """Ativa e força políticas de isolamento RLS por company_id no PostgreSQL."""
    if schema_editor.connection.vendor != "postgresql":
        return

    for table in TENANT_TABLES:
        quoted = schema_editor.quote_name(table)
        schema_editor.execute(f"ALTER TABLE {quoted} ENABLE ROW LEVEL SECURITY;")
        schema_editor.execute(f"ALTER TABLE {quoted} FORCE ROW LEVEL SECURITY;")
        schema_editor.execute(
            f"DROP POLICY IF EXISTS tenant_isolation_policy ON {quoted};"
        )
        schema_editor.execute(
            f"""
            CREATE POLICY tenant_isolation_policy ON {quoted}
                USING (
                    current_setting('app.tenant_bypass', true) = 'true'
                    OR company_id = NULLIF(current_setting('app.current_tenant_id', true), '')::bigint
                )
                WITH CHECK (
                    current_setting('app.tenant_bypass', true) = 'true'
                    OR company_id = NULLIF(current_setting('app.current_tenant_id', true), '')::bigint
                );
            """
        )


def disable_rls(apps: StateApps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    """Remove políticas e desabilita RLS das tabelas tenant-owned no PostgreSQL."""
    if schema_editor.connection.vendor != "postgresql":
        return

    for table in TENANT_TABLES:
        quoted = schema_editor.quote_name(table)
        schema_editor.execute(
            f"DROP POLICY IF EXISTS tenant_isolation_policy ON {quoted};"
        )
        schema_editor.execute(f"ALTER TABLE {quoted} NO FORCE ROW LEVEL SECURITY;")
        schema_editor.execute(f"ALTER TABLE {quoted} DISABLE ROW LEVEL SECURITY;")


class Migration(migrations.Migration):
    dependencies = [
        ("tenants", "0001_initial"),
        ("clients", "0002_alter_client_options_alter_client_managers_and_more"),
        ("contracts", "0006_alter_contract_options_and_more"),
        (
            "finances",
            "0006_alter_budget_options_alter_budgetcategory_options_and_more",
        ),
        (
            "logistics",
            "0019_alter_supplyitem_options_alter_supplyitem_managers_and_more",
        ),
        ("notifications", "0005_alter_notification_options_and_more"),
        (
            "scheduler",
            "0005_alter_checklistitem_options_alter_event_options_and_more",
        ),
        (
            "suppliers",
            "0002_alter_supplier_options_alter_supplier_managers_and_more",
        ),
        (
            "weddings",
            "0009_alter_wedding_options_alter_weddingclient_options_and_more",
        ),
    ]

    operations = [
        migrations.RunPython(enable_rls, disable_rls),
    ]
