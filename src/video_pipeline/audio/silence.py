"""
Script de recorte algorítmico de silencios en video/audio usando FFmpeg.
Detecta pausas por debajo de un umbral de decibeles y duración mínima,
ensamblando un video continuo sin pausas muertas.
"""

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def _resolve_media_bin(binary_name: str) -> str:
    """Resuelve ffmpeg o ffprobe en PATH con mensaje de diagnóstico claro si no está instalado."""
    resolved = shutil.which(binary_name)
    if not resolved:
        raise FileNotFoundError(
            f"No se encontró '{binary_name}' en PATH. Instala FFmpeg "
            "(Linux: 'sudo apt install ffmpeg', Windows: 'winget install Gyan.FFmpeg')."
        )
    return resolved


_FLOAT_PAT = r"[-+]?[0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?"


def detect_silence(
    input_file: str,
    noise_db: float = -30.0,
    min_duration: float = 0.5,
    total_duration: float | None = None,
) -> list[tuple[float, float]]:
    """
    Ejecuta ffmpeg con el filtro silencedetect y extrae los intervalos de silencio
    mediante máquina de estados secuencial (maneja silencios finales abiertos y valores negativos).
    """
    cmd = [
        _resolve_media_bin("ffmpeg"),
        "-hide_banner",
        "-i",
        input_file,
        "-af",
        f"silencedetect=noise={noise_db}dB:d={min_duration}",
        "-f",
        "null",
        "-",
    ]

    print(f"[FFmpeg] Detectando silencios (ruido < {noise_db}dB, duracion > {min_duration}s)...")
    res = subprocess.run(
        cmd, check=True, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace"
    )

    intervals: list[tuple[float, float]] = []
    open_start: float | None = None

    for line in res.stderr.splitlines():
        start_match = re.search(rf"silence_start:\s*({_FLOAT_PAT})", line)
        if start_match:
            open_start = max(0.0, float(start_match.group(1)))
            continue

        end_match = re.search(rf"silence_end:\s*({_FLOAT_PAT})", line)
        if end_match and open_start is not None:
            end_val = float(end_match.group(1))
            if end_val > open_start:
                intervals.append((open_start, end_val))
            open_start = None

    if open_start is not None and total_duration is not None and total_duration > open_start:
        intervals.append((open_start, total_duration))

    return intervals


def get_media_duration(input_file: str) -> float:
    cmd = [
        _resolve_media_bin("ffprobe"),
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        input_file,
    ]
    res = subprocess.run(
        cmd, stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", check=True
    )
    raw = res.stdout.strip()
    try:
        return float(raw)
    except ValueError as exc:
        raise ValueError(
            f"No se pudo determinar la duración numérica de '{input_file}' (ffprobe devolvió: '{raw}')."
        ) from exc


def has_video_stream(input_file: str) -> bool:
    """Verifica mediante ffprobe si el archivo de entrada contiene al menos un stream de video."""
    cmd = [
        _resolve_media_bin("ffprobe"),
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=codec_type",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        input_file,
    ]
    res = subprocess.run(
        cmd, stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", check=True
    )
    return bool(res.stdout.strip())


def compute_keep_intervals(total_duration: float, silence_intervals: list, padding: float = 0.08):
    """
    Invierte los intervalos de silencio para obtener los tramos de voz útil,
    dejando un pequeño margen (padding) para no cortar respiraciones o inicios de palabra.
    """
    keep = []
    current_pos = 0.0

    for s_start, s_end in silence_intervals:
        # Añadir padding para transiciones naturales
        cut_start = min(s_start + padding, s_end)
        cut_end = max(s_end - padding, cut_start)

        if cut_start > current_pos:
            keep.append((current_pos, cut_start))
        current_pos = cut_end

    if current_pos < total_duration:
        keep.append((current_pos, total_duration))

    # Filtrar intervalos demasiado cortos (< 0.1s)
    return [k for k in keep if (k[1] - k[0]) > 0.1]


def build_concat_filter(keep_intervals: list[tuple[float, float]], include_video: bool) -> str:
    """Construye el filter_complex de FFmpeg para extraer y concatenar los segmentos útiles."""
    filter_parts = []
    concat_inputs = []

    for idx, (start, end) in enumerate(keep_intervals):
        a_tag = f"a{idx}"
        if include_video:
            v_tag = f"v{idx}"
            filter_parts.append(
                f"[0:v]trim=start={start:.3f}:end={end:.3f},setpts=PTS-STARTPTS[{v_tag}];"
                f"[0:a]atrim=start={start:.3f}:end={end:.3f},asetpts=PTS-STARTPTS[{a_tag}];"
            )
            concat_inputs.append(f"[{v_tag}][{a_tag}]")
        else:
            filter_parts.append(
                f"[0:a]atrim=start={start:.3f}:end={end:.3f},asetpts=PTS-STARTPTS[{a_tag}];"
            )
            concat_inputs.append(f"[{a_tag}]")

    if include_video:
        return (
            "".join(filter_parts)
            + "".join(concat_inputs)
            + f"concat=n={len(keep_intervals)}:v=1:a=1[outv][outa]"
        )
    return (
        "".join(filter_parts)
        + "".join(concat_inputs)
        + f"concat=n={len(keep_intervals)}:v=0:a=1[outa]"
    )


def cut_and_concat(
    input_file: str,
    output_file: str,
    keep_intervals: list,
    include_video: bool | None = None,
):
    """
    Construye el filtro complejo de FFmpeg para extraer y concatenar los segmentos.
    Soporta tanto archivos de video+audio como archivos de solo audio.
    """
    out_path = Path(output_file)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if not keep_intervals:
        in_path = Path(input_file)
        if in_path.suffix.lower() == out_path.suffix.lower():
            print(
                "[FFmpeg] No se detectaron pausas para recortar o el audio es continuo. Copiando archivo original.",
                file=sys.stderr,
            )
            shutil.copy2(input_file, out_path)
            return
        print(
            f"[FFmpeg] No se detectaron pausas para recortar. Convirtiendo {in_path.suffix} -> {out_path.suffix}...",
            file=sys.stderr,
        )
        conv_cmd = [_resolve_media_bin("ffmpeg"), "-hide_banner", "-y", "-i", input_file]
        if out_path.suffix.lower() == ".wav":
            conv_cmd.extend(["-vn", "-c:a", "pcm_s16le", str(out_path)])
        else:
            conv_cmd.extend(["-c:a", "aac", "-b:a", "192k", str(out_path)])
        conv_res = subprocess.run(
            conv_cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if conv_res.returncode != 0:
            raise subprocess.CalledProcessError(
                conv_res.returncode, conv_cmd, stderr=conv_res.stderr
            )
        return

    video_present = has_video_stream(input_file) if include_video is None else include_video
    concat_filter = build_concat_filter(keep_intervals, include_video=video_present)

    with tempfile.TemporaryDirectory(prefix="vp_cut_") as tmp_dir:
        cmd = [
            _resolve_media_bin("ffmpeg"),
            "-hide_banner",
            "-y",
            "-i",
            input_file,
        ]
        if len(concat_filter) > 4000:
            script_path = Path(tmp_dir) / "concat_filter.txt"
            script_path.write_text(concat_filter, encoding="utf-8")
            cmd.extend(["-/filter_complex", str(script_path)])
        else:
            cmd.extend(["-filter_complex", concat_filter])
        if video_present:
            cmd.extend(
                [
                    "-map",
                    "[outv]",
                    "-map",
                    "[outa]",
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    "-preset",
                    "fast",
                    "-crf",
                    "18",
                ]
            )
        else:
            cmd.extend(["-map", "[outa]"])

        if out_path.suffix.lower() == ".wav":
            cmd.extend(["-c:a", "pcm_s16le", str(out_path)])
        else:
            cmd.extend(["-c:a", "aac", "-b:a", "192k", str(out_path)])

        print(f"[FFmpeg] Ensamblando medio sin silencios ({len(keep_intervals)} tomas útiles)...")
        cut_res = subprocess.run(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if cut_res.returncode != 0:
            raise subprocess.CalledProcessError(cut_res.returncode, cmd, stderr=cut_res.stderr)
    print(f"[FFmpeg] Medio exportado con éxito a: {out_path.resolve()}")
