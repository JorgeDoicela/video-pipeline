"""Auto-reencuadre inteligente 16:9 -> 9:16 centrado en el presentador (100% local)."""

from __future__ import annotations

import json
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from video_pipeline.audio.silence import _resolve_media_bin
from video_pipeline.integrations.image.processor import DEFAULT_ONNX_MODEL, compute_alpha_mask_onnx


@dataclass(frozen=True)
class ReframeResult:
    """Resultado estructurado de una operación de auto-reencuadre."""

    output_path: Path
    source_width: int
    source_height: int
    crop_x: int
    crop_y: int
    crop_w: int
    crop_h: int
    focus_x_norm: float
    method: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "output_path": str(self.output_path),
            "source_width": self.source_width,
            "source_height": self.source_height,
            "crop": {"x": self.crop_x, "y": self.crop_y, "w": self.crop_w, "h": self.crop_h},
            "focus_x_norm": round(self.focus_x_norm, 4),
            "method": self.method,
        }


def _parse_aspect(aspect: str) -> tuple[int, int]:
    clean = aspect.strip()
    if clean == "9:16":
        return 9, 16
    if clean == "16:9":
        return 16, 9
    if clean == "1:1":
        return 1, 1
    if clean == "4:5":
        return 4, 5
    raise ValueError(f"Relación de aspecto no soportada '{aspect}'. Válidas: 9:16, 16:9, 1:1, 4:5.")


def compute_reframe_crop(
    src_w: int,
    src_h: int,
    *,
    target_ratio: tuple[int, int] = (9, 16),
    focus_x_norm: float = 0.5,
    focus_y_norm: float = 0.5,
) -> tuple[int, int, int, int]:
    """Calcula `(crop_x, crop_y, crop_w, crop_h)` pares y acotados dentro del fotograma fuente."""
    if src_w <= 0 or src_h <= 0:
        raise ValueError(f"Dimensiones inválidas: {src_w}x{src_h}")

    rw, rh = target_ratio
    target_ar = rw / rh
    src_ar = src_w / src_h

    if src_ar > target_ar:
        # Fuente más ancha que el destino (ej. 16:9 -> 9:16): recortar horizontalmente
        crop_h = src_h - (src_h % 2)
        crop_w = int(round(crop_h * target_ar))
        crop_w = max(2, min(src_w, crop_w - (crop_w % 2)))
        fx = max(0.0, min(1.0, float(focus_x_norm)))
        center_x = int(round(fx * src_w))
        crop_x = max(0, min(src_w - crop_w, center_x - crop_w // 2))
        crop_x -= crop_x % 2
        crop_y = 0
    else:
        # Fuente más alta o igual que el destino: recortar verticalmente
        crop_w = src_w - (src_w % 2)
        crop_h = int(round(crop_w / target_ar))
        crop_h = max(2, min(src_h, crop_h - (crop_h % 2)))
        fy = max(0.0, min(1.0, float(focus_y_norm)))
        center_y = int(round(fy * src_h))
        crop_y = max(0, min(src_h - crop_h, center_y - crop_h // 2))
        crop_y -= crop_y % 2
        crop_x = 0

    return crop_x, crop_y, crop_w, crop_h


def estimate_subject_center_x(
    img: Image.Image,
    *,
    method: str = "skin",
) -> float | None:
    """Estima el centro horizontal normalizado `[0.0, 1.0]` del rostro/sujeto en un fotograma."""
    rgb = img.convert("RGB")
    arr = np.asarray(rgb, dtype=np.float32)
    h, w, _ = arr.shape
    if h == 0 or w == 0:
        return None

    if method == "rembg":
        mask_arr = compute_alpha_mask_onnx(rgb, model_name=DEFAULT_ONNX_MODEL)
        mask = np.asarray(mask_arr, dtype=np.float32)
        thresh = 0.5 if (mask.size > 0 and float(mask.max()) <= 1.0) else 128.0
        # Priorizar el 65% superior (cabeza y hombros del presentador)
        top_mask = mask[: max(1, int(h * 0.65)), :] > thresh
        ys, xs = np.nonzero(top_mask)
        if xs.size < max(30, int(w * h * 0.005)):
            ys, xs = np.nonzero(mask > thresh)
        if xs.size < 20:
            return None
        return float(np.median(xs)) / float(w)

    # Método rápido por defecto (`skin`): detección de tono de piel en espacio YCbCr
    # en la franja superior-central [5%..72%] donde aparece el rostro del presentador.
    y0, y1 = int(h * 0.05), max(int(h * 0.05) + 1, int(h * 0.72))
    roi = arr[y0:y1, :, :]
    r, g, b = roi[:, :, 0], roi[:, :, 1], roi[:, :, 2]
    cb = 128.0 - 0.168736 * r - 0.331264 * g + 0.5 * b
    cr = 128.0 + 0.5 * r - 0.418688 * g - 0.081312 * b
    y_luma = 0.299 * r + 0.587 * g + 0.114 * b

    skin_mask = (y_luma > 55.0) & (cb >= 77.0) & (cb <= 127.0) & (cr >= 133.0) & (cr <= 173.0)
    _, xs = np.nonzero(skin_mask)
    if xs.size < max(40, int(roi.shape[0] * roi.shape[1] * 0.004)):
        return None
    return float(np.median(xs)) / float(w)


def _probe_video_geometry(video_path: Path) -> tuple[int, int, float]:
    ffprobe_bin = _resolve_media_bin("ffprobe")
    cmd = [
        ffprobe_bin,
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=width,height:format=duration",
        "-of",
        "json",
        str(video_path),
    ]
    res = subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=True
    )
    data = json.loads(res.stdout)
    streams = data.get("streams") or []
    if not streams:
        raise ValueError(f"No se encontró pista de video en '{video_path}'.")
    w = int(streams[0]["width"])
    h = int(streams[0]["height"])
    dur = float((data.get("format") or {}).get("duration") or 0.0)
    return w, h, dur


def reframe_video(
    input_file: str | Path,
    output_file: str | Path,
    *,
    target_aspect: str = "9:16",
    method: str = "skin",
    sample_count: int = 7,
    target_width: int | None = None,
    target_height: int | None = None,
) -> ReframeResult:
    """Reencuadra un video horizontal/cuadrado al aspecto destino centrándose en el presentador."""
    src = Path(input_file)
    if not src.is_file():
        raise FileNotFoundError(f"Archivo de video no encontrado: {src}")
    if method not in {"skin", "rembg", "center"}:
        raise ValueError(f"Método de reencuadre inválido '{method}'. Válidos: skin, rembg, center.")

    ratio = _parse_aspect(target_aspect)
    src_w, src_h, duration = _probe_video_geometry(src)
    ffmpeg_bin = _resolve_media_bin("ffmpeg")

    focus_x = 0.5
    if method != "center" and (src_w / max(1, src_h)) > (ratio[0] / ratio[1]) + 0.02:
        n_samples = max(1, min(15, int(sample_count)))
        with tempfile.TemporaryDirectory(prefix="vp_reframe_") as tmp_dir:
            fps_sample = max(0.2, n_samples / max(1.0, duration)) if duration > 0 else 1.0
            pattern = Path(tmp_dir) / "f_%03d.jpg"
            extract_cmd = [
                ffmpeg_bin,
                "-hide_banner",
                "-y",
                "-i",
                str(src),
                "-vf",
                f"fps={fps_sample:.4f},scale=320:-1",
                "-frames:v",
                str(n_samples),
                str(pattern),
            ]
            subprocess.run(
                extract_cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=True,
            )
            estimates: list[float] = []
            for frame_file in sorted(Path(tmp_dir).glob("f_*.jpg")):
                with Image.open(frame_file) as im:
                    est = estimate_subject_center_x(im, method=method)
                    if est is not None:
                        estimates.append(est)
            if estimates:
                focus_x = float(np.median(estimates))

    crop_x, crop_y, crop_w, crop_h = compute_reframe_crop(
        src_w, src_h, target_ratio=ratio, focus_x_norm=focus_x
    )

    vf_parts = [f"crop={crop_w}:{crop_h}:{crop_x}:{crop_y}"]
    if target_width and target_height:
        vf_parts.append(f"scale={int(target_width)}:{int(target_height)}:flags=lanczos")
    elif target_aspect == "9:16":
        vf_parts.append("scale=1080:1920:flags=lanczos")
    elif target_aspect == "16:9":
        vf_parts.append("scale=1920:1080:flags=lanczos")

    dst = Path(output_file)
    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ffmpeg_bin,
        "-hide_banner",
        "-y",
        "-i",
        str(src),
        "-vf",
        ",".join(vf_parts),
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

    return ReframeResult(
        output_path=dst,
        source_width=src_w,
        source_height=src_h,
        crop_x=crop_x,
        crop_y=crop_y,
        crop_w=crop_w,
        crop_h=crop_h,
        focus_x_norm=focus_x,
        method=method,
    )
