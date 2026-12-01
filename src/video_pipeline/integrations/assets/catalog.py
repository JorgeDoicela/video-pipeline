"""Inventario local de assets resuelto sobre la cascada de workspace."""

from __future__ import annotations

from pathlib import Path

from video_pipeline.domain.paths import resolve_asset_search_dirs
from video_pipeline.domain.runtime import REPO_ROOT as _REPO_ROOT
from video_pipeline.domain.runtime import resolve_project_dir


def list_local_assets(
    *,
    project: str | Path | None = None,
    channel: str | None = None,
    workspace_root: str | Path | None = None,
) -> dict[str, list[str]]:
    """
    Devuelve el inventario unificado de assets disponibles en la cascada activa
    (proyecto -> canal -> workspace -> assets/ semilla del motor), sin duplicados.
    """
    proj_dir = resolve_project_dir(project, base_dir=_REPO_ROOT) if project is not None else None

    def _collect(kind: str, exts: set[str], use_stem: bool) -> list[str]:
        found: set[str] = set()
        for d in resolve_asset_search_dirs(
            kind,
            project_dir=proj_dir,
            channel=channel,
            workspace_root=workspace_root,
            base_dir=_REPO_ROOT,
        ):
            if not d.exists():
                continue
            for p in d.iterdir():
                if p.is_file() and p.suffix.lower() in exts:
                    found.add(p.stem if use_stem else p.name)
        return sorted(found)

    return {
        "icons": _collect("icons", {".svg"}, use_stem=True),
        "maps": _collect("maps", {".svg"}, use_stem=True),
        "audio": _collect("audio", {".wav"}, use_stem=True),
        "music": _collect("music", {".wav", ".mp3"}, use_stem=True),
        "images": _collect("images", {".png", ".webp", ".jpg", ".jpeg", ".svg"}, use_stem=False),
        "models": _collect("models", {".glb", ".gltf"}, use_stem=False),
        "videos": _collect("videos", {".mp4", ".webm", ".mov"}, use_stem=False),
    }
