"""Helpers compartidos y contexto de proyecto activo para renderizadores de escenas."""

from __future__ import annotations

import re
from contextvars import ContextVar
from pathlib import Path

from video_pipeline.scenes.models import ACCENT_TOKEN_MAP

_ACTIVE_PROJECT_DIR: ContextVar[Path | None] = ContextVar("_ACTIVE_PROJECT_DIR", default=None)


def _safe_id(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]", "_", raw.strip())
    return cleaned or "scene"


def _resolve_accent_css(accent: str | None) -> str | None:
    if not accent:
        return None
    key = accent.strip().lower()
    if key in ACCENT_TOKEN_MAP:
        return ACCENT_TOKEN_MAP[key]
    return accent.strip()
