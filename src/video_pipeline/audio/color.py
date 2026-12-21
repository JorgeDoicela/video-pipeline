"""Corrección de color sobria y soporte opcional de LUT (.cube) en FFmpeg para planos a cámara."""

from __future__ import annotations

import subprocess
from pathlib import Path

from video_pipeline.audio.silence import _resolve_media_bin

COLOR_PRESETS: dict[str, str] = {
    "natural_punch": "eq=contrast=1.06:brightness=0.01:saturation=1.10,unsharp=3:3:0.35:3:3:0.0",
    "warm_editorial": (
        "eq=contrast=1.05:brightness=0.01:saturation=1.06,"
        "colorbalance=rs=0.02:gs=0.01:bs=-0.03:rm=0.02:bm=-0.02,"
        "unsharp=3:3:0.30:3:3:0.0"
    ),
    "cool_tech": (
        "eq=contrast=1.08:brightness=0.00:saturation=1.04,"
        "colorbalance=rs=-0.02:gs=0.00:bs=0.03:rm=-0.01:bm=0.02,"
        "unsharp=3:3:0.35:3:3:0.0"
    ),
    "cinema_clean": (
        "eq=contrast=1.10:brightness=-0.01:saturation=0.96,"
        "colorbalance=rs=-0.01:bs=0.02:rh=0.02:bh=-0.01,"
        "unsharp=3:3:0.25:3:3:0.0"
    ),
}


def _escape_ffmpeg_filter_path(path: Path) -> str:
    """Escapa rutas (incluyendo unidad Windows `C:`) para el filtro `lut3d=file=...` de FFmpeg."""
    posix = path.resolve().as_posix()
    return posix.replace(":", "\\:").replace("'", "\\'")


def build_color_filter(
    *,
    preset: str | None = None,
    lut_path: str | Path | None = None,
) -> str:
    """Construye la cadena `-vf` de FFmpeg combinando preset calibrado y/o archivo `.cube`."""
    parts: list[str] = []

    if preset:
        key = preset.strip().lower()
        if key not in COLOR_PRESETS:
            valid = ", ".join(sorted(COLOR_PRESETS))
            raise ValueError(f"Preset de color desconocido '{preset}'. Opciones válidas: {valid}.")
        parts.append(COLOR_PRESETS[key])

    if lut_path:
        lut_file = Path(lut_path)
        if not lut_file.is_file():
            raise FileNotFoundError(f"Archivo LUT no encontrado: {lut_file}")
        if lut_file.suffix.lower() != ".cube":
            raise ValueError(
                f"El archivo LUT debe tener extensión '.cube' (recibido: {lut_file.suffix})."
            )
        escaped = _escape_ffmpeg_filter_path(lut_file)
        parts.append(f"lut3d=file='{escaped}'")

    if not parts:
        raise ValueError(
            "Debe especificar al menos un preset de color (--color-grade) o un archivo LUT (--lut)."
        )

    return ",".join(parts)


def apply_color_grade(
    input_file: str | Path,
    output_file: str | Path,
    *,
    preset: str | None = None,
    lut_path: str | Path | None = None,
) -> Path:
    """Aplica corrección de color y/o LUT `.cube` a `input_file` preservando el stream de audio."""
    src = Path(input_file)
    if not src.is_file():
        raise FileNotFoundError(f"Archivo de video no encontrado: {src}")

    vf_expr = build_color_filter(preset=preset, lut_path=lut_path)
    dst = Path(output_file)
    dst.parent.mkdir(parents=True, exist_ok=True)

    ffmpeg_bin = _resolve_media_bin("ffmpeg")
    cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-y",
        "-i",
        str(src),
        "-vf",
        vf_expr,
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-preset",
        "fast",
        "-crf",
        "18",
        "-c:a",
        "copy",
        str(dst),
    ]
    res = subprocess.run(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if res.returncode != 0:
        raise subprocess.CalledProcessError(res.returncode, cmd, stderr=res.stderr)
    return dst
