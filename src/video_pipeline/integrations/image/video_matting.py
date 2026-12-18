"""Motor local de rotoscopia y video matting con canal alfa real (WebM VP9 / ProRes 4444).

Capacidades 100% locales sin archivos temporales de fotogramas en disco:
  1. Decodificación streaming de segmentos exactos `[start, start + duration]` vía FFmpeg (`rgb24`).
  2. Segmentación cuadro a cuadro mediante modelos ONNX locales (`rmbg-1.4`, `birefnet-lite`,
     `isnet`) o extracción cromática determinista (`color`), reutilizando las primitivas puras de
     `video_pipeline.integrations.image.processor`.
  3. Suavizado temporal exponencial adaptativo al movimiento (motion-gated EMA) para eliminar
     flicker en bordes sin introducir estelas fantasma en gestos rápidos.
  4. Codificación streaming directa a WebM VP9 (`yuva420p`, nativo para HyperFrames/Chromium) o
     ProRes 4444 (`yuva444p10le`, para DaVinci Resolve / Premiere) con escritura atómica y
     caché determinista SHA-256.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

import av
import numpy as np
from PIL import Image, ImageFilter

from video_pipeline.domain.runtime import resolve_ffmpeg
from video_pipeline.integrations.image.processor import (
    DEFAULT_ONNX_MODEL,
    ONNX_MODELS,
    compute_alpha_mask_color_key,
    compute_alpha_mask_onnx,
)

MatteMethod = Literal["ai", "color"]
MatteCodec = Literal["vp9", "prores"]

VALID_MATTE_METHODS: frozenset[str] = frozenset({"ai", "color"})
VALID_MATTE_CODECS: frozenset[str] = frozenset({"vp9", "prores"})


@dataclass(frozen=True)
class VideoStreamInfo:
    """Metadatos básicos del flujo de video de entrada."""

    width: int
    height: int
    fps: float
    duration: float


@dataclass(frozen=True)
class VideoMatteConfig:
    """Configuración inmutable y validada de una operación de video matting."""

    start: float = 0.0
    duration: float | None = None
    fps: float | None = None
    max_width: int | None = None
    method: MatteMethod = "ai"
    model_name: str = DEFAULT_ONNX_MODEL
    fill_holes: bool = True
    key_color: str | None = None
    tolerance: float = 34.0
    feather: float = 16.0
    contiguous: bool = True
    temporal_smooth: float = 0.30
    motion_gate: float = 0.35
    edge_feather: float = 0.6
    codec: MatteCodec = "vp9"
    crf: int = 24

    def validate(self) -> None:
        if self.start < 0.0:
            raise ValueError(f"start debe ser >= 0.0 (recibido: {self.start}).")
        if self.duration is not None and self.duration <= 0.0:
            raise ValueError(f"duration debe ser > 0.0 (recibido: {self.duration}).")
        if self.fps is not None and self.fps <= 0.0:
            raise ValueError(f"fps debe ser > 0.0 (recibido: {self.fps}).")
        if self.max_width is not None and self.max_width < 16:
            raise ValueError(f"max_width debe ser >= 16 (recibido: {self.max_width}).")
        if self.method not in VALID_MATTE_METHODS:
            valid = ", ".join(sorted(VALID_MATTE_METHODS))
            raise ValueError(f"method '{self.method}' inválido. Válidos: {valid}")
        if self.method == "ai" and self.model_name not in ONNX_MODELS:
            valid = ", ".join(ONNX_MODELS)
            raise ValueError(f"model_name '{self.model_name}' inválido. Válidos: {valid}")
        if not (0.0 <= self.temporal_smooth <= 0.95):
            raise ValueError(
                f"temporal_smooth debe estar en [0.0, 0.95] (recibido: {self.temporal_smooth})."
            )
        if not (0.05 <= self.motion_gate <= 1.0):
            raise ValueError(
                f"motion_gate debe estar en [0.05, 1.0] (recibido: {self.motion_gate})."
            )
        if self.edge_feather < 0.0:
            raise ValueError(f"edge_feather debe ser >= 0.0 (recibido: {self.edge_feather}).")
        if self.codec not in VALID_MATTE_CODECS:
            valid = ", ".join(sorted(VALID_MATTE_CODECS))
            raise ValueError(f"codec '{self.codec}' inválido. Válidos: {valid}")
        if not (0 <= self.crf <= 63):
            raise ValueError(f"crf debe estar en [0, 63] (recibido: {self.crf}).")


@dataclass(frozen=True)
class VideoMatteResult:
    """Resultado estructurado de una ejecución de rotoscopia/matting."""

    output_path: Path
    width: int
    height: int
    fps: float
    frame_count: int
    codec: MatteCodec
    cache_key: str
    cached: bool


def probe_video_stream(video_path: Path | str) -> VideoStreamInfo:
    """Inspecciona resolución, FPS y duración del primer stream de video vía PyAV."""
    src = Path(video_path)
    if not src.is_file():
        raise FileNotFoundError(f"No se encontró el archivo de video: '{src}'.")

    try:
        with av.open(str(src)) as container:
            v_streams = [s for s in container.streams if s.type == "video"]
            if not v_streams:
                raise ValueError(f"El archivo '{src}' no contiene ningún flujo de video.")
            stream = v_streams[0]
            width = int(stream.width or 0)
            height = int(stream.height or 0)
            if width <= 0 or height <= 0:
                raise ValueError(f"Dimensiones de video inválidas ({width}x{height}) en '{src}'.")

            raw_rate = stream.average_rate or stream.guessed_rate
            fps = float(raw_rate) if raw_rate and float(raw_rate) > 0 else 30.0

            duration = 0.0
            if stream.duration is not None and stream.time_base is not None:
                duration = float(stream.duration * stream.time_base)
            elif container.duration is not None:
                duration = float(container.duration) / float(av.time_base)
    except (av.AVError, OSError) as exc:
        raise RuntimeError(f"No se pudo inspeccionar el video '{src}': {exc}") from exc

    return VideoStreamInfo(width=width, height=height, fps=fps, duration=max(0.0, duration))


def _even_dimension(value: int) -> int:
    """Garantiza una dimensión par >= 2 (requisito de `yuva420p` en VP9)."""
    rounded = max(2, int(round(value)))
    return rounded if rounded % 2 == 0 else rounded - 1


def compute_output_dimensions(
    src_width: int,
    src_height: int,
    max_width: int | None = None,
) -> tuple[int, int]:
    """Calcula dimensiones de salida pares preservando relación de aspecto."""
    if max_width is not None and src_width > max_width:
        target_w = _even_dimension(max_width)
        target_h = _even_dimension(src_height * (target_w / float(src_width)))
        return target_w, target_h
    return _even_dimension(src_width), _even_dimension(src_height)


def smooth_temporal_mask(
    raw_mask: np.ndarray,
    prev_mask: np.ndarray | None,
    *,
    temporal_smooth: float = 0.30,
    motion_gate: float = 0.35,
) -> np.ndarray:
    """
    Aplica suavizado temporal exponencial adaptativo al movimiento sobre una máscara alfa
    `float32` en `[0.0, 1.0]`:
      - En píxeles estables (`|raw - prev|` pequeño), estabiliza micro-flicker con peso `temporal_smooth`.
      - En píxeles con movimiento rápido (`|raw - prev| >= motion_gate`), reduce el peso a `0.0`
        para evitar ghosting o estelas alrededor de manos y silueta.
    """
    raw = np.asarray(raw_mask, dtype=np.float32)
    if prev_mask is None or temporal_smooth <= 0.0:
        return np.clip(raw, 0.0, 1.0).astype(np.float32)

    prev = np.asarray(prev_mask, dtype=np.float32)
    delta = np.abs(raw - prev)
    gate = max(0.05, float(motion_gate))
    weight = float(temporal_smooth) * np.clip(1.0 - (delta / gate), 0.0, 1.0)
    blended = (1.0 - weight) * raw + weight * prev
    return np.clip(blended, 0.0, 1.0).astype(np.float32)


def _apply_edge_feather(mask: np.ndarray, radius: float) -> np.ndarray:
    """Suaviza sutilmente el canal alfa (`float32` `[0.0, 1.0]`) para bordes limpios en composición."""
    if radius <= 0.0:
        return mask
    mask_u8 = (np.clip(mask, 0.0, 1.0) * 255.0).astype(np.uint8)
    blurred = Image.fromarray(mask_u8, mode="L").filter(
        ImageFilter.GaussianBlur(radius=float(radius))
    )
    return (np.asarray(blurred, dtype=np.float32) / 255.0).astype(np.float32)


def _fingerprint_file(path: Path) -> str:
    """Huella rápida determinista de un archivo (tamaño + mtime_ns + primeros/últimos 64 KiB)."""
    stat = path.stat()
    hasher = hashlib.sha256()
    hasher.update(f"{stat.st_size}:{stat.st_mtime_ns}".encode())
    chunk_size = 65_536
    with path.open("rb") as fh:
        hasher.update(fh.read(chunk_size))
        if stat.st_size > chunk_size:
            fh.seek(max(0, stat.st_size - chunk_size))
            hasher.update(fh.read(chunk_size))
    return hasher.hexdigest()


def compute_matte_cache_key(input_path: Path, config: VideoMatteConfig) -> str:
    """Calcula la clave SHA-256 determinista del video fuente y los parámetros de matting."""
    payload = {
        "schema_version": 1,
        "input_fingerprint": _fingerprint_file(input_path),
        "config": asdict(config),
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _sidecar_path(output_path: Path) -> Path:
    return output_path.with_name(f"{output_path.name}.matte.json")


def _try_load_cached_result(
    output_path: Path,
    cache_key: str,
    config: VideoMatteConfig,
) -> VideoMatteResult | None:
    if not output_path.is_file() or output_path.stat().st_size == 0:
        return None
    meta_path = _sidecar_path(output_path)
    if not meta_path.is_file():
        return None
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if meta.get("cache_key") != cache_key:
        return None
    return VideoMatteResult(
        output_path=output_path,
        width=int(meta.get("width", 0)),
        height=int(meta.get("height", 0)),
        fps=float(meta.get("fps", 0.0)),
        frame_count=int(meta.get("frame_count", 0)),
        codec=config.codec,
        cache_key=cache_key,
        cached=True,
    )


def _write_sidecar(output_path: Path, result: VideoMatteResult) -> None:
    meta_path = _sidecar_path(output_path)
    payload = {
        "cache_key": result.cache_key,
        "width": result.width,
        "height": result.height,
        "fps": result.fps,
        "frame_count": result.frame_count,
        "codec": result.codec,
    }
    meta_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _build_decoder_command(
    ffmpeg_bin: str,
    input_path: Path,
    *,
    start: float,
    duration: float | None,
    out_w: int,
    out_h: int,
    out_fps: float,
) -> list[str]:
    cmd: list[str] = [ffmpeg_bin, "-v", "error"]
    if start > 0.0:
        cmd.extend(["-ss", f"{start:.3f}"])
    cmd.extend(["-i", str(input_path)])
    if duration is not None:
        cmd.extend(["-t", f"{duration:.3f}"])
    vf = f"fps={out_fps:.6f},scale={out_w}:{out_h}:flags=lanczos"
    cmd.extend(["-an", "-sn", "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"])
    return cmd


def _build_encoder_command(
    ffmpeg_bin: str,
    output_path: Path,
    *,
    out_w: int,
    out_h: int,
    out_fps: float,
    codec: MatteCodec,
    crf: int,
) -> list[str]:
    cmd: list[str] = [
        ffmpeg_bin,
        "-y",
        "-v",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgba",
        "-s",
        f"{out_w}x{out_h}",
        "-r",
        f"{out_fps:.6f}",
        "-i",
        "pipe:0",
        "-an",
    ]
    if codec == "prores":
        cmd.extend(
            [
                "-c:v",
                "prores_ks",
                "-profile:v",
                "4444",
                "-pix_fmt",
                "yuva444p10le",
                "-vendor",
                "apl0",
            ]
        )
    else:
        cmd.extend(
            [
                "-c:v",
                "libvpx-vp9",
                "-pix_fmt",
                "yuva420p",
                "-b:v",
                "0",
                "-crf",
                str(crf),
                "-auto-alt-ref",
                "0",
                "-deadline",
                "good",
                "-cpu-used",
                "2",
            ]
        )
    cmd.append(str(output_path))
    return cmd


def matte_video_clip(
    input_path: Path | str,
    output_path: Path | str,
    *,
    config: VideoMatteConfig | None = None,
    model_path: Path | None = None,
    force: bool = False,
) -> VideoMatteResult:
    """
    Extrae el sujeto en primer plano de un clip de video cuadro a cuadro con canal alfa real,
    suavizado temporal adaptativo al movimiento, escritura atómica y caché determinista SHA-256.
    """
    cfg = config or VideoMatteConfig()
    cfg.validate()

    src = Path(input_path)
    dest = Path(output_path)
    info = probe_video_stream(src)
    cache_key = compute_matte_cache_key(src, cfg)

    if not force:
        cached_result = _try_load_cached_result(dest, cache_key, cfg)
        if cached_result is not None:
            print(
                f"[VideoMatting] Caché SHA-256 reutilizada: {dest} "
                f"({cached_result.width}x{cached_result.height}, {cached_result.frame_count} frames)"
            )
            return cached_result

    out_w, out_h = compute_output_dimensions(info.width, info.height, max_width=cfg.max_width)
    out_fps = float(cfg.fps) if cfg.fps is not None else info.fps
    frame_bytes = out_w * out_h * 3
    ffmpeg_bin = resolve_ffmpeg()

    dest.parent.mkdir(parents=True, exist_ok=True)
    suffix = dest.suffix or (".mov" if cfg.codec == "prores" else ".webm")
    with tempfile.NamedTemporaryFile(
        dir=dest.parent,
        prefix=f".{dest.stem}_",
        suffix=suffix,
        delete=False,
    ) as tmp_fh:
        tmp_out = Path(tmp_fh.name)

    dec_cmd = _build_decoder_command(
        ffmpeg_bin,
        src,
        start=cfg.start,
        duration=cfg.duration,
        out_w=out_w,
        out_h=out_h,
        out_fps=out_fps,
    )
    enc_cmd = _build_encoder_command(
        ffmpeg_bin,
        tmp_out,
        out_w=out_w,
        out_h=out_h,
        out_fps=out_fps,
        codec=cfg.codec,
        crf=cfg.crf,
    )

    dec_proc: subprocess.Popen[bytes] | None = None
    enc_proc: subprocess.Popen[bytes] | None = None
    frame_count = 0
    try:
        dec_proc = subprocess.Popen(
            dec_cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        enc_proc = subprocess.Popen(
            enc_cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        assert dec_proc.stdout is not None
        assert enc_proc.stdin is not None

        prev_mask: np.ndarray | None = None
        rgba_buf = np.empty((out_h, out_w, 4), dtype=np.uint8)

        while True:
            raw_chunk = dec_proc.stdout.read(frame_bytes)
            if not raw_chunk or len(raw_chunk) < frame_bytes:
                break

            rgb_arr = np.frombuffer(raw_chunk, dtype=np.uint8).reshape((out_h, out_w, 3))
            if cfg.method == "color":
                raw_mask = compute_alpha_mask_color_key(
                    rgb_arr,
                    key_color=cfg.key_color,
                    tolerance=cfg.tolerance,
                    feather=cfg.feather,
                    contiguous=cfg.contiguous,
                )
            else:
                rgb_img = Image.fromarray(rgb_arr, mode="RGB")
                raw_mask = compute_alpha_mask_onnx(
                    rgb_img,
                    model_path=model_path,
                    model_name=cfg.model_name,
                    fill_holes=cfg.fill_holes,
                )

            smooth_mask = smooth_temporal_mask(
                raw_mask,
                prev_mask,
                temporal_smooth=cfg.temporal_smooth,
                motion_gate=cfg.motion_gate,
            )
            prev_mask = smooth_mask
            final_mask = _apply_edge_feather(smooth_mask, cfg.edge_feather)

            rgba_buf[:, :, :3] = rgb_arr
            rgba_buf[:, :, 3] = (np.clip(final_mask, 0.0, 1.0) * 255.0).astype(np.uint8)
            enc_proc.stdin.write(rgba_buf.tobytes())
            frame_count += 1

        enc_proc.stdin.close()
        dec_stderr = (
            dec_proc.stderr.read().decode("utf-8", errors="replace").strip()
            if dec_proc.stderr
            else ""
        )
        enc_stderr = (
            enc_proc.stderr.read().decode("utf-8", errors="replace").strip()
            if enc_proc.stderr
            else ""
        )
        dec_rc = dec_proc.wait()
        enc_rc = enc_proc.wait()

        if dec_rc != 0:
            raise RuntimeError(
                f"Error de FFmpeg decodificando '{src.name}' (rc={dec_rc}): {dec_stderr}"
            )
        if frame_count == 0:
            raise RuntimeError(
                f"No se decodificó ningún fotograma desde '{src.name}' "
                f"(start={cfg.start:.2f}s, duration={cfg.duration})."
            )
        if enc_rc != 0:
            raise RuntimeError(
                f"Error de FFmpeg codificando video alfa '{dest.name}' (rc={enc_rc}): {enc_stderr}"
            )
        if not tmp_out.is_file() or tmp_out.stat().st_size == 0:
            raise RuntimeError(f"FFmpeg generó un archivo de salida vacío para '{dest.name}'.")

        os.replace(tmp_out, dest)
    except Exception:
        if dec_proc is not None and dec_proc.poll() is None:
            dec_proc.kill()
            dec_proc.wait()
        if enc_proc is not None and enc_proc.poll() is None:
            if enc_proc.stdin and not enc_proc.stdin.closed:
                enc_proc.stdin.close()
            enc_proc.kill()
            enc_proc.wait()
        tmp_out.unlink(missing_ok=True)
        raise

    result = VideoMatteResult(
        output_path=dest,
        width=out_w,
        height=out_h,
        fps=out_fps,
        frame_count=frame_count,
        codec=cfg.codec,
        cache_key=cache_key,
        cached=False,
    )
    _write_sidecar(dest, result)
    print(
        f"[VideoMatting] Generado: {dest} ({out_w}x{out_h} @ {out_fps:.2f}fps, "
        f"{frame_count} frames, {cfg.codec})"
    )
    return result
