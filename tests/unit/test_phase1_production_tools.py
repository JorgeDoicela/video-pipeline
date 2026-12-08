"""Pruebas unitarias y de integración ligera para Fase 1: mix declarativo, TTS timeline, sync-vendor e image frame."""

from __future__ import annotations

import json
import shutil
import subprocess
import wave
from pathlib import Path

import pytest

from video_pipeline.audio.mix import (
    AudioMixManifest,
    MusicTrackSpec,
    SfxTrackEvent,
    VoiceTrackSpec,
    build_manifest_mix_command,
    load_audio_mix_manifest,
    mix_from_manifest,
)
from video_pipeline.cli.app import build_parser
from video_pipeline.domain.runtime import resolve_gsap_vendor
from video_pipeline.integrations.genai.tts import (
    build_turns_timeline,
    probe_audio_duration,
    write_turns_timeline,
)
from video_pipeline.integrations.image import extract_video_frame
from video_pipeline.scenes.asset_sync import sync_gsap_vendor_assets


def _write_silent_wav(path: Path, duration_sec: float = 0.5, sample_rate: int = 48000) -> Path:
    n_frames = int(round(duration_sec * sample_rate))
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00\x00\x00" * n_frames)
    return path


# ---------------------------------------------------------------------------
# 1. Mezclador de audio declarativo (audio_mix.json)
# ---------------------------------------------------------------------------


def test_load_audio_mix_manifest_valid_and_linear_volume(tmp_path: Path) -> None:
    manifest_file = tmp_path / "audio_mix.json"
    manifest_file.write_text(
        json.dumps(
            {
                "duration": 12.5,
                "target_lufs": -14.0,
                "voice": {"src": "voiceover.wav", "gain_db": 1.5, "polish": True},
                "music": {
                    "src": "bg_music.wav",
                    "gain_db": -15.0,
                    "fade_in": 0.4,
                    "fade_out": 1.2,
                    "ducking": True,
                },
                "sfx": [
                    {"name": "whoosh", "at": 2.05, "gain_db": -12.0},
                    {"sfx": "pop", "time_sec": 3.1, "volume": 0.5},
                ],
            }
        ),
        encoding="utf-8",
    )
    manifest = load_audio_mix_manifest(manifest_file)
    assert manifest.duration == pytest.approx(12.5)
    assert manifest.target_lufs == pytest.approx(-14.0)
    assert manifest.voice == VoiceTrackSpec(src="voiceover.wav", gain_db=1.5, polish=True)
    assert manifest.music == MusicTrackSpec(
        src="bg_music.wav", gain_db=-15.0, fade_in=0.4, fade_out=1.2, ducking=True
    )
    assert len(manifest.sfx) == 2
    assert manifest.sfx[0] == SfxTrackEvent(name="whoosh", at=2.05, gain_db=-12.0)
    assert manifest.sfx[1].name == "pop"
    assert manifest.sfx[1].at == pytest.approx(3.1)
    assert manifest.sfx[1].gain_db == pytest.approx(-6.0206, rel=1e-3)


def test_load_audio_mix_manifest_rejects_invalid_duration(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"duration": 0}), encoding="utf-8")
    with pytest.raises(ValueError, match="duration"):
        load_audio_mix_manifest(bad)


def test_build_manifest_mix_command_includes_ducking_adelay_and_loudnorm(tmp_path: Path) -> None:
    cmd = build_manifest_mix_command(
        total_duration=10.0,
        output_wav=tmp_path / "master.wav",
        voice_path=tmp_path / "vo.wav",
        voice_gain_db=1.0,
        voice_polish=True,
        music_path=tmp_path / "bg.wav",
        music_gain_db=-16.0,
        music_fade_in=0.4,
        music_fade_out=1.5,
        music_ducking=True,
        sfx_events=[(tmp_path / "whoosh.wav", 2.05, -12.0)],
        target_lufs=-14.0,
    )
    fc = cmd[cmd.index("-filter_complex") + 1]
    assert "sidechaincompress=" in fc
    assert "adelay=2050|2050" in fc
    assert "loudnorm=I=-14.0:TP=-1.5:LRA=11" in fc
    assert "afade=t=in:st=0:d=0.400" in fc
    assert "afade=t=out:st=8.500:d=1.500" in fc


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg no disponible")
def test_mix_from_manifest_executes_with_real_ffmpeg(tmp_path: Path) -> None:
    vo = _write_silent_wav(tmp_path / "vo.wav", duration_sec=0.8)
    bg = _write_silent_wav(tmp_path / "bg.wav", duration_sec=1.0)
    sfx = _write_silent_wav(tmp_path / "click_custom.wav", duration_sec=0.1)
    manifest = AudioMixManifest(
        duration=1.2,
        voice=VoiceTrackSpec(src=str(vo), gain_db=0.0, polish=False),
        music=MusicTrackSpec(src=str(bg), gain_db=-18.0, fade_in=0.1, fade_out=0.2, ducking=True),
        sfx=(SfxTrackEvent(name=str(sfx), at=0.35, gain_db=-10.0),),
        target_lufs=-14.0,
    )
    out = tmp_path / "master.wav"
    res = mix_from_manifest(manifest, out)
    assert out.is_file()
    assert res["sfx_count"] == 1
    assert probe_audio_duration(out) == pytest.approx(1.2, abs=0.05)


# ---------------------------------------------------------------------------
# 2. Emisión automática de timeline en genai tts --per-turn
# ---------------------------------------------------------------------------


def test_build_and_write_turns_timeline(tmp_path: Path) -> None:
    w1 = _write_silent_wav(tmp_path / "t1.wav", duration_sec=1.2)
    w2 = _write_silent_wav(tmp_path / "t2.wav", duration_sec=0.8)
    turns = [
        {"speaker": "Narrador", "voice": "Orus", "text": "Todo empieza con un mensaje."},
        {"speaker": "Narrador", "voice": "Orus", "text": "Lo envías. Llega."},
    ]
    tl = build_turns_timeline(turns, [w1, w2], turn_gap=0.45)
    assert len(tl) == 2
    assert tl[0]["start"] == pytest.approx(0.0)
    assert tl[0]["end"] == pytest.approx(1.2)
    assert tl[1]["start"] == pytest.approx(1.65)
    assert tl[1]["end"] == pytest.approx(2.45)

    dest_wav = tmp_path / "voiceover.wav"
    timeline_path = write_turns_timeline(dest_wav, tl, turn_gap=0.45)
    assert timeline_path == tmp_path / "voiceover.timeline.json"
    saved = json.loads(timeline_path.read_text(encoding="utf-8"))
    assert saved["audio"] == "voiceover.wav"
    assert saved["total_duration"] == pytest.approx(2.45)
    assert len(saved["turns"]) == 2


# ---------------------------------------------------------------------------
# 3. resolve_gsap_vendor y sync_gsap_vendor_assets
# ---------------------------------------------------------------------------


def test_resolve_and_sync_gsap_vendor_from_pnpm_layout(tmp_path: Path) -> None:
    fake_repo = tmp_path / "repo"
    gsap_dir = (
        fake_repo
        / "node_modules"
        / ".pnpm"
        / "hyperframes@0.9.18"
        / "node_modules"
        / "hyperframes"
        / "dist"
        / "vendor"
        / "npm"
        / "gsap@3.15.0"
        / "dist"
    )
    gsap_dir.mkdir(parents=True)
    (gsap_dir / "gsap.min.js").write_text("// gsap", encoding="utf-8")
    (gsap_dir / "MotionPathPlugin.min.js").write_text("// mp", encoding="utf-8")

    found = resolve_gsap_vendor("gsap.min.js", repo_root=fake_repo)
    assert found == gsap_dir / "gsap.min.js"

    proj = tmp_path / "my-proj"
    synced = sync_gsap_vendor_assets(proj, plugins=["MotionPathPlugin"], repo_root=fake_repo)
    assert len(synced) == 2
    assert (proj / "assets" / "vendor" / "gsap.min.js").is_file()
    assert (proj / "assets" / "vendor" / "MotionPathPlugin.min.js").is_file()


def test_resolve_gsap_vendor_rejects_path_traversal() -> None:
    with pytest.raises(ValueError, match="inválido"):
        resolve_gsap_vendor("../secret.js")


# ---------------------------------------------------------------------------
# 4. Extracción de fotogramas de video (image frame)
# ---------------------------------------------------------------------------


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg no disponible")
def test_extract_video_frame_produces_image(tmp_path: Path) -> None:
    clip = tmp_path / "sample.mp4"
    subprocess.run(
        [
            shutil.which("ffmpeg") or "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=0x25d366:s=320x180:d=1",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(clip),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    out_img = tmp_path / "avatar.jpg"
    res = extract_video_frame(clip, out_img, at_seconds=0.2, width=160, quality=2)
    assert res == out_img
    assert out_img.is_file()
    assert out_img.stat().st_size > 100


def test_extract_video_frame_validates_inputs(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        extract_video_frame(tmp_path / "missing.mp4", tmp_path / "out.jpg")


# ---------------------------------------------------------------------------
# 5. Parsing CLI de los nuevos subcomandos
# ---------------------------------------------------------------------------


def test_cli_parses_phase1_subcommands() -> None:
    parser = build_parser()

    args_mix = parser.parse_args(
        ["mix", "-m", "audio_mix.json", "-o", "master.wav", "-p", "demo", "--duration", "15.0"]
    )
    assert args_mix.subcommand == "mix"
    assert args_mix.duration == pytest.approx(15.0)

    args_vendor = parser.parse_args(
        ["assets", "sync-vendor", "demo", "--plugins", "MotionPathPlugin"]
    )
    assert args_vendor.subcommand == "assets"
    assert args_vendor.asset_action == "sync-vendor"
    assert args_vendor.plugins == "MotionPathPlugin"

    args_frame = parser.parse_args(
        ["image", "frame", "-i", "clip.mp4", "-o", "avatar.jpg", "--at", "1.5", "--width", "512"]
    )
    assert args_frame.subcommand == "image"
    assert args_frame.image_action == "frame"
    assert args_frame.at == pytest.approx(1.5)
    assert args_frame.width == 512
