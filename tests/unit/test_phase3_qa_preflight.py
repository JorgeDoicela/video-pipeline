"""Pruebas unitarias para Fase 3: preview-sheet --mp4/--stamp y preflight estático HyperFrames."""

from __future__ import annotations

import wave
from pathlib import Path

from video_pipeline.cli.app import build_parser
from video_pipeline.export.preview import build_preview_sheet_command
from video_pipeline.pipeline.scaffold import create_project
from video_pipeline.scenes.preflight import run_composition_preflight


def _write_wav(path: Path, duration_sec: float = 1.0, rate: int = 48000) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(b"\x00\x00\x00\x00" * int(round(duration_sec * rate)))
    return path


def test_preview_sheet_command_with_stamp_timestamps(tmp_path: Path) -> None:
    cmd, grid = build_preview_sheet_command(
        "ffmpeg",
        tmp_path / "video.mp4",
        tmp_path / "sheet.jpg",
        [1.2, 3.8, 6.1, 9.7],
        cols=2,
        width=1280,
        stamp_timestamps=True,
    )
    assert grid == "2x2"
    fc = cmd[cmd.index("-filter_complex") + 1]
    assert "drawtext=" in fc
    assert "text='t=1.20s'" in fc
    assert "text='t=9.70s'" in fc


def test_cli_parses_preview_sheet_mp4_and_check_preflight() -> None:
    parser = build_parser()

    args_prev = parser.parse_args(
        [
            "preview-sheet",
            "--mp4",
            "demo.mp4",
            "--timestamps",
            "1.2,3.8,6.1",
            "--stamp",
            "--cols",
            "3",
        ]
    )
    assert args_prev.subcommand == "preview-sheet"
    assert args_prev.project is None
    assert args_prev.video == "demo.mp4"
    assert args_prev.times == "1.2,3.8,6.1"
    assert args_prev.stamp is True

    args_chk = parser.parse_args(["check", "mi-proyecto", "--preflight-only"])
    assert args_chk.subcommand == "check"
    assert args_chk.preflight_only is True
    assert args_chk.skip_preflight is False


def test_preflight_passes_clean_one_take_project(tmp_path: Path) -> None:
    proj = create_project(
        "preflight-ok",
        template="one_take_16_9",
        output_dir=tmp_path,
        record_history=False,
    )
    report = run_composition_preflight(proj)
    assert report.ok is True
    assert len(report.errors) == 0


def test_preflight_catches_transform_conflict_missing_asset_and_clip_fit(tmp_path: Path) -> None:
    proj = tmp_path / "broken-proj"
    proj.mkdir()
    _write_wav(proj / "audio.wav", duration_sec=2.0)

    (proj / "index.html").write_text(
        """<!doctype html>
<html>
  <head>
    <style>
      #hero-box { transform: scale(0.5); transition: opacity 0.2s; }
    </style>
  </head>
  <body>
    <div data-composition-id="main" data-start="0" data-duration="5" data-width="1920" data-height="1080">
      <audio id="a1" src="audio.wav" data-start="0" data-duration="4.5"></audio>
      <img src="missing_photo.png" alt="" />
      <div id="hero-box">Hola</div>
    </div>
    <script>
      window.__timelines = {};
      const tl = gsap.timeline({ paused: true });
      window.__timelines["main"] = tl;
      tl.to("#hero-box", { scale: 1.0, duration: 0.5 }, 0.2);
      tl.seek(0);
    </script>
  </body>
</html>
""",
        encoding="utf-8",
    )

    report = run_composition_preflight(proj)
    assert report.ok is False
    error_codes = {i.code for i in report.errors}
    warn_codes = {i.code for i in report.warnings}

    assert "missing_local_asset" in error_codes
    assert "forbidden_css_transition" in error_codes
    assert "css_gsap_transform_conflict" in error_codes
    assert "clip_media_fit" in warn_codes
