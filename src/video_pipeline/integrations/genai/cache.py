"""Caché determinista por hash y presets `--quality draft|prod` para `integrations/genai/`.

Evita pagar llamadas repetidas a Gemini API cuando prompt, modelo, parámetros y archivos
de referencia no han cambiado, y permite iterar con modelos ligeros/baja resolución en
modo `draft`.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import shutil
import tempfile
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from video_pipeline.integrations.genai.client import (
    DEFAULT_IMAGE_MODEL,
    DEFAULT_MUSIC_MODEL,
    DEFAULT_TTS_MODEL,
    DEFAULT_VIDEO_MODEL,
)

CACHE_FILENAME = ".genai_cache.json"
VALID_QUALITIES = {"draft", "prod"}

DRAFT_IMAGE_MODEL = "gemini-3.1-flash-lite-image"
DRAFT_IMAGE_SIZE = "512"
DRAFT_TTS_MODEL = "gemini-3.8-flash-lite-tts"
DRAFT_VIDEO_RESOLUTION = "360p"


def resolve_quality_preset(
    kind: str,
    *,
    quality: str = "prod",
    model: str | None = None,
    image_size: str | None = None,
    resolution: str | None = None,
) -> dict[str, Any]:
    """Resuelve modelo y resolución efectivos según `--quality draft|prod` sin pisar overrides."""
    if quality not in VALID_QUALITIES:
        raise ValueError(f"Calidad inválida '{quality}'. Usa: {sorted(VALID_QUALITIES)}.")

    if kind == "image":
        eff_model = model or (DRAFT_IMAGE_MODEL if quality == "draft" else DEFAULT_IMAGE_MODEL)
        eff_size = (
            image_size
            if image_size is not None
            else (DRAFT_IMAGE_SIZE if quality == "draft" else None)
        )
        return {"model": eff_model, "image_size": eff_size}

    if kind == "video":
        eff_model = model or DEFAULT_VIDEO_MODEL
        eff_res = (
            resolution
            if resolution is not None
            else (DRAFT_VIDEO_RESOLUTION if quality == "draft" else "720p")
        )
        return {"model": eff_model, "resolution": eff_res}

    if kind == "tts":
        eff_model = model or (DRAFT_TTS_MODEL if quality == "draft" else DEFAULT_TTS_MODEL)
        return {"model": eff_model}

    if kind == "music":
        eff_model = model or DEFAULT_MUSIC_MODEL
        return {"model": eff_model}

    raise ValueError(f"Modalidad GenAI no soportada para preset de calidad: '{kind}'.")


def _hash_reference_item(item: str | Path) -> str:
    p = Path(item)
    if p.is_file():
        h = hashlib.sha256()
        with p.open("rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                h.update(chunk)
        return f"file:{p.name}:{h.hexdigest()}"
    return f"ref:{item}"


def compute_genai_cache_key(
    kind: str,
    model: str,
    params: dict[str, Any],
    ref_paths: Sequence[str | Path] = (),
) -> str:
    """Calcula un SHA-256 determinista a partir de modalidad, modelo, parámetros y referencias."""
    canonical = {
        "kind": kind,
        "model": model,
        "params": params,
        "refs": [_hash_reference_item(r) for r in ref_paths if r],
    }
    raw = json.dumps(canonical, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _load_cache_index(cache_dir: Path) -> dict[str, dict[str, Any]]:
    idx_file = cache_dir / CACHE_FILENAME
    if not idx_file.is_file():
        return {}
    try:
        data = json.loads(idx_file.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_cache_index(cache_dir: Path, data: dict[str, dict[str, Any]]) -> None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    idx_file = cache_dir / CACHE_FILENAME
    payload = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=".genai_cache_", suffix=".tmp", dir=str(cache_dir))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
        os.replace(tmp_name, idx_file)
    except Exception:
        with contextlib.suppress(OSError):
            os.unlink(tmp_name)
        raise


def lookup_cached_asset(
    cache_dir: Path,
    key: str,
    *,
    requested_output: str | Path | None = None,
) -> Path | None:
    """Busca un asset previamente generado por su hash; si existe en disco, lo reutiliza."""
    index = _load_cache_index(cache_dir)
    entry = index.get(key)
    if not isinstance(entry, dict):
        return None
    raw_path = entry.get("path")
    if not isinstance(raw_path, str) or not raw_path:
        return None
    cached = Path(raw_path)
    if not cached.is_absolute():
        cached = cache_dir / cached
    cached_resolved = cached.resolve()
    if not cached_resolved.is_relative_to(cache_dir.resolve()):
        return None
    if not cached_resolved.is_file() or cached_resolved.stat().st_size == 0:
        return None

    if requested_output:
        dest = Path(requested_output).resolve()
        if dest != cached_resolved:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(cached_resolved, dest)
        return dest
    return cached_resolved


def store_cached_asset(
    cache_dir: Path,
    key: str,
    output_path: Path,
    *,
    kind: str,
    model: str,
) -> None:
    """Registra en el índice de caché un asset recién generado (solo si reside dentro de cache_dir)."""
    if not output_path.is_file():
        return
    resolved_out = output_path.resolve()
    resolved_dir = cache_dir.resolve()
    if not resolved_out.is_relative_to(resolved_dir):
        return
    index = _load_cache_index(cache_dir)
    rel_path = str(resolved_out.relative_to(resolved_dir))
    index[key] = {
        "kind": kind,
        "model": model,
        "path": rel_path,
        "created_at": int(time.time()),
    }
    _save_cache_index(cache_dir, index)
