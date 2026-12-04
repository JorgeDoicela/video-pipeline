"""Pruebas unitarias del motor de escenas 3D narrativas en Blender (EEVEE + caché SHA-256)."""

from __future__ import annotations

import ast
import json
import subprocess
from pathlib import Path

import pytest

from video_pipeline.cli.app import main
from video_pipeline.integrations.blender import (
    BLENDER_PRESETS,
    WORLD_MOODS,
    build_blender_render_command,
    build_ffmpeg_encode_command,
    compute_blender_cache_key,
    detect_eevee_engine,
    list_blender_assets,
    preset_source,
    render_blender_scene,
    resolve_blender_render_spec,
    scaffold_blender_scene,
)


def test_eevee_engine_version_detection() -> None:
    assert detect_eevee_engine("4.3.2") == "BLENDER_EEVEE_NEXT"
    assert detect_eevee_engine("4.2.0") == "BLENDER_EEVEE_NEXT"
    assert detect_eevee_engine("5.0.1") == "BLENDER_EEVEE_NEXT"
    assert detect_eevee_engine("4.1.1") == "BLENDER_EEVEE"
    assert detect_eevee_engine("3.6.5") == "BLENDER_EEVEE"


def test_all_blender_presets_compile_as_valid_python() -> None:
    assert len(BLENDER_PRESETS) == 4
    for name in BLENDER_PRESETS:
        src = preset_source(name)
        tree = ast.parse(src)
        fn_names = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
        assert "build_scene" in fn_names, f"Preset '{name}' debe definir build_scene()"

    with pytest.raises(ValueError, match="desconocido"):
        preset_source("nonexistent_preset")


def test_render_spec_and_commands() -> None:
    assert resolve_blender_render_spec(aspect="9:16", quality="draft") == (360, 640, 24, 12)
    assert resolve_blender_render_spec(aspect="16:9", quality="prod") == (1920, 1080, 60, 48)

    with pytest.raises(ValueError):
        resolve_blender_render_spec(aspect="4:3", quality="draft")
    with pytest.raises(ValueError):
        resolve_blender_render_spec(aspect="9:16", quality="ultra")

    b_cmd = build_blender_render_command(Path("/tmp/run.py"), blender_bin="/usr/bin/blender")
    assert b_cmd[:4] == [
        "/usr/bin/blender",
        "--background",
        "--factory-startup",
        "--python-exit-code",
    ]

    mp4_cmd = build_ffmpeg_encode_command(
        Path("/tmp/frame_%04d.png"), Path("/tmp/out.mp4"), fps=30, transparent=False
    )
    assert "libx264" in mp4_cmd and "yuv420p" in mp4_cmd

    webm_cmd = build_ffmpeg_encode_command(
        Path("/tmp/frame_%04d.png"), Path("/tmp/out.webm"), fps=30, transparent=True
    )
    assert "libvpx-vp9" in webm_cmd and "yuva420p" in webm_cmd


def test_cache_key_determinism_and_invalidation() -> None:
    base_kwargs = dict(
        source_text="def build_scene(): pass",
        params={"rows": 10, "cols": 8},
        aspect="9:16",
        quality="draft",
        fps=24,
        duration=4.0,
        mood="sunset",
        transparent=False,
    )
    k1 = compute_blender_cache_key(**base_kwargs)
    k2 = compute_blender_cache_key(**base_kwargs)
    assert k1 == k2

    k_params = compute_blender_cache_key(**{**base_kwargs, "params": {"rows": 12, "cols": 8}})
    k_mood = compute_blender_cache_key(**{**base_kwargs, "mood": "night_city"})
    assert k1 != k_params
    assert k1 != k_mood


def test_scaffold_and_list_isolated_workspace(tmp_path: Path) -> None:
    created = scaffold_blender_scene(
        "pista_demo",
        preset="crowd_formation",
        workspace_root=tmp_path,
    )
    assert created.is_file()
    assert created.parent == tmp_path / "assets" / "blender"

    with pytest.raises(FileExistsError):
        scaffold_blender_scene("pista_demo", preset="crowd_formation", workspace_root=tmp_path)

    inv = list_blender_assets(workspace_root=tmp_path)
    assert "pista_demo" in inv["scripts"]
    assert set(WORLD_MOODS.keys()) == set(inv["moods"])


def test_render_blender_scene_cache_lifecycle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[list[str]] = []

    def fake_run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        if cmd[0] == "fake-ffmpeg":
            Path(cmd[-1]).write_bytes(b"fake-mp4-data")
        return subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr="")

    monkeypatch.setattr(
        "video_pipeline.integrations.blender.runner.resolve_blender", lambda: "fake-blender"
    )
    monkeypatch.setattr(
        "video_pipeline.integrations.blender.runner.resolve_ffmpeg", lambda: "fake-ffmpeg"
    )
    monkeypatch.setattr("video_pipeline.integrations.blender.runner.subprocess.run", fake_run)

    # 1. Primer render -> miss de caché (invoca Blender + FFmpeg)
    r1 = render_blender_scene(
        "crowd_formation",
        slug="test_shot",
        aspect="9:16",
        quality="draft",
        duration=2.0,
        mood="sunset",
        params={"rows": 6, "cols": 6},
        workspace_root=tmp_path,
    )
    assert not r1.cached
    assert r1.output_path.is_file()
    assert r1.frames == 48
    assert len(calls) == 2

    # 2. Segundo render idéntico -> hit de caché (0 subprocesos)
    r2 = render_blender_scene(
        "crowd_formation",
        slug="test_shot",
        aspect="9:16",
        quality="draft",
        duration=2.0,
        mood="sunset",
        params={"rows": 6, "cols": 6},
        workspace_root=tmp_path,
    )
    assert r2.cached
    assert r2.cache_key == r1.cache_key
    assert len(calls) == 2

    # 3. Render con --force -> re-renderiza
    r3 = render_blender_scene(
        "crowd_formation",
        slug="test_shot",
        aspect="9:16",
        quality="draft",
        duration=2.0,
        mood="sunset",
        params={"rows": 6, "cols": 6},
        workspace_root=tmp_path,
        force=True,
    )
    assert not r3.cached
    assert len(calls) == 4


def test_cli_blender_presets_and_catalog_json(capsys: pytest.CaptureFixture[str]) -> None:
    main(["blender", "presets", "--json"])
    data = json.loads(capsys.readouterr().out)
    assert "crowd_formation" in data["presets"]
    assert "sunset" in data["moods"]

    main(["catalog", "--json"])
    cat = json.loads(capsys.readouterr().out)
    assert "crowd_formation" in cat["blender_presets"]
    assert "night_city" in cat["blender_moods"]


def test_blender_clip_sync_and_documentary_3d_profile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from video_pipeline.domain.profiles import load_profile
    from video_pipeline.scenes import (
        OverlaySpec,
        SceneSpec,
        StoryboardSpec,
        build_storyboard_html_and_gsap,
        validate_storyboard,
    )
    from video_pipeline.scenes.asset_sync import _sync_local_video_assets

    profile = load_profile("documentary_3d")
    assert profile.template == "explainer_scenes_9_16"
    assert profile.caption_style == "minimal_clean"

    called: list[dict[str, object]] = []

    def fake_render(ref: str, **kwargs: object) -> None:
        called.append({"ref": ref, **kwargs})
        out_dir = Path(str(kwargs["project"])) / "assets" / "videos"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"{kwargs['slug']}.mp4").write_bytes(b"mp4")

    monkeypatch.setattr("video_pipeline.integrations.blender.render_blender_scene", fake_render)

    spec = StoryboardSpec(
        title="Doc 3D",
        duration=4.0,
        aspect_ratio="9:16",
        presentation="full_bleed",
        scenes=[
            SceneSpec(
                id="sc_3d",
                start=0.0,
                end=4.0,
                headline="",
                component="blender_clip",
                props={
                    "preset": "crowd_formation",
                    "mood": "sunset",
                    "quality": "draft",
                    "params": {"rows": 8, "cols": 8},
                },
                overlays=[
                    OverlaySpec(
                        type="counter_hud",
                        position="center",
                        props={"from_value": 0, "to_value": 96},
                    )
                ],
            )
        ],
    )
    assert validate_storyboard(spec, project_dir=tmp_path).valid

    _sync_local_video_assets(tmp_path, spec)
    assert len(called) == 1
    assert called[0]["ref"] == "crowd_formation"
    assert called[0]["duration"] == 4.0

    markup, gsap = build_storyboard_html_and_gsap(spec, project_dir=tmp_path)
    assert "assets/videos/crowd_formation.mp4" in markup
    assert "ng-vid-mode-full" in markup
    assert "ng-chud-card" in markup
    assert "tl." in gsap
