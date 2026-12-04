"""Catálogo de presets paramétricos de escenas 3D narrativas para Blender (EEVEE)."""

from __future__ import annotations

BLENDER_PRESETS: dict[str, str] = {
    "crowd_formation": (
        "Formación estilizada de multitud instanciada con resaltado emisivo, bandera y grúa cinematográfica."
    ),
    "night_spotlight": (
        "Cuadrícula urbana nocturna low-poly con reflector volumétrico barriendo la calle y órbita aérea."
    ),
    "corridor_flythrough": (
        "Recorrido de cámara interior por túnel o bahía arquitectónica con costillas iluminadas."
    ),
    "serpentine_queue": (
        "Fila serpenteante de instancias hasta el horizonte con elevación de cámara gran angular."
    ),
}


def preset_source(preset: str) -> str:
    """Devuelve el código fuente Python (bpy) limpio y paramétrico para un preset oficial."""
    if preset == "crowd_formation":
        return '''"""Escena Blender paramétrica: formación de multitud con resaltado emisivo."""

import bpy
from video_pipeline.integrations.blender.kit import (
    add_waving_flag,
    animate_camera_spline,
    build_lowpoly_figure_mesh,
    make_stylized_material,
    spawn_crowd_grid,
)
from video_pipeline.integrations.blender.world import apply_mood


def build_scene(params: dict, *, frame_start: int, frame_end: int, mood: str, transparent: bool) -> None:
    cfg = apply_mood(mood, transparent=transparent)
    rows = int(params.get("rows", 18))
    cols = int(params.get("cols", 14))
    highlight_count = int(params.get("highlight_count", 16))

    # Pista / suelo con línea central
    bpy.ops.mesh.primitive_plane_add(size=180.0, location=(0.0, 40.0, 0.0))
    ground = bpy.context.active_object
    ground.data.materials.append(make_stylized_material("GroundMat", cfg["ground_color"], roughness=0.85))

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 40.0, 0.01))
    line = bpy.context.active_object
    line.scale = (0.35, 120.0, 1.0)
    line.data.materials.append(make_stylized_material("LineMat", (0.95, 0.76, 0.25, 1.0), emission_strength=0.4))

    base_mat = make_stylized_material("UnitMat", (0.18, 0.22, 0.26, 1.0), roughness=0.65)
    hl_mat = make_stylized_material("HighlightMat", (0.98, 0.78, 0.22, 1.0), roughness=0.35, emission_strength=2.2)
    base_mesh = build_lowpoly_figure_mesh("UnitMesh", material=base_mat)
    hl_mesh = build_lowpoly_figure_mesh("HighlightMesh", material=hl_mat)

    total = rows * cols
    step = max(1, total // max(1, highlight_count))
    hl_indices = set(range(0, total, step)[:highlight_count])

    spawn_crowd_grid(
        base_mesh,
        rows=rows,
        cols=cols,
        origin=(0.0, 2.0, 0.0),
        highlight_indices=hl_indices,
        highlight_mesh=hl_mesh,
    )
    add_waving_flag("FlagLeft", location=(-9.5, rows * 1.25 + 6.0, 0.0), color_rgba=(0.12, 0.34, 0.82, 1.0))
    add_waving_flag("FlagRight", location=(9.5, rows * 1.25 + 6.0, 0.0), color_rgba=(0.78, 0.16, 0.22, 1.0))

    animate_camera_spline(
        "VP_MainCam",
        positions=[(0.0, -7.5, 4.2), (0.0, 6.0, 7.5), (0.0, 18.0, 11.5)],
        targets=[(0.0, 14.0, 1.8), (0.0, 24.0, 2.2), (0.0, 32.0, 2.0)],
        frame_start=frame_start,
        frame_end=frame_end,
        lens=32.0,
    )
'''

    if preset == "night_spotlight":
        return '''"""Escena Blender paramétrica: cuadrícula urbana nocturna con foco volumétrico."""

import random
import bpy
from video_pipeline.integrations.blender.kit import (
    add_spotlight_cone,
    animate_camera_spline,
    make_stylized_material,
)
from video_pipeline.integrations.blender.world import apply_mood


def build_scene(params: dict, *, frame_start: int, frame_end: int, mood: str, transparent: bool) -> None:
    cfg = apply_mood(mood or "night_city", transparent=transparent)
    grid_size = int(params.get("grid_size", 7))
    seed = int(params.get("seed", 42))
    rng = random.Random(seed)

    bpy.ops.mesh.primitive_plane_add(size=180.0, location=(0.0, 0.0, 0.0))
    ground = bpy.context.active_object
    ground.data.materials.append(make_stylized_material("RoadMat", cfg["ground_color"], roughness=0.9))

    bldg_mat = make_stylized_material("BldgMat", (0.14, 0.18, 0.26, 1.0), roughness=0.7)
    half = grid_size // 2
    for gx in range(-half, half + 1):
        for gy in range(-half, half + 1):
            if gx == 0 and gy == 0:
                continue
            h = rng.uniform(2.2, 6.4)
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(gx * 4.8, gy * 4.8, h * 0.5))
            b = bpy.context.active_object
            b.scale = (3.1, 3.1, h)
            b.data.materials.append(bldg_mat)

    add_spotlight_cone(
        "Searchlight",
        location=(-2.5, -3.5, 16.0),
        target=(0.0, 0.0, 0.0),
        color_rgba=(1.0, 0.95, 0.78, 1.0),
        energy=4200.0,
        spot_size_deg=32.0,
    )

    animate_camera_spline(
        "VP_MainCam",
        positions=[(-12.0, -18.0, 22.0), (-4.0, -11.0, 12.0), (2.0, -7.0, 6.5)],
        targets=[(0.0, 0.0, 1.0), (0.0, 0.0, 0.8), (0.0, 0.0, 0.6)],
        frame_start=frame_start,
        frame_end=frame_end,
        lens=30.0,
    )
'''

    if preset == "corridor_flythrough":
        return '''"""Escena Blender paramétrica: recorrido interior por túnel o bahía iluminada."""

import bpy
from video_pipeline.integrations.blender.kit import (
    animate_camera_spline,
    make_stylized_material,
)
from video_pipeline.integrations.blender.world import apply_mood


def build_scene(params: dict, *, frame_start: int, frame_end: int, mood: str, transparent: bool) -> None:
    apply_mood(mood or "studio_dark", transparent=transparent)
    rib_count = int(params.get("ribs", 16))
    rib_spacing = float(params.get("spacing", 2.4))

    wall_mat = make_stylized_material("WallMat", (0.20, 0.22, 0.26, 1.0), roughness=0.55)
    accent_mat = make_stylized_material("AccentMat", (0.85, 0.24, 0.16, 1.0), roughness=0.4, emission_strength=1.2)

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, rib_count * rib_spacing * 0.5, 0.0))
    floor = bpy.context.active_object
    floor.scale = (8.0, rib_count * rib_spacing + 8.0, 1.0)
    floor.data.materials.append(wall_mat)

    for i in range(rib_count):
        y = i * rib_spacing
        for side in (-1.0, 1.0):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 3.4, y, 2.2))
            col = bpy.context.active_object
            col.scale = (0.35, 0.45, 4.4)
            col.data.materials.append(wall_mat)

            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(side * 2.4, y, 0.65))
            bench = bpy.context.active_object
            bench.scale = (0.8, 1.6, 0.5)
            bench.data.materials.append(accent_mat)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, y, 4.4))
        beam = bpy.context.active_object
        beam.scale = (7.2, 0.45, 0.35)
        beam.data.materials.append(wall_mat)

    end_y = max(10.0, (rib_count - 2) * rib_spacing)
    animate_camera_spline(
        "VP_MainCam",
        positions=[(0.0, -2.5, 1.85), (0.0, end_y * 0.45, 1.85), (0.0, end_y * 0.82, 1.85)],
        targets=[(0.0, end_y + 8.0, 1.75), (0.0, end_y + 10.0, 1.75)],
        frame_start=frame_start,
        frame_end=frame_end,
        lens=26.0,
    )
'''

    if preset == "serpentine_queue":
        return '''"""Escena Blender paramétrica: fila serpenteante de instancias hasta el horizonte."""

import bpy
from video_pipeline.integrations.blender.kit import (
    animate_camera_spline,
    build_lowpoly_figure_mesh,
    make_stylized_material,
    spawn_crowd_path,
)
from video_pipeline.integrations.blender.world import apply_mood


def build_scene(params: dict, *, frame_start: int, frame_end: int, mood: str, transparent: bool) -> None:
    cfg = apply_mood(mood or "daylight", transparent=transparent)
    count = int(params.get("count", 160))
    length = float(params.get("length", 120.0))

    bpy.ops.mesh.primitive_plane_add(size=260.0, location=(0.0, length * 0.5, 0.0))
    ground = bpy.context.active_object
    ground.data.materials.append(make_stylized_material("TerrainMat", cfg["ground_color"], roughness=0.88))

    unit_mat = make_stylized_material("QueueUnitMat", (0.28, 0.34, 0.22, 1.0), roughness=0.62)
    unit_mesh = build_lowpoly_figure_mesh("QueueUnitMesh", material=unit_mat)

    spawn_crowd_path(
        unit_mesh,
        count=count,
        length=length,
        amplitude=7.0,
        waves=2.2,
        origin=(0.0, 0.0, 0.0),
    )

    animate_camera_spline(
        "VP_MainCam",
        positions=[(0.0, -8.0, 4.8), (0.0, 12.0, 14.0), (0.0, 28.0, 32.0)],
        targets=[(0.0, 24.0, 1.2), (0.0, 52.0, 1.0), (0.0, 82.0, 0.8)],
        frame_start=frame_start,
        frame_end=frame_end,
        lens=28.0,
    )
'''

    raise ValueError(
        f"Preset de Blender desconocido '{preset}'. Opciones: {', '.join(BLENDER_PRESETS)}."
    )


__all__ = ["BLENDER_PRESETS", "preset_source"]
