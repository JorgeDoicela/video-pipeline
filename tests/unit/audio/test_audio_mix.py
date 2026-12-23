"""
Pruebas unitarias para generación procedural de SFX y mezcla de audio con FFmpeg.
"""

from pathlib import Path

import pytest

from video_pipeline.audio.mix import build_sfx_mix_command
from video_pipeline.audio.sfx import (
    MUSIC_GENERATORS,
    SFX_GENERATORS,
    ensure_music_assets,
    ensure_sfx_assets,
    resolve_music_source,
)


def test_ensure_sfx_assets_generates_all_wavs(tmp_path: Path):
    assets = ensure_sfx_assets(tmp_path)
    expected_keys = {
        "whoosh",
        "pop",
        "click",
        "chime",
        "beep",
        "sub_hit",
        "glitch",
        "scan",
        "drone",
        "shutter",
        "riser",
        "boom",
        "keyclick",
        "powerdown",
        "alarm",
    }
    assert set(assets.keys()) == expected_keys
    assert set(SFX_GENERATORS.keys()) == expected_keys

    for name, wav_path in assets.items():
        assert wav_path.exists(), f"Falta archivo WAV para {name}"
        assert wav_path.stat().st_size > 1000

    # Autodescubrimiento de SFX personalizados sin sobrescribir archivos existentes
    custom_wav = tmp_path / "cine_hit.wav"
    custom_wav.write_bytes(b"RIFF_CUSTOM_SFX")
    assets_with_custom = ensure_sfx_assets(tmp_path)
    assert assets_with_custom["cine_hit"] == custom_wav
    assert custom_wav.read_bytes() == b"RIFF_CUSTOM_SFX"


def test_ensure_music_assets_and_resolve_music_source(tmp_path: Path):
    music = ensure_music_assets(tmp_path)
    expected_music = {
        "tension_pulse",
        "tech_minimal",
        "editorial_warm",
        "worship_pad",
        "commercial_upbeat",
        "cinematic_ambient",
    }
    assert set(music.keys()) == expected_music
    assert set(MUSIC_GENERATORS.keys()) == expected_music
    for name, wav_path in music.items():
        assert wav_path.exists(), f"Falta pista musical {name}"
        assert wav_path.stat().st_size > 10000

    resolved = resolve_music_source("tension_pulse", music_dir=tmp_path)
    assert resolved == tmp_path / "tension_pulse.wav"
    assert resolve_music_source("none", music_dir=tmp_path) is None

    # Resolución por slug sin extensión de pistas musicales personalizadas
    custom_music = tmp_path / "mi_cama.wav"
    custom_music.write_bytes(b"RIFF_CUSTOM_MUSIC")
    assert resolve_music_source("mi_cama", music_dir=tmp_path) == custom_music
    assert ensure_music_assets(tmp_path)["mi_cama"] == custom_music


def test_build_sfx_mix_command_without_voice(tmp_path: Path):
    sfx_a = tmp_path / "sub_hit.wav"
    sfx_b = tmp_path / "whoosh.wav"
    out = tmp_path / "audio_mix.wav"

    cmd = build_sfx_mix_command(
        voice_path=None,
        events=[
            (sfx_a, 0.0, 0.45),
            (sfx_b, 2.5, 0.35),
        ],
        total_duration=8.0,
        output_wav=out,
        ffmpeg_bin="ffmpeg",
    )

    assert cmd[0] == "ffmpeg"
    assert "anullsrc=r=48000:cl=stereo" in cmd
    assert "-filter_complex" in cmd
    fc = cmd[cmd.index("-filter_complex") + 1]
    assert "adelay=2500|2500" in fc
    assert "amix=inputs=3" in fc
    assert str(out) == cmd[-1]


def test_build_sfx_mix_command_with_voice(tmp_path: Path):
    voice = tmp_path / "voice.wav"
    sfx_a = tmp_path / "pop.wav"
    out = tmp_path / "audio_mix.wav"

    cmd = build_sfx_mix_command(
        voice_path=voice,
        events=[(sfx_a, 1.25, 0.5)],
        total_duration=5.0,
        output_wav=out,
        ffmpeg_bin="ffmpeg",
    )

    assert str(voice) in cmd
    assert "anullsrc=r=48000:cl=stereo" not in cmd
    fc = cmd[cmd.index("-filter_complex") + 1]
    assert "adelay=1250|1250" in fc
    assert "amix=inputs=2" in fc


def test_build_sfx_mix_command_with_music_ducking(tmp_path: Path):
    voice = tmp_path / "voice.wav"
    music = tmp_path / "drone.wav"
    sfx_a = tmp_path / "scan.wav"
    out = tmp_path / "audio_mix.wav"

    cmd = build_sfx_mix_command(
        voice_path=voice,
        events=[(sfx_a, 0.8, 0.4)],
        total_duration=6.0,
        output_wav=out,
        ffmpeg_bin="ffmpeg",
        music_path=music,
        music_volume=0.15,
    )

    assert "-stream_loop" in cmd
    assert str(music) in cmd
    fc = cmd[cmd.index("-filter_complex") + 1]
    assert "asplit=2[base][sc]" in fc
    assert "sidechaincompress=" in fc
    assert "amix=inputs=3" in fc


def test_build_sfx_mix_command_with_voice_polish(tmp_path: Path):
    voice = tmp_path / "voice.wav"
    music = tmp_path / "editorial_warm.wav"
    out = tmp_path / "audio_mix.wav"

    cmd = build_sfx_mix_command(
        voice_path=voice,
        events=[],
        total_duration=6.0,
        output_wav=out,
        ffmpeg_bin="ffmpeg",
        music_path=music,
        music_volume=0.14,
        voice_polish=True,
    )
    fc = cmd[cmd.index("-filter_complex") + 1]
    assert "highpass=f=80" in fc
    assert "afftdn=nf=-25" in fc
    assert "acompressor=" in fc
    assert "loudnorm=I=-14:TP=-1.5:LRA=11" in fc
    assert "asplit=2[base][sc]" in fc
    assert "sidechaincompress" in fc

    cmd_voice_only = build_sfx_mix_command(
        voice_path=voice,
        events=[],
        total_duration=4.0,
        output_wav=out,
        ffmpeg_bin="ffmpeg",
        voice_polish=True,
    )
    fc_only = cmd_voice_only[cmd_voice_only.index("-filter_complex") + 1]
    assert "highpass=f=80" in fc_only
    assert "loudnorm=I=-14:TP=-1.5:LRA=11" in fc_only
    assert "sidechaincompress" not in fc_only


def test_ensure_sfx_and_music_force_regenerates_seeds_only(tmp_path: Path):
    sfx_dir = tmp_path / "audio"
    music_dir = tmp_path / "music"
    sfx_dir.mkdir()
    music_dir.mkdir()

    # Semillas corruptas/truncadas + personalizados
    seed_sfx = sfx_dir / "whoosh.wav"
    seed_sfx.write_bytes(b"TRUNCATED")
    custom_sfx = sfx_dir / "custom_hit.wav"
    custom_sfx.write_bytes(b"CUSTOM_SFX_DATA")

    seed_music = music_dir / "tech_minimal.wav"
    seed_music.write_bytes(b"TRUNCATED")
    custom_music = music_dir / "custom_bed.wav"
    custom_music.write_bytes(b"CUSTOM_MUSIC_DATA")

    # Sin force no sobrescribe semillas existentes
    ensure_sfx_assets(sfx_dir, force=False)
    assert seed_sfx.read_bytes() == b"TRUNCATED"

    # Con force=True regenera semillas pero preserva personalizados
    ensure_sfx_assets(sfx_dir, force=True)
    assert seed_sfx.stat().st_size > 1000
    assert custom_sfx.read_bytes() == b"CUSTOM_SFX_DATA"

    ensure_music_assets(music_dir, force=True)
    assert seed_music.stat().st_size > 10000
    assert custom_music.read_bytes() == b"CUSTOM_MUSIC_DATA"


def test_resolve_music_source_project_relative_path(tmp_path: Path):
    project_dir = tmp_path / "demo_proj"
    track = project_dir / "assets" / "music" / "bed_e2e.wav"
    track.parent.mkdir(parents=True)
    track.write_bytes(b"RIFF0000WAVE")

    resolved = resolve_music_source("assets/music/bed_e2e.wav", project_dir=project_dir)
    assert resolved == track.resolve()


def test_resolve_music_source_blocks_path_traversal(tmp_path: Path):
    project_dir = tmp_path / "demo_proj"
    project_dir.mkdir(parents=True)
    outside = tmp_path / "secret.wav"
    outside.write_bytes(b"RIFF0000WAVE")

    with pytest.raises(ValueError, match="path traversal"):
        resolve_music_source("../secret.wav", project_dir=project_dir)
