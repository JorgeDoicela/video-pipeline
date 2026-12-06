"""Tests unitarios del motor local de análisis rítmico (`audio/beats.py`) y micro-eventos."""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

from video_pipeline.audio.beats import (
    analyze_audio_rhythm,
    load_beat_analysis,
    save_beat_analysis,
)
from video_pipeline.scenes.events import extract_normalized_words, resolve_event_time


def _write_click_track_wav(path: Path, *, bpm: float = 120.0, duration: float = 6.0) -> Path:
    sr = 22050
    n_samples = int(sr * duration)
    buf = np.zeros(n_samples, dtype=np.float32)
    period = 60.0 / bpm
    click_len = int(sr * 0.04)
    t_click = np.arange(click_len, dtype=np.float32) / sr
    click_wave = np.sin(2.0 * np.pi * 880.0 * t_click) * np.exp(-t_click * 55.0)

    t = 0.0
    while t < duration - 0.05:
        start = int(round(t * sr))
        end = min(n_samples, start + click_len)
        buf[start:end] += click_wave[: end - start] * 0.9
        t += period

    pcm = np.clip(buf * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return path


def test_analyze_audio_rhythm_detects_120_bpm_and_roundtrips(tmp_path: Path) -> None:
    wav_path = _write_click_track_wav(tmp_path / "click_120.wav", bpm=120.0, duration=6.0)
    analysis = analyze_audio_rhythm(wav_path)

    assert 5.9 <= analysis.duration <= 6.1
    assert 115.0 <= analysis.bpm <= 125.0
    assert len(analysis.beats) >= 10
    assert len(analysis.onsets) >= 8
    assert len(analysis.energy_curve) > 0

    out_json = save_beat_analysis(analysis, tmp_path / "beats.json")
    loaded = load_beat_analysis(out_json)
    assert loaded.bpm == analysis.bpm
    assert len(loaded.beats) == len(analysis.beats)


def test_resolve_event_time_supports_beat_cue_word_and_at() -> None:
    beats = [0.0, 0.5, 1.0, 1.5, 2.0]
    transcript = {
        "segments": [
            {
                "words": [
                    {"word": "Hola", "start": 0.2},
                    {"word": "código", "start": 1.35},
                ]
            }
        ]
    }
    words = extract_normalized_words(transcript)
    assert resolve_event_time({"beat": 3, "offset": 0.1}, beats=beats) == 1.6
    assert resolve_event_time({"cue_word": "codigo"}, words=words) == 1.35
    assert resolve_event_time({"at": 2.25}, base_start=1.0) == 3.25
