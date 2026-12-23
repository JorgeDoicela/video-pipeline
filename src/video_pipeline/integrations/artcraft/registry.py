"""Catálogo declarativo de aplicaciones de la suite ArtCraft soportadas por `video_pipeline`."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ArtCraftAppSpec:
    """Especificación inmutable de un binario CLI/MCP de la suite ArtCraft."""

    app_id: str
    display_name: str
    cli_name: str
    env_var: str
    windows_subdir: str
    role: str
    pipeline_uses: tuple[str, ...]
    mcp_supports_headless: bool
    mcp_supports_roots: bool
    probe_args: tuple[str, ...]
    required_capabilities: tuple[str, ...]
    priority: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "app_id": self.app_id,
            "display_name": self.display_name,
            "cli_name": self.cli_name,
            "env_var": self.env_var,
            "windows_subdir": self.windows_subdir,
            "role": self.role,
            "pipeline_uses": list(self.pipeline_uses),
            "mcp_supports_headless": self.mcp_supports_headless,
            "mcp_supports_roots": self.mcp_supports_roots,
            "probe_args": list(self.probe_args),
            "required_capabilities": list(self.required_capabilities),
            "priority": self.priority,
        }


LAUNCHER_MCP_ENV_VAR = "ARTCRAFT_MCP_BIN"
LAUNCHER_MCP_CLI_NAME = "craft-ai-mcp"

ARTCRAFT_APPS: dict[str, ArtCraftAppSpec] = {
    "effectcraft": ArtCraftAppSpec(
        app_id="effectcraft",
        display_name="EffectCraft",
        cli_name="effectcraft-cli",
        env_var="EFFECTCRAFT_BIN",
        windows_subdir="EffectCraft",
        role="Motion graphics y composicion VFX (ProRes 4444, WebM alfa, OpenEXR, Lottie)",
        pipeline_uses=(
            "video_clip con canal alfa (WebM VP9 / ProRes 4444)",
            "overlays VFX y transiciones complejas fuera de CSS/GSAP",
            "render headless de plantillas .ectemplate y scripts .jsx",
        ),
        mcp_supports_headless=True,
        mcp_supports_roots=True,
        probe_args=("commands",),
        required_capabilities=("renderQueue.add", "renderQueue.render"),
        priority="high",
    ),
    "photocraft": ArtCraftAppSpec(
        app_id="photocraft",
        display_name="PhotoCraft",
        cli_name="photocraft-cli",
        env_var="PHOTOCRAFT_BIN",
        windows_subdir="PhotoCraft",
        role="Edicion de imagen no destructiva con capas y soporte real PSD/PSB",
        pipeline_uses=(
            "portadas multicapa (thumbnail) con iluminacion y retoque",
            "pre-procesado por lotes de stills y recortes para image_cutout/subject_depth",
            "conversion PSD/EXR/PNG/WebP headless",
        ),
        mcp_supports_headless=True,
        mcp_supports_roots=True,
        probe_args=("commands",),
        required_capabilities=(
            "image.adjustments.vibrance",
            "image.adjustments.brightnessContrast",
            "filter.sharpen.smartSharpen",
        ),
        priority="high",
    ),
    "soundcraft": ArtCraftAppSpec(
        app_id="soundcraft",
        display_name="SoundCraft",
        cli_name="soundcraft-cli",
        env_var="SOUNDCRAFT_BIN",
        windows_subdir="SoundCraft",
        role="DAW multipista con plugins nativos, CLAP/VST3, LUFS/True Peak y bounce de stems",
        pipeline_uses=(
            "cadena profesional de voz (EQ, de-esser, compresor, gate)",
            "mezcla y mastering de audio_mix.wav con verificacion LUFS",
            "exportacion de stems WAV para video_pipeline y export-nle",
        ),
        mcp_supports_headless=False,
        mcp_supports_roots=True,
        probe_args=("plugins",),
        required_capabilities=(
            "expander_gate",
            "eq_7band",
            "de_esser",
            "compressor",
            "maximizer",
        ),
        priority="high",
    ),
    "vectorcraft": ArtCraftAppSpec(
        app_id="vectorcraft",
        display_name="VectorCraft",
        cli_name="vectorcraft-cli",
        env_var="VECTORCRAFT_BIN",
        windows_subdir="VectorCraft",
        role="Ilustracion vectorial con booleanas exactas y exportacion SVG limpia",
        pipeline_uses=(
            "iconos e ilustraciones SVG a medida en assets/icons/",
            "trazos vectoriales limpios para el componente svg_draw",
        ),
        mcp_supports_headless=True,
        mcp_supports_roots=True,
        probe_args=("--help",),
        required_capabilities=(),
        priority="high",
    ),
    "filmcraft": ArtCraftAppSpec(
        app_id="filmcraft",
        display_name="FilmCraft",
        cli_name="filmcraft-cli",
        env_var="FILMCRAFT_BIN",
        windows_subdir="FilmCraft",
        role="Editor NLE con grading 32-bit e intercambio FCPXML/OTIO/EDL",
        pipeline_uses=(
            "destino local automatizable para video_pipeline export-nle (FCPXML)",
            "etalonaje y ajustes finales sobre renders",
        ),
        mcp_supports_headless=True,
        mcp_supports_roots=True,
        probe_args=("--help",),
        required_capabilities=(),
        priority="medium",
    ),
    "anicraft": ArtCraftAppSpec(
        app_id="anicraft",
        display_name="AniCraft",
        cli_name="anicraft-cli",
        env_var="ANICRAFT_BIN",
        windows_subdir="AniCraft",
        role="Animacion vectorial 2D con timeline, tweens y exportacion Lottie/SVG/WebM",
        pipeline_uses=(
            "clips animados 2D y personajes expresivos para explainer_scenes_*",
            "secuencias SVG/PNG o animaciones Lottie",
        ),
        mcp_supports_headless=True,
        mcp_supports_roots=True,
        probe_args=("--help",),
        required_capabilities=(),
        priority="medium",
    ),
}


def get_artcraft_app(app_id: str) -> ArtCraftAppSpec:
    """Devuelve la especificación de una app ArtCraft o lanza ValueError si no existe."""
    key = app_id.strip().lower()
    if key not in ARTCRAFT_APPS:
        valid = ", ".join(ARTCRAFT_APPS)
        raise ValueError(f"Aplicación ArtCraft desconocida: '{app_id}'. Soportadas: {valid}.")
    return ARTCRAFT_APPS[key]


def list_artcraft_specs() -> list[ArtCraftAppSpec]:
    """Devuelve todas las aplicaciones ArtCraft registradas en orden de prioridad."""
    return list(ARTCRAFT_APPS.values())


__all__ = [
    "ARTCRAFT_APPS",
    "ArtCraftAppSpec",
    "LAUNCHER_MCP_CLI_NAME",
    "LAUNCHER_MCP_ENV_VAR",
    "get_artcraft_app",
    "list_artcraft_specs",
]
