"""Historial append-only de producciones (`catalog.jsonl`)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

CATALOG_FILENAME = "catalog.jsonl"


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
    with open(catalog_path, "a", encoding="utf-8") as fh:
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

    records: list[dict[str, Any]] = []
    for line in catalog_path.read_text(encoding="utf-8").splitlines():
        raw = line.strip()
        if not raw:
            continue
        try:
            item = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if channel and item.get("channel") != channel:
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
