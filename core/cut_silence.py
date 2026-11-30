#!/usr/bin/env python3
"""Fachada de transición hacia `video_pipeline.audio.silence` (Fase 2-5)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
for _candidate in (_ROOT / "src", _ROOT):
    if _candidate.is_dir() and str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))

from video_pipeline.audio.silence import (  # noqa: E402, F401
    _resolve_media_bin,
    build_concat_filter,
    compute_keep_intervals,
    cut_and_concat,
    detect_silence,
    get_media_duration,
    has_video_stream,
)
from video_pipeline.domain.runtime import ensure_local_venv, ensure_repo_root_on_path  # noqa: E402

ensure_repo_root_on_path()


def register_cut_arguments(parser: argparse.ArgumentParser) -> None:
    """Registra los argumentos CLI de recorte de silencios en el parser indicado."""
    parser.add_argument("-i", "--input", required=True, help="Ruta al video/audio crudo")
    parser.add_argument("-o", "--output", required=True, help="Ruta al video recortado de salida")
    parser.add_argument(
        "--noise-db", type=float, default=-30.0, help="Umbral de ruido en dB (por defecto -30.0)"
    )
    parser.add_argument(
        "--min-silence",
        type=float,
        default=0.45,
        help="Duración mínima de pausa a recortar en segundos (por defecto 0.45)",
    )


def main() -> None:
    ensure_local_venv()
    parser = argparse.ArgumentParser(
        description="Recorte de pausas y silencios en video/audio con FFmpeg"
    )
    register_cut_arguments(parser)
    args = parser.parse_args()

    total_dur = get_media_duration(args.input)
    silences = detect_silence(args.input, args.noise_db, args.min_silence)
    keep = compute_keep_intervals(total_dur, silences)

    saved_time = total_dur - sum(e - s for s, e in keep)
    print(
        f"[FFmpeg] Duración original: {total_dur:.2f}s | Tiempo recortado: {saved_time:.2f}s | Duración final: {total_dur - saved_time:.2f}s"
    )

    cut_and_concat(args.input, args.output, keep)


if __name__ == "__main__":
    main()
