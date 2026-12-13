"""Auditoria de termos de IA proibidos no código-fonte Python."""

import re
from pathlib import Path

import pytest


FORBIDDEN_AI_TERMS: list[str] = [
    "bolt",
    "jules",
    "copilot",
    "chatgpt",
    "codeium",
    "ai generated",
]

FORBIDDEN_AI_PATTERNS: list[re.Pattern[str]] = [
    re.compile(rf"\b{re.escape(t)}\b", re.IGNORECASE) for t in FORBIDDEN_AI_TERMS
]


def _find_all_python_files() -> list[Path]:
    """Retorna todos os arquivos Python da aplicação apps/."""
    apps_dir = Path(__file__).resolve().parent.parent.parent
    python_files: list[Path] = []

    for path in apps_dir.glob("**/*.py"):
        if "__pycache__" in path.parts or ".venv" in path.parts:
            continue
        python_files.append(path)

    return sorted(python_files)


@pytest.mark.unit
class TestCommentingStandards:
    """Auditoria contra referências proibidas a ferramentas de IA."""

    def test_no_forbidden_ai_terms_in_codebase(self) -> None:
        """Garante ausência de marcas ou menções a ferramentas de IA em apps/."""
        python_files = _find_all_python_files()
        assert len(python_files) > 0, "Nenhum arquivo Python encontrado em apps/."

        found_terms: list[str] = []
        root_dir = Path(__file__).resolve().parent.parent.parent.parent
        current_file = Path(__file__).resolve()

        for file_path in python_files:
            if file_path.resolve() == current_file:
                continue

            lines = file_path.read_text(encoding="utf-8").splitlines()
            rel_path = file_path.relative_to(root_dir)

            for line_idx, line in enumerate(lines, start=1):
                for term, pattern in zip(
                    FORBIDDEN_AI_TERMS, FORBIDDEN_AI_PATTERNS, strict=True
                ):
                    if pattern.search(line):
                        msg = (
                            f"Termo proibido '{term}' em {rel_path}:{line_idx}: "
                            f"'{line.strip()}'"
                        )
                        found_terms.append(msg)

        assert not found_terms, (
            "Termos de IA proibidos foram encontrados no código fonte:\n"
            + "\n".join(found_terms)
        )
