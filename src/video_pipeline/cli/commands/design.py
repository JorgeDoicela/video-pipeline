"""Argumentos CLI del sistema de diseño en 3 niveles."""

from __future__ import annotations

import argparse

from video_pipeline.design.facade import (
    CAPTION_STYLES,
    DESIGN_SYSTEMS,
    LAYOUT_VARIANTS,
    MOTION_PROFILES,
    THEMES,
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
