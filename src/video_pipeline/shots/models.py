"""Modelos declarativos inmutables para producción multi-plano (shots.json)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

VALID_BIBLE_KINDS = frozenset({"character", "style", "keyframe", "location"})
PREV_LAST_FRAME_TOKEN = "prev_last_frame"


@dataclass(frozen=True)
class BibleAssetSpec:
    """Asset visual de referencia de la biblia (personaje, escenario, estilo o keyframe)."""

    id: str
    kind: str
    prompt: str
    refs: tuple[str, ...] = ()
    aspect_ratio: str = "16:9"
    size: str = "2K"
    slug: str | None = None

    @property
    def effective_slug(self) -> str:
        return self.slug or self.id


@dataclass(frozen=True)
class ShotSpec:
    """Especificación declarativa de un plano de video dentro de un shotlist."""

    id: str
    prompt: str
    duration: int = 6
    refs: tuple[str, ...] = ()
    first_frame: str | None = None
    last_frame: str | None = None
    extend_from: str | None = None
    aspect_ratio: str | None = None
    resolution: str | None = None
    keep_audio: bool = True
    transition: str = "hard_cut"
    clip_start: float | None = None
    clip_end: float | None = None
    speed: float = 1.0
    audio_volume: float = 1.0
    object_position: str | None = None
    impact_frames: tuple[dict[str, Any], ...] = ()
    camera_shakes: tuple[dict[str, Any], ...] = ()
    ken_burns: bool = False
    slug: str | None = None

    @property
    def effective_slug(self) -> str:
        return self.slug or self.id

    @property
    def playback_duration(self) -> float:
        """Duración efectiva del plano en el timeline tras aplicar recorte y velocidad."""
        start_s = float(self.clip_start) if self.clip_start is not None else 0.0
        if self.clip_end is not None:
            raw_dur = max(0.2, float(self.clip_end) - start_s)
        else:
            raw_dur = max(0.2, float(self.duration) - start_s)
        spd = max(0.25, min(4.0, float(self.speed)))
        return round(max(0.2, raw_dur / spd), 3)


@dataclass(frozen=True)
class ShotlistSpec:
    """Contrato raíz de `shots.json` (biblia visual + planos + música + postproducción)."""

    title: str
    aspect_ratio: str = "16:9"
    resolution: str = "1080p"
    quality: str = "prod"
    music_prompt: str | None = None
    music_slug: str = "soundtrack"
    music_volume: float = 0.40
    clip_audio: bool = True
    clip_audio_volume: float = 1.0
    postfx: str | dict[str, Any] | None = None
    bible: tuple[BibleAssetSpec, ...] = ()
    shots: tuple[ShotSpec, ...] = ()


@dataclass(frozen=True)
class ShotRunSummary:
    """Resumen estructurado de una ejecución de `run_shotlist`."""

    dry_run: bool
    bible_generated: tuple[str, ...] = ()
    bible_reused: tuple[str, ...] = ()
    shots_generated: tuple[str, ...] = ()
    shots_reused: tuple[str, ...] = ()
    music_generated: bool = False
    music_reused: bool = False
    storyboard_path: Path | None = None
    actions: tuple[str, ...] = field(default_factory=tuple)
