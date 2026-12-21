"""Subcomandos CLI para procesamiento de imágenes (rembg ONNX, color, crop, convert)."""

from __future__ import annotations

import argparse
import sys

from video_pipeline.integrations.image import (
    ASPECT_PRESETS,
    DEFAULT_ONNX_MODEL,
    ONNX_MODELS,
    VideoMatteConfig,
    _parse_crop_box,
    extract_video_frame,
    matte_video_clip,
    process_image_pipeline,
)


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
        help="Eliminar el fondo (por IA local ONNX BiRefNet/IS-Net o extracción cromática) y generar cutout con borde/sombra",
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
        help="Método: 'ai' (red neuronal ONNX local, defecto) o 'color' (fondo sólido/chroma)",
    )
    p_bg.add_argument(
        "--model",
        choices=list(ONNX_MODELS.keys()),
        default=DEFAULT_ONNX_MODEL,
        help=f"Modelo ONNX para modo 'ai' (defecto: {DEFAULT_ONNX_MODEL})",
    )
    p_bg.add_argument(
        "--no-fill-holes",
        action="store_true",
        help="Desactivar el relleno automático de agujeros internos en la máscara IA",
    )
    p_bg.add_argument(
        "--non-contiguous",
        action="store_true",
        help="En modo 'color', eliminar el color clave en toda la imagen en lugar de solo el fondo conectado a los bordes",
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

    # 4. Subcomando: frame
    p_frame = sub.add_parser(
        "frame",
        help="Extraer un fotograma exacto de un video (.mp4/.mov) como imagen (.jpg/.png/.webp)",
    )
    p_frame.add_argument("-i", "--input", required=True, help="Video fuente (.mp4, .mov, .webm)")
    p_frame.add_argument(
        "-o", "--output", required=True, help="Ruta de salida de la imagen (.jpg, .png, .webp)"
    )
    p_frame.add_argument(
        "--at",
        type=float,
        default=0.0,
        help="Instante en segundos del fotograma a extraer (defecto: 0.0)",
    )
    p_frame.add_argument(
        "--width",
        type=int,
        default=None,
        help="Ancho opcional de salida en píxeles (mantiene relación de aspecto)",
    )
    p_frame.add_argument(
        "--quality",
        type=int,
        default=2,
        help="Calidad JPEG FFmpeg (1=máxima .. 31=baja, defecto: 2)",
    )

    # 5. Subcomando: matte-video
    p_matte = sub.add_parser(
        "matte-video",
        help="Extraer sujeto en movimiento con canal alfa (WebM VP9 / ProRes 4444) para composiciones por capas",
    )
    p_matte.add_argument("-i", "--input", required=True, help="Video fuente (.mp4, .mov, .webm)")
    p_matte.add_argument(
        "-o",
        "--output",
        required=True,
        help="Video transparente de salida (.webm para VP9, .mov para ProRes 4444)",
    )
    p_matte.add_argument(
        "--start", type=float, default=0.0, help="Inicio del segmento en segundos (defecto: 0.0)"
    )
    p_matte.add_argument(
        "--duration",
        type=float,
        default=None,
        help="Duración del segmento en segundos (omitir para procesar todo el clip)",
    )
    p_matte.add_argument(
        "--fps",
        type=float,
        default=None,
        help="FPS de salida opcional (por defecto mantiene los FPS del video origen)",
    )
    p_matte.add_argument(
        "--max-width",
        type=int,
        default=None,
        help="Ancho máximo de salida opcional en píxeles pares (ej. 1080 o 720)",
    )
    p_matte.add_argument(
        "-m",
        "--method",
        choices=["ai", "color"],
        default="ai",
        help="Método: 'ai' (modelo ONNX local, defecto) o 'color' (extracción cromática)",
    )
    p_matte.add_argument(
        "--model",
        choices=list(ONNX_MODELS.keys()),
        default=DEFAULT_ONNX_MODEL,
        help=f"Modelo ONNX para modo 'ai' (defecto: {DEFAULT_ONNX_MODEL})",
    )
    p_matte.add_argument(
        "--no-fill-holes",
        action="store_true",
        help="Desactivar el relleno de agujeros internos en la máscara IA",
    )
    p_matte.add_argument(
        "--color", help="Color hexadecimal del fondo en modo 'color' (ej. '#00ff00')"
    )
    p_matte.add_argument(
        "--tolerance", type=float, default=34.0, help="Tolerancia de color (0-255, defecto: 34)"
    )
    p_matte.add_argument(
        "--feather", type=float, default=16.0, help="Suavizado cromático (defecto: 16)"
    )
    p_matte.add_argument(
        "--non-contiguous",
        action="store_true",
        help="En modo 'color', eliminar el color clave en toda la imagen",
    )
    p_matte.add_argument(
        "--temporal-smooth",
        type=float,
        default=0.30,
        help="Suavizado temporal EMA entre frames [0.0..0.95] (defecto: 0.30)",
    )
    p_matte.add_argument(
        "--motion-gate",
        type=float,
        default=0.35,
        help="Umbral de movimiento [0.05..1.0] que atenúa EMA para evitar ghosting (defecto: 0.35)",
    )
    p_matte.add_argument(
        "--edge-feather",
        type=float,
        default=0.6,
        help="Radio de desenfoque suave en el canal alfa (defecto: 0.6)",
    )
    p_matte.add_argument(
        "--codec",
        choices=["vp9", "prores"],
        default="vp9",
        help="Codec de salida con canal alfa: 'vp9' (.webm, defecto) o 'prores' (.mov 4444)",
    )
    p_matte.add_argument(
        "--crf",
        type=int,
        default=24,
        help="Calidad CRF para VP9 (0=lossless .. 63=baja, defecto: 24)",
    )
    p_matte.add_argument(
        "--force",
        action="store_true",
        help="Ignorar caché SHA-256 y reprocesar el video completo",
    )

    # 6. Subcomando: reframe
    p_reframe = sub.add_parser(
        "reframe",
        help="Auto-reencuadrar video (ej. 16:9 -> 9:16) centrado en el presentador",
    )
    p_reframe.add_argument("-i", "--input", required=True, help="Video fuente (.mp4, .mov)")
    p_reframe.add_argument("-o", "--output", required=True, help="Video reencuadrado de salida")
    p_reframe.add_argument(
        "--aspect",
        default="9:16",
        choices=["9:16", "16:9", "1:1", "4:5"],
        help="Relación de aspecto destino (defecto: 9:16)",
    )
    p_reframe.add_argument(
        "--method",
        default="skin",
        choices=["skin", "rembg", "center"],
        help="Detección de encuadre: skin (rápido), rembg (máscara IA ONNX) o center",
    )
    p_reframe.add_argument(
        "--samples",
        type=int,
        default=7,
        help="Fotogramas muestreados para calcular el centro estable del rostro (defecto: 7)",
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
            bg_model=args.model,
            fill_holes=not args.no_fill_holes,
            contiguous=not args.non_contiguous,
            key_color=args.color,
            tolerance=args.tolerance,
            feather=args.feather,
            auto_trim=args.trim,
            trim_padding=args.padding,
            outline_width=args.outline,
            outline_color=args.outline_color,
            shadow_blur=args.shadow,
        )
    elif img_act == "frame":
        extract_video_frame(
            video_path=args.input,
            output_path=args.output,
            at_seconds=args.at,
            width=args.width,
            quality=args.quality,
        )
    elif img_act == "matte-video":
        cfg = VideoMatteConfig(
            start=args.start,
            duration=args.duration,
            fps=args.fps,
            max_width=args.max_width,
            method=args.method,
            model_name=args.model,
            fill_holes=not args.no_fill_holes,
            key_color=args.color,
            tolerance=args.tolerance,
            feather=args.feather,
            contiguous=not args.non_contiguous,
            temporal_smooth=args.temporal_smooth,
            motion_gate=args.motion_gate,
            edge_feather=args.edge_feather,
            codec=args.codec,
            crf=args.crf,
        )
        matte_video_clip(
            input_path=args.input,
            output_path=args.output,
            config=cfg,
            force=args.force,
        )
    elif img_act == "reframe":
        from video_pipeline.integrations.image.reframe import reframe_video

        res = reframe_video(
            input_file=args.input,
            output_file=args.output,
            target_aspect=args.aspect,
            method=args.method,
            sample_count=args.samples,
        )
        print(
            f"[Reframe] {res.source_width}x{res.source_height} -> crop {res.crop_w}x{res.crop_h} "
            f"(x={res.crop_x}, focus_x={res.focus_x_norm:.2f}, method={res.method}) -> {res.output_path}"
        )


def register(subparsers: argparse._SubParsersAction) -> None:
    p_image = subparsers.add_parser(
        "image",
        help="Recortar, convertir y quitar el fondo de imágenes (rembg IA local ONNX / color, crop, convert)",
    )
    register_image_subparsers(p_image, dest="image_action")
    p_image.set_defaults(
        _handler=lambda a, p=p_image: dispatch_image_action(a, parser=p, action_attr="image_action")
    )
