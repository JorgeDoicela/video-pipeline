"""Argumentos CLI para exportación modular NLE (DaVinci Resolve / Premiere / FCPXML)."""

from __future__ import annotations

import argparse
import subprocess
import sys

from video_pipeline.export import export_nle_package


def register_nle_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("project", help="Nombre o ruta del proyecto a exportar")
    parser.add_argument(
        "-o", "--output", help="Directorio destino (defecto: <proyecto>/export_nle)"
    )
    parser.add_argument(
        "--cuts",
        help="Marcas de corte manuales en segundos separadas por coma (ej. 0,3.7,7.5,11.4)",
    )
    parser.add_argument(
        "--split-layers",
        action="store_true",
        help="Renderizar por separado fondo/3D (.mp4) y overlay tipografía/HUD con canal alfa",
    )
    parser.add_argument(
        "--alpha-format",
        default="mov",
        choices=["mov", "webm"],
        help="Formato de la capa transparente con --split-layers (mov=ProRes 4444, webm=VP9 alfa)",
    )
    parser.add_argument("--fps", type=int, default=30, help="Frame rate del timeline (defecto: 30)")
    parser.add_argument(
        "--rerender",
        action="store_true",
        help="Forzar re-renderizado del MP4 base aunque ya exista en el proyecto",
    )


def handle_export_nle(args: argparse.Namespace) -> None:
    try:
        export_nle_package(
            args.project,
            output_dir=args.output,
            cuts=args.cuts,
            split_layers=args.split_layers,
            alpha_format=args.alpha_format,
            fps=args.fps,
            rerender=args.rerender,
        )
    except (FileNotFoundError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


def register(subparsers: argparse._SubParsersAction) -> None:
    p_nle = subparsers.add_parser(
        "export-nle",
        help="Exportar paquete editable para DaVinci Resolve / Premiere (clips por escena, capas alfa, stems WAV y timeline.fcpxml)",
    )
    register_nle_arguments(p_nle)
    p_nle.set_defaults(_handler=handle_export_nle)
