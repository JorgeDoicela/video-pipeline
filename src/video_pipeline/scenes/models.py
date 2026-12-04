"""Modelos declarativos y constantes del motor multi-escena."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

VALID_TRANSITIONS = {"snap", "zoom_in", "slide_up"}
VALID_ATMOSPHERES = {"sunburst", "grid", "clean"}
VALID_CAPTION_POSITIONS = {"bottom", "hero_top"}
VALID_PRESENTATIONS = {"standard", "full_bleed"}
VALID_OVERLAY_TYPES = {"counter_hud", "callout_tag", "lower_third"}
VALID_OVERLAY_POSITIONS = {
    "top",
    "center",
    "bottom",
    "top_left",
    "top_right",
    "bottom_left",
    "bottom_right",
}

ACCENT_TOKEN_MAP = {
    "primary": "var(--accent-primary)",
    "secondary": "var(--accent-secondary)",
    "tertiary": "var(--accent-tertiary)",
    "warning": "var(--accent-warning)",
    "danger": "var(--accent-danger)",
}


@dataclass(frozen=True)
class OverlaySpec:
    """Capa HUD declarativa superpuesta sobre cualquier escena (ej. contador, etiqueta, lower-third)."""

    type: str
    props: dict[str, Any] = field(default_factory=dict)
    start_offset: float = 0.0
    duration: float | None = None
    position: str = "center"


@dataclass(frozen=True)
class SceneSpec:
    """Definición declarativa de una escena dentro de un storyboard temporal."""

    id: str
    start: float
    end: float
    headline: str
    component: str
    props: dict[str, Any] = field(default_factory=dict)
    badge: str | None = None
    transition: str = "snap"
    sfx: str = "whoosh"
    sfx_volume: float = 0.35
    cue_word: str | None = None
    accent: str | None = None
    atmosphere: str | None = None
    overlays: list[OverlaySpec] = field(default_factory=list)

    @property
    def duration(self) -> float:
        return max(0.1, self.end - self.start)


@dataclass(frozen=True)
class StoryboardSpec:
    """Contrato raíz de un guion visual multi-escena."""

    title: str
    duration: float
    aspect_ratio: str = "9:16"
    atmosphere: str = "sunburst"
    caption_position: str = "bottom"
    presentation: str = "standard"
    brand: str | None = None
    category: str | None = None
    ambient_bed: bool = False
    music: str | None = None
    camera_motion: bool = True
    film_grain: bool = False
    voice_polish: bool = False
    words_per_group: int | None = None
    emphasis_words: list[str] = field(default_factory=list)
    scenes: list[SceneSpec] = field(default_factory=list)


ComponentRenderer = Callable[[str, dict[str, Any], float, float], tuple[str, str]]
