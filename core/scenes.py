#!/usr/bin/env python3
"""Fachada de transición hacia `video_pipeline.scenes` (Fase 3-5)."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
for _candidate in (_ROOT / "src", _ROOT):
    if _candidate.is_dir() and str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))

from video_pipeline.domain.runtime import REPO_ROOT  # noqa: E402, F401
from video_pipeline.scenes import (  # noqa: E402, F401
    _COMPONENT_CSS_BLOCKS,
    _SCENES_BASE_CSS,
    ACCENT_TOKEN_MAP,
    COMPONENT_REGISTRY,
    VALID_ATMOSPHERES,
    VALID_CAPTION_POSITIONS,
    VALID_TRANSITIONS,
    ComponentRenderer,
    SceneSpec,
    StoryboardSpec,
    _ensure_runtime_scripts,
    _resolve_manim_clip_filename,
    _select_component_for_text,
    _sync_local_3d_assets,
    _sync_local_image_assets,
    _sync_local_video_assets,
    align_storyboard_to_transcript,
    attach_audio_track_to_html,
    build_scenes_css,
    build_storyboard_from_transcript,
    build_storyboard_html_and_gsap,
    extract_sfx_events,
    inject_storyboard_into_html,
    load_storyboard,
)
