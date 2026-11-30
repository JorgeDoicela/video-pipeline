"""Integración Manim Community (doctor, paleta sincronizada, 7 presets y runner)."""

from __future__ import annotations

from video_pipeline.integrations.manim.doctor import check_manim_environment, resolve_manim
from video_pipeline.integrations.manim.palette import (
    apply_pipeline_background,
    build_scene_header,
    get_pipeline_palette,
    is_transparent_render,
    is_vertical_aspect,
    manim_theme_palette,
)
from video_pipeline.integrations.manim.presets import (
    MANIM_PRESETS,
    SEED_MANIM_SCENES,
    _preset_source,
)
from video_pipeline.integrations.manim.runner import (
    ASPECT_RESOLUTIONS,
    MANIM_SCRIPTS_DIR,
    MANIM_VIDEOS_DIR,
    ManimRenderResult,
    _locate_rendered_video,
    _sanitize_slug,
    build_manim_env,
    build_manim_render_command,
    detect_scene_classes,
    list_manim_assets,
    render_manim_scene,
    resolve_resolution_and_fps,
    scaffold_manim_scene,
    seed_manim_library,
)

__all__ = [
    "ASPECT_RESOLUTIONS",
    "MANIM_PRESETS",
    "MANIM_SCRIPTS_DIR",
    "MANIM_VIDEOS_DIR",
    "SEED_MANIM_SCENES",
    "ManimRenderResult",
    "_locate_rendered_video",
    "_preset_source",
    "_sanitize_slug",
    "apply_pipeline_background",
    "build_manim_env",
    "build_manim_render_command",
    "build_scene_header",
    "check_manim_environment",
    "detect_scene_classes",
    "get_pipeline_palette",
    "is_transparent_render",
    "is_vertical_aspect",
    "list_manim_assets",
    "manim_theme_palette",
    "render_manim_scene",
    "resolve_manim",
    "resolve_resolution_and_fps",
    "scaffold_manim_scene",
    "seed_manim_library",
]
