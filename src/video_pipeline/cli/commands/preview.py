"""Subcomando CLI `preview-sheet` para inspección visual en una sola imagen contact sheet."""

from __future__ import annotations

import argparse
import json

from video_pipeline.domain.runtime import resolve_project_dir
from video_pipeline.export.preview import generate_preview_sheet, parse_times_argument


def handle_preview_sheet(args: argparse.Namespace) -> None:
    p_dir = resolve_project_dir(args.project).resolve()
    if not p_dir.is_dir():
        raise FileNotFoundError(f"El directorio del proyecto '{p_dir}' no existe.")

    times = parse_times_argument(args.times) if args.times else None
    result = generate_preview_sheet(
        p_dir,
        video_path=args.video,
        output_path=args.output,
        times=times,
        count=args.count,
        cols=args.cols,
        width=args.width,
    )
    if getattr(args, "global_json", False):
        print(json.dumps(result.to_dict(), ensure_ascii=False, separators=(",", ":")))
    else:
        times_str = ", ".join(f"{t:.2f}s" for t in result.times)
        print(
            f"Preview sheet generado en {result.output_path} "
            f"(grid {result.grid}, {result.width}px, frames: {times_str})"
        )


def register(subparsers: argparse._SubParsersAction) -> None:
    p_prev = subparsers.add_parser(
        "preview-sheet",
        help="Generar una hoja de contacto (grid) de fotogramas clave para revisión visual económica",
    )
    p_prev.add_argument("project", help="Ruta o nombre del proyecto")
    p_prev.add_argument("--video", help="Ruta explícita al video MP4 (defecto: video_<slug>.mp4)")
    p_prev.add_argument(
        "-o",
        "--output",
        help="Ruta de salida de la imagen (defecto: <proyecto>/preview_sheet.jpg)",
    )
    p_prev.add_argument(
        "--times",
        help="Timestamps en segundos separados por coma (ej. 2,10,18,26). Si se omite, se calculan automáticamente",
    )
    p_prev.add_argument(
        "--count",
        type=int,
        default=4,
        help="Número de fotogramas automáticos si no se pasa --times (defecto: 4)",
    )
    p_prev.add_argument(
        "--cols",
        type=int,
        default=2,
        help="Columnas del grid de contacto (defecto: 2)",
    )
    p_prev.add_argument(
        "--width",
        type=int,
        default=1280,
        help="Ancho total máximo de la hoja de contacto en píxeles (defecto: 1280)",
    )
    p_prev.set_defaults(_handler=handle_preview_sheet)
