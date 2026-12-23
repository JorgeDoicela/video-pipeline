"""Modelos declarativos y constantes del motor multi-escena."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from video_pipeline.scenes.camera import CameraRigSpec
from video_pipeline.scenes.postfx import PostFxSpec

VALID_TRANSITIONS = {
    "snap",
    "zoom_in",
    "slide_up",
    "whip_left",
    "whip_right",
    "whip_up",
    "zoom_through",
    "clip_reveal",
    "iris_wipe",
    "flash_cut",
    "hard_cut",
    "impact_cut",
}
VALID_ATMOSPHERES = {"sunburst", "grid", "clean"}
VALID_CAPTION_POSITIONS = {"bottom", "hero_top"}
VALID_PRESENTATIONS = {"standard", "full_bleed"}
ASPECT_DIMENSIONS: dict[str, tuple[int, int]] = {
    "9:16": (1080, 1920),
    "16:9": (1920, 1080),
    "4:3": (1440, 1080),
    "1:1": (1080, 1080),
    "4:5": (1080, 1350),
}
VALID_ASPECT_RATIOS = set(ASPECT_DIMENSIONS.keys())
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

VIDEO_CLIP_LOOK_FILTERS: dict[str, str] = {
    "none": "",
    "bw": "grayscale(1) contrast(1.08)",
    "bw_noir": "grayscale(1) contrast(1.26) brightness(0.95)",
    "cinema_warm": "contrast(1.06) saturate(1.08) sepia(0.12)",
    "cinema_cool": "contrast(1.08) saturate(0.94) hue-rotate(-6deg)",
    "muted": "saturate(0.55) contrast(1.05)",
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
    theme: str | None = None
    overlays: list[OverlaySpec] = field(default_factory=list)
    camera: CameraRigSpec | None = None

    @property
    def duration(self) -> float:
        return max(0.1, self.end - self.start)


@dataclass(frozen=True)
class StoryboardSpec:
    """Contrato raíz de un guion visual multi-escena."""

    title: str
    duration: float
    aspect_ratio: str = "9:16"
    aspect_ratio_explicit: bool = False
    atmosphere: str = "sunburst"
    caption_position: str = "bottom"
    presentation: str = "full_bleed"
    brand: str | None = None
    category: str | None = None
    audio_src: str | None = None
    ambient_bed: bool = False
    music: str | None = None
    music_volume: float | None = None
    clip_audio: bool = False
    clip_audio_volume: float = 1.0
    camera_motion: bool = True
    film_grain: bool = False
    voice_polish: bool = False
    words_per_group: int | None = None
    emphasis_words: list[str] = field(default_factory=list)
    camera: CameraRigSpec | None = None
    postfx: PostFxSpec | None = None
    scenes: list[SceneSpec] = field(default_factory=list)


ComponentRenderer = Callable[[str, dict[str, Any], float, float], tuple[str, str]]
