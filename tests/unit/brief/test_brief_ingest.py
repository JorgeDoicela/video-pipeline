"""Pruebas reales de ingesta y normalización desde inbox/ (`video-pipeline brief ingest`)."""

from __future__ import annotations

import shutil
import subprocess
import wave
from pathlib import Path

import pytest
from PIL import Image

from video_pipeline.brief import (
    AssetsBrief,
    BriefAssetSpec,
    evaluate_brief_status,
    export_prompts_md,
    ingest_brief_inbox,
    save_assets_brief,
)
from video_pipeline.cli.app import build_parser


def _make_24fps_video_with_audio(dest: Path) -> Path:
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=0x128c7e:s=320x180:r=24:d=1",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=44100:cl=mono",
            "-t",
            "1",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(dest),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return dest


def _make_mono_wav(dest: Path, rate: int = 22050, duration_sec: float = 0.5) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(dest), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(b"\x00\x00" * int(rate * duration_sec))
    return dest


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg no disponible")
def test_ingest_normalizes_video_audio_and_image_and_archives_inbox(tmp_path: Path) -> None:
    proj = tmp_path / "hybrid-demo"
    inbox = proj / "inbox"
    inbox.mkdir(parents=True)

    brief = AssetsBrief(
        project="hybrid-demo",
        assets=(
            BriefAssetSpec(
                id="dani_call",
                kind="video",
                target="assets/videos/dani_call.mp4",
                prompt="Webcam POV call",
                strip_audio=True,
            ),
            BriefAssetSpec(
                id="bg_music",
                kind="music",
                target="assets/music/bg_music.wav",
                prompt="Warm instrumental",
            ),
            BriefAssetSpec(
                id="caller_3",
                kind="image",
                target="assets/images/caller_3.jpg",
                prompt="Webcam portrait",
                aspect_ratio="16:9",
                width=320,
            ),
            BriefAssetSpec(
                id="missing_vo",
                kind="tts",
                target="assets/audio/missing_vo.wav",
                prompt="Pending voiceover",
            ),
        ),
    )
    save_assets_brief(brief, proj / "assets_brief.json")

    # Simular descargas crudas del usuario en inbox/ y PROMPTS.md previo
    export_prompts_md(proj)
    assert "## 01. `dani_call` — [ ] PENDING" in (proj / "PROMPTS.md").read_text(encoding="utf-8")

    _make_24fps_video_with_audio(inbox / "01_dani_call.mp4")
    _make_mono_wav(inbox / "bg_music.wav", rate=22050)
    Image.new("RGB", (400, 400), color=(37, 211, 102)).save(inbox / "03_caller_3.png", format="PNG")
    (inbox / "archivo_desconocido.mp4").write_bytes(b"random")

    # 1. Dry-run no debe modificar nada
    dry = ingest_brief_inbox(proj, dry_run=True)
    assert dry.dry_run is True
    assert len(dry.ingested) == 3
    assert all(r.action == "would_ingest" for r in dry.ingested)
    assert dry.pending == ("missing_vo",)
    assert dry.unmatched == ("archivo_desconocido.mp4",)
    assert not (proj / "assets" / "videos" / "dani_call.mp4").exists()

    # 2. Ingesta real
    rep = ingest_brief_inbox(proj)
    assert len(rep.ingested) == 3
    assert rep.pending == ("missing_vo",)
    assert rep.unmatched == ("archivo_desconocido.mp4",)

    # Verificar video normalizado (30fps y sin audio)
    vid_out = proj / "assets" / "videos" / "dani_call.mp4"
    assert vid_out.is_file()
    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        probe = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "stream=codec_type,r_frame_rate",
                "-of",
                "default=noprint_wrappers=1",
                str(vid_out),
            ],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        assert "30/1" in probe
        assert "codec_type=audio" not in probe

    # Verificar audio normalizado a 48kHz estéreo
    mus_out = proj / "assets" / "music" / "bg_music.wav"
    assert mus_out.is_file()
    with wave.open(str(mus_out), "rb") as wf:
        assert wf.getframerate() == 48000
        assert wf.getnchannels() == 2

    # Verificar imagen convertida a JPG 16:9 (320x180)
    img_out = proj / "assets" / "images" / "caller_3.jpg"
    assert img_out.is_file()
    with Image.open(img_out) as im:
        assert im.size == (320, 180)

    # Verificar originales archivados en inbox/.processed/
    assert (inbox / ".processed" / "01_dani_call.mp4").is_file()
    assert (inbox / ".processed" / "bg_music.wav").is_file()
    assert (inbox / ".processed" / "03_caller_3.png").is_file()
    assert not (inbox / "01_dani_call.mp4").exists()

    # Estado posterior: 3 READY, 1 PENDING y PROMPTS.md refrescado automáticamente
    status = evaluate_brief_status(proj)
    assert status.ready_count == 3
    assert status.pending_count == 1
    prompts_after = (proj / "PROMPTS.md").read_text(encoding="utf-8")
    assert "## 01. `dani_call` — [x] READY" in prompts_after
    assert "## 04. `missing_vo` — [ ] PENDING" in prompts_after


def test_cli_parses_brief_ingest() -> None:
    parser = build_parser()
    args = parser.parse_args(
        ["brief", "ingest", "mi-video", "--dry-run", "--overwrite", "--keep-inbox", "--json"]
    )
    assert args.subcommand == "brief"
    assert args.brief_action == "ingest"
    assert args.dry_run is True
    assert args.overwrite is True
    assert args.keep_inbox is True
    assert args.json is True
