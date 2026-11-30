#!/usr/bin/env python3
"""Fachada de transición hacia `video_pipeline.captions.sync` (Fase 2-5)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
for _candidate in (_ROOT / "src", _ROOT):
    if _candidate.is_dir() and str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))

from video_pipeline.captions.sync import (  # noqa: E402, F401
    _replace_balanced_div,
    _split_timestamp,
    clear_captions_in_html,
    export_srt,
    export_vtt,
    extract_word_list,
    format_timestamp_srt,
    format_timestamp_vtt,
    generate_html_and_gsap,
    group_words,
    inject_into_html,
    load_transcript,
)
from video_pipeline.design.facade import CAPTION_STYLES, DEFAULT_CAPTION_STYLE  # noqa: E402
from video_pipeline.domain.runtime import ensure_local_venv, ensure_repo_root_on_path  # noqa: E402

ensure_repo_root_on_path()


def register_captions_arguments(parser: argparse.ArgumentParser) -> None:
    """Registra los argumentos CLI de sincronización de subtítulos en el parser indicado."""
    parser.add_argument(
        "-i", "--input", required=True, help="Ruta al archivo transcript.json de Whisper"
    )
    parser.add_argument("--inject", help="Ruta al index.html donde inyectar el código HTML y GSAP")
    parser.add_argument("--export-srt", help="Ruta donde exportar archivo de subtítulos .srt")
    parser.add_argument("--export-vtt", help="Ruta donde exportar archivo de subtítulos .vtt")
    parser.add_argument(
        "--caption-style",
        default=DEFAULT_CAPTION_STYLE,
        choices=list(CAPTION_STYLES.keys()),
        help=f"Estilo visual y de animación para subtítulos (defecto: {DEFAULT_CAPTION_STYLE})",
    )
    parser.add_argument(
        "--words-per-group",
        type=int,
        default=6,
        help="Número máximo de palabras por frase visible de 1-2 líneas balanceadas (defecto: 6)",
    )
    parser.add_argument(
        "--pause-threshold",
        type=float,
        default=0.4,
        help="Umbral de pausa en segundos para forzar cambio de frase (defecto: 0.4s)",
    )


def main() -> None:
    ensure_local_venv()
    parser = argparse.ArgumentParser(
        description="Generador y sincronizador de subtítulos cinéticos desde transcript.json"
    )
    register_captions_arguments(parser)
    args = parser.parse_args()

    transcript_path = Path(args.input)
    data = load_transcript(transcript_path)

    words = extract_word_list(data)
    if not words:
        print("[Captions] No se encontraron palabras en la transcripción.", file=sys.stderr)
        sys.exit(0)

    groups = group_words(
        words, words_per_group=args.words_per_group, pause_threshold=args.pause_threshold
    )
    print(f"[Captions] Procesadas {len(words)} palabras en {len(groups)} grupos de subtítulos.")

    if args.export_srt:
        export_srt(groups, Path(args.export_srt))

    if args.export_vtt:
        export_vtt(groups, Path(args.export_vtt))

    html_code, gsap_code = generate_html_and_gsap(groups, caption_style=args.caption_style)

    if args.inject:
        inject_into_html(
            Path(args.inject),
            html_code,
            gsap_code,
            caption_style=args.caption_style,
        )
    elif not args.export_srt and not args.export_vtt:
        print("\n--- Código HTML Generado ---")
        print(html_code)
        print("\n--- Código GSAP Generado ---")
        print(gsap_code)


if __name__ == "__main__":
    main()
