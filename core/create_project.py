#!/usr/bin/env python3
"""Fachada de transición hacia `video_pipeline.pipeline.scaffold` (Fase 5)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
for _candidate in (_ROOT / "src", _ROOT):
    if _candidate.is_dir() and str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))

from core.styles import add_design_arguments  # noqa: E402
from video_pipeline.design.facade import parse_set_overrides  # noqa: E402
from video_pipeline.domain.runtime import ensure_local_venv, ensure_repo_root_on_path  # noqa: E402
from video_pipeline.pipeline.scaffold import (  # noqa: E402, F401
    AVAILABLE_TEMPLATES,
    create_project,
    sanitize_project_name,
    update_composition_duration,
)

ensure_repo_root_on_path()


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


def main() -> None:
    ensure_local_venv()
    parser = argparse.ArgumentParser(
        description="Scaffold de nuevos proyectos de video programático en HyperFrames"
    )
    register_scaffold_arguments(parser)
    args = parser.parse_args()
    parsed_overrides = parse_set_overrides(args.overrides)
    create_project(
        name=args.name,
        template=args.template,
        title=args.title,
        duration=args.duration,
        force=args.force,
        design=args.design,
        style=args.style,
        layout=args.layout,
        motion=args.motion,
        caption_style=args.caption_style,
        overrides=parsed_overrides,
        profile=args.profile,
        channel=args.channel,
        output_dir=args.output_dir,
        dated=args.dated,
    )


if __name__ == "__main__":
    main()
