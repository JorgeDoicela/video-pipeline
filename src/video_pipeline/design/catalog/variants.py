"""Variantes internas de Nivel 2: layouts, perfiles motion GSAP y estilos de subtítulos."""

from __future__ import annotations

from video_pipeline.design.catalog.models import CaptionStyle, LayoutVariant, MotionProfile

DEFAULT_LAYOUT = "standard"
DEFAULT_MOTION = "smooth"
DEFAULT_CAPTION_STYLE = "minimal_clean"


LAYOUT_VARIANTS: dict[str, LayoutVariant] = {
    "standard": LayoutVariant(
        slug="standard",
        name="Standard Balanced",
        description="Distribución equilibrada por defecto con dos columnas simétricas y lower-third a la izquierda.",
        stage_padding="80px 100px",
        stage_gap="40px",
        split_columns="1fr 1fr",
        header_align="left",
        lower_third_side="left",
        caption_bottom="220px",
        caption_size="52px",
    ),
    "asymmetric_focus": LayoutVariant(
        slug="asymmetric_focus",
        name="Asymmetric Focus (60/40 + Lower-Third Derecha)",
        description="Columna principal destacada (1.35fr / 0.85fr) y tarjeta lower-third posicionada a la derecha.",
        stage_padding="72px 96px",
        stage_gap="48px",
        split_columns="1.35fr 0.85fr",
        header_align="left",
        lower_third_side="right",
        caption_bottom="200px",
        caption_size="50px",
    ),
    "stacked": LayoutVariant(
        slug="stacked",
        name="Vertical Stacked (Filas Apiladas)",
        description="Convierte paneles divididos en bloques apilados verticalmente a ancho completo.",
        stage_padding="64px 120px",
        stage_gap="24px",
        split_columns="1fr",
        header_align="center",
        lower_third_side="left",
        caption_bottom="240px",
        caption_size="54px",
    ),
}


MOTION_PROFILES: dict[str, MotionProfile] = {
    "smooth": MotionProfile(
        slug="smooth",
        name="Smooth Editorial (Fluido)",
        description="Desplazamientos desacelerados limpios para tono cinematográfico, documental o corporativo.",
        entry_ease="power2.out",
        panel_ease="power3.out",
        entry_duration=0.95,
        stagger=0.18,
    ),
    "snappy": MotionProfile(
        slug="snappy",
        name="Snappy High-Energy (Rápido)",
        description="Transiciones rápidas y directas ideales para Shorts y Reels.",
        entry_ease="power4.out",
        panel_ease="back.out(2.0)",
        entry_duration=0.45,
        stagger=0.1,
    ),
    "minimal": MotionProfile(
        slug="minimal",
        name="Minimal Fade (Sobrio)",
        description="Apariciones rápidas y discretas con mínima traslación para lectura tranquila.",
        entry_ease="power1.out",
        panel_ease="power1.out",
        entry_duration=0.35,
        stagger=0.08,
    ),
}


CAPTION_STYLES: dict[str, CaptionStyle] = {
    "minimal_clean": CaptionStyle(
        slug="minimal_clean",
        name="Minimal Clean (Editorial Sobrio)",
        description="Tipografía pura sin cajas ni pastillas; resalta la palabra activa mediante color, opacidad y sombra sutil.",
        word_inactive_opacity=0.40,
        active_css=(
            "opacity: 1;",
            "color: var(--caption-active);",
            "text-shadow: var(--caption-shadow);",
        ),
    ),
}
