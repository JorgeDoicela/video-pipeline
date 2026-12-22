"""Diagnóstico del entorno ArtCraft (binarios CLI, versiones y router MCP)."""

from __future__ import annotations

import re
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from video_pipeline.integrations.artcraft.discovery import (
    resolve_artcraft_cli,
    resolve_artcraft_launcher_mcp,
)
from video_pipeline.integrations.artcraft.registry import (
    ARTCRAFT_APPS,
    ArtCraftAppSpec,
    get_artcraft_app,
)

_VERSION_RE = re.compile(r"(\d+\.\d+\.\d+(?:[-+][A-Za-z0-9.]+)?)")
_VERSION_CACHE: dict[tuple[str, int], str | None] = {}


def _parse_cli_version(raw_output: str) -> str | None:
    match = _VERSION_RE.search(raw_output)
    return match.group(1) if match else None


def get_cli_version(app_id: str, *, timeout: int = 10) -> str | None:
    """
    Devuelve la versión del binario CLI cacheada por `(ruta, mtime_ns)`.
    Se invalida automáticamente si el usuario actualiza la app ArtCraft en disco.
    """
    try:
        executable = resolve_artcraft_cli(app_id)
        mtime_ns = Path(executable).stat().st_mtime_ns
    except (FileNotFoundError, OSError):
        return None

    cache_key = (executable, mtime_ns)
    if cache_key in _VERSION_CACHE:
        return _VERSION_CACHE[cache_key]

    try:
        proc = subprocess.run(
            [executable, "--version"],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None

    version = _parse_cli_version(f"{proc.stdout}\n{proc.stderr}") if proc.returncode == 0 else None
    _VERSION_CACHE[cache_key] = version
    return version


@dataclass(frozen=True)
class ArtCraftAppStatus:
    """Estado verificado de una aplicación ArtCraft en el sistema local."""

    app_id: str
    display_name: str
    cli_name: str
    env_var: str
    priority: str
    available: bool
    executable: str | None
    version: str | None
    mcp_supports_headless: bool
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "app_id": self.app_id,
            "display_name": self.display_name,
            "cli_name": self.cli_name,
            "env_var": self.env_var,
            "priority": self.priority,
            "available": self.available,
            "executable": self.executable,
            "version": self.version,
            "mcp_supports_headless": self.mcp_supports_headless,
            "error": self.error,
        }


def inspect_artcraft_app(app_id: str, *, timeout: int = 10) -> ArtCraftAppStatus:
    """Verifica disponibilidad y versión real de un binario ArtCraft CLI."""
    spec: ArtCraftAppSpec = get_artcraft_app(app_id)
    executable: str | None = None
    try:
        executable = resolve_artcraft_cli(spec.app_id)
    except FileNotFoundError as exc:
        return ArtCraftAppStatus(
            app_id=spec.app_id,
            display_name=spec.display_name,
            cli_name=spec.cli_name,
            env_var=spec.env_var,
            priority=spec.priority,
            available=False,
            executable=None,
            version=None,
            mcp_supports_headless=spec.mcp_supports_headless,
            error=str(exc),
        )

    try:
        proc = subprocess.run(
            [executable, "--version"],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return ArtCraftAppStatus(
            app_id=spec.app_id,
            display_name=spec.display_name,
            cli_name=spec.cli_name,
            env_var=spec.env_var,
            priority=spec.priority,
            available=False,
            executable=executable,
            version=None,
            mcp_supports_headless=spec.mcp_supports_headless,
            error=f"Error ejecutando --version: {exc}",
        )

    combined = f"{proc.stdout}\n{proc.stderr}".strip()
    version = _parse_cli_version(combined)
    if proc.returncode != 0:
        return ArtCraftAppStatus(
            app_id=spec.app_id,
            display_name=spec.display_name,
            cli_name=spec.cli_name,
            env_var=spec.env_var,
            priority=spec.priority,
            available=False,
            executable=executable,
            version=version,
            mcp_supports_headless=spec.mcp_supports_headless,
            error=f"Código de salida {proc.returncode}: {combined[:200]}",
        )

    return ArtCraftAppStatus(
        app_id=spec.app_id,
        display_name=spec.display_name,
        cli_name=spec.cli_name,
        env_var=spec.env_var,
        priority=spec.priority,
        available=True,
        executable=executable,
        version=version,
        mcp_supports_headless=spec.mcp_supports_headless,
        error=None,
    )


def check_artcraft_environment(
    apps: Sequence[str] | None = None,
    *,
    timeout: int = 10,
) -> dict[str, Any]:
    """Ejecuta el diagnóstico completo del ecosistema ArtCraft instalado."""
    target_ids = list(apps) if apps else list(ARTCRAFT_APPS)
    statuses = [inspect_artcraft_app(app_id, timeout=timeout) for app_id in target_ids]
    launcher_mcp = resolve_artcraft_launcher_mcp()

    installed = [st.app_id for st in statuses if st.available]
    missing = [st.app_id for st in statuses if not st.available]

    return {
        "ready": bool(installed),
        "ready_count": len(installed),
        "total_checked": len(statuses),
        "installed_apps": installed,
        "missing_apps": missing,
        "launcher_mcp_available": launcher_mcp is not None,
        "launcher_mcp_path": launcher_mcp,
        "apps": {st.app_id: st.to_dict() for st in statuses},
    }


__all__ = [
    "ArtCraftAppStatus",
    "check_artcraft_environment",
    "get_cli_version",
    "inspect_artcraft_app",
]
