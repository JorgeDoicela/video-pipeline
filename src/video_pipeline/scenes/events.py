"""Resolución determinista de micro-eventos temporales (at, beat, cue_word) para escenas y cámara."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

from video_pipeline.audio.beats import load_beat_analysis
from video_pipeline.domain.runtime import normalize_token
from video_pipeline.scenes.camera import CameraKeyframe, CameraRigSpec
from video_pipeline.scenes.models import SceneSpec, StoryboardSpec


def extract_normalized_words(transcript: dict[str, Any] | None) -> list[tuple[str, float]]:
    """Extrae pares `(token_normalizado, start_sec)` desde un transcript.json de Whisper."""
    if not transcript or not isinstance(transcript, dict):
        return []
    result: list[tuple[str, float]] = []
    for seg in transcript.get("segments", []):
        for w in seg.get("words", []):
            tok = normalize_token(str(w.get("word", "")))
            if tok:
                result.append((tok, float(w.get("start", 0.0))))
    return result


def resolve_event_time(
    item: dict[str, Any],
    *,
    base_start: float = 0.0,
    fallback: float = 0.0,
    beats: list[float] | None = None,
    words: list[tuple[str, float]] | None = None,
    min_word_time: float = 0.0,
) -> float:
    """
    Resuelve el instante exacto en segundos de un evento declarativo:
      1. `beat`: índice de pulso en `beats` (0-based) + `offset` opcional.
      2. `cue_word`: primera coincidencia en `words` >= `min_word_time` + `offset` opcional.
      3. `at`: tiempo explícito (relativo a `base_start` si `relative=True`, o directo).
      4. `fallback` en caso de no declararse ninguno.
    """
    offset = float(item.get("offset", 0.0))

    if "beat" in item and item["beat"] is not None and beats:
        beat_idx = int(item["beat"])
        if 0 <= beat_idx < len(beats):
            return round(max(0.0, beats[beat_idx] + offset), 3)

    cue_word = item.get("cue_word")
    if cue_word and words:
        target = normalize_token(str(cue_word))
        if target:
            matched = next((t for tok, t in words if tok == target and t >= min_word_time), None)
            if matched is not None:
                return round(max(0.0, matched + offset), 3)

    if "at" in item and item["at"] is not None:
        return round(max(0.0, base_start + float(item["at"]) + offset), 3)

    return round(max(0.0, base_start + fallback + offset), 3)


def _resolve_camera_rig(
    rig: CameraRigSpec,
    *,
    base_start: float,
    beats: list[float] | None,
) -> CameraRigSpec:
    if not beats or not any(kf.beat is not None for kf in rig.keyframes):
        return rig
    resolved_kfs: list[CameraKeyframe] = []
    for kf in rig.keyframes:
        if kf.beat is not None and 0 <= kf.beat < len(beats):
            rel_t = max(0.0, round(beats[kf.beat] - base_start, 3))
            resolved_kfs.append(replace(kf, at=rel_t))
        else:
            resolved_kfs.append(kf)
    return replace(rig, keyframes=resolved_kfs)


def resolve_storyboard_events(
    storyboard: StoryboardSpec,
    *,
    project_dir: Path | None = None,
    beats: list[float] | None = None,
    transcript: dict[str, Any] | None = None,
) -> StoryboardSpec:
    """
    Resuelve referencias simbólicas (`beat`, `cue_word`) en keyframes de cámara y
    componentes Live Motion (`code_ide_live.steps`, `kinetic_typo.items`) usando
    `beats.json` y/o `transcript.json` del proyecto cuando están disponibles.
    """
    effective_beats = list(beats) if beats is not None else None
    if effective_beats is None and project_dir is not None:
        beats_file = project_dir / "beats.json"
        if beats_file.is_file():
            effective_beats = load_beat_analysis(beats_file).beats

    words = extract_normalized_words(transcript)
    if not words and project_dir is not None:
        tr_file = project_dir / "transcript.json"
        if tr_file.is_file():
            import json

            try:
                words = extract_normalized_words(
                    json.loads(tr_file.read_text(encoding="utf-8-sig"))
                )
            except (OSError, ValueError):
                words = []

    if not effective_beats and not words:
        return storyboard

    root_cam = (
        _resolve_camera_rig(storyboard.camera, base_start=0.0, beats=effective_beats)
        if storyboard.camera is not None
        else None
    )

    resolved_scenes: list[SceneSpec] = []
    for scene in storyboard.scenes:
        new_cam = (
            _resolve_camera_rig(scene.camera, base_start=scene.start, beats=effective_beats)
            if scene.camera is not None
            else None
        )
        new_props = dict(scene.props)

        if scene.component == "code_ide_live" and isinstance(new_props.get("steps"), list):
            updated_steps: list[dict[str, Any]] = []
            for st in new_props["steps"]:
                if isinstance(st, dict) and ("beat" in st or "cue_word" in st):
                    abs_t = resolve_event_time(
                        st,
                        base_start=scene.start,
                        fallback=float(st.get("at", 0.0)),
                        beats=effective_beats,
                        words=words,
                        min_word_time=scene.start,
                    )
                    st_copy = dict(st)
                    st_copy["at"] = round(max(0.0, abs_t - scene.start), 3)
                    updated_steps.append(st_copy)
                else:
                    updated_steps.append(st)
            new_props["steps"] = updated_steps

        elif scene.component == "kinetic_typo" and isinstance(new_props.get("items"), list):
            updated_items: list[Any] = []
            for item in new_props["items"]:
                if isinstance(item, dict) and ("beat" in item or "cue_word" in item):
                    abs_t = resolve_event_time(
                        item,
                        base_start=scene.start,
                        fallback=float(item.get("at", 0.0)),
                        beats=effective_beats,
                        words=words,
                        min_word_time=scene.start,
                    )
                    it_copy = dict(item)
                    it_copy["at"] = round(max(0.0, abs_t - scene.start), 3)
                    updated_items.append(it_copy)
                else:
                    updated_items.append(item)
            new_props["items"] = updated_items

        elif scene.component == "video_clip":
            for ev_key in ("impact_frames", "camera_shakes"):
                raw_evs = new_props.get(ev_key)
                if isinstance(raw_evs, list):
                    resolved_evs: list[Any] = []
                    for ev in raw_evs:
                        if isinstance(ev, dict) and ("beat" in ev or "cue_word" in ev):
                            abs_t = resolve_event_time(
                                ev,
                                base_start=scene.start,
                                fallback=float(ev.get("at", 0.0)),
                                beats=effective_beats,
                                words=words,
                                min_word_time=scene.start,
                            )
                            ev_copy = dict(ev)
                            ev_copy["at"] = round(max(0.0, abs_t - scene.start), 3)
                            resolved_evs.append(ev_copy)
                        else:
                            resolved_evs.append(ev)
                    new_props[ev_key] = resolved_evs

        resolved_scenes.append(replace(scene, props=new_props, camera=new_cam))

    return replace(storyboard, camera=root_cam, scenes=resolved_scenes)
