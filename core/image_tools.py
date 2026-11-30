#!/usr/bin/env python3
"""Fachada de transición hacia `video_pipeline.integrations.image` (Fase 4-5)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
for _candidate in (_ROOT / "src", _ROOT):
    if _candidate.is_dir() and str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))

from video_pipeline.domain.runtime import ensure_local_venv, ensure_repo_root_on_path  # noqa: E402
from video_pipeline.integrations.image import (  # noqa: E402, F401
    ASPECT_PRESETS,
    ISNET_INPUT_SIZE,
    ISNET_MODEL_FILENAME,
    ISNET_MODEL_URL,
    USER_AGENT,
    _parse_crop_box,
    _parse_hex_rgb,
    apply_cutout_outline_and_shadow,
    crop_and_resize_image,
    ensure_onnx_rembg_model,
    load_image,
    process_image_pipeline,
    remove_background_color_key,
    remove_background_onnx,
    save_image,
    trim_transparent_or_solid_borders,
)

ensure_repo_root_on_path()


def register_image_subparsers(
    parser: argparse.ArgumentParser,
    dest: str = "image_action",
) -> None:
    """Registra los subcomandos de procesamiento de imágenes en el parser indicado."""
    sub = parser.add_subparsers(dest=dest, help="Acción sobre imagen")

    # 1. Subcomando: convert
    p_conv = sub.add_parser(
        "convert", help="Convertir formato (PNG, WEBP, JPG) y redimensionar con filtro Lanczos"
    )
    p_conv.add_argument("-i", "--input", required=True, help="Imagen de entrada")
    p_conv.add_argument("-o", "--output", required=True, help="Ruta de salida (.png, .webp, .jpg)")
    p_conv.add_argument("--width", type=int, help="Ancho destino en píxeles")
    p_conv.add_argument("--height", type=int, help="Alto destino en píxeles")
    p_conv.add_argument(
        "--mode",
        choices=["cover", "contain", "stretch"],
        default="cover",
        help="Modo de ajuste al redimensionar (defecto: cover)",
    )
    p_conv.add_argument("--quality", type=int, default=92, help="Calidad WEBP/JPEG (1-100)")

    # 2. Subcomando: crop
    p_crop = sub.add_parser(
        "crop",
        help="Recortar por coordenadas, aspect-ratio (9:16, 16:9, 1:1) o auto-trim de bordes",
    )
    p_crop.add_argument("-i", "--input", required=True, help="Imagen de entrada")
    p_crop.add_argument("-o", "--output", required=True, help="Imagen de salida")
    p_crop.add_argument("--box", help="Caja exacta 'x,y,ancho,alto' en píxeles")
    p_crop.add_argument(
        "--aspect",
        choices=list(ASPECT_PRESETS.keys()),
        help="Recorte centrado a relación de aspecto (9:16, 16:9, 1:1, 4:5, 4:3)",
    )
    p_crop.add_argument(
        "--trim", action="store_true", help="Recortar automáticamente bordes vacíos o sólidos"
    )
    p_crop.add_argument(
        "--padding", type=int, default=0, help="Margen extra en píxeles tras --trim"
    )
    p_crop.add_argument("--width", type=int, help="Ancho final opcional")
    p_crop.add_argument("--height", type=int, help="Alto final opcional")
    p_crop.add_argument(
        "--mode",
        choices=["cover", "contain", "stretch"],
        default="cover",
        help="Modo de redimensionamiento si se indican --width/--height",
    )

    # 3. Subcomando: rembg
    p_bg = sub.add_parser(
        "rembg",
        help="Eliminar el fondo (por IA local ONNX IS-Net 1024x1024 o extracción cromática) y generar cutout con borde/sombra",
    )
    p_bg.add_argument("-i", "--input", required=True, help="Imagen de entrada")
    p_bg.add_argument(
        "-o", "--output", required=True, help="Imagen de salida (.png o .webp transparente)"
    )
    p_bg.add_argument(
        "-m",
        "--method",
        choices=["ai", "color"],
        default="ai",
        help="Método: 'ai' (red neuronal ONNX IS-Net 1024x1024 de estudio, defecto) o 'color' (fondo sólido/chroma)",
    )
    p_bg.add_argument(
        "--color", help="Color hexadecimal del fondo a eliminar en modo color (ej. '#ffffff')"
    )
    p_bg.add_argument(
        "--tolerance", type=float, default=34.0, help="Tolerancia de color (0-255, defecto: 34)"
    )
    p_bg.add_argument(
        "--feather", type=float, default=16.0, help="Suavizado de bordes (defecto: 16)"
    )
    p_bg.add_argument(
        "--trim", action="store_true", help="Ajustar caja al sujeto recortando bordes vacíos"
    )
    p_bg.add_argument(
        "--padding", type=int, default=12, help="Margen alrededor del sujeto al usar --trim"
    )
    p_bg.add_argument(
        "--outline", type=int, default=0, help="Grosor en px del borde estilo sticker/cutout"
    )
    p_bg.add_argument(
        "--outline-color", default="#ffffff", help="Color del borde cutout (defecto: #ffffff)"
    )
    p_bg.add_argument(
        "--shadow",
        type=int,
        default=0,
        help="Radio de desenfoque de sombra paralela (0 = sin sombra)",
    )


def dispatch_image_action(
    args: argparse.Namespace,
    parser: argparse.ArgumentParser,
    action_attr: str = "image_action",
) -> None:
    """Ejecuta la acción de procesamiento de imágenes seleccionada en un argparse.Namespace."""
    img_act = getattr(args, action_attr, None)
    if not img_act:
        parser.print_help()
        sys.exit(0)
    elif img_act == "convert":
        process_image_pipeline(
            input_path=args.input,
            output_path=args.output,
            width=args.width,
            height=args.height,
            resize_mode=args.mode,
            quality=args.quality,
        )
    elif img_act == "crop":
        process_image_pipeline(
            input_path=args.input,
            output_path=args.output,
            crop_box=_parse_crop_box(args.box),
            aspect=args.aspect,
            auto_trim=args.trim,
            trim_padding=args.padding,
            width=args.width,
            height=args.height,
            resize_mode=args.mode,
        )
    elif img_act == "rembg":
        process_image_pipeline(
            input_path=args.input,
            output_path=args.output,
            remove_bg=args.method,
            key_color=args.color,
            tolerance=args.tolerance,
            feather=args.feather,
            auto_trim=args.trim,
            trim_padding=args.padding,
            outline_width=args.outline,
            outline_color=args.outline_color,
            shadow_blur=args.shadow,
        )


def main() -> None:
    ensure_local_venv()
    parser = argparse.ArgumentParser(
        description="Herramientas profesionales de recorte, conversión y eliminación de fondo de imágenes."
    )
    register_image_subparsers(parser, dest="image_action")
    args = parser.parse_args()
    dispatch_image_action(args, parser=parser, action_attr="image_action")


if __name__ == "__main__":
    main()
