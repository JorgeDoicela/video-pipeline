"""Pruebas del compilador multi-escena, inyección HTML, CSS tree-shaking y eventos SFX."""

import json
import re
import shutil
from pathlib import Path

import pytest

from video_pipeline.design.facade import DESIGN_SYSTEMS, apply_style_to_project
from video_pipeline.domain.runtime import REPO_ROOT
from video_pipeline.scenes import (
    SceneSpec,
    StoryboardSpec,
    attach_audio_track_to_html,
    build_storyboard_html_and_gsap,
    extract_sfx_events,
    inject_storyboard_into_html,
    load_storyboard,
)


def _sample_storyboard_dict() -> dict:
    return {
        "title": "Demo Explainer",
        "duration": 10.0,
        "aspect_ratio": "9:16",
        "atmosphere": "sunburst",
        "scenes": [
            {
                "id": "s1",
                "start": 0.0,
                "end": 3.5,
                "badge": "01 · ALERTA",
                "headline": "Sin acceso al servidor",
                "component": "phone_mockup",
                "transition": "snap",
                "sfx": "sub_hit",
                "sfx_volume": 0.4,
                "props": {"app": "SSH", "status": "BLOQUEADO", "detail": "Puerto 22 cerrado"},
            },
            {
                "id": "s2",
                "start": 3.5,
                "end": 7.0,
                "headline": "Mapa de red",
                "component": "network_graph",
                "transition": "zoom_in",
                "sfx": "whoosh",
                "props": {
                    "nodes": [
                        {"id": "gw", "label": "Gateway", "x": 200, "y": 200, "alert": False},
                        {"id": "db", "label": "DB", "x": 650, "y": 420, "alert": True},
                    ]
                },
            },
            {
                "id": "s3",
                "start": 7.0,
                "end": 10.0,
                "headline": "Impacto medido",
                "component": "stat_callout",
                "transition": "slide_up",
                "sfx": "pop",
                "props": {"value": "99.9%", "label": "Disponibilidad", "note": "Cero caidas"},
            },
        ],
    }


def test_load_storyboard_and_extract_sfx(tmp_path: Path):
    spec_path = tmp_path / "storyboard.json"
    spec_path.write_text(json.dumps(_sample_storyboard_dict()), encoding="utf-8")

    sb = load_storyboard(spec_path)
    assert sb.title == "Demo Explainer"
    assert sb.duration == 10.0
    assert len(sb.scenes) == 3

    events = extract_sfx_events(sb)
    assert len(events) == 3
    assert events[0].sfx == "sub_hit"
    assert events[0].time_sec == 0.0
    assert events[0].volume == pytest.approx(0.4)


def test_inject_storyboard_is_idempotent_and_respects_clean_aesthetics(tmp_path: Path):
    base_html = """<!doctype html>
<html lang="es">
<head><meta charset="utf-8"><title>Test</title><style></style></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="10" data-width="1080" data-height="1920">
<!-- @scenes:start -->
<p>old</p>
<!-- @scenes:end -->
</div>
<script>
const tl = gsap.timeline({ paused: true });
// @scenes-gsap:start
// old
// @scenes-gsap:end
window.__timelines = { main: tl };
tl.seek(0);
</script>
</body>
</html>
"""
    html_file = tmp_path / "index.html"
    html_file.write_text(base_html, encoding="utf-8")

    spec_path = tmp_path / "storyboard.json"
    spec_path.write_text(json.dumps(_sample_storyboard_dict()), encoding="utf-8")
    sb = load_storyboard(spec_path)

    inject_storyboard_into_html(html_file, sb)
    first_pass = html_file.read_text(encoding="utf-8")
    inject_storyboard_into_html(html_file, sb)
    second_pass = html_file.read_text(encoding="utf-8")

    assert first_pass == second_pass
    assert "<p>old</p>" not in second_pass
    assert 'id="s1"' in second_pass
    assert 'id="s3"' in second_pass
    assert not re.search(r"border-left\s*:", second_pass)
    assert "transition:" not in second_pass


def test_attach_audio_track_to_html_is_idempotent(tmp_path: Path):
    html_file = tmp_path / "index.html"
    html_file.write_text(
        '<div id="root" data-composition-id="main" data-start="0" data-duration="10" data-width="1080" data-height="1920"></div>',
        encoding="utf-8",
    )
    attach_audio_track_to_html(html_file, "audio_mix.wav", 10.0)
    attach_audio_track_to_html(html_file, "audio_mix.wav", 10.0)

    content = html_file.read_text(encoding="utf-8")
    assert content.count('src="audio_mix.wav"') == 1
    assert 'data-duration="10.00"' in content


def test_explainer_project_supports_switching_all_macro_designs(tmp_path: Path):
    proj_dir = tmp_path / "explainer-demo"
    shutil.copytree(REPO_ROOT / "templates" / "explainer_scenes_9_16", proj_dir)
    html_file = proj_dir / "index.html"
    scenes_css_file = proj_dir / "styles" / "scenes.css"

    for design_slug in DESIGN_SYSTEMS:
        apply_style_to_project(proj_dir, design_slug=design_slug)
        content = html_file.read_text(encoding="utf-8")
        scenes_css = (
            scenes_css_file.read_text(encoding="utf-8") if scenes_css_file.exists() else content
        )
        assert f'data-design="{design_slug}"' in content
        assert "<!-- @scenes:start -->" in content
        assert "<!-- @captions:start -->" in content
        assert ".ng-phone-frame" in scenes_css
        assert ".ng-term-grid" in scenes_css
        assert ".ng-flow-wrap" in scenes_css


def test_extract_sfx_events_suppresses_sub_events_when_sfx_none():
    sb = StoryboardSpec(
        title="Muted",
        duration=10.0,
        scenes=[
            SceneSpec(
                id="s1",
                start=0.0,
                end=5.0,
                headline="",
                component="phone_mockup",
                sfx="none",
                sfx_volume=0.0,
            ),
            SceneSpec(
                id="s2",
                start=5.0,
                end=10.0,
                headline="",
                component="radar_map",
                sfx="none",
                sfx_volume=0.35,
            ),
        ],
    )
    assert extract_sfx_events(sb, include_sub_events=True) == []


def test_build_scenes_css_tree_shaking_and_enhanced_components():
    from video_pipeline.scenes import build_scenes_css

    css_phone_only = build_scenes_css(used_components={"phone_mockup"})
    assert ".ng-phone-hud-wrap" in css_phone_only
    assert ".ng-phone-flash" in css_phone_only
    assert ".ng-hex-card" not in css_phone_only
    assert ".ng-kb-board" not in css_phone_only

    sb = StoryboardSpec(
        title="Enhanced",
        duration=8.0,
        words_per_group=3,
        emphasis_words=["Pegasus"],
        scenes=[
            SceneSpec(
                id="sc_phone",
                start=0.0,
                end=4.0,
                headline="",
                component="phone_mockup",
                props={"mode": "app_grid", "capture_flash": True, "capture_count": 5},
            ),
            SceneSpec(
                id="sc_map",
                start=4.0,
                end=8.0,
                headline="",
                component="radar_map",
                props={"map_preset": "korea", "route": True},
            ),
        ],
    )
    html_out, gsap_out = build_storyboard_html_and_gsap(sb)
    assert "sc_phone_flash" in html_out
    assert "sc_phone_cap_badge" in html_out
    assert "sc_map_route" in html_out
    assert "strokeDashoffset: 0" in gsap_out


def test_align_storyboard_to_transcript_uses_transcript_duration_when_storyboard_omits_it(
    tmp_path: Path,
) -> None:
    from video_pipeline.scenes.compiler import align_storyboard_to_transcript

    sb_file = tmp_path / "storyboard.json"
    sb_file.write_text(
        json.dumps(
            {
                "title": "Cue Aligned",
                "scenes": [
                    {"id": "s1", "start": 0.0, "component": "quote_focus", "props": {"quote": "A"}},
                    {
                        "id": "s2",
                        "cue_word": "segundo",
                        "component": "quote_focus",
                        "props": {"quote": "B"},
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    sb = load_storyboard(sb_file)
    assert sb.duration == 3.0  # Placeholder sin duration explícita

    transcript = {
        "duration": 14.5,
        "segments": [
            {
                "start": 0.0,
                "end": 14.2,
                "words": [
                    {"word": "Primero", "start": 0.0, "end": 0.6},
                    {"word": "segundo", "start": 7.2, "end": 7.9},
                ],
            }
        ],
    }
    aligned = align_storyboard_to_transcript(sb, transcript)
    assert aligned.duration == 14.5
    assert aligned.scenes[0].end == 7.2
    assert aligned.scenes[1].start == 7.2
    assert aligned.scenes[1].end == 14.5


def test_align_storyboard_to_transcript_closes_gap_between_cue_word_and_fixed_next_scene(
    tmp_path: Path,
):
    from video_pipeline.scenes.compiler import align_storyboard_to_transcript

    sb_file = tmp_path / "storyboard.json"
    sb_file.write_text(
        json.dumps(
            {
                "scenes": [
                    {
                        "id": "s1",
                        "start": 0.0,
                        "end": 6.0,
                        "component": "quote_focus",
                        "props": {"quote": "Inicio"},
                    },
                    {
                        "id": "s2",
                        "cue_word": "Motores",
                        "component": "quote_focus",
                        "props": {"quote": "Medio"},
                    },
                    {
                        "id": "s3",
                        "start": 12.2,
                        "end": 17.0,
                        "component": "quote_focus",
                        "props": {"quote": "Fijo"},
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    sb = load_storyboard(sb_file)
    transcript = {
        "duration": 18.0,
        "segments": [
            {
                "start": 0.0,
                "end": 17.5,
                "words": [
                    {"word": "Inicio", "start": 0.0, "end": 0.5},
                    {"word": "Motores", "start": 6.36, "end": 6.8},
                ],
            }
        ],
    }
    aligned = align_storyboard_to_transcript(sb, transcript)
    assert aligned.scenes[0].end == 6.36
    assert aligned.scenes[1].start == 6.36
    assert aligned.scenes[1].end == 12.2
    assert aligned.scenes[2].start == 12.2
    assert aligned.scenes[2].end == 18.0
