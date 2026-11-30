#!/usr/bin/env python3
"""Fachada de transición hacia `video_pipeline.audio.transcribe` (Fase 2-5)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
for _candidate in (_ROOT / "src", _ROOT):
    if _candidate.is_dir() and str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))

from video_pipeline.audio.transcribe import (  # noqa: E402, F401
    _replace_word_sequence,
    _split_edge_punct,
    apply_vocabulary_replacements,
    parse_replacements,
    transcribe,
)
from video_pipeline.domain.runtime import ensure_local_venv, ensure_repo_root_on_path  # noqa: E402

ensure_repo_root_on_path()


def register_transcribe_arguments(parser: argparse.ArgumentParser) -> None:
    """Registra los argumentos CLI de transcripción en el parser indicado."""
    parser.add_argument("-i", "--input", required=True, help="Ruta al archivo de audio o video")
    parser.add_argument("-o", "--output", required=True, help="Ruta al archivo JSON de salida")
    parser.add_argument(
        "-m",
        "--model",
        default="base",
        choices=["tiny", "base", "small", "medium", "large-v3"],
        help="Tamaño del modelo Whisper",
    )
    parser.add_argument("-l", "--language", default="es", help="Código de idioma (es, en, auto)")
    parser.add_argument(
        "-d", "--device", default="cpu", choices=["cpu", "cuda"], help="Dispositivo de cómputo"
    )
    parser.add_argument(
        "--prompt",
        help="Prompt inicial con vocabulario técnico para guiar a Whisper (ej. 'Redis, Kubernetes, PostgreSQL')",
    )
    parser.add_argument(
        "--hotwords",
        help="Lista de palabras clave técnicas prioritarias separadas por coma",
    )
    parser.add_argument(
        "--replace",
        dest="replacements",
        action="append",
        metavar="ERRONEO=CORRECTO",
        help="Reemplazo determinista post-transcripción (ej. --replace lidis=Redis)",
    )


def main() -> None:
    ensure_local_venv()
    parser = argparse.ArgumentParser(description="Transcripción local con word-level timestamps")
    register_transcribe_arguments(parser)
    args = parser.parse_args()

    transcribe(
        args.input,
        args.output,
        args.model,
        args.language,
        args.device,
        initial_prompt=args.prompt,
        hotwords=args.hotwords,
        replacements=parse_replacements(args.replacements),
    )


if __name__ == "__main__":
    main()
