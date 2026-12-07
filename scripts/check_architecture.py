"""AST-based architecture and dependency checker for weingaerten_core and weingaerten_web.

Checks without executing application code:
- Required first-party package roots exist and are non-empty (excluding vendor/__pycache__).
- Resolves absolute and relative `import` / `from ... import ...` targets, plus literal
  `importlib.import_module(...)` and `__import__(...)` calls (including module/function aliases).
- Flags unresolved first-party imports and unapproved computed (non-literal) dynamic imports.
  Note: indirect reflection such as `getattr(importlib, ...)` or `exec(...)` is not statically tracked.
- Builds a combined cross-package directed graph and detects all import cycles (Tarjan SCC).
- Enforces layer rules:
  * Core must never import web.
  * Web may only access core through the public boundary `weingaerten_core` from
    `weingaerten_web.core_client`.
  * Core layer rules (starting policy from Architektur-Exposé + narrow approved exceptions).

Usage:
    python scripts/check_architecture.py
    python scripts/check_architecture.py --code-dir <path>
"""
import argparse
import ast
import os
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Set, Tuple

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(SCRIPTS_DIR)
DEFAULT_CODE_DIR = os.path.join(PROJECT_DIR, "code")

FIRST_PARTY_PACKAGES: Tuple[str, ...] = ("weingaerten_core", "weingaerten_web")
SKIP_DIRS: Set[str] = {"vendor", "__pycache__"}

# Core subpackage layer prohibitions: source_layer -> forbidden target layers
FORBIDDEN_CORE_LAYERS: Dict[str, Set[str]] = {
    "geometry": {"compute", "editing", "ifc", "model", "queries", "validation"},
    "model": {"compute", "editing", "ifc", "queries", "validation"},
    "validation": {"editing", "ifc", "queries"},
    "compute": {"editing", "ifc", "queries"},
    "queries": {"editing", "ifc"},
    "ifc": {"editing", "queries"},
}

# Narrow, explicitly approved module-to-module exceptions with documented rationale
APPROVED_EDGE_EXCEPTIONS: Dict[Tuple[str, str], str] = {
    (
        "weingaerten_core.model.model_cache",
        "weingaerten_core.compute.model_computer",
    ): "ModelCache.load_and_compute orchestrates loading and computing the cached model atomically.",
    (
        "weingaerten_core.ifc.ifc_importer",
        "weingaerten_core.editing.json_file_writer",
    ): "Reuses shared atomic JSON persistence helper instead of duplicating file-writing logic.",
    (
        "weingaerten_core.ifc.ifc_version_store",
        "weingaerten_core.editing.json_file_writer",
    ): "Reuses shared atomic JSON persistence helper for IFC version metadata.",
    (
        "weingaerten_core.ifc.ifc_completeness",
        "weingaerten_core.queries.bill_of_materials",
    ): "IFC completeness audit compares against canonical BOM query totals.",
    (
        "weingaerten_core.ifc.ifc_completeness",
        "weingaerten_core.queries.element_counter",
    ): "IFC completeness audit compares against canonical element counts.",
    (
        "weingaerten_core.ifc.ifc_completeness",
        "weingaerten_core.queries.house_summary",
    ): "IFC completeness audit compares against canonical house summary output.",
    (
        "weingaerten_core.ifc.ifc_exporter",
        "weingaerten_core.queries.element_counter",
    ): "IFC exporter records element counts using the canonical counter.",
    (
        "weingaerten_core.ifc.ifc_importer",
        "weingaerten_core.queries.element_counter",
    ): "IFC importer reports imported element counts using the canonical counter.",
}

# Allowed web -> core public boundary edges
ALLOWED_WEB_TO_CORE_EDGES: Set[Tuple[str, str]] = {
    ("weingaerten_web.core_client", "weingaerten_core"),
}

# Narrow approved non-literal dynamic imports: module -> rationale
APPROVED_COMPUTED_DYNAMIC_IMPORTS: Dict[str, str] = {
    "weingaerten_web.doc.project_facts": (
        "Loads __version__ only for packages listed in VENDORED (pygments), not first-party modules."
    ),
}


@dataclass
class ModuleInfo:
    """Discovered first-party Python module."""

    name: str
    path: str
    is_package: bool


@dataclass
class DynamicImportIssue:
    """Computed (non-literal) dynamic import encountered in AST."""

    module: str
    lineno: int
    call_repr: str


@dataclass
class AnalysisResult:
    """Complete result of checking a code directory."""

    modules: Dict[str, ModuleInfo] = field(default_factory=dict)
    edges: Dict[str, Set[str]] = field(default_factory=lambda: defaultdict(set))
    violations: List[str] = field(default_factory=list)
    approved_used: List[str] = field(default_factory=list)
    cycles: List[List[str]] = field(default_factory=list)
    unresolved: List[str] = field(default_factory=list)
    dynamic_issues: List[DynamicImportIssue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """Return True when no violations, cycles, unresolved imports or unapproved dynamic imports exist."""
        return not (self.violations or self.cycles or self.unresolved or self.dynamic_issues)


def discover_modules(code_dir: str, packages: Sequence[str] = FIRST_PARTY_PACKAGES) -> Tuple[Dict[str, ModuleInfo], List[str]]:
    """Discover all first-party Python modules under code_dir, skipping vendor and __pycache__."""
    modules: Dict[str, ModuleInfo] = {}
    errors: List[str] = []
    if not os.path.isdir(code_dir):
        return modules, [f"Code directory does not exist: {code_dir}"]

    for pkg in packages:
        pkg_dir = os.path.join(code_dir, pkg)
        if not os.path.isdir(pkg_dir):
            errors.append(f"Missing required package directory: {pkg} ({pkg_dir})")
            continue
        pkg_count = 0
        for root, dirs, files in os.walk(pkg_dir):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for fn in sorted(files):
                if not fn.endswith(".py"):
                    continue
                path = os.path.join(root, fn)
                rel = os.path.relpath(path, code_dir)[:-3].replace(os.sep, ".")
                if rel.endswith(".__init__"):
                    mod_name = rel[:-9]
                    is_pkg = True
                else:
                    mod_name = rel
                    is_pkg = False
                modules[mod_name] = ModuleInfo(name=mod_name, path=path, is_package=is_pkg)
                pkg_count += 1
        if pkg_count == 0:
            errors.append(f"Required package is empty (no .py files): {pkg} ({pkg_dir})")
    return modules, errors


def _resolve_relative_base(mod: ModuleInfo, level: int, target_module: Optional[str]) -> Optional[str]:
    """Resolve a relative import's base module name, or None if it escapes the top-level package."""
    parts = mod.name.split(".")
    pkg_parts = parts if mod.is_package else parts[:-1]
    if level < 1 or level > len(pkg_parts):
        return None
    prefix = pkg_parts[: len(pkg_parts) - (level - 1)]
    if target_module:
        return ".".join(prefix + target_module.split("."))
    return ".".join(prefix)


def _extract_module_imports(
    mod: ModuleInfo,
    modules: Dict[str, ModuleInfo],
    packages: Set[str],
) -> Tuple[Set[str], List[str], List[DynamicImportIssue]]:
    """Parse one module AST and return (resolved_targets, unresolved_msgs, computed_dynamic_issues)."""
    targets: Set[str] = set()
    unresolved: List[str] = []
    dynamic_issues: List[DynamicImportIssue] = []

    with open(mod.path, "r", encoding="utf-8") as handle:
        source = handle.read()
    tree = ast.parse(source, filename=mod.path)

    # Track aliases for importlib / importlib.import_module / __import__
    importlib_aliases: Set[str] = set()
    import_module_aliases: Set[str] = set()
    dunder_import_aliases: Set[str] = {"__import__"}

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                bound = alias.asname or alias.name.split(".")[0]
                if alias.name == "importlib":
                    importlib_aliases.add(bound)
                elif alias.name == "builtins":
                    # builtins.__import__ handled below via attribute check
                    pass
                top = alias.name.split(".")[0]
                if top in packages:
                    if alias.name in modules:
                        targets.add(alias.name)
                    else:
                        unresolved.append(f"{mod.name}:{node.lineno} unresolved import '{alias.name}'")

        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module == "importlib":
                for alias in node.names:
                    if alias.name == "import_module":
                        import_module_aliases.add(alias.asname or alias.name)
            if node.level == 0 and node.module == "builtins":
                for alias in node.names:
                    if alias.name == "__import__":
                        dunder_import_aliases.add(alias.asname or alias.name)

            if node.level > 0:
                base = _resolve_relative_base(mod, node.level, node.module)
                if base is None:
                    unresolved.append(
                        f"{mod.name}:{node.lineno} relative import escapes package root (level={node.level}, module={node.module!r})"
                    )
                    continue
                if base.split(".")[0] not in packages:
                    continue
                if base not in modules:
                    unresolved.append(f"{mod.name}:{node.lineno} unresolved relative import base '{base}'")
                    continue
                for alias in node.names:
                    if alias.name == "*":
                        targets.add(base)
                        continue
                    candidate = f"{base}.{alias.name}"
                    if candidate in modules:
                        targets.add(candidate)
                    elif node.module is None:
                        # `from . import missing_mod` where missing_mod is not a known submodule
                        # Only valid if base is a package exporting a symbol, otherwise suspicious.
                        # Check if base is a package; if target is not a module, link to base.
                        targets.add(base)
                    else:
                        targets.add(base)
            elif node.module and node.module.split(".")[0] in packages:
                base = node.module
                if base not in modules:
                    unresolved.append(f"{mod.name}:{node.lineno} unresolved import base '{base}'")
                    continue
                for alias in node.names:
                    if alias.name == "*":
                        targets.add(base)
                        continue
                    candidate = f"{base}.{alias.name}"
                    targets.add(candidate if candidate in modules else base)

    # Second pass for dynamic import calls
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        is_dyn = False
        fn = node.func
        if isinstance(fn, ast.Name) and (fn.id in import_module_aliases or fn.id in dunder_import_aliases):
            is_dyn = True
        elif isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name):
            if fn.value.id in importlib_aliases and fn.attr == "import_module":
                is_dyn = True
            elif fn.value.id == "builtins" and fn.attr == "__import__":
                is_dyn = True
        if not is_dyn:
            continue

        arg0 = node.args[0] if node.args else None
        if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
            lit_name = arg0.value
            # Handle relative literal import_module('.sub', package=...) if present
            if lit_name.startswith("."):
                dynamic_issues.append(DynamicImportIssue(mod.name, node.lineno, ast.unparse(node)))
                continue
            if lit_name.split(".")[0] in packages:
                if lit_name in modules:
                    targets.add(lit_name)
                else:
                    unresolved.append(f"{mod.name}:{node.lineno} unresolved dynamic import '{lit_name}'")
        else:
            dynamic_issues.append(DynamicImportIssue(mod.name, node.lineno, ast.unparse(node)))

    return targets, unresolved, dynamic_issues


def find_cycles(modules: Sequence[str], edges: Dict[str, Set[str]]) -> List[List[str]]:
    """Return strongly connected components representing cycles (size > 1 or self-loop)."""
    index_counter = [0]
    stack: List[str] = []
    on_stack: Set[str] = set()
    indices: Dict[str, int] = {}
    lowlink: Dict[str, int] = {}
    cycles: List[List[str]] = []
    mod_set = set(modules)

    def strongconnect(node: str) -> None:
        indices[node] = lowlink[node] = index_counter[0]
        index_counter[0] += 1
        stack.append(node)
        on_stack.add(node)

        for target in sorted(edges.get(node, ())):
            if target not in mod_set:
                continue
            if target not in indices:
                strongconnect(target)
                lowlink[node] = min(lowlink[node], lowlink[target])
            elif target in on_stack:
                lowlink[node] = min(lowlink[node], indices[target])

        if lowlink[node] == indices[node]:
            component: List[str] = []
            while True:
                member = stack.pop()
                on_stack.remove(member)
                component.append(member)
                if member == node:
                    break
            if len(component) > 1 or node in edges.get(node, ()):
                cycles.append(sorted(component))

    for mod in sorted(modules):
        if mod not in indices:
            strongconnect(mod)
    return cycles


def _core_layer(module_name: str) -> str:
    """Return the top-level subpackage layer of a weingaerten_core module, or '<root>'."""
    parts = module_name.split(".")
    if len(parts) >= 3:
        return parts[1]
    return "<root>"


def check_architecture(
    code_dir: str = DEFAULT_CODE_DIR,
    packages: Sequence[str] = FIRST_PARTY_PACKAGES,
    approved_edges: Optional[Dict[Tuple[str, str], str]] = None,
    approved_dynamic: Optional[Dict[str, str]] = None,
) -> AnalysisResult:
    """Run the full architecture dependency check on code_dir."""
    result = AnalysisResult()
    approved_edges_map = APPROVED_EDGE_EXCEPTIONS if approved_edges is None else approved_edges
    approved_dyn_map = APPROVED_COMPUTED_DYNAMIC_IMPORTS if approved_dynamic is None else approved_dynamic

    modules, disc_errors = discover_modules(code_dir, packages)
    result.modules = modules
    result.violations.extend(disc_errors)
    if disc_errors and not modules:
        return result

    pkg_set = set(packages)
    for mod_name in sorted(modules):
        mod = modules[mod_name]
        try:
            targets, unresolved, dyn_issues = _extract_module_imports(mod, modules, pkg_set)
        except SyntaxError as exc:
            result.violations.append(f"{mod_name}:{exc.lineno} syntax error: {exc.msg}")
            continue
        result.edges[mod_name].update(targets)
        result.unresolved.extend(unresolved)
        for issue in dyn_issues:
            if issue.module in approved_dyn_map:
                result.approved_used.append(
                    f"approved computed dynamic import: {issue.module}:{issue.lineno} ({issue.call_repr})"
                )
            else:
                result.dynamic_issues.append(issue)

    result.cycles = find_cycles(list(modules.keys()), result.edges)

    for src in sorted(result.edges):
        src_pkg = src.split(".")[0]
        for dst in sorted(result.edges[src]):
            dst_pkg = dst.split(".")[0]

            # 1. Core must never depend on Web
            if src_pkg == "weingaerten_core" and dst_pkg == "weingaerten_web":
                result.violations.append(f"forbidden core->web import: {src} -> {dst}")
                continue

            # 2. Web may only access Core through the public boundary
            if src_pkg == "weingaerten_web" and dst_pkg == "weingaerten_core":
                if (src, dst) not in ALLOWED_WEB_TO_CORE_EDGES:
                    result.violations.append(
                        f"forbidden web->core import (must use weingaerten_web.core_client -> weingaerten_core): {src} -> {dst}"
                    )
                continue

            # 3. Core internal layer rules
            if src_pkg == "weingaerten_core" and dst_pkg == "weingaerten_core":
                src_layer = _core_layer(src)
                dst_layer = _core_layer(dst)
                if src_layer == dst_layer:
                    continue
                forbidden = FORBIDDEN_CORE_LAYERS.get(src_layer, set())
                if dst_layer in forbidden:
                    if (src, dst) in approved_edges_map:
                        result.approved_used.append(
                            f"approved layer exception: {src} -> {dst} ({approved_edges_map[(src, dst)]})"
                        )
                    else:
                        result.violations.append(
                            f"forbidden layer import ({src_layer} -> {dst_layer}): {src} -> {dst}"
                        )

    return result


def format_report(result: AnalysisResult, verbose: bool = False) -> str:
    """Format a human-readable summary of the architecture check."""
    lines: List[str] = []
    edge_count = sum(len(t) for t in result.edges.values())
    lines.append(
        f"Architecture check: {len(result.modules)} modules, {edge_count} first-party edges, "
        f"{len(result.cycles)} cycles, {len(result.violations)} violations, "
        f"{len(result.unresolved)} unresolved, {len(result.dynamic_issues)} unapproved dynamic imports"
    )
    if result.cycles:
        lines.append("CYCLES:")
        for comp in result.cycles:
            lines.append("  - " + " <-> ".join(comp))
    if result.violations:
        lines.append("VIOLATIONS:")
        for v in result.violations:
            lines.append("  - " + v)
    if result.unresolved:
        lines.append("UNRESOLVED FIRST-PARTY IMPORTS:")
        for u in result.unresolved:
            lines.append("  - " + u)
    if result.dynamic_issues:
        lines.append("UNAPPROVED COMPUTED DYNAMIC IMPORTS:")
        for d in result.dynamic_issues:
            lines.append(f"  - {d.module}:{d.lineno} {d.call_repr}")
    if verbose and result.approved_used:
        lines.append(f"APPROVED EXCEPTIONS USED ({len(result.approved_used)}):")
        for a in sorted(set(result.approved_used)):
            lines.append("  - " + a)
    if result.ok:
        lines.append(f"OK ({len(set(result.approved_used))} approved exceptions active)")
    else:
        lines.append("FAILED")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Check Weingärten package architecture and import rules.")
    parser.add_argument("--code-dir", default=DEFAULT_CODE_DIR, help="Directory containing first-party packages.")
    parser.add_argument("--verbose", action="store_true", help="List active approved exceptions.")
    args = parser.parse_args(argv)

    result = check_architecture(code_dir=args.code_dir)
    print(format_report(result, verbose=args.verbose))
    return 0 if result.ok else 1


if __name__ == "__main__":
    sys.exit(main())
