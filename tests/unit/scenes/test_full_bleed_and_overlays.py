"""Pruebas unitarias para modo full_bleed, overlays HUD, counter_hud y dossier_stamp."""

from __future__ import annotations

import json
from pathlib import Path

from video_pipeline.scenes import (
    OverlaySpec,
    SceneSpec,
    StoryboardSpec,
    build_storyboard_html_and_gsap,
    extract_sfx_events,
    inject_storyboard_into_html,
    load_storyboard,
    validate_storyboard,
)


def test_load_and_compile_full_bleed_with_overlays(tmp_path: Path) -> None:
    sb_path = tmp_path / "storyboard.json"
    sb_path.write_text(
        json.dumps(
            {
                "title": "Documental 3D Test",
                "duration": 8.0,
                "aspect_ratio": "9:16",
                "presentation": "full_bleed",
                "caption_position": "hero_top",
                "scenes": [
                    {
                        "id": "sc_airfield",
                        "start": 0.0,
                        "end": 4.0,
                        "headline": "",
                        "component": "stat_callout",
                        "props": {"value": "2 500", "label": "Efectivos"},
                        "overlays": [
                            {
                                "type": "counter_hud",
                                "position": "center",
                                "start_offset": 0.5,
                                "duration": 2.5,
                                "props": {
                                    "from_value": 90,
                                    "to_value": 96,
                                    "suffix": " relevos",
                                    "tone": "warning",
                                },
                            },
                            {
                                "type": "lower_third",
                                "position": "bottom_left",
                                "start_offset": 0.2,
                                "props": {"title": "Base Aérea", "subtitle": "Sector Norte"},
                            },
                        ],
                    },
                    {
                        "id": "sc_dossier",
                        "start": 4.0,
                        "end": 8.0,
                        "headline": "",
                        "component": "dossier_stamp",
                        "props": {
                            "title": "HOJA DE SERVICIO",
                            "fields": [
                                {"label": "MISIÓN", "value": "HAITÍ"},
                                {"label": "SERVICIO", "value": "VOLUNTARIO"},
                            ],
                            "stamp_text": "SANCIONADO",
                            "stamp_tone": "danger",
                        },
                        "overlays": [
                            {
                                "type": "callout_tag",
                                "position": "top_right",
                                "props": {"text": "ARCHIVO 04", "subtext": "VERIFICADO"},
                            }
                        ],
                    },
                ],
            }
        ),
        encoding="utf-8",
    )

    spec = load_storyboard(sb_path)
    assert spec.presentation == "full_bleed"
    assert len(spec.scenes[0].overlays) == 2
    assert spec.scenes[0].overlays[0].type == "counter_hud"

    report = validate_storyboard(spec, project_dir=tmp_path)
    assert report.valid, f"Errores inesperados: {report.errors}"

    markup, gsap = build_storyboard_html_and_gsap(spec)
    assert 'class="scene-overlays"' in markup
    assert "ng-chud-card" in markup
    assert "ng-ov-lower-third" in markup
    assert "ng-dossier-sheet" in markup
    assert "SANCIONADO" in markup
    assert "immediateRender: false" in gsap
    assert "transition:" not in markup.lower()

    sfx_events = extract_sfx_events(spec, include_sub_events=True)
    assert any(ev.sfx == "boom" and ev.time_sec > 4.0 for ev in sfx_events)


def test_inject_full_bleed_sets_root_attr_and_includes_overlay_css(tmp_path: Path) -> None:
    html_file = tmp_path / "index.html"
    styles_dir = tmp_path / "styles"
    styles_dir.mkdir()
    scenes_css_file = styles_dir / "scenes.css"
    scenes_css_file.write_text("/* @scenes-css:start */\n/* @scenes-css:end */\n", encoding="utf-8")

    html_file.write_text(
        """<!DOCTYPE html>
<html>
<head><link rel="stylesheet" href="styles/scenes.css" data-pipeline-css="scenes" /></head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="4" data-width="1080" data-height="1920">
<!-- @scenes:start --><!-- @scenes:end -->
<!-- @captions:start --><div id="captions-container" class="caption-bar"></div><!-- @captions:end -->
</div>
<script>
const tl = gsap.timeline({ paused: true });
// @scenes-gsap:start
// @scenes-gsap:end
</script>
</body>
</html>""",
        encoding="utf-8",
    )

    spec = StoryboardSpec(
        title="Full Bleed Overlay CSS",
        duration=4.0,
        presentation="full_bleed",
        scenes=[
            SceneSpec(
                id="sc_1",
                start=0.0,
                end=4.0,
                headline="",
                component="quote_focus",
                props={"quote": "Test"},
                overlays=[
                    OverlaySpec(
                        type="counter_hud",
                        position="top",
                        props={"from_value": 0, "to_value": 5119},
                    )
                ],
            )
        ],
    )
    inject_storyboard_into_html(html_file, spec)

    html_out = html_file.read_text(encoding="utf-8")
    css_out = scenes_css_file.read_text(encoding="utf-8")
    assert 'data-presentation="full_bleed"' in html_out
    assert ".ng-chud-card" in css_out
    assert '#root[data-presentation="full_bleed"]' in css_out


def test_validator_rejects_invalid_presentation_and_overlay_fields() -> None:
    bad_spec = StoryboardSpec(
        title="Invalid",
        duration=4.0,
        presentation="cinematic_max",
        scenes=[
            SceneSpec(
                id="sc_bad",
                start=0.0,
                end=4.0,
                headline="",
                component="counter_hud",
                props={"to_value": 50},
                overlays=[
                    OverlaySpec(
                        type="unknown_ov",
                        position="middle_left",
                        start_offset=-1.0,
                        duration=0.0,
                    ),
                    OverlaySpec(
                        type="counter_hud",
                        position="center",
                        props={"to_valu": 10},
                    ),
                ],
            )
        ],
    )
    report = validate_storyboard(bad_spec)
    assert not report.valid
    fields = {issue.field for issue in report.errors}
    assert "presentation" in fields
    assert "overlays[0].type" in fields
    assert "overlays[0].position" in fields
    assert "overlays[0].start_offset" in fields
    assert "overlays[0].duration" in fields
    assert "overlays[1].props.to_valu" in fields
