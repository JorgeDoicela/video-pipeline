"""Subsistema híbrido de gestión de assets externos (`assets_brief.json`, `PROMPTS.md`, `inbox/`)."""

from __future__ import annotations

from video_pipeline.brief.exporter import export_prompts_md, render_prompts_markdown
from video_pipeline.brief.fulfill import (
    BriefFulfillReport,
    FulfillAssetRecord,
    fulfill_brief_with_api,
)
from video_pipeline.brief.ingest import (
    BriefIngestReport,
    IngestedAssetRecord,
    ingest_brief_inbox,
    normalize_audio_to_wav,
)
from video_pipeline.brief.models import (
    ALLOWED_INBOX_EXTS,
    BRIEF_FILENAME,
    DEFAULT_EXT_BY_KIND,
    DEFAULT_TARGET_SUBDIR,
    DEFAULT_TOOL_HINT,
    INBOX_DIRNAME,
    PROMPTS_FILENAME,
    VALID_ASSET_KINDS,
    AssetsBrief,
    AssetStatusEntry,
    BriefAssetSpec,
    BriefStatusReport,
    evaluate_brief_status,
    find_inbox_match_for_spec,
    init_assets_brief,
    load_assets_brief,
    resolve_brief_path,
    save_assets_brief,
)

__all__ = [
    "ALLOWED_INBOX_EXTS",
    "BRIEF_FILENAME",
    "DEFAULT_EXT_BY_KIND",
    "DEFAULT_TARGET_SUBDIR",
    "DEFAULT_TOOL_HINT",
    "INBOX_DIRNAME",
    "PROMPTS_FILENAME",
    "VALID_ASSET_KINDS",
    "AssetStatusEntry",
    "AssetsBrief",
    "BriefAssetSpec",
    "BriefFulfillReport",
    "BriefIngestReport",
    "BriefStatusReport",
    "FulfillAssetRecord",
    "IngestedAssetRecord",
    "evaluate_brief_status",
    "export_prompts_md",
    "find_inbox_match_for_spec",
    "fulfill_brief_with_api",
    "ingest_brief_inbox",
    "init_assets_brief",
    "load_assets_brief",
    "normalize_audio_to_wav",
    "render_prompts_markdown",
    "resolve_brief_path",
    "save_assets_brief",
]
