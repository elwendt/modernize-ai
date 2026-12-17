"""Tests for the Python AST analyzer: inventory, rules, scoping and failures."""

import textwrap
from pathlib import Path

import pytest

from app.analyzers.base import AnalysisTarget, SourceFile
from app.analyzers.python_ast import (
    DETECTION_METHOD,
    LONG_FUNCTION_THRESHOLD,
    PythonAstAnalyzer,
    analyze_source,
)
from app.analyzers.sources import discover_python_files
from app.models.contract import Confidence, FindingCategory, Severity

SAMPLE_ROOT = Path(__file__).resolve().parents[2] / "samples" / "legacy_inventory"


def _analyze(code: str, name: str = "module.py"):
    source = SourceFile(path=Path(name), relative_path=name)
    return analyze_source(source, textwrap.dedent(code).encode("utf-8"))


def _types(findings) -> list[tuple[str, int]]:
    return sorted((f.finding_type, f.line_number) for f in findings)


# ----------------------------------------------------------------- inventory
def test_inventory_extracts_imports_classes_functions_and_locations() -> None:
    inventory, _ = _analyze(
        """
        import os.path as osp
        from collections import OrderedDict

        class Store(OrderedDict):
            def add(self, item, *extra, quantity=1, **options):
                return osp.join(item)

        async def fetch(url):
            return url
        """
    )

    assert [(i.module, i.name, i.bound_name, i.line) for i in inventory.imports] == [
        ("os.path", None, "osp", 2),
        ("collections", "OrderedDict", "OrderedDict", 3),
    ]
    assert [(c.name, c.line, c.bases, c.methods) for c in inventory.classes] == [
        ("Store", 5, ("OrderedDict",), ("add",))
    ]
    add, fetch = inventory.functions
    assert (add.qualified_name, add.is_method, add.parameters) == (
        "Store.add",
        True,
        ("self", "item", "quantity", "extra", "options"),
    )
    assert (fetch.qualified_name, fetch.is_async, fetch.line, fetch.end_line, fetch.length) == (
        "fetch",
        True,
        9,
        10,
        2,
    )


# ----------------------------------------------------------------- long function
def _function_with_lines(total: int) -> str:
    body = "\n".join(f"    x{index} = {index}" for index in range(total - 1))
    return f"def work():\n{body}\n"


@pytest.mark.parametrize(
    ("length", "expected"),
    [
        (LONG_FUNCTION_THRESHOLD, None),
        (LONG_FUNCTION_THRESHOLD + 1, Severity.LOW),
        (100, Severity.LOW),
        (101, Severity.MEDIUM),
    ],
)
def test_long_function_threshold(length: int, expected: Severity | None) -> None:
    _, findings = _analyze(_function_with_lines(length))
    long_functions = [f for f in findings if f.finding_type == "AST-LONG-FUNCTION"]

    if expected is None:
        assert long_functions == []
    else:
        (finding,) = long_functions
        assert finding.severity is expected
        assert finding.confidence is Confidence.HIGH
        assert finding.category is FindingCategory.MAINTAINABILITY
        assert f"spans {length} lines" in finding.description


# ----------------------------------------------------------------- unused imports
def test_unused_imports_are_reported() -> None:
    _, findings = _analyze(
        """
        import json
        import os
        from re import M, compile as re_compile

        def load(text):
            return json.loads(text), re_compile("x")
        """
    )

    unused = [f for f in findings if f.finding_type == "AST-UNUSED-IMPORT"]
    assert [(f.fingerprint, f.line_number) for f in unused] == [("os", 3), ("M", 4)]
    assert all(f.severity is Severity.INFO and f.confidence is Confidence.MEDIUM for f in unused)


def test_import_shadowed_by_local_variable_is_still_unused() -> None:
    _, findings = _analyze(
        """
        from os import name

        def show(rows):
            for name in rows:
                print(name)
        """
    )

    assert _types(findings) == [("AST-UNUSED-IMPORT", 2)]


def test_import_used_via_attribute_decorator_default_or_class_body_is_used() -> None:
    _, findings = _analyze(
        """
        import functools
        import math
        import os
        import sys

        @functools.cache
        def f(sep=os.sep):
            return sep

        class C:
            pi = math.pi

        handler = lambda: sys.exit
        """
    )

    assert [f for f in findings if f.finding_type == "AST-UNUSED-IMPORT"] == []


def test_import_used_inside_comprehension_is_used() -> None:
    _, findings = _analyze(
        """
        import math
        values = [math.sqrt(x) for x in range(3)]
        """
    )

    assert findings == []


def test_names_in_dunder_all_and_future_imports_are_not_reported() -> None:
    _, findings = _analyze(
        """
        from __future__ import annotations
        from os import path
        __all__ = ["path"]
        """
    )

    assert findings == []


def test_package_init_files_are_exempt_from_unused_imports() -> None:
    _, findings = _analyze("from .core import Engine\n", name="pkg/__init__.py")

    assert findings == []


# ----------------------------------------------------------------- global statement
def test_global_statement_is_reported_with_names() -> None:
    _, findings = _analyze(
        """
        window = None
        count = 0

        def reset():
            global window, count
            window = count = 0
        """
    )

    (finding,) = findings
    assert finding.finding_type == "AST-GLOBAL-STATEMENT"
    assert finding.line_number == 6
    assert "'window', 'count'" in finding.description
    assert finding.category is FindingCategory.ARCHITECTURE


# ----------------------------------------------------------------- UI / database coupling
def test_ui_db_coupling_requires_both_ui_and_db_usage() -> None:
    _, findings = _analyze(
        """
        import sqlite3
        import tkinter as tk
        from tkinter import messagebox

        def save(value):
            with sqlite3.connect("x.db") as conn:
                conn.execute("INSERT INTO t VALUES (?)", (value,))
            messagebox.showinfo("Saved", value)

        def load():
            return sqlite3.connect("x.db")

        def build():
            return tk.Tk()
        """
    )

    coupling = [f for f in findings if f.finding_type == "AST-UI-DB-COUPLING"]
    assert [(f.fingerprint, f.line_number) for f in coupling] == [("save", 6)]
    assert "messagebox" in coupling[0].description
    assert "sqlite3" in coupling[0].description
    assert coupling[0].confidence is Confidence.MEDIUM


def test_ui_db_coupling_ignores_locally_shadowed_names() -> None:
    _, findings = _analyze(
        """
        import sqlite3
        from tkinter import messagebox

        def save(messagebox):
            return sqlite3.connect("x.db"), messagebox
        """
    )

    assert [f for f in findings if f.finding_type == "AST-UI-DB-COUPLING"] == []


def test_all_findings_use_ast_rule_detection_method() -> None:
    _, findings = _analyze("import os\n" + _function_with_lines(60))

    assert findings
    assert {f.detection_method for f in findings} == {DETECTION_METHOD}


# ----------------------------------------------------------------- failures
@pytest.mark.parametrize(
    ("content", "expected"),
    [
        (b"def broken(:\n    pass\n", "syntax error at line 1"),
        (b"x = 1\x00\n", "syntax error: source code string cannot contain null bytes"),
        (b"\xff\xfe\x00bad", "syntax error"),
    ],
)
def test_unparseable_files_are_reported_as_errors(
    tmp_path: Path, content: bytes, expected: str
) -> None:
    (tmp_path / "good.py").write_text("import os\n", encoding="utf-8")
    (tmp_path / "bad.py").write_bytes(content)
    discovery = discover_python_files(tmp_path)

    result = PythonAstAnalyzer().analyze(AnalysisTarget(tmp_path, discovery.files))

    assert not result.succeeded
    (error,) = result.errors
    assert error.source_file == "bad.py"
    assert expected in error.message
    # The parseable file is still inventoried.
    assert [m.source_file for m in result.inventory] == ["good.py"]


def test_analyzed_code_is_never_executed(tmp_path: Path) -> None:
    marker = tmp_path / "executed.txt"
    (tmp_path / "payload.py").write_text(
        f"from pathlib import Path\nPath({str(marker)!r}).write_text('ran')\n"
        "raise SystemExit('executed')\n",
        encoding="utf-8",
    )
    discovery = discover_python_files(tmp_path)

    result = PythonAstAnalyzer().analyze(AnalysisTarget(tmp_path, discovery.files))

    assert result.succeeded
    assert not marker.exists()


# ----------------------------------------------------------------- bundled sample
def test_bundled_sample_findings_are_stable() -> None:
    discovery = discover_python_files(SAMPLE_ROOT)
    result = PythonAstAnalyzer().analyze(AnalysisTarget(SAMPLE_ROOT.resolve(), discovery.files))

    assert result.succeeded
    assert [(f.finding_type, f.line_number, f.fingerprint) for f in result.findings] == [
        ("AST-UNUSED-IMPORT", 1, "Delete"),
        ("AST-UNUSED-IMPORT", 2, "product"),
        ("AST-UNUSED-IMPORT", 3, "name"),
        ("AST-UNUSED-IMPORT", 5, "M"),
        ("AST-UI-DB-COUPLING", 38, "search_product"),
        ("AST-UI-DB-COUPLING", 75, "insert_data"),
        ("AST-LONG-FUNCTION", 122, "update_product"),
        ("AST-UI-DB-COUPLING", 122, "update_product"),
        ("AST-UI-DB-COUPLING", 184, "delete_product"),
        ("AST-UI-DB-COUPLING", 223, "display_products"),
        ("AST-UI-DB-COUPLING", 272, "display_inventory_value"),
        ("AST-LONG-FUNCTION", 288, "create_widget"),
        ("AST-GLOBAL-STATEMENT", 289, "create_widget:main_window"),
    ]
    assert {f.source_file for f in result.findings} == {"inventory.py"}
    assert len(result.inventory[0].functions) == 9
