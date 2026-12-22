"""Resolución agnóstica de SO (Windows, Linux y macOS) para los binarios CLI y MCP de ArtCraft."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from video_pipeline.integrations.artcraft.registry import (
    LAUNCHER_MCP_CLI_NAME,
    LAUNCHER_MCP_ENV_VAR,
    ArtCraftAppSpec,
    get_artcraft_app,
)


def _exe_name(base_name: str, platform: str) -> str:
    if platform == "win32" and not base_name.lower().endswith(".exe"):
        return f"{base_name}.exe"
    return base_name


def _is_runnable_file(candidate: Path, target_platform: str) -> bool:
    if not candidate.is_file():
        return False
    if target_platform == sys.platform and target_platform != "win32":
        return os.access(candidate, os.X_OK)
    return True


def _candidate_cli_paths(spec: ArtCraftAppSpec, platform: str) -> list[Path]:
    exe = _exe_name(spec.cli_name, platform)
    candidates: list[Path] = []
    if platform == "win32":
        prog_files = os.environ.get("PROGRAMFILES", r"C:\Program Files")
        local_app = os.environ.get("LOCALAPPDATA", "")
        candidates.append(Path(prog_files) / "ArtCraft" / spec.windows_subdir / exe)
        if local_app:
            candidates.append(Path(local_app) / "Programs" / "ArtCraft" / spec.windows_subdir / exe)
            candidates.append(Path(local_app) / "ArtCraft" / spec.windows_subdir / exe)
    elif platform == "darwin":
        app_bundle = f"{spec.windows_subdir}.app"
        candidates.extend(
            [
                Path("/Applications") / app_bundle / "Contents" / "MacOS" / exe,
                Path("/Applications/ArtCraft") / app_bundle / "Contents" / "MacOS" / exe,
                Path.home() / "Applications" / app_bundle / "Contents" / "MacOS" / exe,
                Path("/opt/homebrew/bin") / exe,
                Path("/usr/local/bin") / exe,
            ]
        )
    else:
        xdg_bin = os.environ.get("XDG_BIN_HOME", "").strip()
        xdg_data = os.environ.get("XDG_DATA_HOME", "").strip()
        if xdg_bin:
            candidates.append(Path(xdg_bin).expanduser() / exe)
        if xdg_data:
            data_base = Path(xdg_data).expanduser() / "artcraft"
            candidates.extend(
                [
                    data_base / spec.app_id / exe,
                    data_base / spec.windows_subdir / exe,
                ]
            )
        candidates.extend(
            [
                Path.home() / ".local" / "bin" / exe,
                Path.home() / ".local" / "share" / "artcraft" / spec.app_id / exe,
                Path.home() / ".local" / "share" / "artcraft" / spec.windows_subdir / exe,
                Path.home() / "Applications" / spec.windows_subdir / exe,
                Path("/usr/local/bin") / exe,
                Path("/usr/bin") / exe,
                Path("/opt/artcraft") / spec.app_id / exe,
                Path("/opt/artcraft") / spec.windows_subdir / exe,
            ]
        )
    return candidates


def _candidate_launcher_mcp_paths(platform: str) -> list[Path]:
    exe = _exe_name(LAUNCHER_MCP_CLI_NAME, platform)
    candidates: list[Path] = []
    if platform == "win32":
        local_app = os.environ.get("LOCALAPPDATA", "")
        prog_files = os.environ.get("PROGRAMFILES", r"C:\Program Files")
        if local_app:
            candidates.append(Path(local_app) / "Programs" / "ArtCraft" / "Launcher" / exe)
        candidates.append(Path(prog_files) / "ArtCraft" / "Launcher" / exe)
    elif platform == "darwin":
        candidates.extend(
            [
                Path("/Applications/ArtCraft Launcher.app/Contents/MacOS") / exe,
                Path.home() / "Applications" / "ArtCraft Launcher.app" / "Contents" / "MacOS" / exe,
                Path("/opt/homebrew/bin") / exe,
                Path("/usr/local/bin") / exe,
            ]
        )
    else:
        xdg_bin = os.environ.get("XDG_BIN_HOME", "").strip()
        xdg_data = os.environ.get("XDG_DATA_HOME", "").strip()
        if xdg_bin:
            candidates.append(Path(xdg_bin).expanduser() / exe)
        if xdg_data:
            candidates.append(Path(xdg_data).expanduser() / "artcraft" / "launcher" / exe)
        candidates.extend(
            [
                Path.home() / ".local" / "bin" / exe,
                Path.home() / ".local" / "share" / "artcraft" / "launcher" / exe,
                Path("/usr/local/bin") / exe,
                Path("/usr/bin") / exe,
                Path("/opt/artcraft/launcher") / exe,
            ]
        )
    return candidates


def resolve_artcraft_cli(app_id: str, *, platform: str | None = None) -> str:
    """
    Resuelve la ruta absoluta al CLI de una aplicación ArtCraft (Windows, Linux y macOS):
      1. Variable de entorno explícita (`spec.env_var`, ej. `EFFECTCRAFT_BIN`).
      2. Búsqueda en PATH (`shutil.which(spec.cli_name)`).
      3. Rutas estándar de instalación de ArtCraft según SO.
    Lanza FileNotFoundError con diagnóstico claro si no se encuentra.
    """
    spec = get_artcraft_app(app_id)
    target_platform = platform or sys.platform

    env_val = os.environ.get(spec.env_var, "").strip()
    if env_val:
        env_path = Path(env_val).expanduser()
        if _is_runnable_file(env_path, target_platform):
            return str(env_path.resolve())
        resolved_env = shutil.which(env_val)
        if resolved_env:
            return resolved_env
        raise FileNotFoundError(
            f"La variable {spec.env_var}='{env_val}' no apunta a un ejecutable válido."
        )

    in_path = shutil.which(spec.cli_name)
    if in_path:
        return in_path

    for candidate in _candidate_cli_paths(spec, target_platform):
        if _is_runnable_file(candidate, target_platform):
            return str(candidate.resolve())

    raise FileNotFoundError(
        f"No se encontró '{spec.cli_name}' para {spec.display_name}. "
        f"Instálalo desde ArtCraft Launcher o define {spec.env_var} en tu entorno/.env."
    )


def resolve_artcraft_launcher_mcp(*, platform: str | None = None) -> str | None:
    """Resuelve el router MCP unificado del ArtCraft Launcher (`craft-ai-mcp`), si existe."""
    target_platform = platform or sys.platform

    env_val = os.environ.get(LAUNCHER_MCP_ENV_VAR, "").strip()
    if env_val:
        env_path = Path(env_val).expanduser()
        if _is_runnable_file(env_path, target_platform):
            return str(env_path.resolve())
        resolved_env = shutil.which(env_val)
        if resolved_env:
            return resolved_env
        return None

    in_path = shutil.which(LAUNCHER_MCP_CLI_NAME)
    if in_path:
        return in_path

    for candidate in _candidate_launcher_mcp_paths(target_platform):
        if _is_runnable_file(candidate, target_platform):
            return str(candidate.resolve())

    return None


__all__ = ["resolve_artcraft_cli", "resolve_artcraft_launcher_mcp"]
