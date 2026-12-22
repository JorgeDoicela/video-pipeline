"""Adaptador de producción headless para EffectCraft (VFX, motion graphics y alfa)."""

from __future__ import annotations

import json
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from video_pipeline.integrations.artcraft.cache import (
    compute_artcraft_cache_key,
    hash_file_sha256,
    is_cache_hit,
    record_cache_entry,
)
from video_pipeline.integrations.artcraft.doctor import get_cli_version
from video_pipeline.integrations.artcraft.runner import run_artcraft_cli

VALID_EFFECTCRAFT_FORMATS: tuple[str, ...] = (
    "webm",
    "prores",
    "h264",
    "hevc",
    "av1",
    "png",
    "jpeg",
    "tiff",
    "exr",
    "tga",
    "gif",
    "wav",
    "aiff",
)
VALID_EFFECTCRAFT_CHANNELS: tuple[str, ...] = ("rgb", "rgba")
VALID_EFFECTCRAFT_QUALITIES: tuple[str, ...] = ("draft", "best")
VALID_EFFECTCRAFT_RESOLUTIONS: tuple[str, ...] = ("full", "half", "third", "quarter")


@dataclass(frozen=True)
class EffectCraftRenderResult:
    """Resultado estructurado de un render headless de EffectCraft."""

    source: str
    output_path: Path
    fmt: str
    channels: str
    quality: str
    fps: int | None
    frame_only: bool
    cached: bool
    cache_key: str
    duration_ms: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "output": str(self.output_path),
            "format": self.fmt,
            "channels": self.channels,
            "quality": self.quality,
            "fps": self.fps,
            "frame_only": self.frame_only,
            "cached": self.cached,
            "cache_key": self.cache_key,
            "duration_ms": self.duration_ms,
        }


def _infer_format_from_output(output_path: Path) -> str:
    ext = output_path.suffix.lower().lstrip(".")
    mapping = {
        "mp4": "h264",
        "mov": "prores",
        "webm": "webm",
        "png": "png",
        "jpg": "jpeg",
        "jpeg": "jpeg",
        "tif": "tiff",
        "tiff": "tiff",
        "exr": "exr",
        "tga": "tga",
        "gif": "gif",
        "wav": "wav",
        "aif": "aiff",
        "aiff": "aiff",
    }
    return mapping.get(ext, "webm")


def render_with_effectcraft(
    output_path: str | Path,
    *,
    project_path: str | Path | None = None,
    template_path: str | Path | None = None,
    template_values: dict[str, Any] | str | Path | None = None,
    demo: bool = False,
    comp: str | None = None,
    fmt: str | None = None,
    channels: str = "rgba",
    quality: str = "best",
    resolution: str = "full",
    fps: int | None = None,
    start: float | None = None,
    end: float | None = None,
    frame_only: bool = False,
    time_sec: float | None = None,
    webm_codec: str | None = None,
    prores_profile: str | None = None,
    gpu: bool = False,
    force: bool = False,
    timeout: int = 300,
) -> EffectCraftRenderResult:
    """
    Renderiza de forma headless una composición de EffectCraft (`.ecproj`, `.ectemplate` o `--demo`)
    a video (WebM VP9/AV1, ProRes 4444 con canal alfa, H.264/HEVC) o fotograma PNG transparente.
    """
    selected_sources = sum(bool(x) for x in (project_path, template_path, demo))
    if selected_sources != 1:
        raise ValueError(
            "Debes indicar exactamente una fuente: project_path (.ecproj), "
            "template_path (.ectemplate) o demo=True."
        )

    target = Path(output_path).expanduser().resolve()
    effective_fmt = (fmt or _infer_format_from_output(target)).strip().lower()
    if effective_fmt not in VALID_EFFECTCRAFT_FORMATS:
        valid = ", ".join(VALID_EFFECTCRAFT_FORMATS)
        raise ValueError(f"Formato EffectCraft inválido '{effective_fmt}'. Opciones: {valid}.")
    if channels not in VALID_EFFECTCRAFT_CHANNELS:
        raise ValueError(
            f"Canales inválidos '{channels}'. Opciones: {', '.join(VALID_EFFECTCRAFT_CHANNELS)}."
        )
    if quality not in VALID_EFFECTCRAFT_QUALITIES:
        raise ValueError(
            f"Calidad inválida '{quality}'. Opciones: {', '.join(VALID_EFFECTCRAFT_QUALITIES)}."
        )
    if resolution not in VALID_EFFECTCRAFT_RESOLUTIONS:
        raise ValueError(
            f"Resolución inválida '{resolution}'. "
            f"Opciones: {', '.join(VALID_EFFECTCRAFT_RESOLUTIONS)}."
        )
    if fps is not None and fps <= 0:
        raise ValueError(f"FPS inválido: {fps}. Debe ser entero positivo.")
    if start is not None and start < 0:
        raise ValueError(f"Tiempo de inicio inválido: {start}. Debe ser >= 0.")
    if end is not None and end <= 0:
        raise ValueError(f"Tiempo de fin inválido: {end}. Debe ser > 0.")
    if start is not None and end is not None and end <= start:
        raise ValueError(
            f"Rango temporal inválido: end ({end}) debe ser mayor que start ({start})."
        )
    if time_sec is not None and time_sec < 0:
        raise ValueError(f"Tiempo de frame inválido: {time_sec}. Debe ser >= 0.")

    source_label: str
    source_hash: str
    resolved_project: Path | None = None
    resolved_template: Path | None = None

    if project_path is not None:
        resolved_project = Path(project_path).expanduser().resolve()
        if not resolved_project.is_file():
            raise FileNotFoundError(f"Proyecto EffectCraft no encontrado: {resolved_project}")
        source_label = str(resolved_project)
        source_hash = hash_file_sha256(resolved_project)
    elif template_path is not None:
        resolved_template = Path(template_path).expanduser().resolve()
        if not resolved_template.is_file():
            raise FileNotFoundError(f"Plantilla EffectCraft no encontrada: {resolved_template}")
        source_label = str(resolved_template)
        source_hash = hash_file_sha256(resolved_template)
    else:
        source_label = "demo"
        source_hash = "demo"

    values_payload: Any = None
    resolved_values_file: Path | None = None
    if isinstance(template_values, dict):
        values_payload = template_values
    elif template_values is not None:
        resolved_values_file = Path(template_values).expanduser().resolve()
        if not resolved_values_file.is_file():
            raise FileNotFoundError(f"Archivo --values no encontrado: {resolved_values_file}")
        try:
            json.loads(resolved_values_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Archivo --values contiene JSON inválido ({resolved_values_file}): {exc}"
            ) from exc
        values_payload = hash_file_sha256(resolved_values_file)

    effective_webm_codec = webm_codec or (
        "vp9" if effective_fmt == "webm" and channels == "rgba" else None
    )
    effective_prores = prores_profile or (
        "4444" if effective_fmt == "prores" and channels == "rgba" else None
    )

    cache_key = compute_artcraft_cache_key(
        {
            "engine": "effectcraft",
            "cli_version": get_cli_version("effectcraft") or "unknown",
            "source_hash": source_hash,
            "values": values_payload,
            "comp": comp,
            "format": effective_fmt,
            "channels": channels,
            "quality": quality,
            "resolution": resolution,
            "fps": fps,
            "start": start,
            "end": end,
            "frame_only": frame_only,
            "time_sec": time_sec,
            "webm_codec": effective_webm_codec,
            "prores_profile": effective_prores,
            "output_ext": target.suffix.lower(),
        }
    )

    if not force and is_cache_hit(target, cache_key):
        return EffectCraftRenderResult(
            source=source_label,
            output_path=target,
            fmt=effective_fmt,
            channels=channels,
            quality=quality,
            fps=fps,
            frame_only=frame_only,
            cached=True,
            cache_key=cache_key,
            duration_ms=0,
        )

    target.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="vp_effectcraft_") as tmp_dir:
        values_arg_path = resolved_values_file
        if isinstance(template_values, dict):
            values_arg_path = Path(tmp_dir) / "values.json"
            values_arg_path.write_text(
                json.dumps(template_values, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

        cli_args: list[str] = []
        if gpu:
            cli_args.append("--gpu")
        if resolved_project is not None:
            cli_args.extend(["--project", str(resolved_project)])
        elif demo:
            cli_args.append("--demo")

        if frame_only:
            cli_args.append("render-frame")
            if resolved_template is not None:
                cli_args.extend(["--template", str(resolved_template)])
                if values_arg_path is not None:
                    cli_args.extend(["--values", str(values_arg_path)])
            if comp:
                cli_args.extend(["--comp", comp])
            if time_sec is not None:
                cli_args.extend(["--time", str(time_sec)])
            if channels == "rgba":
                cli_args.append("--transparent")
            cli_args.extend(["--out", str(target)])
        else:
            cli_args.append("render")
            if resolved_template is not None:
                cli_args.extend(["--template", str(resolved_template)])
                if values_arg_path is not None:
                    cli_args.extend(["--values", str(values_arg_path)])
            if comp:
                cli_args.extend(["--comp", comp])
            cli_args.extend(
                [
                    "--out",
                    str(target),
                    "--format",
                    effective_fmt,
                    "--channels",
                    channels,
                    "--quality",
                    quality,
                    "--resolution",
                    resolution,
                ]
            )
            if fps is not None:
                cli_args.extend(["--fps", str(fps)])
            if start is not None:
                cli_args.extend(["--start", str(start)])
            if end is not None:
                cli_args.extend(["--end", str(end)])
            if effective_webm_codec is not None:
                cli_args.extend(["--webm-codec", effective_webm_codec])
            if effective_prores is not None:
                cli_args.extend(["--prores", effective_prores])

        res = run_artcraft_cli("effectcraft", cli_args, timeout=timeout, check=True)

    if not target.is_file() or target.stat().st_size == 0:
        raise RuntimeError(f"EffectCraft finalizó sin generar el archivo de salida: {target}")

    record_cache_entry(target, cache_key)
    return EffectCraftRenderResult(
        source=source_label,
        output_path=target,
        fmt=effective_fmt,
        channels=channels,
        quality=quality,
        fps=fps,
        frame_only=frame_only,
        cached=False,
        cache_key=cache_key,
        duration_ms=res.duration_ms,
    )


__all__ = [
    "VALID_EFFECTCRAFT_CHANNELS",
    "VALID_EFFECTCRAFT_FORMATS",
    "VALID_EFFECTCRAFT_QUALITIES",
    "VALID_EFFECTCRAFT_RESOLUTIONS",
    "EffectCraftRenderResult",
    "render_with_effectcraft",
]
