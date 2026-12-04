"""Presets de atmósfera, iluminación EEVEE y configuración de render para escenas Blender."""

from __future__ import annotations

import math
from typing import Any

WORLD_MOODS: dict[str, dict[str, Any]] = {
    "sunset": {
        "description": "Atardecer cálido con cielo degradado violeta-naranja y luz rasante dorada.",
        "sky_top": (0.13, 0.09, 0.28, 1.0),
        "sky_horizon": (0.86, 0.39, 0.24, 1.0),
        "sun_color": (1.0, 0.72, 0.45),
        "sun_energy": 4.2,
        "sun_angle_deg": (18.0, 0.0, -38.0),
        "ambient_strength": 0.45,
        "ground_color": (0.16, 0.13, 0.16, 1.0),
    },
    "night_city": {
        "description": "Noche urbana azul profundo con luz lunar fría y contraste alto para focos.",
        "sky_top": (0.02, 0.03, 0.08, 1.0),
        "sky_horizon": (0.05, 0.08, 0.16, 1.0),
        "sun_color": (0.55, 0.70, 1.0),
        "sun_energy": 0.9,
        "sun_angle_deg": (42.0, 0.0, 25.0),
        "ambient_strength": 0.22,
        "ground_color": (0.04, 0.05, 0.08, 1.0),
    },
    "daylight": {
        "description": "Luz diurna clara con cielo azul estilizado y sombras definidas.",
        "sky_top": (0.14, 0.42, 0.82, 1.0),
        "sky_horizon": (0.64, 0.82, 0.96, 1.0),
        "sun_color": (1.0, 0.96, 0.88),
        "sun_energy": 5.0,
        "sun_angle_deg": (48.0, 0.0, -28.0),
        "ambient_strength": 0.65,
        "ground_color": (0.28, 0.38, 0.22, 1.0),
    },
    "studio_dark": {
        "description": "Estudio oscuro sincronizado con la paleta dark_violet del pipeline.",
        "sky_top": (0.035, 0.043, 0.071, 1.0),
        "sky_horizon": (0.08, 0.09, 0.15, 1.0),
        "sun_color": (0.66, 0.55, 0.98),
        "sun_energy": 3.4,
        "sun_angle_deg": (38.0, 0.0, -45.0),
        "ambient_strength": 0.35,
        "ground_color": (0.06, 0.07, 0.10, 1.0),
    },
    "editorial_warm": {
        "description": "Atmósfera editorial marfil y latón sincronizada con la paleta paper_warm.",
        "sky_top": (0.92, 0.88, 0.82, 1.0),
        "sky_horizon": (0.96, 0.94, 0.90, 1.0),
        "sun_color": (0.95, 0.78, 0.55),
        "sun_energy": 3.8,
        "sun_angle_deg": (44.0, 0.0, -32.0),
        "ambient_strength": 0.75,
        "ground_color": (0.86, 0.82, 0.75, 1.0),
    },
}


def reset_scene() -> None:
    """Limpia la escena activa de Blender para arrancar desde un estado determinista."""
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)


def configure_render(
    *,
    width: int,
    height: int,
    fps: int,
    frame_start: int = 1,
    frame_end: int = 120,
    samples: int = 24,
    transparent: bool = False,
    output_prefix: str = "//frame_",
) -> None:
    """Configura EEVEE, resolución, FPS, rango temporal y salida PNG determinista en Blender."""
    import bpy

    scene = bpy.context.scene
    # Compatibilidad automática Blender >= 4.2 (BLENDER_EEVEE_NEXT) vs <= 4.1 (BLENDER_EEVEE)
    available_engines = {
        item.identifier for item in scene.render.bl_rna.properties["engine"].enum_items
    }
    if "BLENDER_EEVEE_NEXT" in available_engines:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    elif "BLENDER_EEVEE" in available_engines:
        scene.render.engine = "BLENDER_EEVEE"

    if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = max(4, int(samples))

    scene.render.resolution_x = int(width)
    scene.render.resolution_y = int(height)
    scene.render.resolution_percentage = 100
    scene.render.fps = int(fps)
    scene.frame_start = int(frame_start)
    scene.frame_end = max(int(frame_start), int(frame_end))

    scene.render.film_transparent = bool(transparent)
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    scene.render.filepath = output_prefix

    if hasattr(scene, "view_settings"):
        scene.view_settings.view_transform = (
            "AgX"
            if "AgX"
            in {
                i.identifier
                for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items
            }
            else "Filmic"
        )


def apply_mood(mood: str = "sunset", *, transparent: bool = False) -> dict[str, Any]:
    """Aplica cielo degradado procedural y luz direccional principal según el mood elegido."""
    import bpy

    cfg = WORLD_MOODS.get(mood, WORLD_MOODS["sunset"])
    scene = bpy.context.scene
    if scene.world is None:
        scene.world = bpy.data.worlds.new(f"VP_World_{mood}")

    world = scene.world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out_node = nt.nodes.new("ShaderNodeOutputWorld")
    bg_node = nt.nodes.new("ShaderNodeBackground")
    bg_node.inputs["Strength"].default_value = float(cfg["ambient_strength"])

    if transparent:
        bg_node.inputs["Color"].default_value = cfg["sky_horizon"]
        nt.links.new(bg_node.outputs["Background"], out_node.inputs["Surface"])
    else:
        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        sep_xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.0
        ramp.color_ramp.elements[0].color = cfg["sky_horizon"]
        ramp.color_ramp.elements[1].position = 0.42
        ramp.color_ramp.elements[1].color = cfg["sky_top"]

        nt.links.new(tex_coord.outputs["Generated"], sep_xyz.inputs["Vector"])
        nt.links.new(sep_xyz.outputs["Z"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bg_node.inputs["Color"])
        nt.links.new(bg_node.outputs["Background"], out_node.inputs["Surface"])

    # Luz principal (Sun)
    sun_data = bpy.data.lights.new(name=f"VP_Sun_{mood}", type="SUN")
    sun_data.color = cfg["sun_color"]
    sun_data.energy = float(cfg["sun_energy"])
    sun_obj = bpy.data.objects.new(name=f"VP_Sun_{mood}", object_data=sun_data)
    scene.collection.objects.link(sun_obj)
    rx, ry, rz = cfg["sun_angle_deg"]
    sun_obj.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))

    return cfg


__all__ = ["WORLD_MOODS", "apply_mood", "configure_render", "reset_scene"]
