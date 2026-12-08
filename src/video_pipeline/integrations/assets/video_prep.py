"""
Normalización de clips de video MP4 para reproducción determinista en HyperFrames.

Convierte cualquier video (24 fps, VFR o con GOP largo) a H.264 30 fps constante,
keyframe cada 1 segundo (-g 30 -keyint_min 30), pixel format yuv420p, +faststart
y opcionalmente sin pista de audio (-an) para evitar warnings de 'sparse keyframes'.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def build_hyperframes_video_prep_command(
    src: Path,
    dest: Path,
    *,
    fps: int = 30,
    gop: int = 30,
    strip_audio: bool = True,
    crf: int = 18,
    ffmpeg_bin: str = "ffmpeg",
) -> list[str]:
    """Construye el comando FFmpeg determinista para preparar un clip para HyperFrames."""
    if fps <= 0:
        raise ValueError(f"FPS debe ser positivo (recibido: {fps}).")
    if gop <= 0:
        raise ValueError(f"GOP debe ser positivo (recibido: {gop}).")
    if not (0 <= crf <= 51):
        raise ValueError(f"CRF debe estar entre 0 y 51 (recibido: {crf}).")

    cmd: list[str] = [
        ffmpeg_bin,
        "-y",
        "-i",
        str(src),
        "-c:v",
        "libx264",
        "-r",
        str(fps),
        "-g",
        str(gop),
        "-keyint_min",
        str(gop),
        "-pix_fmt",
        "yuv420p",
        "-crf",
        str(crf),
        "-movflags",
        "+faststart",
    ]
    if strip_audio:
        cmd.append("-an")
    else:
        cmd.extend(["-c:a", "aac", "-b:a", "192k"])
    cmd.append(str(dest))
    return cmd


def prepare_video_for_hyperframes(
    src: str | Path,
    dest: str | Path | None = None,
    *,
    fps: int = 30,
    gop: int = 30,
    strip_audio: bool = True,
    crf: int = 18,
) -> Path:
    """
    Normaliza un archivo de video para HyperFrames (30 fps, keyframes densos, yuv420p).
    Si `dest` es None o coincide con `src`, reemplaza el archivo de forma atómica.
    """
    src_path = Path(src)
    if not src_path.is_file():
        raise FileNotFoundError(f"No se encontró el archivo de video: '{src_path}'.")

    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise FileNotFoundError(
            "No se encontró 'ffmpeg' en PATH para normalizar el video para HyperFrames."
        )

    dest_path = Path(dest) if dest is not None else src_path
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    in_place = src_path.resolve() == dest_path.resolve()

    if in_place:
        fd, tmp_name = tempfile.mkstemp(
            dir=dest_path.parent,
            prefix=f".{dest_path.stem}_prep_",
            suffix=dest_path.suffix or ".mp4",
        )
        os.close(fd)
        target = Path(tmp_name)
    else:
        target = dest_path

    cmd = build_hyperframes_video_prep_command(
        src_path,
        target,
        fps=fps,
        gop=gop,
        strip_audio=strip_audio,
        crf=crf,
        ffmpeg_bin=ffmpeg_bin,
    )
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    except subprocess.CalledProcessError as exc:
        if in_place and target.exists():
            target.unlink(missing_ok=True)
        err_tail = (exc.stderr or b"").decode("utf-8", errors="replace").strip().splitlines()[-6:]
        detail = "\n".join(err_tail) if err_tail else str(exc)
        raise RuntimeError(
            f"Error de FFmpeg preparando video para HyperFrames ({src_path.name}):\n{detail}"
        ) from exc
    except Exception:
        if in_place and target.exists():
            target.unlink(missing_ok=True)
        raise

    if in_place:
        os.replace(target, dest_path)

    print(
        f"[VideoPrep] Normalizado para HyperFrames ({fps}fps, gop={gop}"
        f"{', sin audio' if strip_audio else ''}) -> {dest_path}"
    )
    return dest_path
