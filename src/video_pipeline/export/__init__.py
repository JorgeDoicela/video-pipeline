"""Exportador modular NLE (DaVinci Resolve / Premiere / FCPXML v1.10)."""

from __future__ import annotations

from video_pipeline.export.fcpxml import build_fcpxml
from video_pipeline.export.packager import _resolve_pnpm_bin, export_nle_package
from video_pipeline.export.preview import PreviewSheetResult, generate_preview_sheet
from video_pipeline.export.segments import (
    ExportedClip,
    ExportedStem,
    NleExportResult,
    TimelineSegment,
    build_layer_html,
    parse_cuts_argument,
    read_composition_meta,
    resolve_timeline_segments,
)
from video_pipeline.export.stems import (
    _cut_video_segment,
    _export_audio_stems,
    _has_audio_stream,
    _run_ffmpeg,
)
from video_pipeline.export.thumbnail import (
    THUMBNAIL_PRESETS,
    ThumbnailResult,
    generate_thumbnail,
)

__all__ = [
    "ExportedClip",
    "ExportedStem",
    "NleExportResult",
    "PreviewSheetResult",
    "THUMBNAIL_PRESETS",
    "ThumbnailResult",
    "TimelineSegment",
    "_cut_video_segment",
    "_export_audio_stems",
    "_has_audio_stream",
    "_resolve_pnpm_bin",
    "_run_ffmpeg",
    "build_fcpxml",
    "build_layer_html",
    "export_nle_package",
    "generate_preview_sheet",
    "generate_thumbnail",
    "parse_cuts_argument",
    "read_composition_meta",
    "resolve_timeline_segments",
]
