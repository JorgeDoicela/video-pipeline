"""Fachada de transición hacia `video_pipeline.audio.mix` (Fase 2-5)."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
for _candidate in (_ROOT / "src", _ROOT):
    if _candidate.is_dir() and str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))

from video_pipeline.audio.mix import (  # noqa: E402, F401
    SfxEvent,
    build_sfx_mix_command,
    mix_storyboard_audio,
    resolve_ffmpeg,
)
