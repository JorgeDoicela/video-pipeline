"""Subcomando CLI `produce` (orquestación end-to-end del pipeline)."""

from __future__ import annotations

import argparse

from video_pipeline.audio.color import COLOR_PRESETS
from video_pipeline.audio.transcribe import parse_replacements
from video_pipeline.cli.commands._common import WHISPER_MODELS
from video_pipeline.cli.commands.design import add_design_arguments
from video_pipeline.design.facade import parse_set_overrides
from video_pipeline.pipeline.orchestrator import produce_pipeline
from video_pipeline.pipeline.scaffold import AVAILABLE_TEMPLATES


def handle_produce(args: argparse.Namespace) -> None:
    parsed_overrides = parse_set_overrides(args.overrides)
    parsed_replacements = parse_replacements(args.replacements)
    produce_pipeline(
        input_media=args.input,
        project_name=args.project,
        template=args.template,
        design=args.design,
        style=args.style,
        layout=args.layout,
        motion=args.motion,
        caption_style=args.caption_style,
        overrides=parsed_overrides,
        title=args.title,
        whisper_model=args.model,
        language=args.language,
        noise_db=args.noise_db,
        min_silence=args.min_silence,
        auto_render=args.auto_render,
        force=args.force,
        storyboard_path=args.storyboard,
        auto_storyboard=args.auto_storyboard,
        whisper_prompt=args.prompt,
        whisper_hotwords=args.hotwords,
        replacements=parsed_replacements,
        script_path=args.script,
        music_path=args.music,
        music_volume=args.music_volume,
        ambient_bed=args.ambient_bed,
        voice_polish=args.voice_polish,
        skip_cut_silence=args.no_cut_silence,
        skip_sfx=args.no_sfx,
        words_per_group=args.words_per_group,
        profile=args.profile,
        channel=args.channel,
        output_dir=args.output_dir,
        dated=args.dated,
        device=args.device,
        allow_check_warnings=args.allow_check_warnings,
        dedupe_takes=args.dedupe_takes,
        color_grade=args.color_grade,
        lut_path=args.lut,
        reframe_aspect=args.reframe,
        reframe_method=args.reframe_method,
        storyboard_mode=args.storyboard_mode,
    )


def register(subparsers: argparse._SubParsersAction) -> None:
    p_produce = subparsers.add_parser(
        "produce", help="Ejecutar pipeline completo de principio a fin"
    )
    p_produce.add_argument("-i", "--input", required=True, help="Video o audio crudo de entrada")
    p_produce.add_argument("-p", "--project", required=True, help="Nombre del proyecto destino")
    p_produce.add_argument(
        "-t",
        "--template",
        default=None,
        choices=list(AVAILABLE_TEMPLATES.keys()),
        help="Plantilla base para el proyecto (defecto: del perfil o talking_head_16_9)",
    )
    p_produce.add_argument(
        "--profile",
        help="Perfil de canal/cliente en profiles/<slug>.json o ruta directa",
    )
    p_produce.add_argument(
        "--channel",
        help="Subcarpeta de canal o cliente (ej. tech, editorial, clientes/acme)",
    )
    p_produce.add_argument(
        "--output-dir",
        help="Directorio raíz del workspace de proyectos (o variable VIDEO_PIPELINE_WORKSPACE)",
    )
    p_produce.add_argument(
        "--dated",
        action="store_true",
        help="Prefijar fecha YYYY-MM-DD_ al nombre del directorio del proyecto",
    )
    add_design_arguments(p_produce, default_design=None)
    p_produce.add_argument("--title", help="Título principal para inyectar en la composición")
    p_produce.add_argument(
        "--model",
        default=None,
        choices=list(WHISPER_MODELS),
        help=f"Modelo de Whisper ({', '.join(WHISPER_MODELS)})",
    )
    p_produce.add_argument("--language", default=None, help="Idioma para transcripción")
    p_produce.add_argument(
        "--noise-db", type=float, default=-30.0, help="Umbral de ruido para corte (dB)"
    )
    p_produce.add_argument(
        "--min-silence", type=float, default=0.45, help="Duración mínima de silencio (s)"
    )
    p_produce.add_argument(
        "--storyboard",
        help="Ruta opcional a storyboard.json para sincronizar escenas y mezclar SFX con la voz",
    )
    p_produce.add_argument(
        "--auto-storyboard",
        action="store_true",
        help="Generar storyboard.json automáticamente a partir de transcript.json",
    )
    p_produce.add_argument(
        "--storyboard-mode",
        default="graphics",
        choices=["graphics", "talking_head"],
        help="Modo para --auto-storyboard: 'graphics' (gráficos) o 'talking_head' (edición alrededor del presentador)",
    )
    p_produce.add_argument(
        "--dedupe-takes",
        action="store_true",
        help="Detectar y recortar automáticamente tomas repetidas / falsas partidas conservando la última toma limpia",
    )
    p_produce.add_argument(
        "--color-grade",
        default=None,
        choices=sorted(COLOR_PRESETS.keys()),
        help="Aplicar preset calibrado de corrección de color FFmpeg al video de entrada",
    )
    p_produce.add_argument(
        "--lut",
        default=None,
        help="Ruta a un archivo LUT .cube para gradación de color en FFmpeg",
    )
    p_produce.add_argument(
        "--reframe",
        default=None,
        choices=["9:16", "16:9", "1:1", "4:5"],
        help="Auto-reencuadrar el video fuente al aspecto indicado centrándose en el presentador",
    )
    p_produce.add_argument(
        "--reframe-method",
        default="skin",
        choices=["skin", "rembg", "center"],
        help="Método de detección de sujeto para --reframe (defecto: skin)",
    )
    p_produce.add_argument(
        "--prompt",
        help="Prompt inicial de vocabulario técnico para guiar a Whisper (ej. 'Redis, Kubernetes')",
    )
    p_produce.add_argument(
        "--hotwords",
        help="Palabras clave técnicas prioritarias para Whisper separadas por coma",
    )
    p_produce.add_argument(
        "--replace",
        dest="replacements",
        action="append",
        metavar="ERRONEO=CORRECTO",
        help="Corrección determinista de términos en transcripción (ej. --replace lidis=Redis)",
    )
    p_produce.add_argument(
        "--script",
        help="Guion oficial (.txt o .json de turnos TTS) para alinear subtítulos con los timestamps de Whisper",
    )
    p_produce.add_argument(
        "--music",
        help="Ruta opcional a pista de música/ambiente para mezclar con ducking automático",
    )
    p_produce.add_argument(
        "--music-volume",
        type=float,
        default=None,
        help="Volumen base de la pista musical/ambiental (defecto: del perfil o 0.14)",
    )
    p_produce.add_argument(
        "--ambient-bed",
        action="store_true",
        help="Activar cama ambiental sintética grave (drone.wav) con ducking automático",
    )
    p_produce.add_argument(
        "--voice-polish",
        action="store_true",
        help="Aplicar cadena de limpieza vocal de estudio FFmpeg (highpass, afftdn, compresor y loudnorm -14 LUFS)",
    )
    p_produce.add_argument(
        "--no-cut-silence",
        action="store_true",
        help="Preservar el audio/video original sin recortar pausas ni silencios",
    )
    p_produce.add_argument(
        "--no-sfx",
        action="store_true",
        help="Suprimir todos los SFX sintéticos del storyboard y conservar la pista limpia",
    )
    p_produce.add_argument(
        "--words-per-group",
        type=int,
        default=None,
        help="Máximo de palabras por bloque de subtítulo de 1-2 líneas balanceadas (defecto: storyboard o 6)",
    )
    p_produce.add_argument(
        "--device",
        default="cpu",
        choices=["cpu", "cuda"],
        help="Dispositivo de inferencia para Whisper (cpu o cuda; defecto: cpu)",
    )
    p_produce.add_argument(
        "--allow-check-warnings",
        action="store_true",
        help="Continuar hacia --auto-render aunque 'hyperframes check' devuelva errores/advertencias",
    )
    p_produce.add_argument(
        "--auto-render", action="store_true", help="Compilar MP4 automáticamente al concluir"
    )
    p_produce.add_argument(
        "-f", "--force", action="store_true", help="Sobrescribir proyecto si ya existe"
    )
    p_produce.set_defaults(_handler=handle_produce)
