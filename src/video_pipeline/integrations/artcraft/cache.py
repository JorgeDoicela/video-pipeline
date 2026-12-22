"""Caché determinista SHA-256 con escritura atómica concurrente y metadatos persistentes."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

ARTCRAFT_CACHE_FILENAME = ".artcraft_cache.json"
_HASH_CHUNK_BYTES = 1024 * 1024


def hash_file_sha256(path: Path) -> str:
    """Calcula el SHA-256 por bloques de un archivo en disco."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(_HASH_CHUNK_BYTES)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def compute_artcraft_cache_key(payload: dict[str, Any]) -> str:
    """Genera un hash SHA-256 determinista del contrato completo de una operación."""
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def load_cache_index(output_dir: Path) -> dict[str, dict[str, Any]]:
    """Carga el índice `.artcraft_cache.json` normalizando entradas a `{key, metadata}`."""
    cache_path = output_dir / ARTCRAFT_CACHE_FILENAME
    if not cache_path.is_file():
        return {}
    try:
        raw = json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    if not isinstance(raw, dict):
        return {}
    normalized: dict[str, dict[str, Any]] = {}
    for name, entry in raw.items():
        if isinstance(entry, str):
            normalized[str(name)] = {"key": entry, "metadata": None}
        elif isinstance(entry, dict) and isinstance(entry.get("key"), str):
            meta = entry.get("metadata")
            normalized[str(name)] = {
                "key": entry["key"],
                "metadata": meta if isinstance(meta, dict) else None,
            }
    return normalized


def lookup_cache_entry(output_path: Path, cache_key: str) -> tuple[bool, dict[str, Any] | None]:
    """Comprueba si `output_path` coincide con `cache_key` y devuelve `(hit, metadata)`."""
    if not output_path.is_file() or output_path.stat().st_size == 0:
        return False, None
    index = load_cache_index(output_path.parent)
    entry = index.get(output_path.name)
    if entry is None or entry.get("key") != cache_key:
        return False, None
    return True, entry.get("metadata")


def is_cache_hit(output_path: Path, cache_key: str) -> bool:
    """Comprueba si `output_path` existe en disco y coincide con el `cache_key` registrado."""
    hit, _ = lookup_cache_entry(output_path, cache_key)
    return hit


def record_cache_entry(
    output_path: Path,
    cache_key: str,
    *,
    metadata: dict[str, Any] | None = None,
) -> None:
    """Persiste la entrada `output_path.name -> {key, metadata}` con reemplazo atómico seguro."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    index = load_cache_index(output_path.parent)
    index[output_path.name] = {"key": cache_key, "metadata": metadata}
    cache_path = output_path.parent / ARTCRAFT_CACHE_FILENAME
    serialized = json.dumps(index, indent=2, sort_keys=True, ensure_ascii=False) + "\n"

    fd, tmp_name = tempfile.mkstemp(
        dir=str(output_path.parent),
        prefix=".artcraft_cache_",
        suffix=".tmp",
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(serialized)
        os.replace(tmp_path, cache_path)
    except BaseException:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


__all__ = [
    "ARTCRAFT_CACHE_FILENAME",
    "compute_artcraft_cache_key",
    "hash_file_sha256",
    "is_cache_hit",
    "load_cache_index",
    "lookup_cache_entry",
    "record_cache_entry",
]
