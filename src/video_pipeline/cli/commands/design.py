"""Argumentos CLI del sistema de diseño en 3 niveles."""

from __future__ import annotations

import argparse
import json
import sys

from video_pipeline.design.facade import (
    CAPTION_STYLES,
    DESIGN_SYSTEMS,
    LAYOUT_VARIANTS,
    MOTION_PROFILES,
    THEMES,
    apply_style_to_project,
    inspect_project_design,
    parse_set_overrides,
    print_catalog,
)


def add_design_arguments(
    subparser: argparse.ArgumentParser,
    default_design: str | None = None,
) -> None:
    """Registra de forma canónica los argumentos CLI de los 3 niveles de diseño en un parser."""
    subparser.add_argument(
        "-d",
        "--design",
        default=default_design,
        choices=list(DESIGN_SYSTEMS.keys()),
        help=f"Nivel 1: Diseño Macro completo ({', '.join(DESIGN_SYSTEMS.keys())})",
    )
    subparser.add_argument(
        "-s",
        "--style",
        choices=list(THEMES.keys()),
        help=f"Nivel 2: Tema cromático y tipográfico ({', '.join(THEMES.keys())})",
    )
    subparser.add_argument(
        "--layout",
        choices=list(LAYOUT_VARIANTS.keys()),
        help=f"Nivel 2: Variante de distribución interna ({', '.join(LAYOUT_VARIANTS.keys())})",
    )
    subparser.add_argument(
        "--motion",
        choices=list(MOTION_PROFILES.keys()),
        help=f"Nivel 2: Perfil de animación GSAP ({', '.join(MOTION_PROFILES.keys())})",
    )
    subparser.add_argument(
        "--caption-style",
        choices=list(CAPTION_STYLES.keys()),
        help=f"Nivel 2: Estilo de subtítulos cinéticos ({', '.join(CAPTION_STYLES.keys())})",
    )
    subparser.add_argument(
        "--set",
        dest="overrides",
        action="append",
        metavar="CLAVE=VALOR",
        help="Nivel 3: Sobreescribir propiedad puntual de este diseño (ej. --set accent_primary=#ff5500)",
    )


def handle_style(args: argparse.Namespace) -> None:
    try:
        if args.list or not args.project:
            print_catalog(as_json=args.json)
        elif args.inspect:
            state = inspect_project_design(args.project)
            print(json.dumps(state, indent=2, ensure_ascii=False))
        else:
            parsed_overrides = parse_set_overrides(args.overrides)
            apply_style_to_project(
                project_or_html=args.project,
                theme_slug=args.style,
                caption_style_slug=args.caption_style,
                design_slug=args.design,
                layout_slug=args.layout,
                motion_slug=args.motion,
                overrides=parsed_overrides,
                reset_overrides=args.reset_overrides,
            )
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


def register(subparsers: argparse._SubParsersAction) -> None:
    p_st = subparsers.add_parser(
        "style",
        help="Conmutar entre Diseños Macro, opciones internas o ajustes puntuales sin perder datos",
    )
    p_st.add_argument(
        "project",
        nargs="?",
        help="Nombre o ruta del proyecto a estilizar (omitir si se usa --list)",
    )
    add_design_arguments(p_st, default_design=None)
    p_st.add_argument(
        "--reset-overrides",
        action="store_true",
        help="Limpiar ajustes individuales (--set) previos del proyecto",
    )
    p_st.add_argument(
        "-l", "--list", action="store_true", help="Listar catálogo completo de los 3 niveles"
    )
    p_st.add_argument(
        "--inspect",
        action="store_true",
        help="Inspeccionar el estado de diseño activo del proyecto",
    )
    p_st.add_argument("--json", action="store_true", help="Exportar catálogo en JSON")
    p_st.set_defaults(_handler=handle_style)
