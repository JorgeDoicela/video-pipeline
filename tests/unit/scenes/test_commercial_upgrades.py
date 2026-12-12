"""Pruebas unitarias para transiciones comerciales, componentes nuevos y runtime pipeline-fx.js."""

from __future__ import annotations

from pathlib import Path

import pytest

from video_pipeline.scenes.asset_sync import sync_gsap_vendor_assets
from video_pipeline.scenes.compiler import build_storyboard_html_and_gsap
from video_pipeline.scenes.components import COMPONENT_REGISTRY
from video_pipeline.scenes.css import build_scenes_css
from video_pipeline.scenes.models import SceneSpec, StoryboardSpec


def test_iris_wipe_flash_cut_and_deferred_immediate_render() -> None:
    sb = StoryboardSpec(
        title="Commercial Transitions",
        duration=9.0,
        aspect_ratio="16:9",
        scenes=[
            SceneSpec(
                id="sc1",
                start=0.0,
                end=3.0,
                headline="Inicio",
                component="stat_callout",
                transition="snap",
            ),
            SceneSpec(
                id="sc2",
                start=3.0,
                end=6.0,
                headline="Iris",
                component="segmented_bar",
                transition="iris_wipe",
            ),
            SceneSpec(
                id="sc3",
                start=6.0,
                end=9.0,
                headline="Flash",
                component="push_notifications",
                transition="flash_cut",
            ),
        ],
    )
    html_out, gsap_out = build_storyboard_html_and_gsap(sb)
    assert 'id="sc2"' in html_out
    assert 'id="sc3"' in html_out
    assert "circle(0% at 50% 50%)" in gsap_out
    assert "circle(150% at 50% 50%)" in gsap_out
    assert "brightness(2.8)" in gsap_out
    assert 'tl.fromTo("#sc2"' in gsap_out and "immediateRender: false" in gsap_out
    assert 'tl.fromTo("#sc3"' in gsap_out


def test_kinetic_typo_supports_italic_from_x_and_motion_blur() -> None:
    renderer = COMPONENT_REGISTRY["kinetic_typo"]
    html_out, gsap_out = renderer(
        "sc_kt",
        {
            "align": "left",
            "items": [
                {"text": "WHO CLAIMS", "at": 0.0, "from_x": 140, "blur": 16},
                {"text": "one", "at": 0.6, "accent": True, "italic": True, "scale": 1.3},
            ],
        },
        2.0,
        3.0,
    )
    assert "kt-italic" in html_out
    assert "x: 140.0" in gsap_out
    assert 'filter: "blur(16.0px)"' in gsap_out
    assert "immediateRender: false" in gsap_out


def test_new_components_render_and_tree_shake_css() -> None:
    seg_html, seg_gsap = COMPONENT_REGISTRY["segmented_bar"](
        "sc_seg",
        {
            "kicker": "Distribución",
            "highlight_value": "120",
            "highlight_label": "en el coche",
            "segments": [
                {"label": "Regresaron", "value": 41, "tone": "secondary"},
                {"label": "Coche", "value": 120, "tone": "danger"},
            ],
        },
        1.0,
        3.0,
    )
    assert "ng-segbar-wrap" in seg_html
    assert "120" in seg_html
    assert 'tl.to("#sc_seg_seg_0"' in seg_gsap

    push_html, push_gsap = COMPONENT_REGISTRY["push_notifications"](
        "sc_push",
        {
            "clock_time": "10:24",
            "notifications": [
                {"app": "T", "title": "Hola", "body": "Doble sello", "tone": "primary"}
            ],
        },
        1.0,
        3.0,
    )
    assert "ng-push-wrap" in push_html
    assert "Doble sello" in push_html
    assert 'tl.fromTo("#sc_push_push_0"' in push_gsap

    css = build_scenes_css({"segmented_bar", "push_notifications"})
    assert ".ng-segbar-wrap" in css
    assert ".ng-push-wrap" in css
    assert "transition:" not in css
    assert "border-left:" not in css


def test_sync_gsap_vendor_assets_includes_pipeline_fx(tmp_path: Path) -> None:
    proj = tmp_path / "fx-proj"
    proj.mkdir()
    synced = sync_gsap_vendor_assets(proj, include_fx=True)
    names = {p.name for p in synced}
    assert "gsap.min.js" in names
    assert "pipeline-fx.js" in names
    fx_text = (proj / "assets" / "vendor" / "pipeline-fx.js").read_text(encoding="utf-8")
    assert "window.__vpFx" in fx_text or "global.__vpFx" in fx_text
    assert "requestAnimationFrame" not in fx_text


def test_cli_assets_sync_vendor_accepts_fx_flag() -> None:
    from video_pipeline.cli.app import build_parser

    parser = build_parser()
    args = parser.parse_args(["assets", "sync-vendor", "mi-proyecto", "--camera", "--fx"])
    assert args.subcommand == "assets"
    assert args.asset_action == "sync-vendor"
    assert args.camera is True
    assert args.fx is True


def test_canvas_fx_layers_binds_pipeline_fx_and_syncs_on_demand(tmp_path: Path) -> None:
    from video_pipeline.scenes.asset_sync import _sync_pipeline_js_runtimes

    sb_layers = StoryboardSpec(
        title="FX Layers",
        duration=4.0,
        scenes=[
            SceneSpec(
                id="sc_fx",
                start=0.0,
                end=4.0,
                headline="FX",
                component="canvas_fx",
                props={
                    "layers": [
                        {"type": "ambient_glow", "color": "236, 72, 153", "bpm": 120},
                        {"type": "bokeh", "seed": 7, "count": 12},
                    ]
                },
            )
        ],
    )
    html_out, gsap_out = build_storyboard_html_and_gsap(sb_layers)
    assert "sc_fx_canvas" in html_out
    assert "window.__vpFx.bindCanvas" in gsap_out
    needed = _sync_pipeline_js_runtimes(tmp_path, sb_layers)
    assert "pipeline-fx.js" in needed
    assert (tmp_path / "assets" / "vendor" / "pipeline-fx.js").is_file()

    sb_basic = StoryboardSpec(
        title="Basic FX",
        duration=4.0,
        scenes=[
            SceneSpec(
                id="sc_fx2",
                start=0.0,
                end=4.0,
                headline="Basic",
                component="canvas_fx",
                props={"effect": "particles"},
            )
        ],
    )
    needed_basic = _sync_pipeline_js_runtimes(tmp_path / "basic", sb_basic)
    assert "pipeline-fx.js" not in needed_basic


def test_kinetic_typo_opening_line_visible_at_frame_zero() -> None:
    html_out, gsap_out = COMPONENT_REGISTRY["kinetic_typo"](
        "sc_open",
        {"items": [{"text": "VISIBLE AT T0", "at": 0.0}, {"text": "SECOND", "at": 0.5}]},
        0.0,
        3.0,
    )
    assert 'id="sc_open_kt_0" class="vp-kt-line" style="opacity:1;"' in html_out
    assert 'id="sc_open_kt_1" class="vp-kt-line" style="opacity:0;"' in html_out
    assert "immediateRender: false" in gsap_out


def test_audio_mix_manifest_accepts_src_alias_in_sfx(tmp_path: Path) -> None:
    """load_audio_mix_manifest debe aceptar tanto 'src' como 'name' en eventos SFX."""
    import json

    from video_pipeline.audio.mix import load_audio_mix_manifest

    manifest_path = tmp_path / "audio_mix.json"
    manifest_path.write_text(
        json.dumps(
            {
                "duration": 10.0,
                "sfx": [
                    {"src": "assets/audio/custom_turn.wav", "at": 1.2, "gain_db": -10.0},
                    {"name": "chime", "at": 3.5, "gain_db": -8.0},
                ],
            }
        ),
        encoding="utf-8",
    )

    manifest = load_audio_mix_manifest(manifest_path)
    assert len(manifest.sfx) == 2
    assert manifest.sfx[0].name == "assets/audio/custom_turn.wav"
    assert manifest.sfx[0].at == pytest.approx(1.2)
    assert manifest.sfx[1].name == "chime"


def test_assets_sync_vendor_plugins_flag_defaults_to_motion_path(tmp_path: Path) -> None:
    """`assets sync-vendor <proj> --plugins` sin valor debe sincronizar MotionPathPlugin."""
    import argparse

    from video_pipeline.cli.commands.assets import (
        dispatch_assets_action,
        register_assets_subparsers,
    )

    parser = argparse.ArgumentParser()
    register_assets_subparsers(parser, dest="asset_action")
    proj = tmp_path / "demo_vendor"
    proj.mkdir()

    args = parser.parse_args(["sync-vendor", str(proj), "--plugins", "--camera", "--fx"])
    assert args.plugins == "MotionPathPlugin"
    dispatch_assets_action(args, action_attr="asset_action")

    vendor = proj / "assets" / "vendor"
    assert (vendor / "gsap.min.js").is_file()
    assert (vendor / "MotionPathPlugin.min.js").is_file()
    assert (vendor / "pipeline-camera.js").is_file()
    assert (vendor / "pipeline-fx.js").is_file()
