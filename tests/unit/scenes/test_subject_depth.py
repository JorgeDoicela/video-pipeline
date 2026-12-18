"""Pruebas unitarias para el componente `subject_depth` y el preset 3D `rubik_burst`."""

from __future__ import annotations

from pathlib import Path

import pytest

from video_pipeline import scenes
from video_pipeline.scenes.asset_sync import _sync_local_video_assets
from video_pipeline.scenes.css import build_scenes_css
from video_pipeline.scenes.models import SceneSpec, StoryboardSpec
from video_pipeline.scenes.schemas import COMPONENT_SCHEMAS, get_component_schema
from video_pipeline.scenes.validator import validate_storyboard


def test_subject_depth_registered_in_registry_and_schemas() -> None:
    assert "subject_depth" in scenes.COMPONENT_REGISTRY
    assert "subject_depth" in COMPONENT_SCHEMAS
    schema = get_component_schema("subject_depth")
    assert schema.category == "media_3d"
    assert "auto_matte" in schema.allowed_prop_names
    assert "orbit_ring" in schema.allowed_prop_names


def test_subject_depth_hyperframes_contract_and_clean_css() -> None:
    sb = StoryboardSpec(
        title="Demo Depth",
        duration=4.0,
        brand="Studio",
        category="DEMO",
        scenes=[
            SceneSpec(
                id="sc_depth",
                start=0.5,
                end=3.0,
                headline="Profundidad cinematográfica",
                component="subject_depth",
                props={
                    "src": "cut.mp4",
                    "fg_src": "assets/videos/cut_matte.webm",
                    "kicker": "PROFUNDIDAD",
                    "text": "TEXTO",
                    "subtext": "Detrás del sujeto",
                    "text_style": "extruded",
                    "orbit_ring": True,
                    "motion": "pop_up",
                    "layout_mode": "full",
                },
            )
        ],
    )
    report = validate_storyboard(sb)
    assert not report.errors

    html_out, gsap_out = scenes.build_storyboard_html_and_gsap(sb)
    css_out = build_scenes_css({"subject_depth"})

    # Dos <video> con IDs únicos, data-start y data-duration sincronizados
    assert 'id="sc_depth_sd_bg"' in html_out
    assert 'id="sc_depth_sd_fg"' in html_out
    assert 'src="cut.mp4"' in html_out
    assert 'src="assets/videos/cut_matte.webm"' in html_out
    assert html_out.count('data-start="0.50" data-duration="2.50"') == 2
    assert "muted playsinline" in html_out
    assert 'id="sc_depth_sd_orbit"' in html_out

    # Contrato GSAP/CSS limpio
    assert "letterSpacing" not in gsap_out
    assert 'svgOrigin: "450 160"' in gsap_out
    assert "transition:" not in css_out
    assert ".ng-sd-stage" in css_out


def test_subject_depth_asset_sync_manual_and_missing_error(tmp_path: Path) -> None:
    project_dir = tmp_path / "proj"
    (project_dir / "assets" / "videos").mkdir(parents=True)
    (project_dir / "cut.mp4").write_bytes(b"fake-mp4")

    sb_missing = StoryboardSpec(
        title="Missing Matte",
        duration=2.0,
        brand="Test",
        category="TEST",
        scenes=[
            SceneSpec(
                id="sc1",
                start=0.0,
                end=2.0,
                headline="Test",
                component="subject_depth",
                props={"src": "cut.mp4", "fg_src": "missing_matte.webm"},
            )
        ],
    )
    with pytest.raises(FileNotFoundError, match="missing_matte.webm"):
        _sync_local_video_assets(project_dir, sb_missing)

    # Ahora crear el matte en assets/videos/ y confirmar sincronización sin error
    (project_dir / "assets" / "videos" / "presentador_matte.webm").write_bytes(b"fake-webm")
    sb_ok = StoryboardSpec(
        title="Valid Matte",
        duration=2.0,
        brand="Test",
        category="TEST",
        scenes=[
            SceneSpec(
                id="sc1",
                start=0.0,
                end=2.0,
                headline="Test",
                component="subject_depth",
                props={"src": "cut.mp4", "fg_src": "presentador_matte.webm"},
            )
        ],
    )
    _sync_local_video_assets(project_dir, sb_ok)


def test_subject_depth_asset_sync_auto_matte_triggers_video_matting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import subprocess

    from video_pipeline.integrations import image as img_pkg

    project_dir = tmp_path / "proj_auto"
    project_dir.mkdir(parents=True)
    (project_dir / "cut.mp4").write_bytes(b"fake-mp4")

    invoked: dict[str, object] = {}
    ffmpeg_calls: list[list[str]] = []

    def _fake_run(cmd, **kwargs):
        ffmpeg_calls.append(list(cmd))
        out_seg = Path(cmd[-1])
        out_seg.parent.mkdir(parents=True, exist_ok=True)
        out_seg.write_bytes(b"synced-bg-segment")
        return subprocess.CompletedProcess(cmd, 0)

    def _fake_matte(input_path, output_path, *, config, force=False):
        invoked["input_path"] = Path(input_path)
        invoked["output_path"] = Path(output_path)
        invoked["config"] = config
        invoked["force"] = force
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(b"generated-webm")

    monkeypatch.setattr(subprocess, "run", _fake_run)
    monkeypatch.setattr(img_pkg, "matte_video_clip", _fake_matte)

    sb = StoryboardSpec(
        title="Auto Matte",
        duration=3.0,
        brand="Test",
        category="TEST",
        scenes=[
            SceneSpec(
                id="sc_auto",
                start=0.0,
                end=2.2,
                headline="Auto Matte",
                component="subject_depth",
                props={
                    "src": "cut.mp4",
                    "slug": "intro_host",
                    "auto_matte": True,
                    "matte_method": "color",
                    "matte_key_color": "#00ff00",
                    "matte_start": 0.5,
                    "matte_temporal_smooth": 0.4,
                    "layout_mode": "card",
                    "aspect_ratio": "16:9",
                },
            )
        ],
    )
    _sync_local_video_assets(project_dir, sb)

    # Cuando matte_start > 0, extrae segmento base sincronizado intro_host_bg.mp4 y segmenta desde t=0.0
    expected_bg_seg = project_dir / "assets" / "videos" / "intro_host_bg.mp4"
    assert len(ffmpeg_calls) == 1
    assert invoked["input_path"] == expected_bg_seg
    assert invoked["output_path"] == project_dir / "assets" / "videos" / "intro_host.webm"
    cfg = invoked["config"]
    assert cfg.method == "color"
    assert cfg.key_color == "#00ff00"
    assert cfg.start == 0.0
    assert cfg.duration is None
    assert cfg.temporal_smooth == 0.4

    html_out, _ = scenes.build_storyboard_html_and_gsap(sb)
    assert 'src="assets/videos/intro_host_bg.mp4"' in html_out
    assert 'style="aspect-ratio: 16 / 9;"' in html_out


def test_scene_3d_rubik_burst_preset_deterministic() -> None:
    schema = get_component_schema("scene_3d")
    preset_prop = next(p for p in schema.props if p.name == "preset")
    assert "rubik_burst" in preset_prop.choices

    sb = StoryboardSpec(
        title="Rubik 3D",
        duration=3.0,
        brand="Studio",
        category="3D",
        scenes=[
            SceneSpec(
                id="sc_rubik",
                start=0.0,
                end=3.0,
                headline="Cubo 3D",
                component="scene_3d",
                props={
                    "preset": "rubik_burst",
                    "render_style": "solid",
                    "dot_grid": True,
                },
            )
        ],
    )
    report = validate_storyboard(sb)
    assert not report.errors

    html_out, gsap_out = scenes.build_storyboard_html_and_gsap(sb)
    assert "rubik_burst" in html_out
    assert "rubikCubies" in html_out
    assert "preserveDrawingBuffer: true" in html_out
    assert "requestAnimationFrame" not in html_out
    assert 'window.__hf3d["sc_rubik"]' in gsap_out
