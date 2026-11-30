"""Argumentos CLI para scaffolding de proyectos."""

from __future__ import annotations

import argparse

from video_pipeline.cli.commands.design import add_design_arguments
from video_pipeline.pipeline.scaffold import AVAILABLE_TEMPLATES


def register_scaffold_arguments(parser: argparse.ArgumentParser) -> None:
    """Registra los argumentos de creación/scaffolding de proyectos en el parser indicado."""
    parser.add_argument("name", help="Nombre o slug del nuevo proyecto")
    parser.add_argument(
        "-t",
        "--template",
        default=None,
        choices=list(AVAILABLE_TEMPLATES.keys()),
        help="Plantilla base a utilizar (defecto: del perfil o short_quote_9_16)",
    )
    parser.add_argument(
        "--profile",
        help="Perfil de canal/cliente en profiles/<slug>.json o ruta directa",
    )
    parser.add_argument(
        "--channel",
        help="Subcarpeta de canal o cliente (ej. tech, editorial, clientes/acme)",
    )
    parser.add_argument(
        "--output-dir",
        help="Directorio raíz del workspace de proyectos (o variable VIDEO_PIPELINE_WORKSPACE)",
    )
    parser.add_argument(
        "--dated",
        action="store_true",
        help="Prefijar fecha YYYY-MM-DD_ al nombre del directorio del proyecto",
    )
    add_design_arguments(parser, default_design=None)
    parser.add_argument("--title", help="Título principal para inyectar en el index.html")
    parser.add_argument(
        "--duration", type=float, help="Duración en segundos del video (data-duration)"
    )
    parser.add_argument(
        "-f", "--force", action="store_true", help="Sobrescribir si el directorio ya existe"
    )
