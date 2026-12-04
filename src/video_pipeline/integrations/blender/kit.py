"""Primitivas narrativas 3D reutilizables para escenas Blender (`bpy`).

Todas las importaciones de `bpy` son diferidas para permitir importar este módulo
fuera del runtime de Blender sin errores en tests ni introspección CLI.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any


def make_stylized_material(
    name: str,
    color_rgba: tuple[float, float, float, float],
    *,
    roughness: float = 0.58,
    metallic: float = 0.0,
    emission_strength: float = 0.0,
    alpha: float = 1.0,
) -> Any:
    """Crea un material Principled BSDF estilizado (low-poly / emisivo / translúcido)."""
    import bpy

    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = color_rgba
        bsdf.inputs["Roughness"].default_value = float(roughness)
        bsdf.inputs["Metallic"].default_value = float(metallic)
        if emission_strength > 0.0 and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = color_rgba
            bsdf.inputs["Emission Strength"].default_value = float(emission_strength)
        if alpha < 1.0 and "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = float(alpha)
            if hasattr(mat, "blend_method"):
                mat.blend_method = "BLEND"
    return mat


def build_lowpoly_figure_mesh(
    name: str = "VP_FigureMesh",
    *,
    material: Any = None,
) -> Any:
    """Construye una malla low-poly estilizada de figura humana lista para instanciar miles de veces."""
    import bmesh
    import bpy
    from mathutils import Matrix

    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    # Piernas
    for x_off in (-0.12, 0.12):
        bmesh.ops.create_cube(
            bm,
            size=1.0,
            matrix=Matrix.Translation((x_off, 0.0, 0.42))
            @ Matrix.Diagonal((0.18, 0.20, 0.84, 1.0)),
        )
    # Torso
    bmesh.ops.create_cube(
        bm,
        size=1.0,
        matrix=Matrix.Translation((0.0, 0.0, 1.18)) @ Matrix.Diagonal((0.46, 0.26, 0.68, 1.0)),
    )
    # Brazos
    for x_off in (-0.33, 0.33):
        bmesh.ops.create_cube(
            bm,
            size=1.0,
            matrix=Matrix.Translation((x_off, 0.0, 1.15))
            @ Matrix.Diagonal((0.15, 0.16, 0.62, 1.0)),
        )
    # Cabeza / casco estilizado
    bmesh.ops.create_icosphere(
        bm,
        subdivisions=1,
        radius=0.20,
        matrix=Matrix.Translation((0.0, 0.0, 1.72)),
    )

    bm.to_mesh(mesh)
    bm.free()

    if material is not None:
        mesh.materials.append(material)
    return mesh


def spawn_crowd_grid(
    base_mesh: Any,
    *,
    rows: int,
    cols: int,
    spacing_x: float = 1.1,
    spacing_y: float = 1.25,
    origin: tuple[float, float, float] = (0.0, 0.0, 0.0),
    aisle_gap: float = 2.6,
    highlight_indices: set[int] | None = None,
    highlight_mesh: Any = None,
    collection_name: str = "VP_Crowd",
) -> list[Any]:
    """Instancia una formación en grilla compartiendo malla (soporta miles de figuras en EEVEE)."""
    import bpy

    col = bpy.data.collections.new(collection_name)
    bpy.context.scene.collection.children.link(col)

    hl_set = highlight_indices or set()
    half_cols = cols / 2.0
    ox, oy, oz = origin
    created: list[Any] = []
    idx = 0

    for r in range(rows):
        for c in range(cols):
            side_shift = -aisle_gap / 2.0 if c < half_cols else aisle_gap / 2.0
            x = ox + (c - half_cols + 0.5) * spacing_x + side_shift
            y = oy + r * spacing_y
            mesh_to_use = (
                highlight_mesh if (idx in hl_set and highlight_mesh is not None) else base_mesh
            )
            obj = bpy.data.objects.new(f"{collection_name}_{idx:04d}", mesh_to_use)
            obj.location = (x, y, oz)
            col.objects.link(obj)
            created.append(obj)
            idx += 1

    return created


def spawn_crowd_path(
    base_mesh: Any,
    *,
    count: int,
    length: float = 90.0,
    amplitude: float = 6.5,
    waves: float = 2.5,
    origin: tuple[float, float, float] = (0.0, 0.0, 0.0),
    highlight_indices: set[int] | None = None,
    highlight_mesh: Any = None,
    collection_name: str = "VP_Queue",
) -> list[Any]:
    """Instancia una fila serpenteante determinista hasta el horizonte orientada a lo largo de la curva."""
    import bpy

    col = bpy.data.collections.new(collection_name)
    bpy.context.scene.collection.children.link(col)

    hl_set = highlight_indices or set()
    ox, oy, oz = origin
    created: list[Any] = []
    denom = max(1, count - 1)

    for i in range(count):
        t = i / denom
        y = oy + t * length
        x = ox + math.sin(t * math.pi * 2.0 * waves) * amplitude * (0.25 + 0.75 * t)
        dx_dt = (
            math.cos(t * math.pi * 2.0 * waves)
            * (math.pi * 2.0 * waves)
            * amplitude
            * (0.25 + 0.75 * t)
        )
        yaw = math.atan2(-dx_dt, length)
        mesh_to_use = highlight_mesh if (i in hl_set and highlight_mesh is not None) else base_mesh
        obj = bpy.data.objects.new(f"{collection_name}_{i:04d}", mesh_to_use)
        obj.location = (x, y, oz)
        obj.rotation_euler = (0.0, 0.0, yaw)
        col.objects.link(obj)
        created.append(obj)

    return created


def animate_camera_spline(
    name: str,
    *,
    positions: Sequence[tuple[float, float, float]],
    targets: Sequence[tuple[float, float, float]],
    frame_start: int,
    frame_end: int,
    lens: float = 34.0,
    clip_end: float = 1000.0,
) -> Any:
    """Crea una cámara cinematográfica determinista con seguimiento suave `TRACK_TO` y `clip_end=1000`."""
    import bpy

    scene = bpy.context.scene
    cam_data = bpy.data.cameras.new(name=name)
    cam_data.lens = float(lens)
    cam_data.clip_start = 0.1
    cam_data.clip_end = float(clip_end)

    cam_obj = bpy.data.objects.new(name=name, object_data=cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    target_empty = bpy.data.objects.new(name=f"{name}_Target", object_data=None)
    scene.collection.objects.link(target_empty)

    track = cam_obj.constraints.new(type="TRACK_TO")
    track.target = target_empty
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    n_pos = max(1, len(positions))
    for i, pos in enumerate(positions):
        frac = 0.0 if n_pos == 1 else i / (n_pos - 1)
        frame = int(round(frame_start + frac * (frame_end - frame_start)))
        cam_obj.location = pos
        cam_obj.keyframe_insert(data_path="location", frame=frame)

    n_tgt = max(1, len(targets))
    for i, tgt in enumerate(targets):
        frac = 0.0 if n_tgt == 1 else i / (n_tgt - 1)
        frame = int(round(frame_start + frac * (frame_end - frame_start)))
        target_empty.location = tgt
        target_empty.keyframe_insert(data_path="location", frame=frame)

    return cam_obj


def add_spotlight_cone(
    name: str,
    *,
    location: tuple[float, float, float],
    target: tuple[float, float, float],
    color_rgba: tuple[float, float, float, float] = (1.0, 0.96, 0.82, 1.0),
    energy: float = 2500.0,
    spot_size_deg: float = 34.0,
) -> tuple[Any, Any]:
    """Crea un reflector direccional + cono translúcido de haz de luz determinista para EEVEE."""
    import bpy
    from mathutils import Vector

    scene = bpy.context.scene
    light_data = bpy.data.lights.new(name=f"{name}_Light", type="SPOT")
    light_data.color = color_rgba[:3]
    light_data.energy = float(energy)
    light_data.spot_size = math.radians(spot_size_deg)
    light_data.spot_blend = 0.35

    light_obj = bpy.data.objects.new(name=f"{name}_Light", object_data=light_data)
    light_obj.location = location
    scene.collection.objects.link(light_obj)

    direction = Vector(target) - Vector(location)
    dist = max(0.5, direction.length)
    rot_quat = direction.to_track_quat("-Z", "Y")
    light_obj.rotation_euler = rot_quat.to_euler()

    # Cono visual translúcido alineado al haz
    radius_bottom = dist * math.tan(math.radians(spot_size_deg * 0.45))
    bpy.ops.mesh.primitive_cone_add(
        vertices=24,
        radius1=radius_bottom,
        radius2=0.18,
        depth=dist,
        location=(Vector(location) + Vector(target)) * 0.5,
    )
    cone_obj = bpy.context.active_object
    cone_obj.name = f"{name}_Cone"
    cone_obj.rotation_euler = (-direction).to_track_quat("Z", "Y").to_euler()
    cone_mat = make_stylized_material(
        f"{name}_ConeMat",
        color_rgba,
        roughness=1.0,
        emission_strength=1.4,
        alpha=0.14,
    )
    cone_obj.data.materials.append(cone_mat)
    return light_obj, cone_obj


def add_waving_flag(
    name: str,
    *,
    location: tuple[float, float, float] = (0.0, 0.0, 0.0),
    color_rgba: tuple[float, float, float, float] = (0.12, 0.32, 0.78, 1.0),
    pole_height: float = 7.0,
    flag_width: float = 2.6,
    flag_height: float = 1.5,
) -> tuple[Any, Any]:
    """Crea un mástil y bandera con modificador WAVE determinista."""
    import bpy

    ox, oy, oz = location
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=12,
        radius=0.06,
        depth=pole_height,
        location=(ox, oy, oz + pole_height * 0.5),
    )
    pole = bpy.context.active_object
    pole.name = f"{name}_Pole"
    pole.data.materials.append(
        make_stylized_material(
            f"{name}_PoleMat", (0.78, 0.80, 0.84, 1.0), metallic=0.65, roughness=0.35
        )
    )

    bpy.ops.mesh.primitive_grid_add(
        x_subdivisions=14,
        y_subdivisions=6,
        size=1.0,
        location=(ox + flag_width * 0.5, oy, oz + pole_height - flag_height * 0.55),
    )
    flag = bpy.context.active_object
    flag.name = f"{name}_Cloth"
    flag.scale = (flag_width, flag_height, 1.0)
    flag.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    flag.data.materials.append(
        make_stylized_material(f"{name}_FlagMat", color_rgba, roughness=0.72)
    )

    wave = flag.modifiers.new(name="FlagWave", type="WAVE")
    wave.use_x = True
    wave.use_y = False
    wave.height = 0.14
    wave.width = 1.2
    wave.speed = 0.18
    return pole, flag


__all__ = [
    "add_spotlight_cone",
    "add_waving_flag",
    "animate_camera_spline",
    "build_lowpoly_figure_mesh",
    "make_stylized_material",
    "spawn_crowd_grid",
    "spawn_crowd_path",
]
