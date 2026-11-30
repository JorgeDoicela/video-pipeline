"""Serializador de línea de tiempo FCPXML v1.10 (DaVinci Resolve / Premiere / FCP)."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from video_pipeline.export.segments import ExportedClip, ExportedStem, TimelineSegment


def _frames_from_seconds(seconds: float, fps: int) -> int:
    return max(0, round(seconds * fps))


def _rational_from_frames(frames: int, fps: int) -> str:
    """Convierte un conteo exacto de fotogramas a fracción racional FCPXML."""
    if frames <= 0:
        return "0s"
    return f"{frames * 100}/{fps * 100}s"


def _frames_rational(seconds: float, fps: int) -> str:
    """Convierte segundos a fracción racional FCPXML alineada a fotogramas exactos."""
    return _rational_from_frames(_frames_from_seconds(seconds, fps), fps)


def _file_uri(path: Path) -> str:
    return path.resolve().as_uri()


_STANDARD_16_9_FORMATS: set[tuple[int, int]] = {
    (1280, 720),
    (1920, 1080),
    (3840, 2160),
}


def _fcpxml_format_name(width: int, height: int, fps: int) -> str:
    """
    Devuelve el identificador FCPXML estándar para el nodo <format>.
    En FCPXML v1.10 los presets FFVideoFormat<H>p<FPS> aplican solo a 16:9 estándar;
    para vertical 9:16 u otras resoluciones se requiere FFVideoFormatRateUndefined.
    """
    if (width, height) in _STANDARD_16_9_FORMATS:
        return f"FFVideoFormat{height}p{fps}"
    return "FFVideoFormatRateUndefined"


def _compute_segment_frames(segment: TimelineSegment, fps: int) -> tuple[int, int]:
    """Devuelve (start_frame, duration_frames) exactos para un segmento."""
    s_fr = _frames_from_seconds(segment.start, fps)
    e_fr = max(s_fr + 1, _frames_from_seconds(segment.end, fps))
    return s_fr, e_fr - s_fr


def build_fcpxml(
    *,
    project_name: str,
    width: int,
    height: int,
    fps: int,
    total_duration: float,
    clips: list[ExportedClip],
    stems: list[ExportedStem],
) -> str:
    """
    Genera un documento FCPXML v1.10 limpio y estándar compatible con DaVinci Resolve
    (Free y Studio), Premiere Pro y Final Cut Pro.
    """
    root = ET.Element("fcpxml", version="1.10")
    resources = ET.SubElement(root, "resources")

    frame_dur = f"100/{fps * 100}s"
    ET.SubElement(
        resources,
        "format",
        id="r1",
        name=_fcpxml_format_name(width, height, fps),
        frameDuration=frame_dur,
        width=str(width),
        height=str(height),
        colorSpace="1-1-1 (Rec. 709)",
    )

    next_res_id = 2
    video_asset_ids: dict[int, str] = {}
    overlay_asset_ids: dict[int, str] = {}
    stem_asset_ids: dict[str, str] = {}
    clip_frame_bounds: dict[int, tuple[int, int]] = {}

    for clip in clips:
        s_fr, dur_fr = _compute_segment_frames(clip.segment, fps)
        clip_frame_bounds[clip.segment.index] = (s_fr, dur_fr)

        rid = f"r{next_res_id}"
        next_res_id += 1
        video_asset_ids[clip.segment.index] = rid
        asset = ET.SubElement(
            resources,
            "asset",
            id=rid,
            name=clip.video_path.stem,
            start="0s",
            duration=_rational_from_frames(dur_fr, fps),
            hasVideo="1",
            hasAudio="0",
            format="r1",
        )
        ET.SubElement(asset, "media-rep", kind="original-media", src=_file_uri(clip.video_path))

        if clip.overlay_path is not None:
            orid = f"r{next_res_id}"
            next_res_id += 1
            overlay_asset_ids[clip.segment.index] = orid
            ov_asset = ET.SubElement(
                resources,
                "asset",
                id=orid,
                name=clip.overlay_path.stem,
                start="0s",
                duration=_rational_from_frames(dur_fr, fps),
                hasVideo="1",
                hasAudio="0",
                format="r1",
            )
            ET.SubElement(
                ov_asset, "media-rep", kind="original-media", src=_file_uri(clip.overlay_path)
            )

    for stem in stems:
        srid = f"r{next_res_id}"
        next_res_id += 1
        stem_asset_ids[stem.kind] = srid
        s_asset = ET.SubElement(
            resources,
            "asset",
            id=srid,
            name=stem.label,
            start="0s",
            duration=_frames_rational(stem.duration, fps),
            hasVideo="0",
            hasAudio="1",
            audioSources="1",
            audioChannels="2",
            audioRate="48000",
        )
        ET.SubElement(s_asset, "media-rep", kind="original-media", src=_file_uri(stem.path))

    library = ET.SubElement(root, "library")
    event = ET.SubElement(library, "event", name=project_name)
    project = ET.SubElement(event, "project", name=f"{project_name}_NLE")
    sequence = ET.SubElement(
        project,
        "sequence",
        format="r1",
        duration=_frames_rational(total_duration, fps),
        tcStart="0s",
        tcFormat="NDF",
        audioLayout="stereo",
        audioRate="48k",
    )
    spine = ET.SubElement(sequence, "spine")

    anchor_el: ET.Element | None = None
    cursor_fr = 0
    for clip in clips:
        seg = clip.segment
        s_fr, dur_fr = clip_frame_bounds[seg.index]
        if s_fr > cursor_fr:
            gap_el = ET.SubElement(
                spine,
                "gap",
                name="Gap",
                offset=_rational_from_frames(cursor_fr, fps),
                start="0s",
                duration=_rational_from_frames(s_fr - cursor_fr, fps),
            )
            if anchor_el is None:
                anchor_el = gap_el
            cursor_fr = s_fr
        elif s_fr < cursor_fr:
            s_fr = cursor_fr

        clip_el = ET.SubElement(
            spine,
            "asset-clip",
            name=seg.label,
            ref=video_asset_ids[seg.index],
            offset=_rational_from_frames(s_fr, fps),
            start="0s",
            duration=_rational_from_frames(dur_fr, fps),
            format="r1",
        )
        ET.SubElement(
            clip_el,
            "marker",
            start="0s",
            duration=frame_dur,
            value=seg.label,
        )
        if clip.overlay_path is not None:
            ET.SubElement(
                clip_el,
                "asset-clip",
                name=f"{seg.label} (Overlay Alfa)",
                lane="1",
                ref=overlay_asset_ids[seg.index],
                offset="0s",
                start="0s",
                duration=_rational_from_frames(dur_fr, fps),
                format="r1",
            )
        if anchor_el is None:
            anchor_el = clip_el
        cursor_fr = s_fr + dur_fr

    # Conectar stems de audio al primer elemento del spine (siempre en t=0s) en pistas -1, -2, -3
    if anchor_el is not None:
        for lane_idx, stem in enumerate(stems, start=1):
            ET.SubElement(
                anchor_el,
                "asset-clip",
                name=stem.label,
                lane=str(-lane_idx),
                ref=stem_asset_ids[stem.kind],
                offset="0s",
                start="0s",
                duration=_frames_rational(stem.duration, fps),
                role="dialogue"
                if stem.kind == "voz"
                else ("music" if stem.kind == "musica" else "effects"),
            )

    ET.indent(root, space="  ")
    xml_body = ET.tostring(root, encoding="unicode")
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE fcpxml>\n' + xml_body + "\n"
