#!/usr/bin/env python3
"""Fachada de transición hacia `video_pipeline.audio.sfx` (Fase 2-5)."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
for _candidate in (_ROOT / "src", _ROOT):
    if _candidate.is_dir() and str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))

from video_pipeline.audio.sfx import (  # noqa: E402, F401
    MUSIC_GENERATORS,
    SAMPLE_RATE,
    SFX_GENERATORS,
    ensure_music_assets,
    ensure_sfx_assets,
    generate_alarm,
    generate_beep,
    generate_boom,
    generate_chime,
    generate_click,
    generate_drone,
    generate_glitch,
    generate_keyclick,
    generate_music_editorial_warm,
    generate_music_tech_minimal,
    generate_music_tension_pulse,
    generate_pop,
    generate_powerdown,
    generate_riser,
    generate_scan,
    generate_shutter,
    generate_sub_hit,
    generate_whoosh,
    resolve_music_source,
    write_wav,
)
from video_pipeline.domain.runtime import REPO_ROOT  # noqa: E402


def main() -> None:
    audio_dir = REPO_ROOT / "assets" / "audio"
    generated_sfx = ensure_sfx_assets(audio_dir, force=True)
    print(f"[SFX] Generados {len(generated_sfx)} efectos de sonido en {audio_dir}")
    music_dir = REPO_ROOT / "assets" / "music"
    generated_music = ensure_music_assets(music_dir, force=True)
    print(f"[Music] Generadas {len(generated_music)} pistas musicales en {music_dir}")


if __name__ == "__main__":
    main()
