"""Tests unitarios de la capa declarativa de óptica y post-procesado determinista."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from video_pipeline.domain.runtime import REPO_ROOT
from video_pipeline.scenes.compiler import inject_storyboard_into_html, load_storyboard
from video_pipeline.scenes.postfx import (
    POSTFX_PRESETS,
    PostFxSpec,
    parse_postfx_spec,
    render_postfx_markup,
    validate_postfx_spec,
)
from video_pipeline.scenes.validator import validate_storyboard


def test_parse_postfx_presets_and_overrides() -> None:
    studio = parse_postfx_spec("studio_code")
    assert studio is not None
    assert studio.preset == "studio_code"
    assert studio.is_active is True
    assert studio.dof > 0
    assert studio.bloom > 0
    assert validate_postfx_spec(studio) == []

    custom = parse_postfx_spec({"preset": "cinematic_dark", "bloom": 0.65, "grain": 0.2})
    assert custom is not None
    assert custom.bloom == 0.65
    assert custom.grain == 0.2
    assert custom.vignette == POSTFX_PRESETS["cinematic_dark"].vignette


def test_validate_postfx_rejects_invalid_preset_and_ranges() -> None:
    bad = PostFxSpec(preset="unknown_fx", bloom=1.5, dof=-0.2, chromatic_aberration=9.0)
    issues = validate_postfx_spec(bad)
    fields = {f for f, _ in issues}
    assert "postfx.preset" in fields
    assert "postfx.bloom" in fields
    assert "postfx.dof" in fields
    assert "postfx.chromatic_aberration" in fields


def test_render_postfx_markup_inactive_and_active() -> None:
    assert render_postfx_markup(POSTFX_PRESETS["none"]) == ""
    markup = render_postfx_markup(POSTFX_PRESETS["studio_code"])
    assert 'id="vp-postfx-overlay"' in markup
    assert 'id="vp-postfx-svg-defs"' in markup
    assert "vp-postfx-dof" in markup
    assert "vp-postfx-bloom" in markup
    assert "vp-postfx-vignette" in markup
    assert "vp-postfx-grain" in markup


def test_storyboard_with_postfx_compiles_cleanly(tmp_path: Path) -> None:
    proj = tmp_path / "postfx-demo"
    shutil.copytree(REPO_ROOT / "templates" / "explainer_scenes_16_9", proj)
    sb_data = {
        "title": "PostFX Test",
        "duration": 4.0,
        "postfx": {"preset": "studio_code", "bloom": 0.4},
        "scenes": [
            {
                "id": "s1",
                "start": 0.0,
                "end": 4.0,
                "headline": "Óptica",
                "component": "stat_callout",
                "props": {"primary_text": "DoF", "secondary_text": "Determinista"},
            }
        ],
    }
    sb_path = proj / "storyboard.json"
    sb_path.write_text(json.dumps(sb_data), encoding="utf-8")
    spec = load_storyboard(sb_path)
    report = validate_storyboard(spec, project_dir=proj)
    assert report.valid, report.to_dict()

    inject_storyboard_into_html(proj / "index.html", spec)
    html = (proj / "index.html").read_text(encoding="utf-8")
    assert 'id="vp-postfx-overlay"' in html
    assert "backdrop-filter: blur(" in html


def test_postfx_and_film_grain_layers_sit_below_captions() -> None:
    import re

    base_css = (REPO_ROOT / "src" / "video_pipeline" / "scenes" / "css" / "base.css").read_text(
        encoding="utf-8"
    )
    postfx_match = re.search(r"\.vp-postfx-layer\s*\{[^}]*z-index:\s*(\d+);", base_css)
    assert postfx_match is not None
    postfx_z = int(postfx_match.group(1))
    assert 10 < postfx_z < 30

    for css_rel in (
        "src/video_pipeline/scenes/css/base.css",
        "templates/explainer_scenes_9_16/styles/scenes.css",
        "templates/explainer_scenes_16_9/styles/scenes.css",
    ):
        css_text = (REPO_ROOT / css_rel).read_text(encoding="utf-8")
        grain_match = re.search(
            r'#root\[data-film-grain="true"\]::after\s*\{[^}]*z-index:\s*(\d+);',
            css_text,
        )
        assert grain_match is not None, css_rel
        grain_z = int(grain_match.group(1))
        assert 10 < grain_z < 30, css_rel


def test_video_clip_declarative_look_and_impact_frame_restore(tmp_path: Path) -> None:
    from video_pipeline.scenes.components.media_3d import _render_video_clip

    markup, gsap = _render_video_clip(
        "sc_noir",
        {
            "src": "cut.mp4",
            "layout_mode": "full",
            "look": "bw_noir",
            "impact_frames": [{"at": 0.5, "style": "flash", "duration": 0.1}],
        },
        start=1.0,
        dur=3.0,
    )
    assert 'class="ng-vid-el ng-vid-look-bw_noir"' in markup
    assert 'filter: "grayscale(1) contrast(1.26) brightness(0.95)"' in gsap
    assert 'filter: "none"' not in gsap

    proj = tmp_path / "look-demo"
    shutil.copytree(REPO_ROOT / "templates" / "explainer_scenes_9_16", proj)
    (proj / "cut.mp4").write_bytes(b"fake")
    sb_data = {
        "title": "Look Test",
        "duration": 3.0,
        "scenes": [
            {
                "id": "s1",
                "start": 0.0,
                "end": 3.0,
                "component": "video_clip",
                "props": {"src": "cut.mp4", "layout_mode": "full", "look": "bw"},
            }
        ],
    }
    sb_path = proj / "storyboard.json"
    sb_path.write_text(json.dumps(sb_data), encoding="utf-8")
    spec = load_storyboard(sb_path)
    report = validate_storyboard(spec, project_dir=proj)
    assert report.valid, report.to_dict()
