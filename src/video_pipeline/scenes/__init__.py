"""Motor Multi-Escena (Storyboard) y Librería de 42 Componentes Narrativos."""

from __future__ import annotations

from video_pipeline.scenes.asset_sync import (
    _ensure_runtime_scripts,
    _sync_local_3d_assets,
    _sync_local_image_assets,
    _sync_local_video_assets,
)
from video_pipeline.scenes.auto_storyboard import (
    _select_component_for_text,
    build_storyboard_from_transcript,
)
from video_pipeline.scenes.compiler import (
    align_storyboard_to_transcript,
    attach_audio_track_to_html,
    build_storyboard_html_and_gsap,
    export_scene_subcompositions,
    extract_scene_color_schemes,
    extract_sfx_events,
    inject_storyboard_into_html,
    load_storyboard,
    snap_storyboard_to_beats,
)
from video_pipeline.scenes.components import COMPONENT_REGISTRY, _resolve_manim_clip_filename
from video_pipeline.scenes.css import (
    _COMPONENT_CSS_BLOCKS,
    _SCENES_BASE_CSS,
    build_scenes_css,
)
from video_pipeline.scenes.models import (
    ACCENT_TOKEN_MAP,
    VALID_ATMOSPHERES,
    VALID_CAPTION_POSITIONS,
    VALID_OVERLAY_POSITIONS,
    VALID_OVERLAY_TYPES,
    VALID_PRESENTATIONS,
    VALID_TRANSITIONS,
    ComponentRenderer,
    OverlaySpec,
    SceneSpec,
    StoryboardSpec,
)
from video_pipeline.scenes.overlays import OVERLAY_ALLOWED_PROPS, render_scene_overlays
from video_pipeline.scenes.schemas import (
    COMPONENT_SCHEMAS,
    ComponentSchema,
    PropSpec,
    describe_components,
    get_component_schema,
    list_component_summaries,
)
from video_pipeline.scenes.validator import (
    ValidationIssue,
    ValidationReport,
    validate_storyboard,
    validate_storyboard_file,
)

__all__ = [
    "ACCENT_TOKEN_MAP",
    "COMPONENT_REGISTRY",
    "COMPONENT_SCHEMAS",
    "OVERLAY_ALLOWED_PROPS",
    "VALID_ATMOSPHERES",
    "VALID_CAPTION_POSITIONS",
    "VALID_OVERLAY_POSITIONS",
    "VALID_OVERLAY_TYPES",
    "VALID_PRESENTATIONS",
    "VALID_TRANSITIONS",
    "ComponentRenderer",
    "ComponentSchema",
    "OverlaySpec",
    "PropSpec",
    "SceneSpec",
    "StoryboardSpec",
    "ValidationIssue",
    "ValidationReport",
    "_COMPONENT_CSS_BLOCKS",
    "_SCENES_BASE_CSS",
    "_ensure_runtime_scripts",
    "_resolve_manim_clip_filename",
    "_select_component_for_text",
    "_sync_local_3d_assets",
    "_sync_local_image_assets",
    "_sync_local_video_assets",
    "align_storyboard_to_transcript",
    "attach_audio_track_to_html",
    "build_scenes_css",
    "build_storyboard_from_transcript",
    "build_storyboard_html_and_gsap",
    "describe_components",
    "export_scene_subcompositions",
    "extract_scene_color_schemes",
    "extract_sfx_events",
    "get_component_schema",
    "inject_storyboard_into_html",
    "list_component_summaries",
    "load_storyboard",
    "render_scene_overlays",
    "snap_storyboard_to_beats",
    "validate_storyboard",
    "validate_storyboard_file",
]
