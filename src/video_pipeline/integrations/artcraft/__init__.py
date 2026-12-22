"""Integración opcional y desacoplada con la suite local ArtCraft (CLI + MCP)."""

from __future__ import annotations

from video_pipeline.integrations.artcraft.cache import (
    ARTCRAFT_CACHE_FILENAME,
    compute_artcraft_cache_key,
    hash_file_sha256,
    is_cache_hit,
    lookup_cache_entry,
    record_cache_entry,
)
from video_pipeline.integrations.artcraft.discovery import (
    resolve_artcraft_cli,
    resolve_artcraft_launcher_mcp,
)
from video_pipeline.integrations.artcraft.doctor import (
    ArtCraftAppStatus,
    check_artcraft_environment,
    get_cli_version,
    inspect_artcraft_app,
)
from video_pipeline.integrations.artcraft.effectcraft import (
    VALID_EFFECTCRAFT_CHANNELS,
    VALID_EFFECTCRAFT_FORMATS,
    VALID_EFFECTCRAFT_QUALITIES,
    VALID_EFFECTCRAFT_RESOLUTIONS,
    EffectCraftRenderResult,
    render_with_effectcraft,
)
from video_pipeline.integrations.artcraft.mcp_config import (
    VALID_MCP_MODES,
    build_mcp_config,
    resolve_mcp_automation_roots,
    write_mcp_config,
)
from video_pipeline.integrations.artcraft.photocraft import (
    PHOTOCRAFT_PRESETS,
    VALID_PHOTOCRAFT_METADATA,
    PhotoCraftImageResult,
    inspect_image_with_photocraft,
    process_image_with_photocraft,
)
from video_pipeline.integrations.artcraft.registry import (
    ARTCRAFT_APPS,
    LAUNCHER_MCP_CLI_NAME,
    LAUNCHER_MCP_ENV_VAR,
    ArtCraftAppSpec,
    get_artcraft_app,
    list_artcraft_specs,
)
from video_pipeline.integrations.artcraft.runner import (
    ArtCraftCommandResult,
    ArtCraftExecutionError,
    ArtCraftProbeResult,
    parse_engine_commands,
    probe_artcraft_app,
    probe_installed_artcraft_apps,
    run_artcraft_cli,
)
from video_pipeline.integrations.artcraft.soundcraft import (
    SOUNDCRAFT_PRESETS,
    VALID_SOUNDCRAFT_BIT_DEPTHS,
    SoundCraftAudioResult,
    inspect_audio_with_soundcraft,
    process_audio_with_soundcraft,
)

__all__ = [
    "ARTCRAFT_APPS",
    "ARTCRAFT_CACHE_FILENAME",
    "ArtCraftAppSpec",
    "ArtCraftAppStatus",
    "ArtCraftCommandResult",
    "ArtCraftExecutionError",
    "ArtCraftProbeResult",
    "EffectCraftRenderResult",
    "LAUNCHER_MCP_CLI_NAME",
    "LAUNCHER_MCP_ENV_VAR",
    "PHOTOCRAFT_PRESETS",
    "PhotoCraftImageResult",
    "SOUNDCRAFT_PRESETS",
    "SoundCraftAudioResult",
    "VALID_EFFECTCRAFT_CHANNELS",
    "VALID_EFFECTCRAFT_FORMATS",
    "VALID_EFFECTCRAFT_QUALITIES",
    "VALID_EFFECTCRAFT_RESOLUTIONS",
    "VALID_MCP_MODES",
    "VALID_PHOTOCRAFT_METADATA",
    "VALID_SOUNDCRAFT_BIT_DEPTHS",
    "build_mcp_config",
    "check_artcraft_environment",
    "compute_artcraft_cache_key",
    "get_artcraft_app",
    "get_cli_version",
    "hash_file_sha256",
    "inspect_artcraft_app",
    "inspect_audio_with_soundcraft",
    "inspect_image_with_photocraft",
    "is_cache_hit",
    "list_artcraft_specs",
    "lookup_cache_entry",
    "parse_engine_commands",
    "probe_artcraft_app",
    "probe_installed_artcraft_apps",
    "process_audio_with_soundcraft",
    "process_image_with_photocraft",
    "record_cache_entry",
    "render_with_effectcraft",
    "resolve_artcraft_cli",
    "resolve_artcraft_launcher_mcp",
    "resolve_mcp_automation_roots",
    "run_artcraft_cli",
    "write_mcp_config",
]
