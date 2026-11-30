#!/usr/bin/env python3
"""Fachada de transición hacia `video_pipeline.integrations.genai` (Fase 4-5)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
for _candidate in (_ROOT / "src", _ROOT):
    if _candidate.is_dir() and str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))

from video_pipeline.domain.runtime import ensure_local_venv, ensure_repo_root_on_path  # noqa: E402
from video_pipeline.integrations.genai import (  # noqa: E402, F401
    DEFAULT_IMAGE_MODEL,
    DEFAULT_MUSIC_MODEL,
    DEFAULT_TTS_MODEL,
    DEFAULT_VIDEO_MODEL,
    DEPRECATED_MODELS,
    GENAI_MODEL_CATALOG,
    IMAGE_ASPECT_RATIOS,
    IMAGE_SIZES,
    MAX_NANO_BANANA_REFS,
    MAX_OMNI_DURATION,
    MAX_OMNI_KEYFRAME_OR_EXTEND,
    MAX_OMNI_REF_IMAGES,
    MAX_OMNI_REF_VIDEOS_LONG,
    MAX_OMNI_REF_VIDEOS_SHORT,
    MIN_OMNI_DURATION,
    VIDEO_ASPECT_RATIOS,
    VIDEO_RESOLUTIONS,
    GenAIMediaResult,
    _append_uploaded_media,
    _build_inline_image_part,
    _detect_mime_type,
    _is_file_uri,
    _normalize_file_uri,
    _parse_dialogue_lines,
    _parse_speakers_map,
    _resolve_asset_output_path,
    _sanitize_slug,
    _upload_and_wait_active,
    _write_audio_output,
    check_genai_environment,
    generate_genai_image,
    generate_genai_music,
    generate_genai_tts,
    generate_genai_video,
    load_genai_sdk,
    require_gemini_api_key,
    resolve_gemini_api_key,
    sanitize_error,
    strip_query_params,
    validate_model_name,
    validate_omni_constraints,
)

ensure_repo_root_on_path()


def register_genai_subparsers(parser: argparse.ArgumentParser, dest: str = "genai_action") -> None:
    sub = parser.add_subparsers(
        dest=dest, help="Generación multimedia opcional con Google Gemini API"
    )

    p_doc = sub.add_parser(
        "doctor", help="Verificar SDK google-genai, FFmpeg y presencia segura de GEMINI_API_KEY"
    )
    p_doc.add_argument("--json", action="store_true", help="Imprimir diagnóstico en JSON")

    p_mod = sub.add_parser("models", help="Listar modelos actuales soportados por modalidad")
    p_mod.add_argument("--json", action="store_true", help="Imprimir catálogo en JSON")

    p_img = sub.add_parser("image", help="Generar o editar imagen con Nano Banana 2.1")
    p_img.add_argument("prompt", help="Descripción de la escena o edición deseada")
    p_img.add_argument(
        "-i", "--input", dest="inputs", action="append", help="Imagen(es) de referencia (hasta 14)"
    )
    p_img.add_argument("-m", "--model", default=DEFAULT_IMAGE_MODEL)
    p_img.add_argument("--aspect-ratio", default=None, help="Ej. 16:9, 9:16, 1:1, 4:5")
    p_img.add_argument(
        "--size", default=None, choices=sorted(IMAGE_SIZES), help="Resolución (512, 1K, 2K, 4K)"
    )
    p_img.add_argument(
        "--mime", default=None, choices=["image/jpeg"], help="Forzar JPEG (omitir para PNG nativo)"
    )
    p_img.add_argument("--previous-interaction-id", help="Continuar edición desde un turno previo")
    p_img.add_argument("-p", "--project", help="Proyecto destino (<proyecto>/assets/images/)")
    p_img.add_argument(
        "--channel", help="Canal o cliente destino (<workspace>/<canal>/assets/images/)"
    )
    p_img.add_argument(
        "--output-dir", help="Workspace externo destino (<workspace>/assets/images/)"
    )
    p_img.add_argument("--slug", help="Nombre base del archivo")
    p_img.add_argument("-o", "--output", help="Ruta explícita de salida")

    p_vid = sub.add_parser(
        "video", help="Generar, animar o extender video MP4 con Gemini Omni 1.2 Flash"
    )
    p_vid.add_argument("prompt", help="Prompt narrativo o de edición de video")
    p_vid.add_argument("-m", "--model", default=DEFAULT_VIDEO_MODEL)
    p_vid.add_argument("--aspect-ratio", default="16:9", choices=sorted(VIDEO_ASPECT_RATIOS))
    p_vid.add_argument("--resolution", default="720p", choices=sorted(VIDEO_RESOLUTIONS))
    p_vid.add_argument(
        "--duration",
        type=int,
        default=None,
        help="Segundos (3..15; 3..10 en transiciones/extensión)",
    )
    p_vid.add_argument("--first-frame", help="Imagen inicial (archivo local o files/<id>)")
    p_vid.add_argument("--last-frame", help="Imagen final (requiere --first-frame)")
    p_vid.add_argument(
        "-i", "--image", dest="ref_images", action="append", help="Imágenes de referencia (hasta 6)"
    )
    p_vid.add_argument("--video", dest="video_input", help="Video fuente a editar")
    p_vid.add_argument("--extend", dest="extend_video", help="Video fuente a extender (3..10s)")
    p_vid.add_argument(
        "--video-reference",
        dest="video_refs",
        action="append",
        help="Video(s) de referencia para generación nueva",
    )
    p_vid.add_argument("--task", choices=["generate", "edit", "extend"], default=None)
    p_vid.add_argument(
        "--strip-audio", action="store_true", help="Quitar audio previo antes de subir"
    )
    p_vid.add_argument("--previous-interaction-id", help="Continuar turno previo sin re-subir")
    p_vid.add_argument("--timeout", type=int, default=600, help="Timeout HTTP/polling en segundos")
    p_vid.add_argument("-p", "--project", help="Proyecto destino (<proyecto>/assets/videos/)")
    p_vid.add_argument(
        "--channel", help="Canal o cliente destino (<workspace>/<canal>/assets/videos/)"
    )
    p_vid.add_argument(
        "--output-dir", help="Workspace externo destino (<workspace>/assets/videos/)"
    )
    p_vid.add_argument("--slug", help="Nombre base del archivo MP4")
    p_vid.add_argument("-o", "--output", help="Ruta explícita de salida")

    p_tts = sub.add_parser(
        "tts", help="Generar locución o diálogo multi-personaje con Gemini 3.8 TTS"
    )
    p_tts.add_argument("text", nargs="?", default=None, help="Texto o líneas 'Personaje: texto'")
    p_tts.add_argument(
        "--turns-json", help="Archivo JSON con lista de turnos [{speaker, voice, style, text}]"
    )
    p_tts.add_argument("--voice", default="Kore", help="Voz principal (ej. Kore, Puck)")
    p_tts.add_argument(
        "--style", default=None, help="Estilo emocional (ej. 'dramatic and intense')"
    )
    p_tts.add_argument("--speakers", default=None, help="Mapa multi-voz: 'Coco=Puck,Fresa=Kore'")
    p_tts.add_argument("-m", "--model", default=DEFAULT_TTS_MODEL)
    p_tts.add_argument(
        "--no-normalize", action="store_true", help="Guardar WAV crudo sin convertir a 48kHz"
    )
    p_tts.add_argument("-p", "--project", help="Proyecto destino (<proyecto>/assets/audio/)")
    p_tts.add_argument(
        "--channel", help="Canal o cliente destino (<workspace>/<canal>/assets/audio/)"
    )
    p_tts.add_argument("--output-dir", help="Workspace externo destino (<workspace>/assets/audio/)")
    p_tts.add_argument("--slug", help="Nombre base del archivo WAV")
    p_tts.add_argument("-o", "--output", help="Ruta explícita de salida")

    p_mus = sub.add_parser("music", help="Generar pista musical con Lyria 3.5")
    p_mus.add_argument("prompt", help="Descripción musical, género, tempo e instrumentación")
    p_mus.add_argument(
        "-i", "--input", dest="inputs", action="append", help="Imagen opcional de inspiración"
    )
    p_mus.add_argument("-m", "--model", default=DEFAULT_MUSIC_MODEL)
    p_mus.add_argument(
        "--no-normalize",
        action="store_true",
        help="Mantener MP3/formato crudo sin pasar a WAV 48kHz",
    )
    p_mus.add_argument("-p", "--project", help="Proyecto destino (<proyecto>/assets/music/)")
    p_mus.add_argument(
        "--channel", help="Canal o cliente destino (<workspace>/<canal>/assets/music/)"
    )
    p_mus.add_argument("--output-dir", help="Workspace externo destino (<workspace>/assets/music/)")
    p_mus.add_argument("--slug", help="Nombre base de la pista")
    p_mus.add_argument("-o", "--output", help="Ruta explícita de salida")


def dispatch_genai_action(
    args: argparse.Namespace,
    parser: argparse.ArgumentParser | None = None,
    action_attr: str = "genai_action",
) -> None:
    action = getattr(args, action_attr, None)
    if not action:
        if parser is not None:
            parser.print_help()
        return

    try:
        if action == "doctor":
            info = check_genai_environment()
            print(json.dumps(info, indent=2, ensure_ascii=False))
            return

        if action == "models":
            if getattr(args, "json", False):
                print(json.dumps(GENAI_MODEL_CATALOG, indent=2, ensure_ascii=False))
                return
            print("\n=== MODELOS GEMINI SOPORTADOS (BAJO DEMANDA) ===")
            for kind, meta in GENAI_MODEL_CATALOG.items():
                print(f"  - {kind:<6} : {meta['default']} | {meta['notes']}")
            print()
            return

        if action == "image":
            generate_genai_image(
                args.prompt,
                reference_images=args.inputs,
                model=args.model,
                aspect_ratio=args.aspect_ratio,
                image_size=args.size,
                mime_type=args.mime,
                previous_interaction_id=args.previous_interaction_id,
                project=args.project,
                channel=getattr(args, "channel", None),
                workspace_root=getattr(args, "output_dir", None),
                output_path=args.output,
                slug=args.slug,
            )
            return

        if action == "video":
            generate_genai_video(
                args.prompt,
                model=args.model,
                aspect_ratio=args.aspect_ratio,
                duration=args.duration,
                resolution=args.resolution,
                first_frame=args.first_frame,
                last_frame=args.last_frame,
                reference_images=args.ref_images,
                video_input=args.video_input,
                extend_video=args.extend_video,
                video_references=args.video_refs,
                task=args.task,
                strip_audio=args.strip_audio,
                previous_interaction_id=args.previous_interaction_id,
                timeout=args.timeout,
                project=args.project,
                channel=getattr(args, "channel", None),
                workspace_root=getattr(args, "output_dir", None),
                output_path=args.output,
                slug=args.slug,
            )
            return

        if action == "tts":
            generate_genai_tts(
                args.text,
                turns_file=args.turns_json,
                voice=args.voice,
                style=args.style,
                speakers=args.speakers,
                model=args.model,
                normalize_wav=not args.no_normalize,
                project=args.project,
                channel=getattr(args, "channel", None),
                workspace_root=getattr(args, "output_dir", None),
                output_path=args.output,
                slug=args.slug,
            )
            return

        if action == "music":
            generate_genai_music(
                args.prompt,
                reference_images=args.inputs,
                model=args.model,
                normalize_wav=not args.no_normalize,
                project=args.project,
                channel=getattr(args, "channel", None),
                workspace_root=getattr(args, "output_dir", None),
                output_path=args.output,
                slug=args.slug,
            )
            return
    except (
        FileNotFoundError,
        ValueError,
        RuntimeError,
        TimeoutError,
        subprocess.CalledProcessError,
    ) as exc:
        print(f"Error: {sanitize_error(exc)}", file=sys.stderr)
        sys.exit(1)


def main() -> None:
    ensure_local_venv()
    parser = argparse.ArgumentParser(
        description="Conector opcional bajo demanda para Google Gemini API (Nano Banana, Omni Flash, TTS, Lyria)"
    )
    register_genai_subparsers(parser)
    args = parser.parse_args()
    dispatch_genai_action(args, parser=parser)


if __name__ == "__main__":
    main()
