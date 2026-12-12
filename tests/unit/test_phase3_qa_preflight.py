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


def test_preflight_supports_modular_external_js_and_reversed_link_attrs(tmp_path: Path) -> None:
    proj = tmp_path / "modular-proj"
    (proj / "styles").mkdir(parents=True)
    (proj / "scripts").mkdir(parents=True)
    (proj / "styles" / "app.css").write_text(".hero { opacity: 1; }\n", encoding="utf-8")
    (proj / "scripts" / "timeline.js").write_text(
        """window.__timelines = window.__timelines || {};
const mainTl = gsap.timeline({ paused: true });
window.__timelines["main"] = mainTl;
mainTl.fromTo(".hero", { opacity: 0 }, { opacity: 1, duration: 0.4, immediateRender: false }, 1.2);
mainTl.seek(0);
""",
        encoding="utf-8",
    )
    (proj / "index.html").write_text(
        """<!doctype html>
<html>
  <head>
    <link href="styles/app.css" rel="stylesheet" />
  </head>
  <body>
    <div data-composition-id="main" data-start="0" data-duration="5" data-width="1920" data-height="1080">
      <div class="hero">Modular</div>
    </div>
    <script src="./scripts/timeline.js"></script>
  </body>
</html>
""",
        encoding="utf-8",
    )

    report = run_composition_preflight(proj)
    assert report.ok is True
    assert len(report.errors) == 0
    assert len(report.warnings) == 0


def test_preflight_catches_external_js_violations_preserve3d_zclip_and_deferred_fromto(
    tmp_path: Path,
) -> None:
    proj = tmp_path / "risky-modular"
    (proj / "styles").mkdir(parents=True)
    (proj / "scripts").mkdir(parents=True)
    (proj / "styles" / "scene.css").write_text(
        """.act-panel {
  background: #140507;
  transform-style: preserve-3d;
}
.tilt-card {
  transform: rotateY(-10deg);
}
""",
        encoding="utf-8",
    )
    (proj / "scripts" / "anim.js").write_text(
        """window.__timelines = {};
const tl = gsap.timeline({ paused: true });
window.__timelines["main"] = tl;
tl.to(".tilt-card", { rotateY: 12, duration: 0.6 }, 0.5);
tl.fromTo(".act-panel", { opacity: 0 }, { opacity: 1, duration: 0.3 }, 2.0);
requestAnimationFrame(() => {});
tl.seek(0);
""",
        encoding="utf-8",
    )
    (proj / "index.html").write_text(
        """<!doctype html>
<html>
  <head>
    <link href="styles/scene.css" rel="stylesheet" />
  </head>
  <body>
    <div data-composition-id="main" data-start="0" data-duration="5" data-width="1920" data-height="1080">
      <div class="act-panel"><div class="tilt-card">3D</div></div>
    </div>
    <script src="./scripts/anim.js"></script>
  </body>
</html>
""",
        encoding="utf-8",
    )

    report = run_composition_preflight(proj)
    assert report.ok is False
    error_codes = {i.code for i in report.errors}
    warn_codes = {i.code for i in report.warnings}
    assert "forbidden_raf" in error_codes
    assert "css_gsap_transform_conflict" in error_codes
    assert "preserve_3d_z_clip" in warn_codes
    assert "missing_immediate_render" in warn_codes


def test_preflight_blocks_path_traversal_and_ignores_comments(tmp_path: Path) -> None:
    secret_js = tmp_path / "secret.js"
    secret_js.write_text("requestAnimationFrame(() => {});", encoding="utf-8")

    proj = tmp_path / "safe-proj"
    proj.mkdir()
    (proj / "index.html").write_text(
        """<!doctype html>
<html>
  <head>
    <style>
      /* transition: all 0.2s; transform: scale(0.5); */
      .ok { opacity: 1; }
    </style>
  </head>
  <body>
    <div data-composition-id="main" data-start="0" data-duration="5" data-width="1920" data-height="1080">
      <div class="ok">Clean</div>
    </div>
    <script>
      // Nunca usar requestAnimationFrame ni letterSpacing aqui
      /* requestAnimationFrame(); letterSpacing: "2px" */
      window.__timelines = {};
      const tl = gsap.timeline({ paused: true });
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
""",
        encoding="utf-8",
    )
    clean_report = run_composition_preflight(proj)
    assert clean_report.ok is True
    assert len(clean_report.errors) == 0

    # Path traversal hacia archivo externo debe reportar path_traversal_asset
    evil_proj = tmp_path / "evil-proj"
    evil_proj.mkdir()
    (evil_proj / "index.html").write_text(
        """<!doctype html>
<html>
  <head>
    <link rel="stylesheet" href="../outside.css" />
  </head>
  <body>
    <div data-composition-id="main" data-start="0" data-duration="5" data-width="1920" data-height="1080"></div>
    <script src="..\\secret.js"></script>
    <script src="C:/Windows/win.ini"></script>
    <script>
      window.__timelines = {};
      const tl = gsap.timeline({ paused: true });
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
""",
        encoding="utf-8",
    )
    evil_report = run_composition_preflight(evil_proj)
    assert evil_report.ok is False
    codes = [i.code for i in evil_report.errors]
    assert codes.count("path_traversal_asset") == 3
