#!/usr/bin/env python3
"""Fachada de transición hacia `video_pipeline.domain` (Fase 1-5).

Mantiene temporalmente el registro CLI de `profiles` hasta la Fase 6,
cuando toda la capa `argparse` se consolidará en `video_pipeline.cli`.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
for _candidate in (_ROOT / "src", _ROOT):
    if _candidate.is_dir() and str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))

from core._styles_catalog import (  # noqa: E402
    CAPTION_STYLES,
    DEFAULT_DESIGN,
    DESIGN_SYSTEMS,
    LAYOUT_VARIANTS,
    MOTION_PROFILES,
    THEMES,
)
from core._styles_renderer import parse_set_overrides  # noqa: E402
from video_pipeline.domain.history import (  # noqa: E402, F401
    CATALOG_FILENAME,
    load_history,
    print_history_table,
    record_history_event,
)
from video_pipeline.domain.paths import (  # noqa: E402, F401
    WORKSPACE_ENV_VAR,
    _dedupe_paths,
    find_asset_in_cascade,
    format_project_slug,
    get_configured_workspace_root,
    infer_project_ancestors,
    infer_project_context,
    infer_workspace_root_from_project,
    resolve_asset_search_dirs,
    resolve_asset_write_dir,
    resolve_profile_search_dirs,
    resolve_profile_write_dir,
    resolve_workspace_root,
    sanitize_channel_path,
    sanitize_slug,
)
from video_pipeline.domain.profiles import (  # noqa: E402, F401
    PROFILES_DIR,
    VALID_TEMPLATES,
    ChannelProfile,
    _validate_profile_payload,
    list_profiles,
    load_profile,
    print_profiles_table,
    resolve_profile_path,
    save_profile,
)
from video_pipeline.domain.runtime import (  # noqa: E402, F401
    REPO_ROOT,
    ensure_repo_root_on_path,
    resolve_project_dir,
)

ensure_repo_root_on_path()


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
    try:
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
                output_root=args.output_root,
            )
            saved = save_profile(
                profile,
                force=args.force,
                workspace_root=ws_arg or args.output_root,
                global_repo=getattr(args, "global_repo", False),
            )
            print(f"[Profiles] Perfil '{profile.slug}' guardado en: {saved}")
    except (FileNotFoundError, FileExistsError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
