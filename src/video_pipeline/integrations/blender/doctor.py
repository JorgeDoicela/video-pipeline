"""Diagnóstico del entorno Blender (EEVEE) y FFmpeg para renderizado de escenas 3D."""

from __future__ import annotations

import re
import subprocess
from typing import Any

from video_pipeline.domain.runtime import resolve_ffmpeg
from video_pipeline.integrations.assets.blender import resolve_blender


def _parse_blender_version(raw_output: str) -> str | None:
    match = re.search(r"Blender\s+(\d+\.\d+(?:\.\d+)?)", raw_output)
    return match.group(1) if match else None


def detect_eevee_engine(version_str: str | None) -> str:
    """Devuelve el identificador EEVEE correcto según versión de Blender (>= 4.2 usa EEVEE_NEXT)."""
    if not version_str:
        return "BLENDER_EEVEE_NEXT"
    parts = [int(p) for p in version_str.split(".")[:2] if p.isdigit()]
    if len(parts) >= 2 and (parts[0] > 4 or (parts[0] == 4 and parts[1] >= 2)):
        return "BLENDER_EEVEE_NEXT"
    return "BLENDER_EEVEE"


def check_blender_environment() -> dict[str, Any]:
    """Verifica disponibilidad de Blender headless, motor EEVEE y FFmpeg."""
    blender_path: str | None = None
    blender_version: str | None = None
    blender_available = False

    try:
        blender_path = resolve_blender()
        proc = subprocess.run(
            [blender_path, "--version"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if proc.returncode == 0:
            blender_version = _parse_blender_version(proc.stdout)
            blender_available = True
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        blender_available = False

    ffmpeg_path: str | None = None
    ffmpeg_available = False
    try:
        ffmpeg_path = resolve_ffmpeg()
        ffmpeg_available = bool(ffmpeg_path)
    except Exception:
        ffmpeg_available = False

    return {
        "blender_available": blender_available,
        "blender_path": blender_path,
        "blender_version": blender_version,
        "eevee_engine": detect_eevee_engine(blender_version),
        "ffmpeg_available": ffmpeg_available,
        "ffmpeg_path": ffmpeg_path,
    }


__all__ = ["check_blender_environment", "detect_eevee_engine"]
