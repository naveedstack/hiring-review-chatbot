"""The core rule: scoring modules never import LLM code (CLAUDE.md, PRD §1)."""

import ast
from pathlib import Path

import pytest

CORE = Path(__file__).resolve().parents[1] / "app" / "core"
PURE_MODULES = ["dates.py", "rules.py", "scoring.py", "ranking.py", "names.py"]
ALLOWED_INTERNAL = {"app.core.rules", "app.core.dates", "app.core.names", "app.core"}
FORBIDDEN_PREFIXES = ("instructor", "openai", "google", "anthropic", "httpx", "requests")


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
            if node.module == "app.core":
                found.update(f"app.core.{a.name}" for a in node.names)
    return found


@pytest.mark.parametrize("module", PURE_MODULES)
def test_pure_modules_do_not_import_llm_code(module):
    for name in _imports(CORE / module):
        assert not name.startswith(FORBIDDEN_PREFIXES), f"{module} imports {name}"
        if name.startswith("app."):
            assert name in ALLOWED_INTERNAL, f"{module} imports {name}"


APP = Path(__file__).resolve().parents[1] / "app"
DB_LIBRARIES = ("sqlmodel", "sqlalchemy")


def test_only_the_db_package_uses_database_libraries():
    """Switching to Postgres must only touch app/db (docs/ASSUMPTIONS.md S1)."""
    for path in APP.rglob("*.py"):
        if "db" in path.relative_to(APP).parts[:1]:
            continue
        for name in _imports(path):
            assert not name.startswith(DB_LIBRARIES), f"{path.relative_to(APP)} imports {name}"


def test_core_never_imports_the_database():
    for path in CORE.glob("*.py"):
        for name in _imports(path):
            assert not name.startswith("app.db"), f"core/{path.name} imports {name}"


AI_SDKS = ("google", "openai", "instructor", "anthropic")


def test_only_llm_module_imports_ai_sdks():
    for path in APP.rglob("*.py"):
        if path == CORE / "llm.py":
            continue
        for name in _imports(path):
            assert not name.startswith(AI_SDKS), f"{path.relative_to(APP)} imports {name}"


def test_schema_has_no_rating_or_personal_detail_fields():
    from app.core.schemas import DutyOut, EducationOut, ExcelOut, JobOut, ResumeExtraction

    banned = {"rating", "points", "score", "total", "rank", "gate", "age", "birth", "gender", "sex", "photo",
              "nationality", "ethnicity", "race", "religion", "marital", "address", "visa", "citizenship"}
    for model in (ResumeExtraction, JobOut, DutyOut, EducationOut, ExcelOut):
        words = {w for f in model.model_fields for w in f.split("_")}
        assert not (words & banned), (model.__name__, words & banned)
