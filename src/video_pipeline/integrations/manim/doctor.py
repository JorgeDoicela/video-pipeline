"""Diagnóstico del entorno Manim Community (binario, versión, FFmpeg, LaTeX)."""

from __future__ import annotations

import os
import shutil
import subprocess
from typing import Any

from video_pipeline.domain.runtime import REPO_ROOT


def resolve_manim() -> str:
    """Resuelve el ejecutable de Manim en el .venv local o en PATH (Linux, Windows, macOS)."""
    venv_bin = REPO_ROOT / ".venv" / ("Scripts/manim.exe" if os.name == "nt" else "bin/manim")
    if venv_bin.exists():
        return str(venv_bin)
    found = shutil.which("manim")
    if found:
        return found
    raise FileNotFoundError(
        "No se encontró 'manim' en .venv ni en PATH. Instálalo como extra opcional:\n"
        '  uv pip install -e ".[dev,manim]"'
    )


def check_manim_environment() -> dict[str, Any]:
    """Diagnostica disponibilidad de Manim, FFmpeg y herramientas LaTeX opcionales."""
    info: dict[str, Any] = {
        "manim_available": False,
        "manim_bin": None,
        "manim_version": None,
        "ffmpeg_bin": shutil.which("ffmpeg"),
        "latex_bin": shutil.which("latex") or shutil.which("xelatex"),
        "dvisvgm_bin": shutil.which("dvisvgm"),
        "mathtex_ready": False,
    }
    try:
        manim_bin = resolve_manim()
        info["manim_available"] = True
        info["manim_bin"] = manim_bin
        proc = subprocess.run(
            [manim_bin, "--version"],
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )
        ver = (proc.stdout or proc.stderr or "").strip().splitlines()
        info["manim_version"] = ver[0] if ver else None
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass

    info["mathtex_ready"] = bool(info["latex_bin"] and info["dvisvgm_bin"])
    return info
