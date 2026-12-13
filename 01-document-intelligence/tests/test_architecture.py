"""The hexagon, enforced. import-linter covers layer direction; this covers 'stdlib only'."""

import ast
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1] / "src" / "contract_extraction"


def _imports(path: Path) -> list[tuple[int, str]]:
    tree = ast.parse(path.read_text())
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out += [(0, a.name) for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            out.append((node.level, node.module or ""))
    return out


def _check_pure(layer: str, allowed_relative: set[str]) -> list[str]:
    problems = []
    for path in (PKG / layer).rglob("*.py"):
        for level, module in _imports(path):
            if level == 0:
                top = module.split(".")[0]
                if top not in sys.stdlib_module_names and top != "__future__":
                    problems.append(f"{path.name}: imports third-party '{module}'")
            elif level == 1:
                continue  # same layer
            elif module.split(".")[0] not in allowed_relative:
                problems.append(f"{path.name}: imports '{'.' * level}{module}'")
    return problems


def test_domain_is_stdlib_only_and_self_contained():
    assert _check_pure("domain", allowed_relative=set()) == []


def test_application_depends_only_on_domain_and_stdlib():
    assert _check_pure("application", allowed_relative={"domain"}) == []


def test_lint_imports_contracts_hold():
    from importlinter.cli import lint_imports

    assert lint_imports() == 0
