"""Generación de hojas de contacto (contact sheets) vía FFmpeg para revisión visual económica.

Combina múltiples fotogramas clave de un video en una sola imagen grid (`2x2`, `3x2`, etc.),
reduciendo en 75%-80% el consumo de tokens multimodales frente a inspeccionar frames Full HD.
"""

from __future__ import annotations

import math
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from video_pipeline.audio.mix import resolve_ffmpeg
from video_pipeline.domain.runtime import REPO_ROOT


def _resolve_drawtext_fontfile() -> str | None:
    """Resuelve una fuente TTF/OTF local para evitar dependencia de Fontconfig en Windows/Linux."""
    candidates: list[Path] = []
    fonts_dir = REPO_ROOT / "assets" / "fonts"
    if fonts_dir.is_dir():
        candidates.extend(sorted(fonts_dir.glob("*.ttf")))
        candidates.extend(sorted(fonts_dir.glob("*.otf")))
    candidates.extend(
        [
            Path("C:/Windows/Fonts/segoeui.ttf"),
            Path("C:/Windows/Fonts/arial.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/usr/share/fonts/TTF/DejaVuSans.ttf"),
            Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
        ]
    )
    for cand in candidates:
        if cand.is_file():
            # Escapar ':' y '\' según sintaxis de filtro FFmpeg drawtext
            return str(cand).replace("\\", "/").replace(":", r"\:")
    return None


@dataclass(frozen=True)
class PreviewSheetResult:
    """Resultado estructurado de una hoja de contacto generada."""

    output_path: Path
    video_path: Path
    times: tuple[float, ...]
    grid: str
    width: int

    def to_dict(self) -> dict[str, object]:
        return {
            "ok": True,
            "command": "preview-sheet",
            "video": str(self.video_path),
            "output": str(self.output_path),
            "times": [round(t, 2) for t in self.times],
            "grid": self.grid,
            "width": self.width,
        }


def resolve_ffprobe(ffmpeg_bin: str | None = None) -> str:
    """Deriva el binario de `ffprobe` desde `resolve_ffmpeg()` o `PATH` de forma portable entre SO."""
    ff = Path(ffmpeg_bin or resolve_ffmpeg())
    suffix = ff.suffix
    candidate = ff.with_name(f"ffprobe{suffix}")
    if candidate.is_file():
        return str(candidate)
    return shutil.which("ffprobe") or "ffprobe"


def probe_video_duration(video_path: Path, ffmpeg_bin: str | None = None) -> float:
    """Obtiene la duración en segundos de un archivo de video mediante `ffprobe`."""
    if not video_path.is_file():
        raise FileNotFoundError(f"Video no encontrado: {video_path}")
    ffprobe = resolve_ffprobe(ffmpeg_bin)
    cmd = [
        ffprobe,
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(video_path),
    ]
    proc = subprocess.run(cmd, check=False, capture_output=True, text=True)
    if proc.returncode != 0 or not proc.stdout.strip():
        raise RuntimeError(
            f"No se pudo leer la duración de '{video_path}' con ffprobe: {proc.stderr.strip()}"
        )
    duration = float(proc.stdout.strip())
    if duration <= 0:
        raise ValueError(f"Duración inválida ({duration}s) para '{video_path}'.")
    return duration


MAX_PREVIEW_FRAMES = 36
MAX_PREVIEW_COLS = 12
MAX_PREVIEW_WIDTH = 4096


def compute_default_timestamps(duration: float, count: int = 4) -> list[float]:
    """Distribuye `count` marcas de tiempo uniformemente entre el 10% y el 88% del video."""
    if duration <= 0:
        raise ValueError("La duración debe ser mayor que 0.")
    if count < 1 or count > MAX_PREVIEW_FRAMES:
        raise ValueError(f"count debe estar entre 1 y {MAX_PREVIEW_FRAMES}.")
    if count == 1:
        return [round(duration * 0.5, 2)]
    start = duration * 0.10
    end = duration * 0.88
    step = (end - start) / (count - 1)
    return [round(start + i * step, 2) for i in range(count)]


def parse_times_argument(raw: str) -> list[float]:
    """Parsea una lista separada por comas de segundos finitos no negativos (ej. '2,10.5,18,26')."""
    values: list[float] = []
    for chunk in raw.split(","):
        item = chunk.strip()
        if not item:
            continue
        t = float(item)
        if not math.isfinite(t) or t < 0:
            raise ValueError(f"Timestamp inválido (debe ser finito y >= 0): {t}")
        values.append(round(t, 3))
    if not values:
        raise ValueError("Debe proporcionar al menos un timestamp válido en --times.")
    return values


def resolve_project_video(project_dir: Path, explicit_video: str | Path | None = None) -> Path:
    """Resuelve el MP4 renderizado del proyecto o la ruta explícita indicada."""
    if explicit_video:
        p = Path(explicit_video)
        if not p.is_absolute() and not p.exists():
            candidate = project_dir / p
            if candidate.is_file():
                return candidate
        if not p.is_file():
            raise FileNotFoundError(f"Video no encontrado: {p}")
        return p

    default_mp4 = project_dir / f"video_{project_dir.name}.mp4"
    if default_mp4.is_file():
        return default_mp4

    mp4s = sorted(project_dir.glob("*.mp4"))
    if mp4s:
        return mp4s[0]
    raise FileNotFoundError(
        f"No se encontró ningún video renderizado (.mp4) en '{project_dir}'. "
        "Ejecuta primero `video-pipeline render` o pasa `--video <ruta>`."
    )


def build_preview_sheet_command(
    ffmpeg_bin: str,
    video_path: Path,
    output_path: Path,
    times: list[float],
    *,
    cols: int = 2,
    width: int = 1280,
    stamp_timestamps: bool = False,
) -> tuple[list[str], str]:
    """Construye el comando FFmpeg que extrae N frames por seek rápido y los une en 1 grid."""
    if not times or len(times) > MAX_PREVIEW_FRAMES:
        raise ValueError(
            f"El número de fotogramas debe estar entre 1 y {MAX_PREVIEW_FRAMES} (recibido: {len(times)})."
        )
    if cols < 1 or cols > MAX_PREVIEW_COLS:
        raise ValueError(f"cols debe estar entre 1 y {MAX_PREVIEW_COLS}.")
    if width < 320 or width > MAX_PREVIEW_WIDTH:
        raise ValueError(f"width debe estar entre 320 y {MAX_PREVIEW_WIDTH}.")

    n = len(times)
    eff_cols = min(cols, n)
    rows = math.ceil(n / eff_cols)
    cell_width = max(160, (width // eff_cols) - ((width // eff_cols) % 2))
    grid = f"{eff_cols}x{rows}"

    src_resolved = str(video_path.resolve())
    cmd: list[str] = [ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error"]
    for t in times:
        if not math.isfinite(t) or t < 0:
            raise ValueError(f"Timestamp inválido: {t}")
        cmd.extend(["-ss", f"{t:.3f}", "-i", src_resolved])

    filter_parts: list[str] = []
    stream_labels: list[str] = []
    for idx, t in enumerate(times):
        lbl = f"v{idx}"
        stamp_filter = ""
        if stamp_timestamps:
            label_text = f"t={t:.2f}s".replace(":", r"\:")
            font_spec = _resolve_drawtext_fontfile()
            font_arg = f"fontfile='{font_spec}':" if font_spec else ""
            stamp_filter = (
                f",drawtext={font_arg}text='{label_text}':x=10:y=10:fontsize=20:"
                "fontcolor=white:box=1:boxcolor=black@0.65:boxborderw=5"
            )
        filter_parts.append(
            f"[{idx}:v]trim=end_frame=1,setpts=PTS-STARTPTS,"
            f"scale={cell_width}:-2:flags=lanczos,setsar=1{stamp_filter}[{lbl}]"
        )
        stream_labels.append(f"[{lbl}]")

    concat_in = "".join(stream_labels)
    filter_parts.append(
        f"{concat_in}concat=n={n}:v=1:a=0,tile={eff_cols}x{rows}:padding=8:margin=8:color=0x111111[out]"
    )
    filter_complex = ";".join(filter_parts)

    cmd.extend(
        [
            "-filter_complex",
            filter_complex,
            "-map",
            "[out]",
            "-frames:v",
            "1",
            "-q:v",
            "3",
            str(output_path),
        ]
    )
    return cmd, grid


def generate_preview_sheet(
    project_dir: Path,
    *,
    video_path: str | Path | None = None,
    output_path: str | Path | None = None,
    times: list[float] | None = None,
    count: int = 4,
    cols: int = 2,
    width: int = 1280,
    stamp_timestamps: bool = False,
) -> PreviewSheetResult:
    """Genera una hoja de contacto única para inspección visual rápida y económica."""
    ffmpeg_bin = resolve_ffmpeg()
    src_video = resolve_project_video(project_dir, explicit_video=video_path)

    if times is None:
        duration = probe_video_duration(src_video, ffmpeg_bin=ffmpeg_bin)
        selected_times = compute_default_timestamps(duration, count=count)
    else:
        selected_times = list(times)

    dest = Path(output_path) if output_path else project_dir / "preview_sheet.jpg"
    dest.parent.mkdir(parents=True, exist_ok=True)

    cmd, grid = build_preview_sheet_command(
        ffmpeg_bin,
        src_video,
        dest,
        selected_times,
        cols=cols,
        width=width,
        stamp_timestamps=stamp_timestamps,
    )
    proc = subprocess.run(cmd, check=False, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"FFmpeg falló generando preview-sheet: {proc.stderr.strip() or proc.returncode}"
        )

    return PreviewSheetResult(
        output_path=dest,
        video_path=src_video,
        times=tuple(selected_times),
        grid=grid,
        width=width,
    )
