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
