"""
Pruebas de interfaz y comprobación de subcomandos para la CLI `video_pipeline`.
"""

import subprocess
import sys

import pytest

from video_pipeline.pipeline.orchestrator import resolve_pnpm


def test_pipeline_cli_help():
    res = subprocess.run(
        [sys.executable, "-m", "video_pipeline", "--help"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "Orquestador Maestro" in res.stdout
    assert "produce" in res.stdout
    assert "captions" in res.stdout
    assert "scaffold" in res.stdout
    assert "style" in res.stdout
    assert "manim" in res.stdout
    assert "genai" in res.stdout
    assert "export-nle" in res.stdout
    assert "profiles" in res.stdout
    assert "history" in res.stdout


def test_pipeline_subcommand_produce_help():
    res = subprocess.run(
        [sys.executable, "-m", "video_pipeline", "produce", "--help"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "--input" in res.stdout
    assert "--project" in res.stdout
    assert "--template" in res.stdout
    assert "--profile" in res.stdout
    assert "--channel" in res.stdout
    assert "--output-dir" in res.stdout
    assert "--dated" in res.stdout
    assert "--style" in res.stdout
    assert "--caption-style" in res.stdout
    assert "--voice-polish" in res.stdout
    assert "--auto-render" in res.stdout


def test_pipeline_subcommand_profiles_list():
    res = subprocess.run(
        [sys.executable, "-m", "video_pipeline", "profiles", "list"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "tech_short" in res.stdout
    assert "editorial_essay" in res.stdout
    assert "client_clean" in res.stdout


def test_pipeline_subcommands_delegate_full_arguments():
    res_caps = subprocess.run(
        [sys.executable, "-m", "video_pipeline", "captions", "--help"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "--words-per-group" in res_caps.stdout
    assert "--pause-threshold" in res_caps.stdout

    res_tr = subprocess.run(
        [sys.executable, "-m", "video_pipeline", "transcribe", "--help"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "--device" in res_tr.stdout
    assert "--replace" in res_tr.stdout

    res_assets = subprocess.run(
        [sys.executable, "-m", "video_pipeline", "assets", "--help"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "seed-icons" in res_assets.stdout
    assert "seed-models" in res_assets.stdout
    assert "icon" in res_assets.stdout
    assert "map" in res_assets.stdout
    assert "audio" in res_assets.stdout
    assert "model" in res_assets.stdout

    res_genai = subprocess.run(
        [sys.executable, "-m", "video_pipeline", "genai", "--help"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "doctor" in res_genai.stdout
    assert "image" in res_genai.stdout
    assert "video" in res_genai.stdout
    assert "tts" in res_genai.stdout
    assert "music" in res_genai.stdout


def test_pipeline_subcommand_style_list():
    res = subprocess.run(
        [sys.executable, "-m", "video_pipeline", "style", "--list"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "cinematic" in res.stdout
    assert "editorial" in res.stdout
    assert "clean" in res.stdout
    assert "dark_violet" in res.stdout
    assert "paper_warm" in res.stdout
    assert "clean_light" in res.stdout
    assert "minimal_clean" in res.stdout


def test_resolve_pnpm(monkeypatch):
    monkeypatch.setattr(
        "video_pipeline.pipeline.orchestrator.shutil.which", lambda name: r"C:\tools\pnpm.cmd"
    )
    assert resolve_pnpm() == r"C:\tools\pnpm.cmd"

    monkeypatch.setattr("video_pipeline.pipeline.orchestrator.shutil.which", lambda name: None)
    with pytest.raises(FileNotFoundError, match="pnpm"):
        resolve_pnpm()


def test_pipeline_subcommand_style_missing_project_exits_cleanly():
    res = subprocess.run(
        [sys.executable, "-m", "video_pipeline", "style", "proyecto-inexistente-xyz", "--inspect"],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 1
    assert "Error:" in res.stderr
    assert "Traceback" not in res.stderr


def test_pipeline_cli_global_error_boundary_exits_cleanly():
    res = subprocess.run(
        [
            sys.executable,
            "-m",
            "video_pipeline",
            "image",
            "crop",
            "-i",
            "no_existe_xyz.png",
            "-o",
            "out_xyz.png",
        ],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 1
    assert "Error:" in res.stderr
    assert "Traceback" not in res.stderr


def test_produce_merges_profile_brand_and_category_on_frozen_storyboard(tmp_path, monkeypatch):
    import json

    from video_pipeline.pipeline import orchestrator

    audio_in = tmp_path / "voz.wav"
    audio_in.write_bytes(b"RIFF_FAKE")
    sb_in = tmp_path / "guion.json"
    sb_in.write_text(
        json.dumps(
            {
                "title": "Demo Frozen",
                "duration": 3.0,
                "aspect_ratio": "9:16",
                "scenes": [
                    {
                        "id": "s1",
                        "start": 0.0,
                        "end": 3.0,
                        "headline": "Hola",
                        "component": "quote_focus",
                        "sfx": "none",
                        "props": {"quote": "Hola", "author": "Test"},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    captured_sb = {}

    monkeypatch.setattr(orchestrator, "get_media_duration", lambda _: 3.0)
    monkeypatch.setattr(
        orchestrator,
        "transcribe",
        lambda audio_path, output_path, **kw: (
            __import__("pathlib")
            .Path(output_path)
            .write_text('{"duration": 3.0, "segments": []}', encoding="utf-8")
        ),
    )

    real_inject = orchestrator.inject_storyboard_into_html

    def spy_inject(html_path, sb):
        captured_sb["category"] = sb.category
        captured_sb["brand"] = sb.brand
        return real_inject(html_path, sb)

    monkeypatch.setattr(orchestrator, "inject_storyboard_into_html", spy_inject)
    monkeypatch.setattr(orchestrator, "mix_storyboard_audio", lambda **kw: tmp_path / "mix.wav")
    monkeypatch.setattr(orchestrator, "resolve_pnpm", lambda: "pnpm")
    monkeypatch.setattr(orchestrator, "run_command", lambda *a, **kw: None)

    orchestrator.produce_pipeline(
        input_media=str(audio_in),
        project_name="test-frozen-profile",
        profile="tech_short",
        storyboard_path=str(sb_in),
        output_dir=tmp_path / "ws",
        skip_cut_silence=True,
        skip_sfx=True,
    )
    assert captured_sb["category"] == "TECNOLOGIA"


def test_produce_inherits_profile_color_grade_and_lut(tmp_path, monkeypatch):
    import json
    from pathlib import Path

    from video_pipeline.audio import color as color_mod
    from video_pipeline.domain.profiles import ChannelProfile, save_profile
    from video_pipeline.pipeline import orchestrator

    ws = tmp_path / "studio"
    lut_dir = ws / "assets" / "luts"
    lut_dir.mkdir(parents=True)
    lut_file = lut_dir / "camara_bn.cube"
    lut_file.write_text("LUT_3D_SIZE 2\n", encoding="utf-8")

    prof = ChannelProfile(
        slug="jorge_camara_test",
        name="Jorge Camera",
        template="explainer_scenes_9_16",
        design="editorial",
        style="dark_violet",
        postfx="editorial_film",
        color_grade="cinema_clean",
        lut="camara_bn.cube",
    )
    save_profile(prof, workspace_root=ws)

    video_in = tmp_path / "camara.mp4"
    video_in.write_bytes(b"FAKE_MP4")
    sb_in = tmp_path / "guion.json"
    sb_in.write_text(
        json.dumps(
            {
                "title": "Demo Camera",
                "duration": 3.0,
                "aspect_ratio": "9:16",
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
        ),
        encoding="utf-8",
    )

    color_calls: list[dict[str, object]] = []

    def spy_apply_color_grade(src, dst, *, preset=None, lut_path=None):
        color_calls.append({"preset": preset, "lut_path": Path(lut_path) if lut_path else None})
        Path(dst).write_bytes(b"GRADED_MP4")
        return Path(dst)

    monkeypatch.setattr(color_mod, "apply_color_grade", spy_apply_color_grade)
    monkeypatch.setattr(orchestrator, "get_media_duration", lambda _: 3.0)
    monkeypatch.setattr(
        orchestrator,
        "transcribe",
        lambda audio_path, output_path, **kw: Path(output_path).write_text(
            '{"duration": 3.0, "segments": []}', encoding="utf-8"
        ),
    )
    monkeypatch.setattr(orchestrator, "mix_storyboard_audio", lambda **kw: tmp_path / "mix.wav")
    monkeypatch.setattr(orchestrator, "resolve_pnpm", lambda: "pnpm")
    monkeypatch.setattr(orchestrator, "run_command", lambda *a, **kw: None)

    orchestrator.produce_pipeline(
        input_media=str(video_in),
        project_name="test-camera-profile",
        profile="jorge_camara_test",
        storyboard_path=str(sb_in),
        output_dir=ws,
        skip_cut_silence=True,
        skip_sfx=True,
    )

    assert len(color_calls) == 1
    assert color_calls[0]["preset"] == "cinema_clean"
    assert color_calls[0]["lut_path"] == lut_file.resolve()
