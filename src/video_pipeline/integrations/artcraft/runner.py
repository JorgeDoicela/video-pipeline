"""Ejecución headless controlada y pruebas de humo (probe) sobre binarios ArtCraft CLI."""

from __future__ import annotations

import json
import subprocess
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from video_pipeline.integrations.artcraft.discovery import resolve_artcraft_cli
from video_pipeline.integrations.artcraft.doctor import inspect_artcraft_app
from video_pipeline.integrations.artcraft.registry import ARTCRAFT_APPS, get_artcraft_app


class ArtCraftExecutionError(RuntimeError):
    """Error tipado al invocar un binario CLI de ArtCraft."""

    def __init__(
        self,
        app_id: str,
        returncode: int,
        stderr: str,
        command: Sequence[str],
    ) -> None:
        self.app_id = app_id
        self.returncode = returncode
        self.stderr = stderr
        self.command = list(command)
        detail = stderr.strip()[:400] or "(sin stderr)"
        super().__init__(f"[{app_id}] Falló el comando CLI (exit {returncode}): {detail}")


@dataclass(frozen=True)
class ArtCraftCommandResult:
    """Resultado estructurado de una invocación headless de ArtCraft CLI."""

    app_id: str
    executable: str
    args: tuple[str, ...]
    returncode: int
    stdout: str
    stderr: str
    duration_ms: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "app_id": self.app_id,
            "executable": self.executable,
            "args": list(self.args),
            "returncode": self.returncode,
            "stdout_lines": len(self.stdout.splitlines()),
            "stderr_lines": len(self.stderr.splitlines()),
            "duration_ms": self.duration_ms,
        }


@dataclass(frozen=True)
class ArtCraftProbeResult:
    """Resultado de una prueba de humo y validación de contrato contra el motor real de una app."""

    app_id: str
    display_name: str
    ok: bool
    version: str | None
    probe_command: tuple[str, ...]
    items_detected: int
    duration_ms: int
    missing_capabilities: tuple[str, ...] = ()
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "app_id": self.app_id,
            "display_name": self.display_name,
            "ok": self.ok,
            "version": self.version,
            "probe_command": list(self.probe_command),
            "items_detected": self.items_detected,
            "duration_ms": self.duration_ms,
            "missing_capabilities": list(self.missing_capabilities),
            "error": self.error,
        }


def parse_engine_commands(
    cmd_specs: Sequence[str] = (),
    commands_file: str | Path | None = None,
) -> list[tuple[str, dict[str, Any]]]:
    """
    Parsea comandos arbitrarios de motor desde `--cmd ID[=JSON]` y/o un archivo JSON/JSONL.
    Formatos aceptados en archivo:
      - Lista JSON de `{"command": "id", "params": {...}}` (o clave `"id"`).
      - JSON Lines (un objeto JSON por línea; líneas vacías o `#` ignoradas).
    """
    parsed: list[tuple[str, dict[str, Any]]] = []

    if commands_file is not None:
        src = Path(commands_file).expanduser().resolve()
        if not src.is_file():
            raise FileNotFoundError(f"Archivo de comandos no encontrado: {src}")
        raw_text = src.read_text(encoding="utf-8").strip()
        if raw_text:
            items: list[Any]
            if raw_text.startswith("["):
                loaded = json.loads(raw_text)
                if not isinstance(loaded, list):
                    raise ValueError(f"El archivo de comandos debe ser una lista JSON: {src}")
                items = loaded
            else:
                items = []
                for lineno, line in enumerate(raw_text.splitlines(), start=1):
                    clean = line.strip()
                    if not clean or clean.startswith("#"):
                        continue
                    try:
                        items.append(json.loads(clean))
                    except json.JSONDecodeError as exc:
                        raise ValueError(f"JSON inválido en {src}:{lineno}: {exc}") from exc
            for idx, item in enumerate(items):
                if not isinstance(item, dict):
                    raise ValueError(f"Entrada #{idx + 1} en {src} debe ser un objeto JSON.")
                cmd_id = str(item.get("command") or item.get("id") or "").strip()
                if not cmd_id:
                    raise ValueError(
                        f"Entrada #{idx + 1} en {src} requiere la clave 'command' o 'id'."
                    )
                params = item.get("params") or {}
                if not isinstance(params, dict):
                    raise ValueError(f"'params' en entrada #{idx + 1} de {src} debe ser un objeto.")
                parsed.append((cmd_id, params))

    for raw_spec in cmd_specs:
        if "=" in raw_spec:
            cmd_id, raw_json = raw_spec.split("=", 1)
            cmd_id = cmd_id.strip()
            try:
                params = json.loads(raw_json) if raw_json.strip() else {}
            except json.JSONDecodeError as exc:
                raise ValueError(f"JSON inválido en --cmd '{raw_spec}': {exc}") from exc
            if not isinstance(params, dict):
                raise ValueError(f"Los parámetros de --cmd '{cmd_id}' deben ser un objeto JSON.")
        else:
            cmd_id = raw_spec.strip()
            params = {}
        if not cmd_id:
            raise ValueError("El identificador de --cmd no puede estar vacío.")
        parsed.append((cmd_id, params))

    return parsed


def run_artcraft_cli(
    app_id: str,
    args: Sequence[str],
    *,
    cwd: Path | None = None,
    timeout: int = 120,
    check: bool = True,
) -> ArtCraftCommandResult:
    """Ejecuta un subcomando del CLI de una app ArtCraft con timeout estricto."""
    if timeout <= 0:
        raise ValueError(f"Timeout inválido: {timeout}. Debe ser un entero positivo en segundos.")
    spec = get_artcraft_app(app_id)
    executable = resolve_artcraft_cli(spec.app_id)
    cmd = [executable, *args]

    started = time.monotonic()
    proc = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd is not None else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )
    elapsed_ms = int((time.monotonic() - started) * 1000)

    if check and proc.returncode != 0:
        raise ArtCraftExecutionError(
            app_id=spec.app_id,
            returncode=proc.returncode,
            stderr=proc.stderr or proc.stdout,
            command=cmd,
        )

    return ArtCraftCommandResult(
        app_id=spec.app_id,
        executable=executable,
        args=tuple(args),
        returncode=proc.returncode,
        stdout=proc.stdout,
        stderr=proc.stderr,
        duration_ms=elapsed_ms,
    )


def probe_artcraft_app(app_id: str, *, timeout: int = 20) -> ArtCraftProbeResult:
    """Ejecuta una prueba de humo real (no destructiva) contra el motor de la app."""
    if timeout <= 0:
        raise ValueError(f"Timeout inválido: {timeout}. Debe ser un entero positivo en segundos.")
    spec = get_artcraft_app(app_id)
    status = inspect_artcraft_app(spec.app_id, timeout=min(timeout, 10))
    if not status.available:
        return ArtCraftProbeResult(
            app_id=spec.app_id,
            display_name=spec.display_name,
            ok=False,
            version=status.version,
            probe_command=spec.probe_args,
            items_detected=0,
            duration_ms=0,
            error=status.error,
        )

    try:
        res = run_artcraft_cli(spec.app_id, spec.probe_args, timeout=timeout, check=False)
    except (FileNotFoundError, OSError, subprocess.SubprocessError) as exc:
        return ArtCraftProbeResult(
            app_id=spec.app_id,
            display_name=spec.display_name,
            ok=False,
            version=status.version,
            probe_command=spec.probe_args,
            items_detected=0,
            duration_ms=0,
            error=str(exc),
        )

    non_empty_lines = [line for line in res.stdout.splitlines() if line.strip()]
    if res.returncode != 0:
        detail = (res.stderr or res.stdout).strip()[:200]
        return ArtCraftProbeResult(
            app_id=spec.app_id,
            display_name=spec.display_name,
            ok=False,
            version=status.version,
            probe_command=spec.probe_args,
            items_detected=len(non_empty_lines),
            duration_ms=res.duration_ms,
            error=f"exit {res.returncode}: {detail}",
        )

    missing_caps = tuple(cap for cap in spec.required_capabilities if cap not in res.stdout)
    if missing_caps:
        return ArtCraftProbeResult(
            app_id=spec.app_id,
            display_name=spec.display_name,
            ok=False,
            version=status.version,
            probe_command=spec.probe_args,
            items_detected=len(non_empty_lines),
            duration_ms=res.duration_ms,
            missing_capabilities=missing_caps,
            error=(
                "Posible breaking change tras actualización: faltan capacidades esperadas: "
                + ", ".join(missing_caps)
            ),
        )

    return ArtCraftProbeResult(
        app_id=spec.app_id,
        display_name=spec.display_name,
        ok=True,
        version=status.version,
        probe_command=spec.probe_args,
        items_detected=len(non_empty_lines),
        duration_ms=res.duration_ms,
        missing_capabilities=(),
        error=None,
    )


def probe_installed_artcraft_apps(
    apps: Sequence[str] | None = None,
    *,
    timeout: int = 20,
) -> list[ArtCraftProbeResult]:
    """Ejecuta `probe_artcraft_app` sobre las apps indicadas o todas las instaladas."""
    if apps:
        return [probe_artcraft_app(app_id, timeout=timeout) for app_id in apps]

    results: list[ArtCraftProbeResult] = []
    for app_id in ARTCRAFT_APPS:
        status = inspect_artcraft_app(app_id, timeout=min(timeout, 10))
        if status.available:
            results.append(probe_artcraft_app(app_id, timeout=timeout))
    return results


__all__ = [
    "ArtCraftCommandResult",
    "ArtCraftExecutionError",
    "ArtCraftProbeResult",
    "parse_engine_commands",
    "probe_artcraft_app",
    "probe_installed_artcraft_apps",
    "run_artcraft_cli",
]
