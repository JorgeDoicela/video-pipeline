"""Fachada de transición hacia `video_pipeline.design.renderer` (Fase 2-5)."""

from __future__ import annotations

import sys
from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if _SRC_DIR.is_dir() and str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from video_pipeline.design.renderer import (  # noqa: E402, F401
    apply_style_to_html,
    apply_style_to_project,
    build_root_css_block,
    generate_caption_css,
    generate_design_structural_css,
    inspect_project_design,
    parse_set_overrides,
    print_catalog,
    upsert_marked_css_block,
)
