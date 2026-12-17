"""Python AST analyzer: source inventory plus a small set of documented rules.

The analyzer parses source files with :func:`ast.parse`. It never imports, compiles
to bytecode or executes them. It produces two different things:

* **Inventory observations** (imports, classes, functions, parameters, lengths,
  locations). These are descriptive facts, not findings, and are not exported as
  contract records.
* **Findings** from the rules below (``detection_method = "AST_RULE"``):

  ======================  ===============  ==========================  ==========
  finding_type            category         severity                    confidence
  ======================  ===============  ==========================  ==========
  AST-LONG-FUNCTION       MAINTAINABILITY  LOW (51-100 lines),         HIGH
                                           MEDIUM (> 100 lines)
  AST-UNUSED-IMPORT       MAINTAINABILITY  INFO                        MEDIUM
  AST-GLOBAL-STATEMENT    ARCHITECTURE     LOW                         HIGH
  AST-UI-DB-COUPLING      ARCHITECTURE     MEDIUM                      MEDIUM
  ======================  ===============  ==========================  ==========

Known limitations and false positives are documented in ``docs/analyzers.md``.
"""

import ast
from collections import defaultdict
from dataclasses import dataclass, field

from app.analyzers.base import (
    AnalysisTarget,
    AnalyzerError,
    AnalyzerFinding,
    AnalyzerResult,
    SourceFile,
    sorted_findings,
)
from app.models.contract import Confidence, FindingCategory, Severity

ANALYZER_NAME = "ast"
DETECTION_METHOD = "AST_RULE"
RULESET_VERSION = "1.0.0"

LONG_FUNCTION_THRESHOLD = 50  # a function longer than this many lines is reported
VERY_LONG_FUNCTION_THRESHOLD = 100  # above this the severity rises to MEDIUM

# Top-level packages treated as user-interface toolkits and database APIs by the
# UI/database coupling heuristic.
UI_PACKAGES = frozenset({"tkinter", "PyQt5", "PyQt6", "PySide2", "PySide6", "wx", "kivy"})
DB_PACKAGES = frozenset(
    {"sqlite3", "pyodbc", "psycopg", "psycopg2", "pymysql", "mysql", "pymssql",
     "sqlalchemy", "cx_Oracle", "oracledb"}
)  # fmt: skip

_FUNCTION_NODES = (ast.FunctionDef, ast.AsyncFunctionDef)
_COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


# --------------------------------------------------------------------------- inventory
@dataclass(frozen=True)
class ImportObservation:
    module: str  # imported module ("" for relative "from . import x")
    name: str | None  # imported name for "from" imports, else None
    bound_name: str  # name bound in the module namespace
    line: int


@dataclass(frozen=True)
class FunctionObservation:
    qualified_name: str
    line: int
    end_line: int
    length: int
    parameters: tuple[str, ...]
    is_method: bool
    is_async: bool


@dataclass(frozen=True)
class ClassObservation:
    name: str
    line: int
    end_line: int
    bases: tuple[str, ...]
    methods: tuple[str, ...]


@dataclass(frozen=True)
class ModuleInventory:
    source_file: str
    line_count: int
    imports: tuple[ImportObservation, ...]
    classes: tuple[ClassObservation, ...]
    functions: tuple[FunctionObservation, ...]


@dataclass(frozen=True)
class AstAnalyzerResult(AnalyzerResult):
    """AST analyzer outcome, including non-contract inventory observations."""

    inventory: tuple[ModuleInventory, ...] = ()


# --------------------------------------------------------------------------- scopes
def _parameters(node: ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda) -> list[str]:
    args = node.args
    names = [a.arg for a in (*args.posonlyargs, *args.args, *args.kwonlyargs)]
    if args.vararg:
        names.append(args.vararg.arg)
    if args.kwarg:
        names.append(args.kwarg.arg)
    return names


def _bound_import_name(alias: ast.alias, is_from: bool) -> str:
    if alias.asname:
        return alias.asname
    return alias.name if is_from else alias.name.split(".")[0]


def _local_bindings(node: ast.AST) -> tuple[set[str], set[str]]:
    """Return (local names, names declared global) for a function or lambda body.

    Nested function, class, lambda and comprehension bodies are separate scopes and
    are not descended into; only the names they bind in this scope are recorded.
    """
    local: set[str] = set()
    declared_global: set[str] = set()
    if isinstance(node, (*_FUNCTION_NODES, ast.Lambda)):
        local.update(_parameters(node))
    pending: list[ast.AST] = (
        [node.body] if isinstance(node, ast.Lambda) else list(node.body)  # type: ignore[attr-defined]
    )
    while pending:
        current = pending.pop()
        if isinstance(current, (*_FUNCTION_NODES, ast.ClassDef)):
            local.add(current.name)
            pending.extend(current.decorator_list)
            continue
        if isinstance(current, (ast.Lambda, *_COMPREHENSIONS)):
            continue
        if isinstance(current, ast.Global):
            declared_global.update(current.names)
            continue
        if isinstance(current, ast.Name) and isinstance(current.ctx, (ast.Store, ast.Del)):
            local.add(current.id)
        elif isinstance(current, (ast.Import, ast.ImportFrom)):
            is_from = isinstance(current, ast.ImportFrom)
            local.update(_bound_import_name(a, is_from) for a in current.names if a.name != "*")
        elif isinstance(current, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)) and current.name:
            local.add(current.name)
        pending.extend(ast.iter_child_nodes(current))
    return local - declared_global, declared_global


@dataclass
class _Scope:
    kind: str  # "module", "class", "function", "lambda", "comprehension"
    qualified_name: str
    local_names: set[str] = field(default_factory=set)


class _ModuleVisitor(ast.NodeVisitor):
    """Collects inventory, global name usage per function, and rule evidence."""

    def __init__(self) -> None:
        self.scopes: list[_Scope] = [_Scope("module", "")]
        self.imports: list[ImportObservation] = []
        self.classes: list[ClassObservation] = []
        self.functions: list[FunctionObservation] = []
        self.module_loads: set[str] = set()
        self.function_globals: dict[str, set[str]] = defaultdict(set)
        self.global_statements: list[tuple[str, int, tuple[str, ...]]] = []
        self.dunder_all: set[str] = set()

    # ----------------------------------------------------------------- helpers
    def _qualify(self, name: str) -> str:
        parent = self.scopes[-1].qualified_name
        return f"{parent}.{name}" if parent else name

    def _innermost_function(self) -> str | None:
        for scope in reversed(self.scopes):
            if scope.kind == "function":
                return scope.qualified_name
        return None

    def _resolves_to_module(self, name: str) -> bool:
        """Python scoping: enclosing class scopes are skipped for nested scopes."""
        innermost = len(self.scopes) - 1
        for index in range(innermost, -1, -1):
            scope = self.scopes[index]
            if scope.kind == "module":
                return True
            if scope.kind == "class" and index != innermost:
                continue
            if name in scope.local_names:
                return False
        return True

    # ----------------------------------------------------------------- imports
    def _record_imports(self, node: ast.Import | ast.ImportFrom) -> None:
        if self.scopes[-1].kind != "module":
            return
        is_from = isinstance(node, ast.ImportFrom)
        module = (node.module or "") if is_from else ""
        for alias in node.names:
            if alias.name == "*":
                continue
            self.imports.append(
                ImportObservation(
                    module=module if is_from else alias.name,
                    name=alias.name if is_from else None,
                    bound_name=_bound_import_name(alias, is_from),
                    line=node.lineno,
                )
            )

    def visit_Import(self, node: ast.Import) -> None:
        self._record_imports(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        self._record_imports(node)

    # ----------------------------------------------------------------- names
    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, ast.Load) and self._resolves_to_module(node.id):
            self.module_loads.add(node.id)
            function = self._innermost_function()
            if function is not None:
                self.function_globals[function].add(node.id)

    def visit_Assign(self, node: ast.Assign) -> None:
        if self.scopes[-1].kind == "module":
            for target in node.targets:
                if (
                    isinstance(target, ast.Name)
                    and target.id == "__all__"
                    and isinstance(node.value, (ast.List, ast.Tuple))
                ):
                    self.dunder_all.update(
                        element.value
                        for element in node.value.elts
                        if isinstance(element, ast.Constant) and isinstance(element.value, str)
                    )
        self.generic_visit(node)

    # ----------------------------------------------------------------- scopes
    def _visit_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        # Decorators, defaults and annotations are evaluated in the enclosing scope.
        for expression in (*node.decorator_list, *node.args.defaults, *node.args.kw_defaults):
            if expression is not None:
                self.visit(expression)
        qualified_name = self._qualify(node.name)
        end_line = node.end_lineno or node.lineno
        self.functions.append(
            FunctionObservation(
                qualified_name=qualified_name,
                line=node.lineno,
                end_line=end_line,
                length=end_line - node.lineno + 1,
                parameters=tuple(_parameters(node)),
                is_method=self.scopes[-1].kind == "class",
                is_async=isinstance(node, ast.AsyncFunctionDef),
            )
        )
        local_names, _ = _local_bindings(node)
        self.scopes.append(_Scope("function", qualified_name, local_names))
        for statement in node.body:
            self.visit(statement)
        self.scopes.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_function(node)

    def visit_Global(self, node: ast.Global) -> None:
        function = self._innermost_function()
        if function is not None and self.scopes[-1].kind == "function":
            self.global_statements.append((function, node.lineno, tuple(node.names)))

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        for expression in (*node.decorator_list, *node.bases, *(k.value for k in node.keywords)):
            self.visit(expression)
        qualified_name = self._qualify(node.name)
        self.classes.append(
            ClassObservation(
                name=qualified_name,
                line=node.lineno,
                end_line=node.end_lineno or node.lineno,
                bases=tuple(ast.unparse(base) for base in node.bases),
                methods=tuple(
                    child.name for child in node.body if isinstance(child, _FUNCTION_NODES)
                ),
            )
        )
        class_locals = {
            target.id
            for statement in node.body
            for target in ast.walk(statement)
            if isinstance(target, ast.Name) and isinstance(target.ctx, ast.Store)
        } | {
            child.name for child in node.body if isinstance(child, (*_FUNCTION_NODES, ast.ClassDef))
        }
        self.scopes.append(_Scope("class", qualified_name, class_locals))
        for statement in node.body:
            self.visit(statement)
        self.scopes.pop()

    def visit_Lambda(self, node: ast.Lambda) -> None:
        for expression in (*node.args.defaults, *node.args.kw_defaults):
            if expression is not None:
                self.visit(expression)
        local_names, _ = _local_bindings(node)
        self.scopes.append(_Scope("lambda", self.scopes[-1].qualified_name, local_names))
        self.visit(node.body)
        self.scopes.pop()

    def _visit_comprehension(
        self, node: ast.ListComp | ast.SetComp | ast.DictComp | ast.GeneratorExp
    ) -> None:
        # The first iterable is evaluated in the enclosing scope.
        self.visit(node.generators[0].iter)
        targets = {
            name.id
            for generator in node.generators
            for name in ast.walk(generator.target)
            if isinstance(name, ast.Name)
        }
        self.scopes.append(_Scope("comprehension", self.scopes[-1].qualified_name, targets))
        for index, generator in enumerate(node.generators):
            self.visit(generator.target)
            if index:
                self.visit(generator.iter)
            for condition in generator.ifs:
                self.visit(condition)
        if isinstance(node, ast.DictComp):
            self.visit(node.key)
            self.visit(node.value)
        else:
            self.visit(node.elt)
        self.scopes.pop()

    def visit_ListComp(self, node: ast.ListComp) -> None:
        self._visit_comprehension(node)

    def visit_SetComp(self, node: ast.SetComp) -> None:
        self._visit_comprehension(node)

    def visit_DictComp(self, node: ast.DictComp) -> None:
        self._visit_comprehension(node)

    def visit_GeneratorExp(self, node: ast.GeneratorExp) -> None:
        self._visit_comprehension(node)


# --------------------------------------------------------------------------- rules
def _finding(
    source: SourceFile,
    line: int,
    finding_type: str,
    category: FindingCategory,
    severity: Severity,
    confidence: Confidence,
    description: str,
    fingerprint: str,
) -> AnalyzerFinding:
    return AnalyzerFinding(
        category=category,
        finding_type=finding_type,
        severity=severity,
        confidence=confidence,
        source_file=source.relative_path,
        line_number=line,
        description=description,
        detection_method=DETECTION_METHOD,
        fingerprint=fingerprint,
    )


def _long_function_findings(source: SourceFile, visitor: _ModuleVisitor) -> list[AnalyzerFinding]:
    findings = []
    for function in visitor.functions:
        if function.length <= LONG_FUNCTION_THRESHOLD:
            continue
        severity = (
            Severity.MEDIUM if function.length > VERY_LONG_FUNCTION_THRESHOLD else Severity.LOW
        )
        findings.append(
            _finding(
                source,
                function.line,
                "AST-LONG-FUNCTION",
                FindingCategory.MAINTAINABILITY,
                severity,
                Confidence.HIGH,
                f"Function '{function.qualified_name}' spans {function.length} lines "
                f"(lines {function.line}-{function.end_line}); the threshold is "
                f"{LONG_FUNCTION_THRESHOLD}. Long functions are harder to test and change.",
                function.qualified_name,
            )
        )
    return findings


def _unused_import_findings(source: SourceFile, visitor: _ModuleVisitor) -> list[AnalyzerFinding]:
    if source.relative_path.endswith("__init__.py"):
        return []  # package initializers commonly re-export imported names
    findings = []
    for observation in visitor.imports:
        if observation.module == "__future__":
            continue
        if observation.bound_name in visitor.module_loads | visitor.dunder_all:
            continue
        imported = (
            f"'{observation.name}' from '{observation.module}'"
            if observation.name
            else f"module '{observation.module}'"
        )
        findings.append(
            _finding(
                source,
                observation.line,
                "AST-UNUSED-IMPORT",
                FindingCategory.MAINTAINABILITY,
                Severity.INFO,
                Confidence.MEDIUM,
                f"Imported {imported} (bound as '{observation.bound_name}') is never "
                "referenced in this module.",
                observation.bound_name,
            )
        )
    return findings


def _global_statement_findings(
    source: SourceFile, visitor: _ModuleVisitor
) -> list[AnalyzerFinding]:
    return [
        _finding(
            source,
            line,
            "AST-GLOBAL-STATEMENT",
            FindingCategory.ARCHITECTURE,
            Severity.LOW,
            Confidence.HIGH,
            f"Function '{function}' rebinds module-level variable(s) "
            f"{', '.join(repr(name) for name in names)} through a 'global' statement, "
            "creating hidden shared state.",
            f"{function}:{','.join(names)}",
        )
        for function, line, names in visitor.global_statements
    ]


def _ui_db_coupling_findings(source: SourceFile, visitor: _ModuleVisitor) -> list[AnalyzerFinding]:
    package_of = {
        observation.bound_name: observation.module.split(".")[0]
        for observation in visitor.imports
        if observation.module
    }
    lines = {function.qualified_name: function.line for function in visitor.functions}
    findings = []
    for function, names in sorted(visitor.function_globals.items()):
        ui = sorted(name for name in names if package_of.get(name) in UI_PACKAGES)
        db = sorted(name for name in names if package_of.get(name) in DB_PACKAGES)
        if not (ui and db):
            continue
        findings.append(
            _finding(
                source,
                lines[function],
                "AST-UI-DB-COUPLING",
                FindingCategory.ARCHITECTURE,
                Severity.MEDIUM,
                Confidence.MEDIUM,
                f"Function '{function}' uses user-interface APIs ({', '.join(ui)}) and "
                f"database APIs ({', '.join(db)}) directly. Heuristic indicator that "
                "presentation and data access are not separated.",
                function,
            )
        )
    return findings


_RULES = (
    _long_function_findings,
    _unused_import_findings,
    _global_statement_findings,
    _ui_db_coupling_findings,
)


# --------------------------------------------------------------------------- analyzer
def analyze_source(
    source: SourceFile, text: bytes
) -> tuple[ModuleInventory, list[AnalyzerFinding]]:
    """Parse one module's source (never executed) and apply every rule.

    Raises SyntaxError, ValueError or RecursionError for unparseable input.
    """
    tree = ast.parse(text, filename=source.relative_path)
    visitor = _ModuleVisitor()
    visitor.visit(tree)
    inventory = ModuleInventory(
        source_file=source.relative_path,
        line_count=len(text.splitlines()),
        imports=tuple(visitor.imports),
        classes=tuple(visitor.classes),
        functions=tuple(visitor.functions),
    )
    findings = [finding for rule in _RULES for finding in rule(source, visitor)]
    return inventory, findings


class PythonAstAnalyzer:
    """Deterministic Python AST analyzer."""

    name = ANALYZER_NAME

    def version(self) -> str:
        return f"ast-rules-{RULESET_VERSION}"

    def analyze(self, target: AnalysisTarget) -> AstAnalyzerResult:
        inventory: list[ModuleInventory] = []
        findings: list[AnalyzerFinding] = []
        errors: list[AnalyzerError] = []
        for source in target.files:
            try:
                text = source.path.read_bytes()
            except OSError as exc:
                errors.append(
                    AnalyzerError(
                        self.name, f"cannot read file ({exc.strerror})", source.relative_path
                    )
                )
                continue
            try:
                module_inventory, module_findings = analyze_source(source, text)
            except SyntaxError as exc:
                location = f" at line {exc.lineno}" if exc.lineno else ""
                errors.append(
                    AnalyzerError(
                        self.name, f"syntax error{location}: {exc.msg}", source.relative_path
                    )
                )
                continue
            except (ValueError, RecursionError, MemoryError) as exc:
                errors.append(
                    AnalyzerError(
                        self.name, f"cannot parse file ({type(exc).__name__})", source.relative_path
                    )
                )
                continue
            inventory.append(module_inventory)
            findings.extend(module_findings)
        return AstAnalyzerResult(
            analyzer=self.name,
            version=self.version(),
            findings=sorted_findings(findings),
            errors=tuple(errors),
            inventory=tuple(inventory),
        )
