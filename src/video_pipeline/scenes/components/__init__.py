"""Registro unificado de los 42 componentes narrativos del motor multi-escena."""

from __future__ import annotations

from video_pipeline.scenes.components.commercial import (
    _render_chat_prompt,
    _render_mosaic_tunnel,
    _render_retro_hero,
    _render_split_compare,
)
from video_pipeline.scenes.components.editorial import (
    _render_bar_chart,
    _render_comparison_split,
    _render_counter_hud,
    _render_cta_card,
    _render_dossier_stamp,
    _render_icon_spotlight,
    _render_quote_focus,
    _render_segmented_bar,
    _render_stat_callout,
    _render_timeline_steps,
)
from video_pipeline.scenes.components.live_motion import (
    _render_code_ide_live,
    _render_kinetic_typo,
)
from video_pipeline.scenes.components.media_3d import (
    _render_blender_clip,
    _render_image_cutout,
    _render_manim_clip,
    _render_scene_3d,
    _render_subject_depth,
    _render_video_clip,
    _resolve_blender_clip_filename,
    _resolve_manim_clip_filename,
    _resolve_subject_depth_fg_filename,
)
from video_pipeline.scenes.components.motion_canvas import (
    _render_canvas_fx,
    _render_conveyor_factory,
    _render_custom_scene,
    _render_infinite_canvas,
    _render_svg_draw,
)
from video_pipeline.scenes.components.security import (
    _render_connector_flow,
    _render_hex_inspector,
    _render_network_graph,
    _render_padlock_denied,
    _render_radar_map,
    _render_system_alert,
    _render_xray_scanner,
)
from video_pipeline.scenes.components.tech_ui import (
    _render_code_spotlight,
    _render_desktop_monitor,
    _render_file_cards,
    _render_keyboard_type,
    _render_phone_mockup,
    _render_push_notifications,
    _render_terminal_grid,
    _render_toggle_alert,
)
from video_pipeline.scenes.models import ComponentRenderer

COMPONENT_REGISTRY: dict[str, ComponentRenderer] = {
    "phone_mockup": _render_phone_mockup,
    "network_graph": _render_network_graph,
    "terminal_grid": _render_terminal_grid,
    "connector_flow": _render_connector_flow,
    "stat_callout": _render_stat_callout,
    "timeline_steps": _render_timeline_steps,
    "comparison_split": _render_comparison_split,
    "quote_focus": _render_quote_focus,
    "bar_chart": _render_bar_chart,
    "code_spotlight": _render_code_spotlight,
    "icon_spotlight": _render_icon_spotlight,
    "radar_map": _render_radar_map,
    "xray_scanner": _render_xray_scanner,
    "system_alert": _render_system_alert,
    "hex_inspector": _render_hex_inspector,
    "desktop_monitor": _render_desktop_monitor,
    "keyboard_type": _render_keyboard_type,
    "padlock_denied": _render_padlock_denied,
    "file_cards": _render_file_cards,
    "toggle_alert": _render_toggle_alert,
    "conveyor_factory": _render_conveyor_factory,
    "cta_card": _render_cta_card,
    "canvas_fx": _render_canvas_fx,
    "image_cutout": _render_image_cutout,
    "infinite_canvas": _render_infinite_canvas,
    "svg_draw": _render_svg_draw,
    "scene_3d": _render_scene_3d,
    "video_clip": _render_video_clip,
    "manim_clip": _render_manim_clip,
    "blender_clip": _render_blender_clip,
    "custom_scene": _render_custom_scene,
    "counter_hud": _render_counter_hud,
    "dossier_stamp": _render_dossier_stamp,
    "code_ide_live": _render_code_ide_live,
    "kinetic_typo": _render_kinetic_typo,
    "segmented_bar": _render_segmented_bar,
    "push_notifications": _render_push_notifications,
    "subject_depth": _render_subject_depth,
    "split_compare": _render_split_compare,
    "mosaic_tunnel": _render_mosaic_tunnel,
    "chat_prompt": _render_chat_prompt,
    "retro_hero": _render_retro_hero,
}

__all__ = [
    "COMPONENT_REGISTRY",
    "_resolve_blender_clip_filename",
    "_resolve_manim_clip_filename",
    "_resolve_subject_depth_fg_filename",
]
