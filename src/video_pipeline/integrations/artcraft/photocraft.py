"""Adaptador de producción headless para PhotoCraft (inspección, conversión y retoque PSD/PNG)."""

from __future__ import annotations

import json
from collections.abc import Sequence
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

VALID_PHOTOCRAFT_METADATA: tuple[str, ...] = ("all", "none", "scrub")

PHOTOCRAFT_PRESETS: dict[str, dict[str, Any]] = {
    "convert": {
        "description": "Conversión limpia entre PSD, .pcraft, PNG, JPG, WebP, TIFF o EXR.",
        "commands": (),
    },
    "thumbnail_pop": {
        "description": "Acabado de portada YouTube/Shorts: vibrance, contraste y smart sharpen.",
        "commands": (
            ("image.adjustments.vibrance", {"vibrance": 18, "saturation": 6}),
            ("image.adjustments.brightnessContrast", {"brightness": 4, "contrast": 12}),
            ("filter.sharpen.smartSharpen", {"amount": 65, "radius": 1.2, "reduceNoise": 15}),
        ),
    },
    "editorial_clean": {
        "description": "Contraste suave y nitidez controlada para estilo editorial.",
        "commands": (
            ("image.adjustments.brightnessContrast", {"brightness": 2, "contrast": 6}),
            ("filter.sharpen.smartSharpen", {"amount": 40, "radius": 0.9, "reduceNoise": 10}),
        ),
    },
    "sharpen_crisp": {
        "description": "Enfoque nítido para capturas técnicas, diagramas o recortes.",
        "commands": (
            ("filter.sharpen.smartSharpen", {"amount": 80, "radius": 1.0, "reduceNoise": 10}),
        ),
    },
}


@dataclass(frozen=True)
class PhotoCraftImageResult:
    """Resultado estructurado de un procesamiento de imagen con PhotoCraft."""

    input_path: Path
    output_path: Path
    preset: str
    commands_count: int
    cached: bool
    cache_key: str
    duration_ms: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "input": str(self.input_path),
            "output": str(self.output_path),
            "preset": self.preset,
            "commands_count": self.commands_count,
            "cached": self.cached,
            "cache_key": self.cache_key,
            "duration_ms": self.duration_ms,
        }


def inspect_image_with_photocraft(
    input_path: str | Path,
    *,
    detail: bool = False,
    timeout: int = 30,
) -> dict[str, Any]:
    """Inspecciona un documento PSD/.pcraft/PNG/WebP vía `photocraft-cli info --compact`."""
    source = Path(input_path).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Archivo de imagen no encontrado: {source}")
    args = ["info", "--compact"]
    if detail:
        args.append("--detail")
    args.append(str(source))
    res = run_artcraft_cli("photocraft", args, timeout=timeout, check=True)
    try:
        parsed = json.loads(res.stdout)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Salida JSON inválida de photocraft-cli info: {exc}") from exc
    if not isinstance(parsed, dict):
        return {"raw": parsed}
    return parsed


def process_image_with_photocraft(
    input_path: str | Path,
    output_path: str | Path,
    *,
    preset: str = "convert",
    commands: Sequence[tuple[str, dict[str, Any]]] | None = None,
    quality: int | None = None,
    metadata: str = "scrub",
    gpu: bool = False,
    force: bool = False,
    timeout: int = 120,
) -> PhotoCraftImageResult:
    """
    Procesa o convierte una imagen/documento PSD de forma headless con PhotoCraft y caché SHA-256.
    """
    if preset not in PHOTOCRAFT_PRESETS:
        valid = ", ".join(PHOTOCRAFT_PRESETS)
        raise ValueError(f"Preset PhotoCraft inválido '{preset}'. Opciones: {valid}.")
    if metadata not in VALID_PHOTOCRAFT_METADATA:
        valid_meta = ", ".join(VALID_PHOTOCRAFT_METADATA)
        raise ValueError(f"Política de metadatos inválida '{metadata}'. Opciones: {valid_meta}.")
    if quality is not None and not (1 <= quality <= 100):
        raise ValueError(f"Calidad inválida ({quality}). Debe estar entre 1 y 100.")

    source = Path(input_path).expanduser().resolve()
    target = Path(output_path).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Imagen de entrada no encontrada: {source}")
    if source == target:
        raise ValueError("La ruta de salida no puede ser igual a la de entrada.")

    preset_cmds = list(PHOTOCRAFT_PRESETS[preset]["commands"])
    extra_cmds = [(cmd_id, dict(params)) for cmd_id, params in (commands or ())]
    all_cmds = [*preset_cmds, *extra_cmds]

    cache_key = compute_artcraft_cache_key(
        {
            "engine": "photocraft",
            "cli_version": get_cli_version("photocraft") or "unknown",
            "input_sha256": hash_file_sha256(source),
            "output_ext": target.suffix.lower(),
            "preset": preset,
            "commands": all_cmds,
            "quality": quality,
            "metadata": metadata,
        }
    )

    if not force and is_cache_hit(target, cache_key):
        return PhotoCraftImageResult(
            input_path=source,
            output_path=target,
            preset=preset,
            commands_count=len(all_cmds),
            cached=True,
            cache_key=cache_key,
            duration_ms=0,
        )

    target.parent.mkdir(parents=True, exist_ok=True)
    flat_raster_exts = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"}
    allow_scrub = target.suffix.lower() in flat_raster_exts
    effective_meta = metadata if (metadata != "scrub" or allow_scrub) else "none"

    if not all_cmds:
        cli_args: list[str] = ["convert"]
        if gpu:
            cli_args.append("--gpu")
        if quality is not None:
            cli_args.extend(["--quality", str(quality)])
        cli_args.extend(["--metadata", effective_meta, str(source), str(target)])
    else:
        cli_args = ["run", str(source)]
        if gpu:
            cli_args.append("--gpu")
        for cmd_id, params in all_cmds:
            cli_args.extend(["--cmd", cmd_id])
            if params:
                cli_args.extend(["--params", json.dumps(params, ensure_ascii=False)])
        if quality is not None:
            cli_args.extend(["--quality", str(quality)])
        cli_args.extend(["--metadata", effective_meta, "--out", str(target)])

    res = run_artcraft_cli("photocraft", cli_args, timeout=timeout, check=True)
    if not target.is_file() or target.stat().st_size == 0:
        raise RuntimeError(f"PhotoCraft finalizó sin generar la imagen de salida: {target}")

    record_cache_entry(target, cache_key)
    return PhotoCraftImageResult(
        input_path=source,
        output_path=target,
        preset=preset,
        commands_count=len(all_cmds),
        cached=False,
        cache_key=cache_key,
        duration_ms=res.duration_ms,
    )


__all__ = [
    "PHOTOCRAFT_PRESETS",
    "VALID_PHOTOCRAFT_METADATA",
    "PhotoCraftImageResult",
    "inspect_image_with_photocraft",
    "process_image_with_photocraft",
]
