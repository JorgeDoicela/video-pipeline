"""Motor de escenas 3D narrativas con Blender (EEVEE) y caché determinista SHA-256."""

from __future__ import annotations

from video_pipeline.integrations.blender.doctor import (
    check_blender_environment,
    detect_eevee_engine,
)
from video_pipeline.integrations.blender.presets import BLENDER_PRESETS, preset_source
from video_pipeline.integrations.blender.runner import (
    BLENDER_ASPECT_RESOLUTIONS,
    BLENDER_CACHE_FILENAME,
    BLENDER_SCRIPTS_DIR,
    BlenderRenderResult,
    build_blender_render_command,
    build_ffmpeg_encode_command,
    compute_blender_cache_key,
    list_blender_assets,
    render_blender_scene,
    resolve_blender_render_spec,
    resolve_blender_script,
    scaffold_blender_scene,
)
from video_pipeline.integrations.blender.world import WORLD_MOODS

__all__ = [
    "BLENDER_ASPECT_RESOLUTIONS",
    "BLENDER_CACHE_FILENAME",
    "BLENDER_PRESETS",
    "BLENDER_SCRIPTS_DIR",
    "WORLD_MOODS",
    "BlenderRenderResult",
    "build_blender_render_command",
    "build_ffmpeg_encode_command",
    "check_blender_environment",
    "compute_blender_cache_key",
    "detect_eevee_engine",
    "list_blender_assets",
    "preset_source",
    "render_blender_scene",
    "resolve_blender_render_spec",
    "resolve_blender_script",
    "scaffold_blender_scene",
]
