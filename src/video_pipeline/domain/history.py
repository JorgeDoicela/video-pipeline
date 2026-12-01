"""Historial append-only de producciones (`catalog.jsonl`)."""

from __future__ import annotations

import json
import os
import sys
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from video_pipeline.domain.paths import sanitize_channel_path

CATALOG_FILENAME = "catalog.jsonl"


@contextmanager
def _locked_append_file(path: Path):
    """Abre un archivo en modo append con lock inter-proceso portable (fcntl / msvcrt)."""
    with open(path, "a+", encoding="utf-8") as fh:
        if os.name == "nt":
            import msvcrt

            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
            fh.seek(0, os.SEEK_END)
            try:
                yield fh
                fh.flush()
            finally:
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            fh.seek(0, os.SEEK_END)
            try:
                yield fh
                fh.flush()
            finally:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def record_history_event(
    workspace_root: Path,
    *,
    action: str,
    project_slug: str,
    project_dir: Path,
    channel: str | None = None,
    profile: str | None = None,
    title: str | None = None,
    template: str | None = None,
    design: str | None = None,
    style: str | None = None,
    layout: str | None = None,
    motion: str | None = None,
    duration: float | None = None,
    output_video: Path | str | None = None,
    status: str = "ok",
) -> Path:
    """Registra un evento estructurado en <workspace_root>/catalog.jsonl (append-only)."""
    workspace_root.mkdir(parents=True, exist_ok=True)
    catalog_path = workspace_root / CATALOG_FILENAME

    try:
        rel_dir = project_dir.resolve().relative_to(workspace_root.resolve()).as_posix()
    except ValueError:
        rel_dir = str(project_dir.resolve())

    entry: dict[str, Any] = {
        "timestamp": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "action": action,
        "status": status,
        "project": project_slug,
        "channel": channel or "",
        "profile": profile or "",
        "title": title or "",
        "template": template or "",
        "design": design or "",
        "style": style or "",
        "layout": layout or "",
        "motion": motion or "",
        "duration": round(duration, 2) if duration is not None else None,
        "project_dir": rel_dir,
        "output_video": str(output_video) if output_video else "",
    }
    with _locked_append_file(catalog_path) as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return catalog_path


def load_history(
    workspace_root: Path,
    channel: str | None = None,
    profile: str | None = None,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Lee y filtra el historial de producciones desde catalog.jsonl (orden más reciente primero)."""
    catalog_path = workspace_root / CATALOG_FILENAME
    if not catalog_path.exists():
        return []

    norm_channel: str | None = None
    if channel:
        ch_rel = sanitize_channel_path(channel)
        norm_channel = ch_rel.as_posix() if ch_rel else channel.strip()

    records: list[dict[str, Any]] = []
    with open(catalog_path, encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, start=1):
            raw = line.strip()
            if not raw:
                continue
            try:
                item = json.loads(raw)
            except json.JSONDecodeError:
                print(
                    f"[History] Advertencia: línea corrupta #{line_no} omitida en '{catalog_path}'.",
                    file=sys.stderr,
                )
                continue
            if not isinstance(item, dict):
                continue
            if norm_channel and item.get("channel") != norm_channel:
                continue
            if profile and item.get("profile") != profile:
                continue
            records.append(item)

    records.reverse()
    if limit is not None and limit > 0:
        return records[:limit]
    return records


def print_history_table(records: list[dict[str, Any]], as_json: bool = False) -> None:
    if as_json:
        print(json.dumps(records, indent=2, ensure_ascii=False))
        return
    if not records:
        print("No hay registros en el historial todavía (catalog.jsonl).")
        return
    print("\n=== HISTORIAL DE PRODUCCIONES (más recientes primero) ===")
    for item in records:
        ts = item.get("timestamp", "")[:16].replace("T", " ")
        ch = item.get("channel") or "-"
        prof = item.get("profile") or "-"
        dur = f"{item['duration']}s" if item.get("duration") is not None else "-"
        print(
            f"  [{ts}] {item.get('action', ''):<8} | canal={ch:<14} | perfil={prof:<15} | "
            f"{item.get('project', '')} ({item.get('template', '')}, {item.get('design', '')}, {dur})"
        )
        if item.get("output_video"):
            print(f"    MP4: {item['output_video']}")
    print()
