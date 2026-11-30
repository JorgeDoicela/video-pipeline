"""Cargador de hojas de estilo modulares (.css) del motor de escenas con tree-shaking."""

from __future__ import annotations

from importlib import resources

_ORDERED_COMPONENT_CSS_KEYS: tuple[str, ...] = (
    "phone_mockup",
    "terminal_grid",
    "connector_flow",
    "network_graph",
    "stat_callout",
    "timeline_steps",
    "comparison_split",
    "quote_focus",
    "bar_chart",
    "code_spotlight",
    "icon_spotlight",
    "radar_map",
    "xray_scanner",
    "system_alert",
    "hex_inspector",
    "desktop_monitor",
    "keyboard_type",
    "padlock_denied",
    "file_cards",
    "canvas_fx",
    "image_cutout",
    "infinite_canvas",
    "svg_draw",
    "scene_3d",
    "video_clip",
)


def _load_css_text(rel_parts: tuple[str, ...]) -> str:
    node = resources.files("video_pipeline.scenes.css")
    for part in rel_parts:
        node = node.joinpath(part)
    return node.read_text(encoding="utf-8")


_SCENES_BASE_CSS: str = _load_css_text(("base.css",))

_COMPONENT_CSS_BLOCKS: dict[str, str] = {
    key: _load_css_text(("components", f"{key}.css")) for key in _ORDERED_COMPONENT_CSS_KEYS
}
_COMPONENT_CSS_BLOCKS["manim_clip"] = _COMPONENT_CSS_BLOCKS["video_clip"]


def build_scenes_css(used_components: set[str] | None = None) -> str:
    """
    Devuelve el bloque CSS canónico para los componentes narrativos usados,
    cabecera de marca, subtítulos Hero-Top y atmósfera dinámica.
    Si used_components es None, incluye todos los bloques (compatibilidad total).
    """
    parts = ["      /* @scenes-css:start */", _SCENES_BASE_CSS]
    for comp_name, css_block in _COMPONENT_CSS_BLOCKS.items():
        if used_components is None or comp_name in used_components:
            parts.append(css_block)
    parts.append("      /* @scenes-css:end */")
    return "\n".join(parts)


__all__ = ["_COMPONENT_CSS_BLOCKS", "_SCENES_BASE_CSS", "build_scenes_css"]
