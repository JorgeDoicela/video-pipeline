"""Subcomandos CLI para conector opcional Google Gemini API."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from video_pipeline.cli.commands._common import add_target_workspace_arguments
from video_pipeline.domain.paths import resolve_asset_write_dir
from video_pipeline.integrations.genai import (
    GENAI_MODEL_CATALOG,
    IMAGE_SIZES,
    VALID_QUALITIES,
    VIDEO_ASPECT_RATIOS,
    VIDEO_RESOLUTIONS,
    check_genai_environment,
    compute_genai_cache_key,
    generate_genai_image,
    generate_genai_music,
    generate_genai_tts,
    generate_genai_video,
    lookup_cached_asset,
    parse_turn_indices,
    resolve_quality_preset,
    store_cached_asset,
)


def _add_quality_and_cache_args(
    parser: argparse.ArgumentParser, *, with_quality: bool = True
) -> None:
    if with_quality:
        parser.add_argument(
            "--quality",
            default="prod",
            choices=sorted(VALID_QUALITIES),
            help="Preset de coste/calidad: draft (modelos lite / baja res) o prod (defecto)",
        )
    parser.add_argument(
        "--no-cache",
        "--force",
        dest="no_cache",
        action="store_true",
        help="Ignorar caché determinista por hash y forzar nueva llamada a Gemini API",
    )


def _resolve_genai_cache_dir(kind: str, args: argparse.Namespace) -> Path:
    if getattr(args, "output", None):
        return Path(args.output).resolve().parent
    return resolve_asset_write_dir(
        kind,
        project=getattr(args, "project", None),
        channel=getattr(args, "channel", None),
        workspace_root=getattr(args, "output_dir", None),
    )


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
    p_img.add_argument("-m", "--model", default=None)
    p_img.add_argument("--aspect-ratio", default=None, help="Ej. 16:9, 9:16, 1:1, 4:5")
    p_img.add_argument(
        "--size", default=None, choices=sorted(IMAGE_SIZES), help="Resolución (512, 1K, 2K, 4K)"
    )
    p_img.add_argument(
        "--mime", default=None, choices=["image/jpeg"], help="Forzar JPEG (omitir para PNG nativo)"
    )
    p_img.add_argument("--previous-interaction-id", help="Continuar edición desde un turno previo")
    _add_quality_and_cache_args(p_img)
    add_target_workspace_arguments(p_img, "images")
    p_img.add_argument("--slug", help="Nombre base del archivo")
    p_img.add_argument("-o", "--output", help="Ruta explícita de salida")

    p_vid = sub.add_parser(
        "video", help="Generar, animar o extender video MP4 con Gemini Omni 1.2 Flash"
    )
    p_vid.add_argument("prompt", help="Prompt narrativo o de edición de video")
    p_vid.add_argument("-m", "--model", default=None)
    p_vid.add_argument("--aspect-ratio", default="16:9", choices=sorted(VIDEO_ASPECT_RATIOS))
    p_vid.add_argument("--resolution", default=None, choices=sorted(VIDEO_RESOLUTIONS))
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
    p_vid.add_argument(
        "--raw",
        action="store_true",
        help="Conservar el MP4 original de la API sin re-codificar a 30fps/GOP=30 para HyperFrames",
    )
    p_vid.add_argument(
        "--keep-audio",
        action="store_true",
        help="Conservar la pista de audio generada al normalizar para HyperFrames",
    )
    p_vid.add_argument("--previous-interaction-id", help="Continuar turno previo sin re-subir")
    p_vid.add_argument("--timeout", type=int, default=600, help="Timeout HTTP/polling en segundos")
    _add_quality_and_cache_args(p_vid)
    add_target_workspace_arguments(p_vid, "videos")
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
    p_tts.add_argument("-m", "--model", default=None)
    p_tts.add_argument(
        "--no-normalize", action="store_true", help="Guardar WAV crudo sin convertir a 48kHz"
    )
    p_tts.add_argument(
        "--per-turn",
        action="store_true",
        help="Sintetizar y cachear cada turno por separado y concatenar con FFmpeg",
    )
    p_tts.add_argument(
        "--turn-gap",
        type=float,
        default=0.35,
        help="Pausa en segundos entre turnos en modo --per-turn (defecto: 0.35)",
    )
    p_tts.add_argument(
        "--regenerate-turn",
        help="Índices 1-based de turnos a regenerar sin tocar los demás (ej. '1' o '1,3')",
    )
    _add_quality_and_cache_args(p_tts)
    add_target_workspace_arguments(p_tts, "audio")
    p_tts.add_argument("--slug", help="Nombre base del archivo WAV")
    p_tts.add_argument("-o", "--output", help="Ruta explícita de salida")

    p_mus = sub.add_parser("music", help="Generar pista musical con Lyria 3.5")
    p_mus.add_argument("prompt", help="Descripción musical, género, tempo e instrumentación")
    p_mus.add_argument(
        "-i", "--input", dest="inputs", action="append", help="Imagen opcional de inspiración"
    )
    p_mus.add_argument("-m", "--model", default=None)
    p_mus.add_argument(
        "--no-normalize",
        action="store_true",
        help="Mantener MP3/formato crudo sin pasar a WAV 48kHz",
    )
    _add_quality_and_cache_args(p_mus, with_quality=False)
    add_target_workspace_arguments(p_mus, "music")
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

    if action == "doctor":
        info = check_genai_environment()
        if getattr(args, "json", False):
            print(json.dumps(info, indent=2, ensure_ascii=False))
        else:
            print("\n=== DIAGNÓSTICO GOOGLE GEMINI API (OPCIONAL) ===")
            for key, val in info.items():
                print(f"  - {key:<22} : {val}")
            print()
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
        preset = resolve_quality_preset(
            "image",
            quality=getattr(args, "quality", "prod"),
            model=args.model,
            image_size=args.size,
        )
        cache_dir = _resolve_genai_cache_dir("images", args)
        cache_key = compute_genai_cache_key(
            "image",
            preset["model"],
            {
                "prompt": args.prompt,
                "aspect_ratio": args.aspect_ratio,
                "image_size": preset["image_size"],
                "mime_type": args.mime,
                "previous_interaction_id": args.previous_interaction_id,
            },
            ref_paths=args.inputs or (),
        )
        if not getattr(args, "no_cache", False) and not args.previous_interaction_id:
            hit = lookup_cached_asset(cache_dir, cache_key, requested_output=args.output)
            if hit is not None:
                print(f"[GenAI Cache] Imagen reutilizada ({preset['model']}): {hit}")
                return
        res = generate_genai_image(
            args.prompt,
            reference_images=args.inputs,
            model=preset["model"],
            aspect_ratio=args.aspect_ratio,
            image_size=preset["image_size"],
            mime_type=args.mime,
            previous_interaction_id=args.previous_interaction_id,
            project=args.project,
            channel=getattr(args, "channel", None),
            workspace_root=getattr(args, "output_dir", None),
            output_path=args.output,
            slug=args.slug,
        )
        if not args.previous_interaction_id:
            store_cached_asset(
                cache_dir, cache_key, res.output_path, kind="image", model=preset["model"]
            )
        return

    if action == "video":
        preset = resolve_quality_preset(
            "video",
            quality=getattr(args, "quality", "prod"),
            model=args.model,
            resolution=args.resolution,
        )
        cache_dir = _resolve_genai_cache_dir("videos", args)
        refs: list[str] = []
        for single in (args.first_frame, args.last_frame, args.video_input, args.extend_video):
            if single:
                refs.append(single)
        refs.extend(args.ref_images or ())
        refs.extend(args.video_refs or ())
        cache_key = compute_genai_cache_key(
            "video",
            preset["model"],
            {
                "prompt": args.prompt,
                "aspect_ratio": args.aspect_ratio,
                "duration": args.duration,
                "resolution": preset["resolution"],
                "task": args.task,
                "strip_audio": args.strip_audio,
                "hyperframes_ready": not getattr(args, "raw", False),
                "keep_output_audio": bool(getattr(args, "keep_audio", False)),
            },
            ref_paths=refs,
        )
        if not getattr(args, "no_cache", False) and not args.previous_interaction_id:
            hit = lookup_cached_asset(cache_dir, cache_key, requested_output=args.output)
            if hit is not None:
                print(f"[GenAI Cache] Video reutilizado ({preset['model']}): {hit}")
                return
        res = generate_genai_video(
            args.prompt,
            model=preset["model"],
            aspect_ratio=args.aspect_ratio,
            duration=args.duration,
            resolution=preset["resolution"],
            first_frame=args.first_frame,
            last_frame=args.last_frame,
            reference_images=args.ref_images,
            video_input=args.video_input,
            extend_video=args.extend_video,
            video_references=args.video_refs,
            task=args.task,
            strip_audio=args.strip_audio,
            hyperframes_ready=not getattr(args, "raw", False),
            keep_output_audio=bool(getattr(args, "keep_audio", False)),
            previous_interaction_id=args.previous_interaction_id,
            timeout=args.timeout,
            project=args.project,
            channel=getattr(args, "channel", None),
            workspace_root=getattr(args, "output_dir", None),
            output_path=args.output,
            slug=args.slug,
        )
        if not args.previous_interaction_id:
            store_cached_asset(
                cache_dir, cache_key, res.output_path, kind="video", model=preset["model"]
            )
        return

    if action == "tts":
        preset = resolve_quality_preset(
            "tts",
            quality=getattr(args, "quality", "prod"),
            model=args.model,
        )
        regen_turns = parse_turn_indices(getattr(args, "regenerate_turn", None))
        use_per_turn = bool(getattr(args, "per_turn", False) or regen_turns)
        turn_gap = float(getattr(args, "turn_gap", 0.35))
        cache_dir = _resolve_genai_cache_dir("audio", args)
        cache_key = compute_genai_cache_key(
            "tts",
            preset["model"],
            {
                "text": args.text,
                "voice": args.voice,
                "style": args.style,
                "speakers": args.speakers,
                "normalize_wav": not args.no_normalize,
                "per_turn": use_per_turn,
                "turn_gap": turn_gap,
            },
            ref_paths=[args.turns_json] if args.turns_json else (),
        )
        if not getattr(args, "no_cache", False) and not regen_turns:
            hit = lookup_cached_asset(cache_dir, cache_key, requested_output=args.output)
            if hit is not None:
                print(f"[GenAI Cache] Audio TTS reutilizado ({preset['model']}): {hit}")
                return
        res = generate_genai_tts(
            args.text,
            turns_file=args.turns_json,
            voice=args.voice,
            style=args.style,
            speakers=args.speakers,
            model=preset["model"],
            normalize_wav=not args.no_normalize,
            per_turn=use_per_turn,
            turn_gap=turn_gap,
            regenerate_turns=regen_turns or None,
            force_regenerate=bool(getattr(args, "no_cache", False)),
            project=args.project,
            channel=getattr(args, "channel", None),
            workspace_root=getattr(args, "output_dir", None),
            output_path=args.output,
            slug=args.slug,
        )
        store_cached_asset(cache_dir, cache_key, res.output_path, kind="tts", model=preset["model"])
        return

    if action == "music":
        preset = resolve_quality_preset("music", quality="prod", model=args.model)
        cache_dir = _resolve_genai_cache_dir("music", args)
        cache_key = compute_genai_cache_key(
            "music",
            preset["model"],
            {
                "prompt": args.prompt,
                "normalize_wav": not args.no_normalize,
            },
            ref_paths=args.inputs or (),
        )
        if not getattr(args, "no_cache", False):
            hit = lookup_cached_asset(cache_dir, cache_key, requested_output=args.output)
            if hit is not None:
                print(f"[GenAI Cache] Música reutilizada ({preset['model']}): {hit}")
                return
        res = generate_genai_music(
            args.prompt,
            reference_images=args.inputs,
            model=preset["model"],
            normalize_wav=not args.no_normalize,
            project=args.project,
            channel=getattr(args, "channel", None),
            workspace_root=getattr(args, "output_dir", None),
            output_path=args.output,
            slug=args.slug,
        )
        store_cached_asset(
            cache_dir, cache_key, res.output_path, kind="music", model=preset["model"]
        )
        return


def register(subparsers: argparse._SubParsersAction) -> None:
    p_genai = subparsers.add_parser(
        "genai",
        help="Conector opcional bajo demanda para Google Gemini API (Nano Banana, Omni Flash, TTS, Lyria)",
    )
    register_genai_subparsers(p_genai, dest="genai_action")
    p_genai.set_defaults(
        _handler=lambda a, p=p_genai: dispatch_genai_action(a, parser=p, action_attr="genai_action")
    )
