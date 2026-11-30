"""Puente de paleta y tema entre el sistema de diseño del pipeline y escenas Manim."""

from __future__ import annotations

import json
import os
from typing import Any

from video_pipeline.design.facade import DEFAULT_THEME, get_theme


def manim_theme_palette(
    theme_slug: str = DEFAULT_THEME,
    overrides: dict[str, str] | None = None,
) -> dict[str, str]:
    """Devuelve el diccionario de tokens cromáticos WCAG AA del pipeline listo para Manim."""
    theme = get_theme(theme_slug)
    ov = overrides or {}
    return {
        "theme": theme.slug,
        "color_scheme": theme.color_scheme,
        "bg": ov.get("bg", theme.bg),
        "surface": ov.get("node_fill", theme.node_fill),
        "text_primary": ov.get("text_primary", theme.text_primary),
        "text_secondary": ov.get("text_secondary", theme.text_secondary),
        "text_muted": ov.get("text_muted", theme.text_muted),
        "accent_primary": ov.get("accent_primary", theme.accent_primary),
        "accent_secondary": ov.get("accent_secondary", theme.accent_secondary),
        "accent_tertiary": ov.get("accent_tertiary", theme.accent_tertiary),
        "accent_warning": ov.get("accent_warning", theme.accent_warning),
        "accent_danger": ov.get("accent_danger", theme.accent_danger),
        "cable_idle": ov.get("cable_idle", theme.cable_idle),
        "font_sans": "Inter",
        "font_mono": "JetBrains Mono",
    }


def is_vertical_aspect() -> bool:
    """Devuelve True si la escena Manim se está renderizando en formato vertical 9:16."""
    return os.environ.get("VP_MANIM_ASPECT", "16:9").strip() == "9:16"


def is_transparent_render() -> bool:
    """Devuelve True si la escena Manim se está renderizando con fondo transparente (--transparent)."""
    return os.environ.get("VP_MANIM_TRANSPARENT", "0").strip() == "1"


def apply_pipeline_background(scene: Any, palette: dict[str, str]) -> None:
    """Aplica el color de fondo del tema solo cuando no se solicitó canal alfa transparente."""
    if not is_transparent_render():
        scene.camera.background_color = palette["bg"]


def build_scene_header(
    title: str,
    subtitle: str,
    palette: dict[str, str],
    vertical: bool = False,
) -> Any:
    """
    Construye un encabezado tipográfico limpio (sin cajas, cápsulas ni líneas horizontales)
    sincronizado con los tokens del pipeline para cualquier escena Manim.
    """
    from manim import DOWN, UP, Text, VGroup  # import diferido para no exigir manim en CI

    eyebrow = Text(
        subtitle.upper(),
        font=palette["font_mono"],
        color=palette["accent_primary"],
        weight="BOLD",
    ).scale(0.24 if vertical else 0.34)
    heading = Text(
        title,
        font=palette["font_sans"],
        color=palette["text_primary"],
        weight="BOLD",
    ).scale(0.42 if vertical else 0.66)
    group = VGroup(eyebrow, heading).arrange(DOWN, buff=0.14 if vertical else 0.18)
    group.to_edge(UP, buff=0.42 if vertical else 0.45)
    return group


def get_pipeline_palette(default_theme: str = DEFAULT_THEME) -> dict[str, str]:
    """
    Helper importable desde cualquier escena Manim (.py):
        from video_pipeline.integrations.manim import get_pipeline_palette
    Lee el tema inyectado por el pipeline (VP_MANIM_THEME / VP_MANIM_PALETTE_JSON)
    o usa default_theme si la escena se ejecuta manualmente con 'manim'.
    """
    raw_json = os.environ.get("VP_MANIM_PALETTE_JSON")
    if raw_json:
        try:
            parsed = json.loads(raw_json)
            if isinstance(parsed, dict):
                return {str(k): str(v) for k, v in parsed.items()}
        except json.JSONDecodeError:
            pass
    theme_slug = os.environ.get("VP_MANIM_THEME", default_theme)
    return manim_theme_palette(theme_slug)
