"""
Auditoria estática de segurança e isolamento multi-tenant via AST e registro Django.

Analisa o código-fonte de `backend/apps/` para garantir:
1. Nenhum serviço importa ou invoca `django.shortcuts.get_object_or_404`
   (deve utilizar `get_object_or_404_scoped` de `apps.tenants.shortcuts`).
2. Serviços de domínio não declaram parâmetro manual `company` (escopo implícito
   via `tenant_context`, com exceção apenas dos diretórios auth/infra e dos
   crons batch globais explicitamente isentos).
3. Usos de `.unscoped` e `tenant_bypass` ficam restritos à allowlist auditada.
4. Todos os modelos concretos de `TenantModel` aplicam `base_manager_name = "unscoped"`,
   `objects` como `TenantManager` e `unscoped` como `models.Manager`.
"""

import ast
from pathlib import Path

import pytest
from django.apps import apps
from django.db import models

from apps.core.tests.utils import find_service_files
from apps.tenants.managers import TenantManager
from apps.tenants.models import TenantModel


BACKEND_DIR = Path(__file__).resolve().parent.parent.parent.parent
APPS_DIR = BACKEND_DIR / "apps"

EXEMPT_COMPANY_PARAM_PREFIXES: tuple[str, ...] = (
    "apps/users/services/",
    "apps/tenants/services/",
    "apps/core/services/",
)

EXEMPT_COMPANY_PARAM_FUNCTIONS: set[tuple[str, str]] = {
    ("apps/finances/services/installment_service.py", "mark_overdue_installments"),
    ("apps/scheduler/services/events.py", "notify_upcoming_events"),
    ("apps/scheduler/services/tasks.py", "notify_due_tasks"),
}

ALLOWED_UNSCOPED_AND_BYPASS_PREFIXES: tuple[str, ...] = ("apps/tenants/",)

ALLOWED_UNSCOPED_AND_BYPASS_FILES: set[str] = {
    "apps/contracts/managers.py",
    "apps/finances/managers.py",
    "apps/reporting/selectors/summaries/contract.py",
    "apps/reporting/selectors/summaries/wedding.py",
    "apps/finances/services/installment_service.py",
    "apps/scheduler/services/events.py",
    "apps/scheduler/services/tasks.py",
}


def _to_backend_rel_posix(filepath: Path) -> str:
    """Converte um caminho em string POSIX relativa à raiz `backend/`."""
    try:
        return filepath.resolve().relative_to(BACKEND_DIR.resolve()).as_posix()
    except ValueError:
        return filepath.as_posix()


def _find_app_python_files() -> list[Path]:
    """Localiza todos os módulos Python de produção sob `backend/apps/`."""
    ignored_parts = {"tests", "migrations", "__pycache__", ".venv", "venv"}
    files = [
        path
        for path in APPS_DIR.rglob("*.py")
        if not any(part in ignored_parts for part in path.parts)
    ]
    return sorted(files)


def _is_exempt_service_company_param(rel_path: str, func_name: str) -> bool:
    """Verifica se a função de serviço está isenta da proibição do parâmetro `company`."""
    if rel_path.startswith(EXEMPT_COMPANY_PARAM_PREFIXES):
        return True
    return (rel_path, func_name) in EXEMPT_COMPANY_PARAM_FUNCTIONS


def _is_allowlisted_unscoped_or_bypass(rel_path: str) -> bool:
    """Verifica se o módulo pertence à allowlist auditada para `.unscoped`/`tenant_bypass`."""
    if rel_path.startswith(ALLOWED_UNSCOPED_AND_BYPASS_PREFIXES):
        return True
    return rel_path in ALLOWED_UNSCOPED_AND_BYPASS_FILES


def _check_node_for_get_object_or_404(node: ast.AST, filename: str) -> list[str]:
    """Verifica se um nó AST representa importação ou uso de get_object_or_404."""
    violations: list[str] = []

    if isinstance(node, ast.ImportFrom) and node.module == "django.shortcuts":
        for alias in node.names:
            if alias.name == "get_object_or_404":
                violations.append(
                    f"{filename}:{node.lineno} importa "
                    "'django.shortcuts.get_object_or_404'"
                )

    if isinstance(node, ast.Call):
        func = node.func
        if isinstance(func, ast.Name) and func.id == "get_object_or_404":
            violations.append(f"{filename}:{node.lineno} chama 'get_object_or_404()'")
        elif isinstance(func, ast.Attribute) and func.attr == "get_object_or_404":
            violations.append(f"{filename}:{node.lineno} chama '.get_object_or_404()'")

    return violations


def check_service_manual_company_params(tree: ast.AST, rel_path: str) -> list[str]:
    """Detecta funções/métodos públicos em serviços que declaram parâmetro `company`."""
    violations: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if node.name.startswith("_"):
            continue
        if _is_exempt_service_company_param(rel_path, node.name):
            continue

        arg_names = [
            arg.arg
            for arg in (node.args.posonlyargs + node.args.args + node.args.kwonlyargs)
        ]
        if "company" in arg_names:
            violations.append(
                f"{rel_path}:{node.lineno} -> {node.name}({', '.join(arg_names)})"
            )
    return violations


def check_unscoped_and_tenant_bypass_usage(tree: ast.AST, rel_path: str) -> list[str]:
    """Detecta usos de `.unscoped` ou do símbolo exato `tenant_bypass` fora da allowlist."""
    if _is_allowlisted_unscoped_or_bypass(rel_path):
        return []

    violations: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            if node.attr == "unscoped":
                violations.append(
                    f"{rel_path}:{node.lineno} usa '.unscoped' fora da allowlist"
                )
            elif node.attr == "tenant_bypass":
                violations.append(
                    f"{rel_path}:{node.lineno} acessa '.tenant_bypass' fora da allowlist"
                )
        elif isinstance(node, ast.Name) and node.id == "tenant_bypass":
            violations.append(
                f"{rel_path}:{node.lineno} referencia 'tenant_bypass' fora da allowlist"
            )
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name == "tenant_bypass" or alias.asname == "tenant_bypass":
                    violations.append(
                        f"{rel_path}:{node.lineno} importa 'tenant_bypass' fora da allowlist"
                    )
    return violations


@pytest.mark.unit
class TestSecurityAudit:
    """Auditoria estática por AST e validação estrutural dos modelos multi-tenant."""

    @property
    def service_files(self) -> list[Path]:
        """Retorna a lista de caminhos para todos os arquivos de serviço do projeto."""
        return find_service_files()

    def test_services_do_not_use_django_get_object_or_404(self) -> None:
        """Garante que nenhum serviço utiliza django.shortcuts.get_object_or_404."""
        violations: list[str] = []

        for filepath in self.service_files:
            try:
                tree = ast.parse(
                    filepath.read_text(encoding="utf-8"), filename=str(filepath)
                )
            except SyntaxError:
                continue

            for node in ast.walk(tree):
                violations.extend(
                    _check_node_for_get_object_or_404(node, filepath.name)
                )

        assert not violations, (
            "Serviços utilizando django.shortcuts.get_object_or_404 encontrados. "
            "Use get_object_or_404_scoped de apps.tenants.shortcuts para isolamento "
            "por tenant:\n" + "\n".join(violations)
        )

    def test_domain_services_do_not_declare_manual_company_parameter(self) -> None:
        """Garante que serviços de domínio usam escopo implícito sem parâmetro `company`."""
        violations: list[str] = []

        for filepath in self.service_files:
            rel_path = _to_backend_rel_posix(filepath)
            try:
                tree = ast.parse(
                    filepath.read_text(encoding="utf-8"), filename=str(filepath)
                )
            except SyntaxError:
                continue

            violations.extend(check_service_manual_company_params(tree, rel_path))

        assert not violations, (
            "Funções públicas de serviços de domínio declarando parâmetro manual "
            "'company':\n" + "\n".join(violations)
        )

    def test_unscoped_and_tenant_bypass_restricted_to_allowlist(self) -> None:
        """Garante que `.unscoped` e `tenant_bypass` só ocorrem na allowlist auditada."""
        app_files = _find_app_python_files()
        assert app_files, "Nenhum módulo Python encontrado sob backend/apps/."

        violations: list[str] = []
        for filepath in app_files:
            rel_path = _to_backend_rel_posix(filepath)
            try:
                tree = ast.parse(
                    filepath.read_text(encoding="utf-8"), filename=str(filepath)
                )
            except SyntaxError:
                continue

            violations.extend(check_unscoped_and_tenant_bypass_usage(tree, rel_path))

        assert not violations, (
            "Usos de '.unscoped' ou 'tenant_bypass' fora da allowlist auditada:\n"
            + "\n".join(violations)
        )

    def test_all_tenant_models_enforce_unscoped_base_manager(self) -> None:
        """Valida base_manager_name, TenantManager e unscoped em todos os TenantModels."""
        tenant_models = [
            model
            for model in apps.get_models()
            if issubclass(model, TenantModel) and not model._meta.abstract
        ]
        assert tenant_models, "Nenhum modelo concreto de TenantModel encontrado."

        for model in tenant_models:
            assert model._meta.base_manager_name == "unscoped", (
                f"{model.__name__}._meta.base_manager_name deve ser 'unscoped'"
            )
            assert isinstance(model.objects, TenantManager), (
                f"{model.__name__}.objects deve ser instância de TenantManager"
            )
            assert type(model.unscoped) is models.Manager, (
                f"{model.__name__}.unscoped deve ser exatamente models.Manager"
            )

    def test_auditor_detects_forbidden_manual_company_in_domain_service(self) -> None:
        """Valida detecção de parâmetro manual `company` e isenções pontuais."""
        code = """
def create(payload):
    pass

def _private_helper(company, payload):
    pass

def forbidden_method(company, payload):
    pass

async def forbidden_kwonly(*, company, item_id):
    pass

def mark_overdue_installments(company=None, today=None):
    pass
"""
        tree = ast.parse(code)

        regular_violations = check_service_manual_company_params(
            tree, "apps/finances/services/expense_service.py"
        )
        assert len(regular_violations) == 3
        assert any("forbidden_method" in v for v in regular_violations)
        assert any("forbidden_kwonly" in v for v in regular_violations)
        assert any("mark_overdue_installments" in v for v in regular_violations)

        # No arquivo isento apenas para o cron específico, outros métodos seguem auditados
        installment_violations = check_service_manual_company_params(
            tree, "apps/finances/services/installment_service.py"
        )
        assert len(installment_violations) == 2
        assert all("mark_overdue_installments" not in v for v in installment_violations)

        # Diretório de infra/auth é isento
        assert (
            check_service_manual_company_params(
                tree, "apps/users/services/registration_service.py"
            )
            == []
        )

    def test_auditor_detects_unscoped_and_tenant_bypass_outside_allowlist(self) -> None:
        """Valida detecção de `.unscoped` e `tenant_bypass` sem falsos positivos."""
        forbidden_code = """
from apps.tenants.context import (
    is_tenant_bypass_active,
    reset_tenant_bypass,
    set_tenant_bypass,
    tenant_bypass,
)
import apps.tenants.context as ctx

def run():
    if is_tenant_bypass_active():
        return
    token = set_tenant_bypass(False)
    reset_tenant_bypass(token)
    with tenant_bypass():
        pass
    with ctx.tenant_bypass():
        pass
    return Wedding.unscoped.all()
"""
        tree = ast.parse(forbidden_code)
        violations = check_unscoped_and_tenant_bypass_usage(
            tree, "apps/weddings/services.py"
        )

        # Espera: ImportFrom tenant_bypass, Name tenant_bypass, Attribute tenant_bypass, Attribute unscoped
        assert len(violations) == 4
        assert not any("is_tenant_bypass_active" in v for v in violations)
        assert not any("set_tenant_bypass" in v for v in violations)
        assert not any("reset_tenant_bypass" in v for v in violations)

        # Allowlist aceita os mesmos padrões
        assert (
            check_unscoped_and_tenant_bypass_usage(
                tree, "apps/reporting/selectors/summaries/wedding.py"
            )
            == []
        )
        assert (
            check_unscoped_and_tenant_bypass_usage(tree, "apps/tenants/admin_mixins.py")
            == []
        )
