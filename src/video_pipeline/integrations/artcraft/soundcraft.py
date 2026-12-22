"""Adaptador de producción headless para SoundCraft (conversión, cadena de voz y mastering)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from video_pipeline.integrations.artcraft.cache import (
    compute_artcraft_cache_key,
    hash_file_sha256,
    lookup_cache_entry,
    record_cache_entry,
)
from video_pipeline.integrations.artcraft.doctor import get_cli_version
from video_pipeline.integrations.artcraft.runner import run_artcraft_cli

VALID_SOUNDCRAFT_BIT_DEPTHS: tuple[str, ...] = ("16", "24", "32f")

SOUNDCRAFT_PRESETS: dict[str, dict[str, Any]] = {
    "convert": {
        "description": "Conversión y normalización lossless sin sesión DAW (soundcraft-cli convert).",
        "mode": "convert",
        "plugins": (),
    },
    "voice_polish": {
        "description": "Cadena de voz en DAW: gate, EQ 7 bandas, de-esser, compresor y maximizer.",
        "mode": "daw",
        "plugins": ("expander_gate", "eq_7band", "de_esser", "compressor", "maximizer"),
    },
    "master_broadcast": {
        "description": "Mastering limpio de mezcla: EQ 7 bandas, compresor y maximizer.",
        "mode": "daw",
        "plugins": ("eq_7band", "compressor", "maximizer"),
    },
}


@dataclass(frozen=True)
class SoundCraftAudioResult:
    """Resultado estructurado de un procesamiento de audio con SoundCraft."""

    input_path: Path
    output_path: Path
    preset: str
    sample_rate: int | None
    bit_depth: str
    normalize: bool
    cached: bool
    cache_key: str
    duration_ms: int
    metrics: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "input": str(self.input_path),
            "output": str(self.output_path),
            "preset": self.preset,
            "sample_rate": self.sample_rate,
            "bit_depth": self.bit_depth,
            "normalize": self.normalize,
            "cached": self.cached,
            "cache_key": self.cache_key,
            "duration_ms": self.duration_ms,
            "metrics": self.metrics,
        }


def _parse_bounce_metrics(stdout: str) -> dict[str, Any] | None:
    """Extrae el JSON de métricas post-bounce (lufs, peak_db, true_peak_db) si SoundCraft lo emite."""
    for raw_line in reversed(stdout.splitlines()):
        line = raw_line.strip()
        if not line.startswith("{"):
            continue
        try:
            parsed = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict) and any(
            k in parsed for k in ("lufs", "peak_db", "true_peak_db")
        ):
            return parsed
    return None


def inspect_audio_with_soundcraft(
    input_path: str | Path,
    *,
    timeout: int = 30,
) -> dict[str, Any]:
    """Inspecciona metadatos de un archivo de audio o sesión `.scraft` vía `soundcraft-cli info`."""
    source = Path(input_path).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Archivo de audio/sesión no encontrado: {source}")
    res = run_artcraft_cli("soundcraft", ["info", str(source)], timeout=timeout, check=True)
    try:
        parsed = json.loads(res.stdout)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Salida JSON inválida de soundcraft-cli info: {exc}") from exc
    if not isinstance(parsed, dict):
        return {"raw": parsed}
    return parsed


def process_audio_with_soundcraft(
    input_path: str | Path,
    output_path: str | Path,
    *,
    preset: str = "convert",
    sample_rate: int | None = None,
    bit_depth: str = "24",
    normalize: bool = False,
    commands: Sequence[tuple[str, dict[str, Any]]] | None = None,
    force: bool = False,
    timeout: int = 180,
) -> SoundCraftAudioResult:
    """
    Procesa un archivo de audio de forma headless y determinista con SoundCraft:
      - `preset="convert"`: usa `soundcraft-cli convert` (resample, bit-depth, normalización).
      - `preset="voice_polish"` / `"master_broadcast"` o `commands` explícitos:
        importa el audio en una sesión DAW headless, aplica la cadena de plugins/comandos
        y realiza `--bounce` al archivo destino.
    Incluye caché SHA-256 determinista en `<output_dir>/.artcraft_cache.json`.
    """
    if preset not in SOUNDCRAFT_PRESETS:
        valid = ", ".join(SOUNDCRAFT_PRESETS)
        raise ValueError(f"Preset SoundCraft inválido '{preset}'. Opciones: {valid}.")
    if bit_depth not in VALID_SOUNDCRAFT_BIT_DEPTHS:
        valid_bd = ", ".join(VALID_SOUNDCRAFT_BIT_DEPTHS)
        raise ValueError(f"Bit depth inválido '{bit_depth}'. Opciones: {valid_bd}.")
    if sample_rate is not None and sample_rate <= 0:
        raise ValueError(f"Sample rate inválido: {sample_rate}. Debe ser entero positivo.")

    source = Path(input_path).expanduser().resolve()
    target = Path(output_path).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Archivo de audio de entrada no encontrado: {source}")
    if source == target:
        raise ValueError("La ruta de salida no puede ser igual a la de entrada.")

    custom_cmds = [(cmd_id, dict(params)) for cmd_id, params in (commands or ())]
    cache_key = compute_artcraft_cache_key(
        {
            "engine": "soundcraft",
            "cli_version": get_cli_version("soundcraft") or "unknown",
            "input_sha256": hash_file_sha256(source),
            "output_ext": target.suffix.lower(),
            "preset": preset,
            "sample_rate": sample_rate,
            "bit_depth": bit_depth,
            "normalize": normalize,
            "commands": custom_cmds,
        }
    )

    hit, cached_metrics = lookup_cache_entry(target, cache_key)
    if not force and hit:
        return SoundCraftAudioResult(
            input_path=source,
            output_path=target,
            preset=preset,
            sample_rate=sample_rate,
            bit_depth=bit_depth,
            normalize=normalize,
            cached=True,
            cache_key=cache_key,
            duration_ms=0,
            metrics=cached_metrics,
        )

    target.parent.mkdir(parents=True, exist_ok=True)
    spec = SOUNDCRAFT_PRESETS[preset]

    if spec["mode"] == "convert" and not custom_cmds:
        cli_args: list[str] = ["convert", "--bit-depth", bit_depth]
        if sample_rate is not None:
            cli_args.extend(["--rate", str(sample_rate)])
        if normalize:
            cli_args.append("--normalize")
        cli_args.extend([str(source), str(target)])
    else:
        cli_args = ["run"]
        track_params = json.dumps(
            {"name": "audio_in", "kind": "audio", "format": "stereo"},
            ensure_ascii=False,
        )
        import_params = json.dumps(
            {"path": str(source), "new_tracks": False},
            ensure_ascii=False,
        )
        cli_args.extend(["--cmd", f"track.new={track_params}"])
        cli_args.extend(["--cmd", f"file.import_audio={import_params}"])
        for slot, plugin_id in enumerate(spec["plugins"]):
            insert_params = json.dumps(
                {"slot": slot, "plugin": plugin_id},
                ensure_ascii=False,
            )
            cli_args.extend(["--cmd", f"mix.insert={insert_params}"])
        for cmd_id, params in custom_cmds:
            encoded = json.dumps(params, ensure_ascii=False)
            cli_args.extend(["--cmd", f"{cmd_id}={encoded}"])
        cli_args.extend(["--bounce", str(target)])

    res = run_artcraft_cli("soundcraft", cli_args, timeout=timeout, check=True)
    if not target.is_file() or target.stat().st_size == 0:
        raise RuntimeError(f"SoundCraft finalizó sin generar el archivo de salida: {target}")

    metrics = _parse_bounce_metrics(res.stdout)
    record_cache_entry(target, cache_key, metadata=metrics)
    return SoundCraftAudioResult(
        input_path=source,
        output_path=target,
        preset=preset,
        sample_rate=sample_rate,
        bit_depth=bit_depth,
        normalize=normalize,
        cached=False,
        cache_key=cache_key,
        duration_ms=res.duration_ms,
        metrics=metrics,
    )


__all__ = [
    "SOUNDCRAFT_PRESETS",
    "VALID_SOUNDCRAFT_BIT_DEPTHS",
    "SoundCraftAudioResult",
    "inspect_audio_with_soundcraft",
    "process_audio_with_soundcraft",
]
