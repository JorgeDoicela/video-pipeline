"""Tests unitarios del motor de cámara virtual 2.5D/3D y motion blur determinista."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from video_pipeline.domain.runtime import REPO_ROOT
from video_pipeline.scenes.camera import (
    CameraKeyframe,
    CameraRigSpec,
    build_camera_svg_defs,
    compile_camera_gsap,
    parse_camera_spec,
    validate_camera_spec,
)
from video_pipeline.scenes.compiler import inject_storyboard_into_html, load_storyboard
from video_pipeline.scenes.validator import validate_storyboard


def test_parse_and_validate_camera_spec() -> None:
    raw = {
        "perspective": 1100,
        "motion_blur": True,
        "motion_blur_strength": 1.35,
        "keyframes": [
            {"at": 0.0, "x": 0, "y": 0, "zoom": 1.0, "rotate_y": -14, "rotate_x": 6},
            {"at": 2.5, "x": -120, "y": -90, "zoom": 1.18, "rotate_y": -10, "ease": "power4.out"},
        ],
    }
    spec = parse_camera_spec(raw)
    assert spec is not None
    assert spec.perspective == 1100.0
    assert spec.motion_blur is True
    assert len(spec.keyframes) == 2
    assert spec.keyframes[0].rotate_y == -14.0
    assert validate_camera_spec(spec) == []


def test_validate_camera_spec_catches_invalid_values() -> None:
    bad = CameraRigSpec(
        perspective=50.0,
        motion_blur_strength=9.0,
        keyframes=[CameraKeyframe(at=-1.0, zoom=0.0, ease="invalid_ease")],
    )
    issues = validate_camera_spec(bad)
    fields = {f for f, _ in issues}
    assert "camera.perspective" in fields
    assert "camera.motion_blur_strength" in fields
    assert "camera.keyframes[0].at" in fields
    assert "camera.keyframes[0].zoom" in fields
    assert "camera.keyframes[0].ease" in fields


def test_camera_svg_defs_and_gsap_compilation() -> None:
    defs = build_camera_svg_defs("vp-motion-blur")
    assert 'id="vp-motion-blur"' in defs
    assert 'id="vp-motion-blur-node"' in defs
    assert "feGaussianBlur" in defs

    spec = CameraRigSpec(keyframes=[CameraKeyframe(at=0.0, rotate_y=-12.0)])
    js = compile_camera_gsap("#scenes-stage", spec, base_start=0.0, total_duration=4.0)
    assert "window.__vpCamera.bindRig" in js
    assert '"ry": -12.0' in js


def test_inject_storyboard_with_camera_syncs_vendor_js_and_defs(tmp_path: Path) -> None:
    proj = tmp_path / "cam-demo"
    shutil.copytree(REPO_ROOT / "templates" / "explainer_scenes_16_9", proj)
    sb_data = {
        "title": "Camera 3D Demo",
        "duration": 5.0,
        "aspect_ratio": "4:3",
        "presentation": "full_bleed",
        "camera": {
            "perspective": 1200,
            "motion_blur": True,
            "keyframes": [
                {"at": 0.0, "zoom": 1.0, "rotate_y": -14, "rotate_x": 5},
                {"at": 2.5, "x": -60, "y": -40, "zoom": 1.15, "rotate_y": -8},
            ],
        },
        "scenes": [
            {
                "id": "s1",
                "start": 0.0,
                "end": 5.0,
                "headline": "",
                "component": "stat_callout",
                "transition": "whip_left",
                "props": {"primary_text": "3D", "secondary_text": "Camera"},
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
    assert (proj / "assets" / "vendor" / "pipeline-camera.js").is_file()
    assert "./assets/vendor/pipeline-camera.js" in html
    assert 'id="vp-camera-svg-defs"' in html
    assert 'data-aspect="4:3"' in html
    assert 'data-width="1440"' in html
    assert 'data-height="1080"' in html
    assert "window.__vpCamera.bindRig" in html
