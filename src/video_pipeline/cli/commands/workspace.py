"""Subcomandos CLI para gestión de perfiles de canal y cliente."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict

from video_pipeline.audio.transcribe import parse_replacements
from video_pipeline.cli.commands._common import WHISPER_MODELS
from video_pipeline.design.facade import (
    CAPTION_STYLES,
    DEFAULT_DESIGN,
    DESIGN_SYSTEMS,
    LAYOUT_VARIANTS,
    MOTION_PROFILES,
    THEMES,
    parse_set_overrides,
)
from video_pipeline.domain.history import load_history, print_history_table
from video_pipeline.domain.paths import (
    resolve_workspace_root,
    sanitize_channel_path,
    sanitize_slug,
)
from video_pipeline.domain.profiles import (
    VALID_PROFILE_COLOR_GRADES,
    VALID_PROFILE_POSTFX,
    VALID_TEMPLATES,
    ChannelProfile,
    list_profiles,
    load_profile,
    print_profiles_table,
    save_profile,
)


def register_profiles_subparsers(
    parser: argparse.ArgumentParser, dest: str = "profile_action"
) -> None:
    sub = parser.add_subparsers(dest=dest, help="Gestión de perfiles de canal y cliente")

    p_list = sub.add_parser(
        "list", help="Listar perfiles disponibles en el workspace activo y profiles/ semilla"
    )
    p_list.add_argument(
        "--output-dir",
        help="Workspace externo del que leer perfiles (<workspace>/profiles/)",
    )
    p_list.add_argument("--json", action="store_true", help="Exportar en formato JSON")

    p_show = sub.add_parser("show", help="Mostrar la configuración completa de un perfil")
    p_show.add_argument("profile", help="Slug del perfil o ruta a archivo .json")
    p_show.add_argument(
        "--output-dir",
        help="Workspace externo del que resolver el perfil (<workspace>/profiles/)",
    )

    p_init = sub.add_parser(
        "init",
        help="Crear un nuevo perfil de canal o cliente (en <workspace>/profiles/ si hay workspace externo)",
    )
    p_init.add_argument("slug", help="Identificador del perfil (ej. canal_ciber, cliente_acme)")
    p_init.add_argument("--name", help="Nombre legible del canal o cliente")
    p_init.add_argument("--description", default="", help="Descripción breve del perfil")
    p_init.add_argument(
        "--channel", default="", help="Subcarpeta de canal/cliente (ej. tech o clientes/acme)"
    )
    p_init.add_argument(
        "-t",
        "--template",
        default="explainer_scenes_9_16",
        choices=list(VALID_TEMPLATES),
        help="Plantilla base",
    )
    p_init.add_argument("-d", "--design", default=DEFAULT_DESIGN, choices=list(DESIGN_SYSTEMS))
    p_init.add_argument("-s", "--style", choices=list(THEMES))
    p_init.add_argument("--layout", choices=list(LAYOUT_VARIANTS))
    p_init.add_argument("--motion", choices=list(MOTION_PROFILES))
    p_init.add_argument("--caption-style", choices=list(CAPTION_STYLES))
    p_init.add_argument("--set", dest="overrides", action="append", metavar="CLAVE=VALOR")
    p_init.add_argument("--brand", default="", help="Firma de marca opcional")
    p_init.add_argument("--category", default="", help="Categoría temática opcional")
    p_init.add_argument("--music", help="Preset musical o ruta de pista por defecto")
    p_init.add_argument("--music-volume", type=float, default=0.14)
    p_init.add_argument("--ambient-bed", action="store_true")
    p_init.add_argument("--voice-polish", action="store_true")
    p_init.add_argument("--words-per-group", type=int, default=None)
    p_init.add_argument(
        "--whisper-model",
        default="base",
        choices=list(WHISPER_MODELS),
        help="Modelo Whisper por defecto para este perfil",
    )
    p_init.add_argument("--language", default="es", help="Idioma por defecto de transcripción")
    p_init.add_argument("--whisper-prompt", default=None, help="Vocabulario inicial de Whisper")
    p_init.add_argument(
        "--whisper-hotwords", default=None, help="Palabras clave prioritarias de Whisper"
    )
    p_init.add_argument(
        "--replace",
        dest="replacements",
        action="append",
        metavar="ERRONEO=CORRECTO",
        help="Correcciones fonéticas por defecto del perfil",
    )
    p_init.add_argument(
        "--postfx",
        default=None,
        choices=list(VALID_PROFILE_POSTFX),
        help="Preset de óptica/post-procesado por defecto del perfil",
    )
    p_init.add_argument(
        "--color-grade",
        default=None,
        choices=list(VALID_PROFILE_COLOR_GRADES),
        help="Preset de gradación de color FFmpeg por defecto para planos a cámara",
    )
    p_init.add_argument(
        "--lut",
        default=None,
        help="Nombre o ruta relativa de LUT .cube en assets/luts/ por defecto del perfil",
    )
    p_init.add_argument("--output-root", help="Directorio/repo externo donde guardar este canal")
    p_init.add_argument(
        "--output-dir",
        help="Workspace destino donde guardar el archivo de perfil (<workspace>/profiles/<slug>.json)",
    )
    p_init.add_argument(
        "--global",
        dest="global_repo",
        action="store_true",
        help="Guardar explícitamente en profiles/ del repositorio motor",
    )
    p_init.add_argument("-f", "--force", action="store_true", help="Sobrescribir si ya existe")


def dispatch_profiles_action(args: argparse.Namespace, action_attr: str = "profile_action") -> None:
    action = getattr(args, action_attr, None)
    ws_arg = getattr(args, "output_dir", None)
    if not action or action == "list":
        print_profiles_table(
            list_profiles(workspace_root=ws_arg), as_json=getattr(args, "json", False)
        )
        return
    if action == "show":
        profile = load_profile(args.profile, workspace_root=ws_arg)
        print(json.dumps(asdict(profile), indent=2, ensure_ascii=False))
        return
    if action == "init":
        parsed_overrides = parse_set_overrides(args.overrides)
        parsed_replacements = parse_replacements(getattr(args, "replacements", None))
        slug = sanitize_slug(args.slug, label="slug de perfil")
        ch_path = sanitize_channel_path(args.channel)
        profile = ChannelProfile(
            slug=slug,
            name=(args.name or slug).strip(),
            description=args.description.strip(),
            channel=ch_path.as_posix() if ch_path else "",
            template=args.template,
            design=args.design,
            style=args.style,
            layout=args.layout,
            motion=args.motion,
            caption_style=args.caption_style,
            overrides=parsed_overrides,
            brand=args.brand.strip(),
            category=args.category.strip(),
            music=args.music,
            music_volume=args.music_volume,
            ambient_bed=args.ambient_bed,
            voice_polish=args.voice_polish,
            words_per_group=args.words_per_group,
            whisper_model=getattr(args, "whisper_model", "base"),
            language=getattr(args, "language", "es"),
            whisper_prompt=getattr(args, "whisper_prompt", None),
            whisper_hotwords=getattr(args, "whisper_hotwords", None),
            replacements=parsed_replacements,
            output_root=args.output_root,
            postfx=getattr(args, "postfx", None),
            color_grade=getattr(args, "color_grade", None),
            lut=getattr(args, "lut", None),
        )
        saved = save_profile(
            profile,
            force=args.force,
            workspace_root=ws_arg or args.output_root,
            global_repo=getattr(args, "global_repo", False),
        )
        print(f"[Profiles] Perfil '{profile.slug}' guardado en: {saved}")


def handle_history(args: argparse.Namespace) -> None:
    ws_root = resolve_workspace_root(output_dir=args.output_dir)
    records = load_history(
        ws_root,
        channel=args.channel,
        profile=args.profile,
        limit=args.limit,
    )
    print_history_table(records, as_json=args.json)


def register(subparsers: argparse._SubParsersAction) -> None:
    p_profiles = subparsers.add_parser(
        "profiles",
        help="Gestionar perfiles de canal y cliente (profiles/*.json)",
    )
    register_profiles_subparsers(p_profiles, dest="profile_action")
    p_profiles.set_defaults(
        _handler=lambda a: dispatch_profiles_action(a, action_attr="profile_action")
    )

    p_hist = subparsers.add_parser(
        "history",
        help="Consultar el historial de videos producidos y renderizados (catalog.jsonl)",
    )
    p_hist.add_argument("--channel", help="Filtrar historial por canal (ej. tech)")
    p_hist.add_argument("--profile", help="Filtrar historial por slug de perfil")
    p_hist.add_argument("--limit", type=int, default=20, help="Máximo de registros a mostrar")
    p_hist.add_argument("--output-dir", help="Directorio raíz del workspace a consultar")
    p_hist.add_argument("--json", action="store_true", help="Exportar historial en JSON")
    p_hist.set_defaults(_handler=handle_history)
