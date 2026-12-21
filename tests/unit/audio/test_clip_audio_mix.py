"""Tests unitarios para mezcla nativa de audio de video_clip + música + atempo + loudnorm."""

from __future__ import annotations

from pathlib import Path

from video_pipeline.audio.mix import (
    ClipAudioSegment,
    _build_atempo_chain,
    build_sfx_mix_command,
)


def test_atempo_chain_handles_extremes_safely() -> None:
    assert _build_atempo_chain(1.0) == ""
    assert _build_atempo_chain(1.5) == "atempo=1.5000"
    assert _build_atempo_chain(3.0) == "atempo=2.0,atempo=1.5000"
    assert _build_atempo_chain(0.25) == "atempo=0.5,atempo=0.5000"


def test_build_sfx_mix_command_includes_clip_audio_segments_and_loudnorm(tmp_path: Path) -> None:
    c1 = tmp_path / "shot_01.mp4"
    c2 = tmp_path / "shot_02.mp4"
    mus = tmp_path / "battle.wav"
    out = tmp_path / "audio_mix.wav"
    for f in (c1, c2, mus):
        f.write_bytes(b"stub")

    cmd = build_sfx_mix_command(
        voice_path=None,
        events=[],
        total_duration=10.0,
        output_wav=out,
        music_path=mus,
        music_volume=0.40,
        clip_audio_segments=[
            ClipAudioSegment(
                src=c1, timeline_start=0.0, duration=5.0, clip_start=0.5, speed=1.0, volume=1.0
            ),
            ClipAudioSegment(
                src=c2, timeline_start=5.0, duration=5.0, clip_start=0.0, speed=1.5, volume=0.9
            ),
        ],
        target_lufs=-14.0,
    )
    fc = cmd[cmd.index("-filter_complex") + 1]
    assert "[clip_a_1]" in fc
    assert "[clip_a_2]" in fc
    assert "atrim=start=0.500:duration=5.000" in fc
    assert "atempo=1.5000" in fc
    assert "adelay=5000|5000[clip_a_2]" in fc
    assert "amix=inputs=4:duration=first" in fc
    assert "loudnorm=I=-14:TP=-1.5:LRA=11" in fc
