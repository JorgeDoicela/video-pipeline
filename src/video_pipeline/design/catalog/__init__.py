"""Catálogo declarativo modular del sistema de diseño en 3 niveles."""

from __future__ import annotations

from typing import TypeVar

from video_pipeline.design.catalog.models import (
    OVERRIDABLE_KEYS,
    CaptionStyle,
    DesignSystem,
    LayoutVariant,
    MotionProfile,
    VisualTheme,
)
from video_pipeline.design.catalog.systems import DEFAULT_DESIGN, DESIGN_SYSTEMS
from video_pipeline.design.catalog.themes import DEFAULT_THEME, THEMES
from video_pipeline.design.catalog.variants import (
    CAPTION_STYLES,
    DEFAULT_CAPTION_STYLE,
    DEFAULT_LAYOUT,
    DEFAULT_MOTION,
    LAYOUT_VARIANTS,
    MOTION_PROFILES,
)

T = TypeVar("T")


def _get_entry(mapping: dict[str, T], slug: str, label: str) -> T:
    if slug not in mapping:
        available = ", ".join(mapping.keys())
        raise ValueError(f"{label} '{slug}' no existe. Opciones válidas: {available}")
    return mapping[slug]


def get_design_system(slug: str) -> DesignSystem:
    return _get_entry(DESIGN_SYSTEMS, slug, "El diseño macro")


def get_theme(slug: str) -> VisualTheme:
    return _get_entry(THEMES, slug, "El estilo visual")


def get_layout_variant(slug: str) -> LayoutVariant:
    return _get_entry(LAYOUT_VARIANTS, slug, "La variante de layout")


def get_motion_profile(slug: str) -> MotionProfile:
    return _get_entry(MOTION_PROFILES, slug, "El perfil de movimiento")


def get_caption_style(slug: str) -> CaptionStyle:
    return _get_entry(CAPTION_STYLES, slug, "El estilo de subtítulos")


__all__ = [
    "CAPTION_STYLES",
    "DEFAULT_CAPTION_STYLE",
    "DEFAULT_DESIGN",
    "DEFAULT_LAYOUT",
    "DEFAULT_MOTION",
    "DEFAULT_THEME",
    "DESIGN_SYSTEMS",
    "LAYOUT_VARIANTS",
    "MOTION_PROFILES",
    "OVERRIDABLE_KEYS",
    "THEMES",
    "CaptionStyle",
    "DesignSystem",
    "LayoutVariant",
    "MotionProfile",
    "VisualTheme",
    "get_caption_style",
    "get_design_system",
    "get_layout_variant",
    "get_motion_profile",
    "get_theme",
]
