"""Generación determinista de configuración MCP con principio de mínimo privilegio."""

from __future__ import annotations

import json
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from video_pipeline.domain.paths import resolve_workspace_root
from video_pipeline.domain.runtime import REPO_ROOT, resolve_project_dir
from video_pipeline.integrations.artcraft.discovery import (
    resolve_artcraft_cli,
    resolve_artcraft_launcher_mcp,
)
from video_pipeline.integrations.artcraft.registry import (
    ARTCRAFT_APPS,
    get_artcraft_app,
)

VALID_MCP_MODES: tuple[str, ...] = ("apps", "unified")


def _dedupe_paths(paths: Sequence[Path]) -> list[Path]:
    seen: set[str] = set()
    unique: list[Path] = []
    for path in paths:
        resolved = path.expanduser().resolve()
        key = os.path.normcase(str(resolved))
        if key not in seen:
            seen.add(key)
            unique.append(resolved)
    return unique


def resolve_mcp_automation_roots(
    *,
    project: str | None = None,
    workspace_root: str | Path | None = None,
    extra_read_roots: Sequence[str | Path] = (),
    extra_write_roots: Sequence[str | Path] = (),
) -> tuple[list[Path], list[Path]]:
    """
    Calcula directorios de lectura y escritura estrictamente acotados para servidores MCP headless.
    Nunca expone la raíz del disco: limita lectura a `assets/` y el workspace/proyecto,
    y escritura únicamente al proyecto o carpeta de proyectos activa.
    """
    ws_root = resolve_workspace_root(workspace_root).resolve()
    default_projects_dir = (REPO_ROOT / "projects").resolve()
    read_candidates: list[Path] = [REPO_ROOT / "assets"]
    write_candidates: list[Path] = []

    if project:
        if ws_root != default_projects_dir:
            direct = Path(project).expanduser()
            if direct.is_absolute():
                proj_dir = direct.resolve()
            else:
                candidate = (ws_root / direct).resolve()
                if not candidate.is_relative_to(ws_root):
                    raise ValueError(
                        f"Ruta de proyecto inválida (path traversal bloqueado): '{project}'."
                    )
                proj_dir = candidate
        else:
            raw_proj = Path(project).expanduser()
            if not raw_proj.is_absolute() and ".." in raw_proj.parts:
                raise ValueError(
                    f"Ruta de proyecto inválida (path traversal bloqueado): '{project}'."
                )
            proj_dir = resolve_project_dir(project, base_dir=REPO_ROOT)
        read_candidates.append(proj_dir)
        write_candidates.append(proj_dir)
    else:
        read_candidates.append(ws_root)
        write_candidates.append(ws_root)
        if ws_root != default_projects_dir and (ws_root / "assets").is_dir():
            read_candidates.append(ws_root / "assets")

    for raw in extra_read_roots:
        read_candidates.append(Path(raw))
    for raw in extra_write_roots:
        write_candidates.append(Path(raw))

    return _dedupe_paths(read_candidates), _dedupe_paths(write_candidates)


def build_mcp_config(
    *,
    mode: str = "apps",
    apps: Sequence[str] | None = None,
    headless: bool = True,
    project: str | None = None,
    workspace_root: str | Path | None = None,
    extra_read_roots: Sequence[str | Path] = (),
    extra_write_roots: Sequence[str | Path] = (),
    include_missing: bool = False,
) -> dict[str, Any]:
    """
    Construye un diccionario `{"mcpServers": {...}}` listo para clientes MCP estándar.

    - `mode="apps"`: registra un servidor MCP por cada app ArtCraft instalada (o solicitada),
      aplicando los flags reales verificados de cada binario (`--headless`, roots de seguridad).
    - `mode="unified"`: registra el router `craft-ai-mcp --stdio` del ArtCraft Launcher.
    """
    if mode not in VALID_MCP_MODES:
        raise ValueError(f"Modo MCP inválido: '{mode}'. Opciones: {', '.join(VALID_MCP_MODES)}.")

    servers: dict[str, dict[str, Any]] = {}

    if mode == "unified":
        launcher_bin = resolve_artcraft_launcher_mcp()
        if launcher_bin is None:
            raise FileNotFoundError(
                "No se encontró 'craft-ai-mcp' del ArtCraft Launcher. "
                "Usa --mode apps o define ARTCRAFT_MCP_BIN."
            )
        servers["artcraft"] = {
            "command": launcher_bin,
            "args": ["--stdio"],
        }
        return {"mcpServers": servers}

    read_roots, write_roots = resolve_mcp_automation_roots(
        project=project,
        workspace_root=workspace_root,
        extra_read_roots=extra_read_roots,
        extra_write_roots=extra_write_roots,
    )

    target_ids = list(apps) if apps else list(ARTCRAFT_APPS)
    for app_id in target_ids:
        spec = get_artcraft_app(app_id)
        try:
            executable = resolve_artcraft_cli(spec.app_id)
        except FileNotFoundError:
            if include_missing:
                executable = spec.cli_name
            else:
                continue

        args: list[str] = ["mcp"]
        if headless and spec.mcp_supports_headless:
            args.append("--headless")
        if spec.mcp_supports_roots:
            for root in read_roots:
                args.extend(["--automation-read-root", str(root)])
            for root in write_roots:
                args.extend(["--automation-write-root", str(root)])

        servers[spec.app_id] = {
            "command": executable,
            "args": args,
        }

    return {"mcpServers": servers}


def write_mcp_config(config: dict[str, Any], output_path: Path) -> Path:
    """Guarda la configuración MCP en formato JSON legible."""
    target = output_path.expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(config, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return target


__all__ = [
    "VALID_MCP_MODES",
    "build_mcp_config",
    "resolve_mcp_automation_roots",
    "write_mcp_config",
]
