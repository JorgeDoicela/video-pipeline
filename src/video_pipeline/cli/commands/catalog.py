"""Subcomando CLI `catalog` para introspección compacta orientada a agentes y operadores."""

from __future__ import annotations

import argparse
import json
from typing import Any

from video_pipeline.audio.color import COLOR_PRESETS
from video_pipeline.audio.sfx import MUSIC_GENERATORS, SFX_GENERATORS
from video_pipeline.design.catalog import (
    CAPTION_STYLES,
    DESIGN_SYSTEMS,
    LAYOUT_VARIANTS,
    MOTION_PROFILES,
    THEMES,
)
from video_pipeline.integrations.artcraft import (
    ARTCRAFT_APPS,
    PHOTOCRAFT_PRESETS,
    SOUNDCRAFT_PRESETS,
)
from video_pipeline.integrations.blender import BLENDER_PRESETS, WORLD_MOODS
from video_pipeline.pipeline.scaffold import AVAILABLE_TEMPLATES
from video_pipeline.scenes.camera import VALID_CAMERA_EASES
from video_pipeline.scenes.models import (
    VALID_ASPECT_RATIOS,
    VALID_OVERLAY_POSITIONS,
    VALID_OVERLAY_TYPES,
    VALID_PRESENTATIONS,
    VALID_TRANSITIONS,
)
from video_pipeline.scenes.postfx import VALID_POSTFX_PRESETS
from video_pipeline.scenes.schemas import (
    COMPONENT_SCHEMAS,
    describe_components,
    list_component_summaries,
)


def build_catalog_summary() -> dict[str, Any]:
    """Construye un resumen estructurado y compacto del ecosistema del motor."""
    return {
        "templates": sorted(AVAILABLE_TEMPLATES.keys()),
        "designs": list(DESIGN_SYSTEMS.keys()),
        "styles": list(THEMES.keys()),
        "layouts": list(LAYOUT_VARIANTS.keys()),
        "motions": list(MOTION_PROFILES.keys()),
        "caption_styles": list(CAPTION_STYLES.keys()),
        "presentations": sorted(VALID_PRESENTATIONS),
        "aspect_ratios": sorted(VALID_ASPECT_RATIOS),
        "transitions": sorted(VALID_TRANSITIONS),
        "camera_eases": sorted(VALID_CAMERA_EASES),
        "postfx_presets": sorted(VALID_POSTFX_PRESETS),
        "color_grades": sorted(COLOR_PRESETS.keys()),
        "overlay_types": sorted(VALID_OVERLAY_TYPES),
        "overlay_positions": sorted(VALID_OVERLAY_POSITIONS),
        "blender_presets": sorted(BLENDER_PRESETS.keys()),
        "blender_moods": sorted(WORLD_MOODS.keys()),
        "artcraft_apps": sorted(ARTCRAFT_APPS.keys()),
        "artcraft_sound_presets": sorted(SOUNDCRAFT_PRESETS.keys()),
        "artcraft_photo_presets": sorted(PHOTOCRAFT_PRESETS.keys()),
        "sfx": sorted(SFX_GENERATORS.keys()),
        "music_presets": sorted(MUSIC_GENERATORS.keys()),
        "components": list_component_summaries(),
    }


def _print_compact_summary(data: dict[str, Any]) -> None:
    print(f"templates: {', '.join(data['templates'])}")
    print(f"designs: {', '.join(data['designs'])} | styles: {', '.join(data['styles'])}")
    print(
        f"layouts: {', '.join(data['layouts'])} | motions: {', '.join(data['motions'])} "
        f"| captions: {', '.join(data['caption_styles'])}"
    )
    print(f"sfx ({len(data['sfx'])}): {', '.join(data['sfx'])}")
    print(f"music ({len(data['music_presets'])}): {', '.join(data['music_presets'])}")
    print(f"components ({len(data['components'])}):")
    for item in data["components"]:
        print(f"  - {item['name']} [{item['category']}]: {item['summary']}")


def _print_component_details(details: list[dict[str, Any]]) -> None:
    for comp in details:
        print(f"{comp['name']} [{comp['category']}] — {comp['summary']}")
        for prop in comp["props"]:
            flags: list[str] = [prop["type"]]
            if prop.get("required"):
                flags.append("required")
            if "default" in prop:
                flags.append(f"default={prop['default']!r}")
            if "choices" in prop:
                flags.append(f"choices={prop['choices']}")
            print(f"  - {prop['name']} ({', '.join(flags)}): {prop['description']}")
        print(
            f"  example: {json.dumps(comp['example'], ensure_ascii=False, separators=(',', ':'))}"
        )


def handle_catalog(args: argparse.Namespace) -> None:
    as_json = bool(getattr(args, "json", False) or getattr(args, "global_json", False))
    action = getattr(args, "catalog_action", None)
    if action == "describe":
        details = describe_components(args.names)
        if as_json:
            print(
                json.dumps(
                    {"ok": True, "components": details}, ensure_ascii=False, separators=(",", ":")
                )
            )
        else:
            _print_component_details(details)
        return

    data = build_catalog_summary()
    if as_json:
        print(json.dumps({"ok": True, **data}, ensure_ascii=False, separators=(",", ":")))
    else:
        _print_compact_summary(data)


def register(subparsers: argparse._SubParsersAction) -> None:
    p_cat = subparsers.add_parser(
        "catalog",
        help="Introspección compacta de componentes, plantillas, diseños y SFX",
    )
    p_cat.add_argument(
        "--json",
        action="store_true",
        help="Emitir salida JSON minificada para consumo eficiente por agentes",
    )
    cat_sub = p_cat.add_subparsers(dest="catalog_action")

    p_desc = cat_sub.add_parser(
        "describe",
        help="Mostrar esquema exacto de props y ejemplo mínimo para uno o más componentes",
    )
    p_desc.add_argument(
        "names",
        nargs="+",
        metavar="COMPONENT",
        help=f"Nombre(s) de componente (total: {len(COMPONENT_SCHEMAS)})",
    )
    p_desc.add_argument(
        "--json",
        action="store_true",
        help="Emitir salida JSON minificada",
    )

    p_cat.set_defaults(_handler=handle_catalog)
