"""Gestión centralizada de salida compacta (`--json` / `--quiet`) para el CLI.

Permite que cualquier subcomando opere en modo humano por defecto (sin cambios) o en
modo máquina (`--json`), capturando logs verbosos de subprocesos en `<proyecto>/.logs/`
y devolviendo un único objeto JSON minificado por stdout.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from video_pipeline.domain.runtime import resolve_project_dir, set_quiet_capture_active

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"AIza[0-9A-Za-z_\-]{20,}"), "[REDACTED_API_KEY]"),
    (re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9._\-]{12,}"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(x-goog-api-key\s*[:=]\s*)\S+"), r"\1[REDACTED]"),
    (
        re.compile(r"(?i)((?:GEMINI_API_KEY|FREESOUND_API_KEY|API_KEY)\s*=\s*)[^\s\"']+"),
        r"\1[REDACTED]",
    ),
    (re.compile(r"(?i)([?&](?:key|api_key|token|access_token)=)[^&\s\"']+"), r"\1[REDACTED]"),
    (re.compile(r"(https?://[^/\s:@]+:)[^/\s@]+(@)"), r"\1[REDACTED]\2"),
)


def strip_ansi(text: str) -> str:
    """Elimina secuencias de escape ANSI de salidas de CLI externos."""
    return _ANSI_RE.sub("", text)


def redact_secrets(text: str) -> str:
    """Redacta claves de API, tokens Bearer y query params sensibles antes de loguear o emitir JSON."""
    sanitized = strip_ansi(text)
    for pattern, repl in _SECRET_PATTERNS:
        sanitized = pattern.sub(repl, sanitized)
    return sanitized


def _infer_log_path(args: argparse.Namespace, command: str) -> Path | None:
    raw_project = getattr(args, "project", None)
    if not raw_project:
        return None
    try:
        p_dir = resolve_project_dir(str(raw_project))
    except Exception:
        return None
    if p_dir.is_dir():
        safe_cmd = re.sub(r"[^a-zA-Z0-9_-]+", "_", command).strip("_") or "cli"
        return p_dir / ".logs" / f"{safe_cmd}.log"
    return None


def _persist_log(log_path: Path | None, stdout_text: str, stderr_text: str) -> str | None:
    if log_path is None:
        return None
    combined = stdout_text
    if stderr_text:
        combined = f"{combined}\n--- STDERR ---\n{stderr_text}" if combined else stderr_text
    if not combined.strip():
        return None
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(redact_secrets(combined), encoding="utf-8")
        return str(log_path)
    except OSError:
        return None


def _extract_summary(stdout_text: str, stderr_text: str) -> str:
    lines = [
        line.strip()
        for line in redact_secrets(stdout_text).splitlines()
        if line.strip() and not line.strip().startswith("[Exec]")
    ]
    if lines:
        return lines[-1]
    err_lines = [line.strip() for line in redact_secrets(stderr_text).splitlines() if line.strip()]
    return err_lines[-1] if err_lines else "ok"


def _extract_tail(stdout_text: str, stderr_text: str, max_lines: int = 8) -> list[str]:
    merged = redact_secrets(f"{stdout_text}\n{stderr_text}").splitlines()
    clean = [line.strip() for line in merged if line.strip()]
    return clean[-max_lines:]


def _try_parse_json(raw: str) -> Any | None:
    stripped = raw.strip()
    if not stripped or stripped[0] not in "{[":
        return None
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        return None


def emit_json(payload: dict[str, Any]) -> None:
    """Imprime un único objeto JSON minificado por stdout."""
    print(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))


def run_with_cli_output(
    handler: Callable[[argparse.Namespace], None],
    args: argparse.Namespace,
    *,
    json_mode: bool = False,
    quiet_mode: bool = False,
    debug: bool = False,
) -> int:
    """Ejecuta un handler CLI aplicando captura `--json`/`--quiet` si fue solicitada."""
    if not json_mode and not quiet_mode:
        if debug:
            handler(args)
            return 0
        try:
            handler(args)
            return 0
        except KeyboardInterrupt:
            print("\nOperación cancelada por el usuario.", file=sys.stderr)
            return 130
        except (
            FileNotFoundError,
            FileExistsError,
            ValueError,
            RuntimeError,
            TimeoutError,
            ImportError,
            subprocess.CalledProcessError,
        ) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    command = str(getattr(args, "subcommand", "unknown") or "unknown")
    log_path = _infer_log_path(args, command)
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()

    prev_capture = set_quiet_capture_active(True)
    exit_code = 0
    error_message: str | None = None
    try:
        with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(stderr_buf):
            handler(args)
    except KeyboardInterrupt:
        exit_code = 130
        error_message = "Operación cancelada por el usuario."
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 1
        exit_code = code
        if code != 0:
            err_lines = _extract_tail(stdout_buf.getvalue(), stderr_buf.getvalue(), max_lines=2)
            error_message = err_lines[-1] if err_lines else f"Exit code {code}"
    except (
        FileNotFoundError,
        FileExistsError,
        ValueError,
        RuntimeError,
        TimeoutError,
        ImportError,
        subprocess.CalledProcessError,
    ) as exc:
        if debug:
            raise
        exit_code = 1
        error_message = str(exc)
    finally:
        set_quiet_capture_active(prev_capture)

    out_text = stdout_buf.getvalue()
    err_text = stderr_buf.getvalue()
    saved_log = _persist_log(log_path, out_text, err_text)

    if json_mode:
        if exit_code == 0:
            parsed = _try_parse_json(out_text)
            if isinstance(parsed, dict):
                emit_json(parsed)
                return 0
            payload: dict[str, Any] = {
                "ok": True,
                "command": command,
                "summary": _extract_summary(out_text, err_text),
            }
            if saved_log:
                payload["log"] = saved_log
            emit_json(payload)
            return 0

        err_payload: dict[str, Any] = {
            "ok": False,
            "command": command,
            "error": redact_secrets(error_message or "Error desconocido"),
            "tail": _extract_tail(out_text, err_text, max_lines=6),
        }
        if saved_log:
            err_payload["log"] = saved_log
        emit_json(err_payload)
        return exit_code

    # Modo --quiet (sin --json)
    if exit_code != 0:
        print(f"Error: {error_message}", file=sys.stderr)
        if saved_log:
            print(f"Log completo: {saved_log}", file=sys.stderr)
        return exit_code

    summary = _extract_summary(out_text, err_text)
    if summary and summary != "ok":
        print(summary)
    return 0
