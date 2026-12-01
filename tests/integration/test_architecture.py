"""Tests de gobernanza arquitectónica para prevenir regresiones estructurales."""

from __future__ import annotations

import ast
from pathlib import Path

from video_pipeline.domain.runtime import REPO_ROOT

SRC_PKG = REPO_ROOT / "src" / "video_pipeline"


def _iter_pkg_python_files() -> list[Path]:
    return sorted(SRC_PKG.rglob("*.py"))


def test_no_argparse_outside_cli() -> None:
    offenders: list[str] = []
    for py_file in _iter_pkg_python_files():
        rel = py_file.relative_to(SRC_PKG).as_posix()
        if rel.startswith("cli/"):
            continue
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Import)
                and any(a.name == "argparse" for a in node.names)
                or isinstance(node, ast.ImportFrom)
                and node.module == "argparse"
            ):
                offenders.append(rel)
    assert not offenders, f"Módulos fuera de cli/ importando argparse: {offenders}"


def test_no_sys_exit_outside_cli() -> None:
    offenders: list[str] = []
    for py_file in _iter_pkg_python_files():
        rel = py_file.relative_to(SRC_PKG).as_posix()
        if rel.startswith("cli/"):
            continue
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "sys"
                and node.func.attr == "exit"
            ):
                offenders.append(f"{rel}:{node.lineno}")
    assert not offenders, (
        f"Módulos de librería fuera de cli/ invocando sys.exit() (usa excepciones tipadas): {offenders}"
    )


def test_no_legacy_core_imports() -> None:
    offenders: list[str] = []
    for root in (SRC_PKG, REPO_ROOT / "tests"):
        for py_file in sorted(root.rglob("*.py")):
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name == "core" or alias.name.startswith("core."):
                            offenders.append(
                                f"{py_file.relative_to(REPO_ROOT).as_posix()}:{node.lineno}"
                            )
                elif isinstance(node, ast.ImportFrom):
                    mod = node.module or ""
                    if mod == "core" or mod.startswith("core."):
                        offenders.append(
                            f"{py_file.relative_to(REPO_ROOT).as_posix()}:{node.lineno}"
                        )
    assert not offenders, f"Imports legacy hacia core/ detectados: {offenders}"


def test_no_python_files_in_assets() -> None:
    py_files = [
        p.relative_to(REPO_ROOT).as_posix() for p in sorted((REPO_ROOT / "assets").rglob("*.py"))
    ]
    assert not py_files, f"assets/ debe contener solo media estática, no código Python: {py_files}"


def test_no_hardcoded_parent_chains_for_repo_root() -> None:
    offenders: list[str] = []
    for py_file in _iter_pkg_python_files():
        text = py_file.read_text(encoding="utf-8")
        if "Path(__file__).resolve().parent.parent" in text:
            offenders.append(py_file.relative_to(REPO_ROOT).as_posix())
    assert not offenders, (
        f"Usa domain.runtime.REPO_ROOT en lugar de .parent.parent manual: {offenders}"
    )


def test_no_circular_imports_in_package() -> None:
    """Verifica con DFS que el grafo de imports top-level entre subpaquetes sea acíclico."""
    all_modules: dict[str, Path] = {}
    for py_file in _iter_pkg_python_files():
        rel_parts = py_file.relative_to(SRC_PKG).with_suffix("").parts
        if rel_parts[-1] == "__init__":
            mod_name = ".".join(("video_pipeline", *rel_parts[:-1]))
        else:
            mod_name = ".".join(("video_pipeline", *rel_parts))
        all_modules[mod_name] = py_file

    graph: dict[str, set[str]] = {}
    for mod_name, py_file in all_modules.items():
        deps: set[str] = set()
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith("video_pipeline."):
                        deps.add(alias.name)
            elif (
                isinstance(node, ast.ImportFrom)
                and node.module
                and node.module.startswith("video_pipeline")
            ):
                for alias in node.names:
                    submod = f"{node.module}.{alias.name}"
                    if submod in all_modules:
                        deps.add(submod)
                    else:
                        deps.add(node.module)
        graph[mod_name] = deps

    visited: set[str] = set()
    stack: set[str] = set()
    cycles: list[list[str]] = []

    def dfs(node: str, path: list[str]) -> None:
        visited.add(node)
        stack.add(node)
        for nxt in sorted(graph.get(node, ())):
            if nxt not in graph:
                continue
            if nxt in stack:
                idx = path.index(nxt)
                cycles.append([*path[idx:], nxt])
            elif nxt not in visited:
                dfs(nxt, [*path, nxt])
        stack.remove(node)

    for mod in sorted(graph):
        if mod not in visited:
            dfs(mod, [mod])

    assert not cycles, f"Dependencias circulares detectadas en video_pipeline: {cycles}"
