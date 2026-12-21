"""The capabilities must never read the answer key."""

import ast
from pathlib import Path

SRC = Path(__file__).parents[1] / "src" / "earshot"


def imported_names(path):
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            yield from (f"{node.module}.{alias.name}" for alias in node.names)


def test_capabilities_do_not_import_the_truth():
    files = [
        path
        for folder in ("services", "model_calls", "agents")
        for path in (SRC / folder).rglob("*.py")
    ]
    assert len(files) > 14
    leaks = [
        path.name for path in files for name in imported_names(path) if "earshot.truth" in name
    ]
    assert leaks == []
