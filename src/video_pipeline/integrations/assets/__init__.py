"""Gestor de assets abiertos (Iconify SVG, mapas Natural Earth, audio CC0 y Blender 3D)."""

from __future__ import annotations

from video_pipeline.integrations.assets._http import USER_AGENT, _http_get_bytes, _sanitize_slug
from video_pipeline.integrations.assets.audio_cc0 import (
    FREESOUND_SEARCH_URL,
    _resolve_freesound_preview_url,
    build_audio_normalize_command,
    fetch_audio_cc0,
)
from video_pipeline.integrations.assets.blender import (
    BASE_BLENDER_MODELS,
    compile_blender_to_glb,
    ensure_base_models,
    fetch_model,
    resolve_blender,
    validate_3d_model_bytes,
)
from video_pipeline.integrations.assets.catalog import list_local_assets
from video_pipeline.integrations.assets.icons import (
    BASE_ICONS,
    ICONIFY_API_BASE,
    ensure_base_icons,
    fetch_icon,
    normalize_iconify_svg,
)
from video_pipeline.integrations.assets.maps import (
    NATURAL_EARTH_110M_URL,
    compile_geojson_to_radar_svg,
    fetch_map,
)
from video_pipeline.integrations.assets.video_prep import (
    build_hyperframes_video_prep_command,
    prepare_video_for_hyperframes,
)

__all__ = [
    "BASE_BLENDER_MODELS",
    "BASE_ICONS",
    "FREESOUND_SEARCH_URL",
    "ICONIFY_API_BASE",
    "NATURAL_EARTH_110M_URL",
    "USER_AGENT",
    "_http_get_bytes",
    "_resolve_freesound_preview_url",
    "_sanitize_slug",
    "build_audio_normalize_command",
    "build_hyperframes_video_prep_command",
    "compile_blender_to_glb",
    "compile_geojson_to_radar_svg",
    "ensure_base_icons",
    "ensure_base_models",
    "fetch_audio_cc0",
    "fetch_icon",
    "fetch_map",
    "fetch_model",
    "list_local_assets",
    "normalize_iconify_svg",
    "prepare_video_for_hyperframes",
    "resolve_blender",
    "validate_3d_model_bytes",
]
