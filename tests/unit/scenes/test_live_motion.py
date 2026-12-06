"""Tests unitarios de los componentes Live Motion (`code_ide_live` y `kinetic_typo`)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from video_pipeline.domain.runtime import REPO_ROOT
from video_pipeline.scenes.compiler import inject_storyboard_into_html, load_storyboard
from video_pipeline.scenes.components import COMPONENT_REGISTRY
from video_pipeline.scenes.schemas import COMPONENT_SCHEMAS
from video_pipeline.scenes.validator import validate_storyboard


def test_live_motion_components_registered_and_schematized() -> None:
    for name in ("code_ide_live", "kinetic_typo"):
        assert name in COMPONENT_REGISTRY
        assert name in COMPONENT_SCHEMAS


def test_code_ide_live_compiles_and_syncs_runtimes(tmp_path: Path) -> None:
    proj = tmp_path / "ide-live-demo"
    shutil.copytree(REPO_ROOT / "templates" / "explainer_scenes_16_9", proj)
    sb_data = {
        "title": "Live IDE Test",
        "duration": 6.0,
        "aspect_ratio": "4:3",
        "presentation": "full_bleed",
        "postfx": "studio_code",
        "scenes": [
            {
                "id": "ide_scene",
                "start": 0.0,
                "end": 6.0,
                "headline": "",
                "component": "code_ide_live",
                "props": {
                    "filename": "Darkside.js",
                    "secondary_tab": "neon.css",
                    "breadcrumb": "src  >  Darkside.js",
                    "initial_lines": ["// Studio Live IDE"],
                    "steps": [
                        {
                            "at": 0.3,
                            "duration": 1.6,
                            "line": 2,
                            "text": "as.diamonds.shine();",
                            "suggest": {
                                "prefix": "di",
                                "completion": "diamonds",
                                "items": ["diamonds", "Wait", "us"],
                                "selected": 0,
                            },
                            "annotation": "{ glow: '#00d4ff' }",
                        },
                        {
                            "at": 2.4,
                            "duration": 1.8,
                            "line": 3,
                            "text": "blind(us);",
                            "diagnostic": {
                                "word": "blind",
                                "message": "vision: obscured",
                                "level": "warning",
                            },
                        },
                    ],
                },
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
    css = (proj / "styles" / "scenes.css").read_text(encoding="utf-8")

    assert (proj / "assets" / "vendor" / "pipeline-ide.js").is_file()
    assert (proj / "assets" / "vendor" / "pipeline-camera.js").is_file()
    assert "./assets/vendor/pipeline-ide.js" in html
    assert "window.__vpIde.bindIde" in html
    assert ".vp-ide-window" in css
    assert "transition:" not in css


def test_kinetic_typo_renders_clean_typography_without_pills(tmp_path: Path) -> None:
    proj = tmp_path / "kt-demo"
    shutil.copytree(REPO_ROOT / "templates" / "explainer_scenes_9_16", proj)
    sb_data = {
        "title": "Kinetic Typo Test",
        "duration": 4.0,
        "scenes": [
            {
                "id": "kt1",
                "start": 0.0,
                "end": 4.0,
                "headline": "",
                "component": "kinetic_typo",
                "transition": "zoom_through",
                "props": {
                    "align": "center",
                    "items": [
                        {"text": "ARQUITECTURA", "at": 0.0},
                        {"text": "SIN PARCHES", "at": 0.8, "accent": True, "scale": 1.15},
                    ],
                },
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
    css = (proj / "styles" / "scenes.css").read_text(encoding="utf-8")
    assert "ARQUITECTURA" in html
    assert "SIN PARCHES" in html
    assert ".vp-kt-line" in css
    assert "transition:" not in css


def test_beats_json_resolves_events_and_isolates_motion_blur_filters(tmp_path: Path) -> None:
    proj = tmp_path / "beats-wired-demo"
    shutil.copytree(REPO_ROOT / "templates" / "explainer_scenes_16_9", proj)
    (proj / "beats.json").write_text(
        json.dumps({"duration": 6.0, "bpm": 120.0, "beats": [0.0, 0.5, 1.0, 1.5, 2.0, 2.5]}),
        encoding="utf-8",
    )
    sb_data = {
        "title": "Beats Wired",
        "duration": 6.0,
        "camera": {
            "keyframes": [
                {"beat": 0, "zoom": 1.0},
                {"beat": 4, "zoom": 1.15},
            ]
        },
        "scenes": [
            {
                "id": "ide_beats",
                "start": 0.0,
                "end": 4.0,
                "headline": "",
                "component": "code_ide_live",
                "props": {
                    "theme": "editorial_light",
                    "steps": [{"beat": 3, "duration": 0.8, "line": 2, "text": "ok();"}],
                },
            },
            {
                "id": "kt_beats",
                "start": 4.0,
                "end": 6.0,
                "headline": "",
                "component": "kinetic_typo",
                "props": {"items": [{"text": "BEAT", "beat": 5}]},
            },
        ],
    }
    sb_path = proj / "storyboard.json"
    sb_path.write_text(json.dumps(sb_data), encoding="utf-8")
    spec = load_storyboard(sb_path)
    inject_storyboard_into_html(proj / "index.html", spec)
    html = (proj / "index.html").read_text(encoding="utf-8")

    # Filtros aislados por rig
    assert 'id="vp-motion-blur-stage"' in html
    assert 'id="vp-motion-blur-ide_beats"' in html
    # beat 4 -> 2.0s en cámara raíz, beat 3 -> 1.5s en step del IDE
    assert '"at": 2.0' in html
    assert '"at": 1.5' in html
