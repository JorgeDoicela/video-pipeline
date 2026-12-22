"""Subcomando CLI `preview-sheet` para inspección visual en una sola imagen contact sheet."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from video_pipeline.domain.runtime import resolve_project_dir
from video_pipeline.export.preview import generate_preview_sheet, parse_times_argument
from video_pipeline.export.thumbnail import THUMBNAIL_PRESETS, generate_thumbnail


def handle_preview_sheet(args: argparse.Namespace) -> None:
    explicit_video = getattr(args, "video", None)
    raw_project = getattr(args, "project", None)

    if raw_project:
        candidate = Path(raw_project)
        if candidate.is_file() and candidate.suffix.lower() in {".mp4", ".mov", ".webm", ".mkv"}:
            p_dir = candidate.resolve().parent
            explicit_video = str(candidate.resolve())
        else:
            p_dir = resolve_project_dir(raw_project).resolve()
            if not p_dir.is_dir():
                raise FileNotFoundError(f"El directorio del proyecto '{p_dir}' no existe.")
    elif explicit_video:
        vid_path = Path(explicit_video).resolve()
        if not vid_path.is_file():
            raise FileNotFoundError(f"Video no encontrado: '{vid_path}'.")
        p_dir = vid_path.parent
    else:
        raise ValueError("Debes indicar un proyecto o pasar --mp4 / --video <ruta.mp4>.")

    times = parse_times_argument(args.times) if args.times else None
    result = generate_preview_sheet(
        p_dir,
        video_path=explicit_video,
        output_path=args.output,
        times=times,
        count=args.count,
        cols=args.cols,
        width=args.width,
        stamp_timestamps=bool(getattr(args, "stamp", False)),
    )
    if getattr(args, "json", False) or getattr(args, "global_json", False):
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
    p_prev.add_argument(
        "project",
        nargs="?",
        default=None,
        help="Ruta o nombre del proyecto (o archivo .mp4 directo)",
    )
    p_prev.add_argument(
        "--video",
        "--mp4",
        dest="video",
        help="Ruta explícita al video MP4 (defecto: video_<slug>.mp4)",
    )
    p_prev.add_argument(
        "-o",
        "--output",
        help="Ruta de salida de la imagen (defecto: <proyecto>/preview_sheet.jpg)",
    )
    p_prev.add_argument(
        "--times",
        "--timestamps",
        dest="times",
        help="Timestamps en segundos separados por coma (ej. 2,10,18,26). Si se omite, se calculan automáticamente",
    )
    p_prev.add_argument(
        "--stamp",
        action="store_true",
        help="Estampar la marca de tiempo (t=X.XXs) en la esquina superior izquierda de cada celda",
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
    p_prev.add_argument("--json", action="store_true", help="Imprimir resultado en JSON")
    p_prev.set_defaults(_handler=handle_preview_sheet)

    p_thumb = subparsers.add_parser(
        "thumbnail",
        help="Generar miniatura/portada limpia (16:9, 9:16 o 1:1) lista para publicar",
    )
    p_thumb.add_argument("project", help="Ruta o nombre del proyecto (o archivo .mp4 directo)")
    p_thumb.add_argument("--video", "--mp4", dest="video", help="Ruta explícita al video MP4")
    p_thumb.add_argument("-o", "--output", help="Ruta de salida de la miniatura (.png/.jpg/.webp)")
    p_thumb.add_argument(
        "--at", type=float, default=0.5, help="Instante en segundos del fotograma (defecto: 0.5)"
    )
    p_thumb.add_argument("--title", default="", help="Titular principal de la portada")
    p_thumb.add_argument(
        "--kicker", default="", help="Etiqueta tipográfica limpia sobre el titular"
    )
    p_thumb.add_argument(
        "--aspect",
        choices=list(THUMBNAIL_PRESETS.keys()),
        default="16:9",
        help="Relación de aspecto de la portada (defecto: 16:9)",
    )
    p_thumb.add_argument("--style", help="Tema visual opcional (por defecto el del proyecto)")
    p_thumb.add_argument(
        "--cutout",
        action="store_true",
        help="Recortar el sujeto con IA local ONNX sobre el fondo del tema",
    )
    p_thumb.add_argument("--json", action="store_true", help="Imprimir resultado en JSON")
    p_thumb.set_defaults(_handler=handle_thumbnail)


def handle_thumbnail(args: argparse.Namespace) -> None:
    raw_project = args.project
    explicit_video = getattr(args, "video", None)
    candidate = Path(raw_project)
    if candidate.is_file() and candidate.suffix.lower() in {".mp4", ".mov", ".webm", ".mkv"}:
        p_dir = candidate.resolve().parent
        explicit_video = str(candidate.resolve())
    else:
        p_dir = resolve_project_dir(raw_project).resolve()
        if not p_dir.is_dir():
            raise FileNotFoundError(f"El directorio del proyecto '{p_dir}' no existe.")

    res = generate_thumbnail(
        p_dir,
        video_path=explicit_video,
        output_path=args.output,
        at_seconds=args.at,
        title=args.title,
        kicker=args.kicker,
        aspect_ratio=args.aspect,
        theme_slug=args.style,
        cutout=bool(args.cutout),
    )
    if getattr(args, "json", False) or getattr(args, "global_json", False):
        print(json.dumps(res.to_dict(), ensure_ascii=False, separators=(",", ":")))
    else:
        print(
            f"[Thumbnail] Portada generada en {res.output_path} "
            f"({res.width}x{res.height}, tema={res.theme}, t={res.at_seconds:.2f}s)"
        )
