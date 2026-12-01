"""Modelos de datos (dataclasses) y tabla de overrides del sistema de diseño en 3 niveles."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class VisualTheme:
    """Especificación inmutable de paleta y tokens cromáticos/tipográficos (WCAG AA >= 4.5:1)."""

    slug: str
    name: str
    description: str
    color_scheme: str
    bg: str
    bg_gradient: str
    surface: str
    surface_elevated: str
    border: str
    border_strong: str
    divider: str
    shadow: str
    panel_highlight: str
    panel_sheen: str
    headline_shadow: str
    text_primary: str
    text_secondary: str
    text_muted: str
    title_gradient: str
    font_display: str
    font_sans: str
    font_mono: str
    accent_primary: str
    accent_primary_soft: str
    accent_primary_glow: str
    accent_secondary: str
    accent_secondary_soft: str
    accent_tertiary: str
    accent_warning: str
    accent_danger: str
    node_fill: str
    cable_idle: str
    caption_bg: str
    caption_text: str
    caption_active: str
    caption_shadow: str
    caption_glow: str


@dataclass(frozen=True)
class DesignSystem:
    """
    Nivel 1 (Diseño Macro): Define de forma declarativa la geometría, modo de sombra,
    reglas CSS estructurales y opciones de Nivel 2 por defecto.
    """

    slug: str
    name: str
    description: str
    default_theme: str
    default_motion: str
    default_caption_style: str
    radius_lg: str
    radius_md: str
    radius_sm: str
    border_width: str
    panel_backdrop: str
    shadow_mode: str = "theme"  # "theme" | "none"
    structural_css: tuple[str, ...] = ()


@dataclass(frozen=True)
class LayoutVariant:
    """Nivel 2 (Opción interna de Layout): Controla proporciones, espaciados y alineaciones."""

    slug: str
    name: str
    description: str
    stage_padding: str
    stage_gap: str
    split_columns: str
    header_align: str
    lower_third_side: str
    caption_bottom: str
    caption_size: str


@dataclass(frozen=True)
class MotionProfile:
    """Nivel 2 (Opción interna de Animación GSAP): Controla curvas de aceleración y tiempos."""

    slug: str
    name: str
    description: str
    entry_ease: str
    panel_ease: str
    entry_duration: float
    stagger: float


@dataclass(frozen=True)
class CaptionStyle:
    """Nivel 2 (Opción interna de Subtítulos Cinéticos): Estilo visual y animación de palabras."""

    slug: str
    name: str
    description: str
    word_inactive_opacity: float
    active_css: tuple[str, ...]


OVERRIDABLE_KEYS: set[str] = {
    "bg",
    "bg_gradient",
    "surface",
    "surface_elevated",
    "border",
    "border_strong",
    "divider",
    "shadow",
    "panel_highlight",
    "panel_sheen",
    "headline_shadow",
    "text_primary",
    "text_secondary",
    "text_muted",
    "title_gradient",
    "font_display",
    "font_sans",
    "font_mono",
    "accent_primary",
    "accent_primary_soft",
    "accent_primary_glow",
    "accent_secondary",
    "accent_secondary_soft",
    "accent_tertiary",
    "accent_warning",
    "accent_danger",
    "node_fill",
    "cable_idle",
    "caption_bg",
    "caption_text",
    "caption_active",
    "caption_shadow",
    "caption_glow",
    "radius_lg",
    "radius_md",
    "radius_sm",
    "border_width",
    "panel_backdrop",
    "stage_padding",
    "stage_gap",
    "split_columns",
    "header_align",
    "lower_third_side",
    "caption_bottom",
    "caption_size",
}
