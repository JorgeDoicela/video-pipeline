"""Fachada de transición hacia `video_pipeline.design.catalog` (Fase 2-5)."""

from __future__ import annotations

import sys
from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if _SRC_DIR.is_dir() and str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from video_pipeline.design.catalog import (  # noqa: E402, F401
    CAPTION_STYLES,
    DEFAULT_CAPTION_STYLE,
    DEFAULT_DESIGN,
    DEFAULT_LAYOUT,
    DEFAULT_MOTION,
    DEFAULT_THEME,
    DESIGN_SYSTEMS,
    LAYOUT_VARIANTS,
    MOTION_PROFILES,
    OVERRIDABLE_KEYS,
    THEMES,
    CaptionStyle,
    DesignSystem,
    LayoutVariant,
    MotionProfile,
    VisualTheme,
    get_caption_style,
    get_design_system,
    get_layout_variant,
    get_motion_profile,
    get_theme,
)
