"""Cargador de hojas de estilo modulares (.css) del motor de escenas con tree-shaking."""

from __future__ import annotations

from importlib import resources

_ORDERED_COMPONENT_CSS_SPECS: tuple[tuple[str, str], ...] = (
    ("phone_mockup", "tech_ui"),
    ("terminal_grid", "tech_ui"),
    ("connector_flow", "security"),
    ("network_graph", "security"),
    ("stat_callout", "editorial"),
    ("timeline_steps", "editorial"),
    ("comparison_split", "editorial"),
    ("quote_focus", "editorial"),
    ("bar_chart", "editorial"),
    ("code_spotlight", "tech_ui"),
    ("icon_spotlight", "editorial"),
    ("radar_map", "security"),
    ("xray_scanner", "security"),
    ("system_alert", "security"),
    ("hex_inspector", "security"),
    ("desktop_monitor", "tech_ui"),
    ("keyboard_type", "tech_ui"),
    ("padlock_denied", "security"),
    ("file_cards", "tech_ui"),
    ("canvas_fx", "motion_canvas"),
    ("image_cutout", "media_3d"),
    ("infinite_canvas", "motion_canvas"),
    ("svg_draw", "motion_canvas"),
    ("scene_3d", "media_3d"),
    ("video_clip", "media_3d"),
    ("counter_hud", "editorial"),
    ("dossier_stamp", "editorial"),
    ("code_ide_live", "live_motion"),
    ("kinetic_typo", "live_motion"),
    ("segmented_bar", "editorial"),
    ("push_notifications", "tech_ui"),
    ("subject_depth", "media_3d"),
    ("split_compare", "commercial"),
    ("mosaic_tunnel", "commercial"),
    ("chat_prompt", "commercial"),
    ("retro_hero", "commercial"),
)


def _load_css_text(rel_parts: tuple[str, ...]) -> str:
    node = resources.files("video_pipeline.scenes.css")
    for part in rel_parts:
        node = node.joinpath(part)
    return node.read_text(encoding="utf-8")


_SCENES_BASE_CSS: str = _load_css_text(("base.css",))

_COMPONENT_CSS_BLOCKS: dict[str, str] = {
    key: _load_css_text(("components", domain, f"{key}.css"))
    for key, domain in _ORDERED_COMPONENT_CSS_SPECS
}
_COMPONENT_CSS_BLOCKS["manim_clip"] = _COMPONENT_CSS_BLOCKS["video_clip"]
_COMPONENT_CSS_BLOCKS["blender_clip"] = _COMPONENT_CSS_BLOCKS["video_clip"]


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
