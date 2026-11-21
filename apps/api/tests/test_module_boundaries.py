import ast
from pathlib import Path


def test_business_domains_do_not_import_another_domains_persistence_rows() -> None:
    modules = Path(__file__).resolve().parents[1] / "src/neuroproctor/modules"
    for path in modules.rglob("*.py"):
        if path.name == "serve.py":
            continue
        owner = path.relative_to(modules).parts[0]
        if owner == "demo_university":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module:
                parts = node.module.split(".")
                if (
                    len(parts) >= 3
                    and parts[:2] == ["neuroproctor", "modules"]
                    and parts[2] != owner
                    and parts[2] not in {"demo_university", "invigilators", "identity"}
                ):
                    assert all(
                        not alias.name.endswith("Row")
                        and alias.name not in {"models", "*"}
                        and not alias.name.startswith("SQL")
                        for alias in node.names
                    ), path.name
            if isinstance(node, ast.Import):
                for alias in node.names:
                    parts = alias.name.split(".")
                    if (
                        len(parts) >= 4
                        and parts[:2] == ["neuroproctor", "modules"]
                        and parts[2] != owner
                    ):
                        assert parts[3] not in {"models", "repository"}, path.name
