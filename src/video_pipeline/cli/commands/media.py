"""Argumentos CLI para recorte de silencios, transcripción y subtítulos."""

from __future__ import annotations

import argparse

from video_pipeline.design.facade import CAPTION_STYLES, DEFAULT_CAPTION_STYLE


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
