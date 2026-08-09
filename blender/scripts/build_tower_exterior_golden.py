"""Build the first authored exterior golden asset for VMC Spatial.

Run from the repository root:

    blender --background --python blender/scripts/build_tower_exterior_golden.py

The script intentionally uses only project-authored geometry and the public,
textual facts already recorded in docs/EXTERIOR_REFERENCE.md. It does not load
reference photographs, logos, CAD/BIM, or restricted evidence. All horizontal
dimensions, the floor-16 datum and the access geometry remain DEMO / NO
VERIFICADO.

Artifacts:
  - blender/source/VMC_TOWER_EXTERIOR_GOLDEN_01.blend
  - blender/exports/VMC_TOWER_EXTERIOR_GOLDEN_01_LOD{0,1,2}.working.glb
  - blender/previews/VMC_TOWER_EXTERIOR_GOLDEN_01_*.png

Blender is Z-up. Helpers in this file accept Three.js-style plan coordinates
(x/z, y vertical) and convert them to Blender (x/-z, z vertical), so the glTF
export lands in the existing Three.js world frame without a corrective wrapper.
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
SOURCE_PATH = REPO_ROOT / "blender/source/VMC_TOWER_EXTERIOR_GOLDEN_01.blend"
EXPORT_DIR = REPO_ROOT / "blender/exports"
PREVIEW_DIR = REPO_ROOT / "blender/previews"

ASSET_ID = "VMC_TOWER_EXTERIOR_GOLDEN_01"
CLASSIFICATION = "DEMO / NO VERIFICADO"
FLOOR16_DATUM_M = 0.0
BASE_ELEVATION_M = -60.0
TOP_ELEVATION_M = 100.0
HEIGHT_M = 160.0
FLOOR_BANDS = 36


@dataclass(frozen=True)
class LodConfig:
    index: int
    city_segments: int
    prow_curve_steps: int
    floor_bands: int
    city_vertical_step: int
    prow_vertical_step: int
    bevel_segments: int
    foliage_count: int
    foliage_subdivisions: int
    include_window_lights: bool
    include_pergola: bool


LOD_CONFIGS = (
    LodConfig(0, 28, 12, 36, 1, 3, 2, 24, 2, True, True),
    LodConfig(1, 16, 7, 18, 2, 3, 1, 12, 1, True, True),
    LodConfig(2, 8, 3, 9, 4, 4, 1, 0, 1, False, False),
)


def ensure_output_dirs() -> None:
    for path in (SOURCE_PATH.parent, EXPORT_DIR, PREVIEW_DIR):
        path.mkdir(parents=True, exist_ok=True)


def clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for collection in list(bpy.data.collections):
        if collection.name != "Collection":
            bpy.data.collections.remove(collection)


def three_to_blender(x: float, y: float, z: float) -> tuple[float, float, float]:
    """Three.js (x, y-up, z) -> Blender (x, y, z-up)."""

    return (x, -z, y)


def rotate_plan(
    point: tuple[float, float],
    angle: float,
    center: tuple[float, float] = (0.0, 0.0),
) -> tuple[float, float]:
    px, pz = point
    cx, cz = center
    dx = px - cx
    dz = pz - cz
    cosine = math.cos(angle)
    sine = math.sin(angle)
    return (cx + dx * cosine + dz * sine, cz - dx * sine + dz * cosine)


def scale_plan(
    points: Sequence[tuple[float, float]],
    center: tuple[float, float],
    scale: float,
) -> list[tuple[float, float]]:
    cx, cz = center
    return [(cx + (x - cx) * scale, cz + (z - cz) * scale) for x, z in points]


def rounded_square(
    center: tuple[float, float],
    width: float,
    depth: float,
    segments: int,
) -> list[tuple[float, float]]:
    cx, cz = center
    half_width = width / 2
    half_depth = depth / 2
    exponent = 2 / 4.6
    points: list[tuple[float, float]] = []
    for index in range(segments):
        angle = index / segments * math.tau
        cosine = math.cos(angle)
        sine = math.sin(angle)
        x = math.copysign(abs(cosine) ** exponent, cosine) * half_width
        z = math.copysign(abs(sine) ** exponent, sine) * half_depth
        points.append((cx + x, cz + z))
    return points


def quadratic(
    start: tuple[float, float],
    control: tuple[float, float],
    end: tuple[float, float],
    steps: int,
    include_start: bool,
) -> list[tuple[float, float]]:
    points: list[tuple[float, float]] = []
    first = 0 if include_start else 1
    for index in range(first, steps + 1):
        progress = index / steps
        inverse = 1 - progress
        points.append(
            (
                inverse * inverse * start[0]
                + 2 * inverse * progress * control[0]
                + progress * progress * end[0],
                inverse * inverse * start[1]
                + 2 * inverse * progress * control[1]
                + progress * progress * end[1],
            )
        )
    return points


def river_prow(
    center: tuple[float, float],
    width: float,
    depth: float,
    curve_steps: int,
    yaw: float,
) -> list[tuple[float, float]]:
    half_width = width / 2
    half_depth = depth / 2
    tip = (half_width, 0.0)
    upper_back = (-half_width * 0.82, half_depth * 0.9)
    lower_back = (-half_width * 0.82, -half_depth * 0.9)
    local = quadratic(
        tip,
        (half_width * 0.36, half_depth * 1.08),
        upper_back,
        curve_steps,
        True,
    )
    local.extend(
        quadratic(
            upper_back,
            (-half_width * 1.08, 0.0),
            lower_back,
            curve_steps,
            False,
        )
    )
    local.extend(
        quadratic(
            lower_back,
            (half_width * 0.36, -half_depth * 1.08),
            tip,
            curve_steps,
            False,
        )[:-1]
    )
    translated = [(center[0] + x, center[1] + z) for x, z in local]
    return [rotate_plan(point, yaw, center) for point in translated]


def make_material(
    name: str,
    color: tuple[float, float, float, float],
    *,
    metallic: float,
    roughness: float,
    alpha: float = 1.0,
    ior: float = 1.5,
    emission: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    material = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    material.use_nodes = True
    material.diffuse_color = (color[0], color[1], color[2], alpha)
    material.metallic = metallic
    material.roughness = roughness

    principled = material.node_tree.nodes.get("Principled BSDF") if material.node_tree else None
    if principled:
        values = {
            "Base Color": color,
            "Metallic": metallic,
            "Roughness": roughness,
            "IOR": ior,
            "Alpha": alpha,
        }
        for socket_name, value in values.items():
            socket = principled.inputs.get(socket_name)
            if socket is not None:
                socket.default_value = value
        if emission is not None:
            emission_socket = principled.inputs.get("Emission Color") or principled.inputs.get(
                "Emission"
            )
            strength_socket = principled.inputs.get("Emission Strength")
            if emission_socket is not None:
                emission_socket.default_value = emission
            if strength_socket is not None:
                strength_socket.default_value = emission_strength

    if alpha < 1:
        if hasattr(material, "surface_render_method"):
            material.surface_render_method = "DITHERED"
        elif hasattr(material, "blend_method"):
            material.blend_method = "BLEND"
        material.use_transparency_overlap = False
    return material


def build_materials() -> dict[str, bpy.types.Material]:
    return {
        "city_core": make_material(
            "MAT_TOWER_CITY_CORE", (0.055, 0.075, 0.082, 1), metallic=0, roughness=0.5
        ),
        "prow_core": make_material(
            "MAT_TOWER_RIVER_CORE", (0.048, 0.069, 0.078, 1), metallic=0, roughness=0.46
        ),
        "city_glass": make_material(
            "MAT_TOWER_GLASS_CITY",
            (0.19, 0.3, 0.34, 1),
            metallic=0,
            roughness=0.32,
            alpha=0.88,
            ior=1.48,
        ),
        "river_glass": make_material(
            "MAT_TOWER_GLASS_RIVER",
            (0.28, 0.43, 0.48, 1),
            metallic=0,
            roughness=0.25,
            alpha=0.84,
            ior=1.48,
        ),
        "garden_glass": make_material(
            "MAT_TOWER_GARDEN_GLASS",
            (0.2, 0.39, 0.42, 1),
            metallic=0,
            roughness=0.2,
            alpha=0.2,
            ior=1.48,
        ),
        "steel": make_material(
            "MAT_TOWER_STAINLESS", (0.52, 0.59, 0.6, 1), metallic=0.92, roughness=0.29
        ),
        "city_grid": make_material(
            "MAT_TOWER_CITY_STEEL_GRID",
            (0.13, 0.17, 0.18, 1),
            metallic=0.78,
            roughness=0.4,
        ),
        "aluminum": make_material(
            "MAT_TOWER_RIVER_ALUMINUM",
            (0.66, 0.73, 0.74, 1),
            metallic=0.88,
            roughness=0.27,
        ),
        "spandrel": make_material(
            "MAT_TOWER_SPANDREL", (0.12, 0.18, 0.2, 1), metallic=0, roughness=0.52
        ),
        "base": make_material(
            "MAT_TOWER_BASE", (0.27, 0.3, 0.29, 1), metallic=0, roughness=0.76
        ),
        "garden": make_material(
            "MAT_TOWER_GARDEN", (0.045, 0.32, 0.105, 1), metallic=0, roughness=0.78
        ),
        "trunk": make_material(
            "MAT_TOWER_GARDEN_TRUNK", (0.16, 0.095, 0.052, 1), metallic=0, roughness=0.9
        ),
        "light": make_material(
            "MAT_TOWER_INTERIOR_LIGHT",
            (0.56, 0.39, 0.19, 1),
            metallic=0,
            roughness=0.7,
            emission=(1.0, 0.48, 0.13, 1),
            emission_strength=2.2,
        ),
        "clay": make_material(
            "MAT_PREVIEW_CLAY", (0.31, 0.335, 0.33, 1), metallic=0, roughness=0.72
        ),
        "ground": make_material(
            "MAT_PREVIEW_GROUND", (0.095, 0.105, 0.1, 1), metallic=0, roughness=0.86
        ),
    }


def create_mesh_object(
    name: str,
    vertices: Sequence[tuple[float, float, float]],
    faces: Sequence[Sequence[int]],
    material: bpy.types.Material,
    parent: bpy.types.Object,
    surface: str,
    *,
    smooth: bool | None = None,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(f"{name}_MESH")
    mesh.from_pydata(vertices, [], faces)
    mesh.validate(verbose=False)
    mesh.update(calc_edges=True)
    object_ = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(object_)
    object_.data.materials.append(material)
    object_.parent = parent
    object_["vmc_surface"] = surface
    object_["classification"] = CLASSIFICATION
    should_smooth = surface in {"facade", "crown", "garden"} if smooth is None else smooth
    for polygon in mesh.polygons:
        polygon.use_smooth = should_smooth
    return object_


def prism_geometry(
    footprint: Sequence[tuple[float, float]],
    base: float,
    top: float,
    *,
    top_scale: float = 1.0,
    top_shift: tuple[float, float] = (0.0, 0.0),
    center: tuple[float, float] = (0.0, 0.0),
) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]]]:
    count = len(footprint)
    cx, cz = center
    bottom_points = list(footprint)
    top_points = [
        (
            cx + (x - cx) * top_scale + top_shift[0],
            cz + (z - cz) * top_scale + top_shift[1],
        )
        for x, z in footprint
    ]
    vertices = [three_to_blender(x, base, z) for x, z in bottom_points]
    vertices.extend(three_to_blender(x, top, z) for x, z in top_points)
    faces: list[tuple[int, ...]] = [tuple(reversed(range(count))), tuple(range(count, count * 2))]
    for index in range(count):
        next_index = (index + 1) % count
        faces.append((index, next_index, count + next_index, count + index))
    return vertices, faces


def crown_geometry(
    footprint: Sequence[tuple[float, float]],
    base: float,
    low_top: float,
    high_top: float,
    *,
    high_at_positive_x: bool,
) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]]]:
    xs = [point[0] for point in footprint]
    minimum = min(xs)
    span = max(max(xs) - minimum, 0.001)
    count = len(footprint)
    top_heights: list[float] = []
    for x, _ in footprint:
        progress = (x - minimum) / span
        if not high_at_positive_x:
            progress = 1 - progress
        top_heights.append(low_top + (high_top - low_top) * progress)
    vertices = [three_to_blender(x, base, z) for x, z in footprint]
    vertices.extend(
        three_to_blender(x, height, z)
        for (x, z), height in zip(footprint, top_heights, strict=True)
    )
    faces: list[tuple[int, ...]] = [tuple(reversed(range(count))), tuple(range(count, count * 2))]
    for index in range(count):
        next_index = (index + 1) % count
        faces.append((index, next_index, count + next_index, count + index))
    return vertices, faces


def add_bevel(object_: bpy.types.Object, width: float, segments: int) -> None:
    bpy.context.view_layer.objects.active = object_
    modifier = object_.modifiers.new(name="VMC_EDGE_BEVEL", type="BEVEL")
    modifier.width = width
    modifier.segments = segments
    modifier.limit_method = "ANGLE"
    modifier.angle_limit = math.radians(24)
    bpy.ops.object.modifier_apply(modifier=modifier.name)


def cut_winter_garden_opening(objects: Sequence[bpy.types.Object]) -> None:
    """Remove the facade/core volume in front of the six-level garden.

    Keeping the uncut city shell nearly coplanar with the garden glass caused a
    deterministic V-shaped z-fighting artifact in clay renders. A real opening
    also better expresses the public description of the garden as a void.
    """

    bpy.ops.mesh.primitive_cube_add(
        size=1,
        location=three_to_blender(-29.6, 63.2, -10.4),
    )
    cutter = bpy.context.active_object
    cutter.name = "VMC_BUILD_ONLY_WINTER_GARDEN_CUTTER"
    # Blender x / y(plan) / z(vertical). The volume crosses the full west skin
    # and stops at the recessed garden back wall.
    cutter.dimensions = (12.8, 30.8, 27.2)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    for object_ in objects:
        bpy.context.view_layer.objects.active = object_
        modifier = object_.modifiers.new(name="VMC_WINTER_GARDEN_OPENING", type="BOOLEAN")
        modifier.operation = "DIFFERENCE"
        modifier.solver = "EXACT"
        modifier.object = cutter
        bpy.ops.object.modifier_apply(modifier=modifier.name)

    bpy.data.objects.remove(cutter, do_unlink=True)


class MeshBuilder:
    def __init__(self) -> None:
        self.vertices: list[tuple[float, float, float]] = []
        self.faces: list[tuple[int, int, int, int]] = []

    def add_box(
        self,
        center: tuple[float, float, float],
        size: tuple[float, float, float],
        yaw: float = 0.0,
    ) -> None:
        center_x, center_y, center_z = center
        size_x, size_y, size_z = size
        half_x = size_x / 2
        half_y = size_y / 2
        half_z = size_z / 2
        cosine = math.cos(yaw)
        sine = math.sin(yaw)
        offset = len(self.vertices)
        for local_x, local_y, local_z in (
            (-half_x, -half_y, -half_z),
            (half_x, -half_y, -half_z),
            (half_x, half_y, -half_z),
            (-half_x, half_y, -half_z),
            (-half_x, -half_y, half_z),
            (half_x, -half_y, half_z),
            (half_x, half_y, half_z),
            (-half_x, half_y, half_z),
        ):
            plan_x = center_x + local_x * cosine + local_y * sine
            plan_z = center_z - local_x * sine + local_y * cosine
            self.vertices.append(three_to_blender(plan_x, center_y + local_z, plan_z))
        self.faces.extend(
            (
                (offset + 0, offset + 3, offset + 2, offset + 1),
                (offset + 4, offset + 5, offset + 6, offset + 7),
                (offset + 0, offset + 1, offset + 5, offset + 4),
                (offset + 1, offset + 2, offset + 6, offset + 5),
                (offset + 2, offset + 3, offset + 7, offset + 6),
                (offset + 3, offset + 0, offset + 4, offset + 7),
            )
        )

    def add_segment_box(
        self,
        start: tuple[float, float],
        end: tuple[float, float],
        elevation: float,
        thickness: float,
        height: float,
        length_scale: float = 1.02,
    ) -> None:
        delta_x = end[0] - start[0]
        delta_z = end[1] - start[1]
        length = math.hypot(delta_x, delta_z) * length_scale
        if length <= 0.0001:
            return
        self.add_box(
            ((start[0] + end[0]) / 2, elevation, (start[1] + end[1]) / 2),
            (length, thickness, height),
            math.atan2(-delta_z, delta_x),
        )


def create_facade_grid(
    name: str,
    footprint: Sequence[tuple[float, float]],
    center: tuple[float, float],
    base: float,
    top: float,
    floor_bands: int,
    vertical_step: int,
    material: bpy.types.Material,
    parent: bpy.types.Object,
    top_scale: float,
    top_shift: tuple[float, float],
) -> bpy.types.Object:
    builder = MeshBuilder()
    count = len(footprint)
    cx, cz = center
    for band in range(floor_bands + 1):
        progress = band / floor_bands
        current = [
            (
                cx + (x - cx) * (1 + (top_scale - 1) * progress) + top_shift[0] * progress,
                cz + (z - cz) * (1 + (top_scale - 1) * progress) + top_shift[1] * progress,
            )
            for x, z in footprint
        ]
        elevation = base + (top - base) * progress
        for index, point in enumerate(current):
            builder.add_segment_box(
                point,
                current[(index + 1) % count],
                elevation,
                0.22,
                0.1,
            )

    vertical_step = max(1, vertical_step)
    vertical_height = top - base
    for index in range(0, count, vertical_step):
        point = footprint[index]
        builder.add_box(
            (point[0], base + vertical_height / 2, point[1]),
            (0.2, 0.2, vertical_height),
        )

    return create_mesh_object(
        name,
        builder.vertices,
        builder.faces,
        material,
        parent,
        "facade",
        smooth=False,
    )


def create_window_lights(
    footprints: Sequence[Sequence[tuple[float, float]]],
    base: float,
    top: float,
    material: bpy.types.Material,
    parent: bpy.types.Object,
) -> bpy.types.Object:
    builder = MeshBuilder()
    floor_height = (top - base) / FLOOR_BANDS
    for skin_index, footprint in enumerate(footprints):
        for floor in range(2, FLOOR_BANDS - 2):
            elevation = base + (floor + 0.5) * floor_height
            for segment_index, point in enumerate(footprint):
                if (floor * 13 + segment_index * 7 + skin_index * 5) % 29 not in {0, 1}:
                    continue
                next_point = footprint[(segment_index + 1) % len(footprint)]
                delta_x = next_point[0] - point[0]
                delta_z = next_point[1] - point[1]
                length = math.hypot(delta_x, delta_z)
                if length < 0.4:
                    continue
                normal_x = delta_z / length
                normal_z = -delta_x / length
                placement = 0.24 + ((floor + segment_index * 3) % 3) * 0.26
                center = (
                    point[0] + delta_x * placement + normal_x * 0.11,
                    elevation,
                    point[1] + delta_z * placement + normal_z * 0.11,
                )
                builder.add_box(
                    center,
                    (min(2.35, max(0.78, length * 0.22)), 0.035, floor_height * 0.52),
                    math.atan2(-delta_z, delta_x),
                )
    return create_mesh_object(
        "VMC_TOWER_INTERIOR_LIGHTS",
        builder.vertices,
        builder.faces,
        material,
        parent,
        "lights",
    )


def create_winter_garden(
    config: LodConfig,
    materials: dict[str, bpy.types.Material],
    parent: bpy.types.Object,
) -> list[bpy.types.Object]:
    objects: list[bpy.types.Object] = []
    center_x = -31.15
    center_z = -10.4
    center_y = 63.2
    width = 30.0
    height = 26.4
    depth = 5.2
    frame = MeshBuilder()
    frame.add_box((center_x, center_y - height / 2, center_z), (0.38, width, 0.38))
    frame.add_box((center_x, center_y + height / 2, center_z), (0.38, width, 0.38))
    frame.add_box((center_x, center_y, center_z - width / 2), (0.38, 0.38, height))
    frame.add_box((center_x, center_y, center_z + width / 2), (0.38, 0.38, height))
    for level in range(1, 6):
        elevation = center_y - height / 2 + level * (height / 6)
        frame.add_box((center_x + depth / 2, elevation, center_z), (depth, width * 0.95, 0.16))
    objects.append(
        create_mesh_object(
            "VMC_TOWER_WINTER_GARDEN_FRAME",
            frame.vertices,
            frame.faces,
            materials["steel"],
            parent,
            "garden",
            smooth=False,
        )
    )

    recess = MeshBuilder()
    recess.add_box((center_x + depth, center_y, center_z), (0.28, width * 0.94, height * 0.94))
    recess.add_box((center_x + depth / 2, center_y, center_z - width / 2), (depth, 0.24, height))
    recess.add_box((center_x + depth / 2, center_y, center_z + width / 2), (depth, 0.24, height))
    objects.append(
        create_mesh_object(
            "VMC_TOWER_WINTER_GARDEN_RECESS",
            recess.vertices,
            recess.faces,
            materials["spandrel"],
            parent,
            "garden",
            smooth=False,
        )
    )

    glass = MeshBuilder()
    glass.add_box((center_x - 0.12, center_y, center_z), (0.08, width, height))
    objects.append(
        create_mesh_object(
            "VMC_TOWER_WINTER_GARDEN_GLASS",
            glass.vertices,
            glass.faces,
            materials["garden_glass"],
            parent,
            "facade",
            smooth=False,
        )
    )

    if config.foliage_count:
        foliage: list[bpy.types.Object] = []
        for index in range(config.foliage_count):
            level = index % 6
            slot = index // 6
            x = center_x + 2.0 + (slot % 2) * 1.2
            level_base = center_y - height / 2 + level * (height / 6)
            y = level_base + 2.55 + (slot % 2) * 0.22
            lateral_slots = (-10.8, -3.7, 3.9, 10.7)
            z = center_z + lateral_slots[slot % len(lateral_slots)] + ((level % 3) - 1) * 0.42
            bpy.ops.mesh.primitive_ico_sphere_add(
                subdivisions=config.foliage_subdivisions,
                radius=1,
                location=three_to_blender(x, y, z),
            )
            object_ = bpy.context.active_object
            object_.scale = (
                1.45 + (index % 3) * 0.12,
                2.35 + (slot % 2) * 0.24,
                3.0 + (index % 2) * 0.36,
            )
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
            object_.data.materials.append(materials["garden"])
            foliage.append(object_)
        bpy.ops.object.select_all(action="DESELECT")
        for object_ in foliage:
            object_.select_set(True)
        bpy.context.view_layer.objects.active = foliage[0]
        bpy.ops.object.join()
        foliage_object = bpy.context.active_object
        foliage_object.name = "VMC_TOWER_WINTER_GARDEN_FOLIAGE"
        foliage_object.data.name = f"{foliage_object.name}_MESH"
        foliage_object.parent = parent
        foliage_object["vmc_surface"] = "garden"
        foliage_object["classification"] = CLASSIFICATION
        for polygon in foliage_object.data.polygons:
            polygon.use_smooth = True
        objects.append(foliage_object)

        trunks = MeshBuilder()
        trunk_count = min(config.foliage_count, 18 if config.index == 0 else 12)
        for index in range(trunk_count):
            level = index % 6
            slot = index // 6
            level_base = center_y - height / 2 + level * (height / 6)
            lateral_slots = (-9.3, 0.0, 9.2)
            trunks.add_box(
                (
                    center_x + 2.35 + (slot % 2) * 0.65,
                    level_base + 1.42,
                    center_z + lateral_slots[slot % len(lateral_slots)] + ((level % 2) - 0.5) * 0.5,
                ),
                (0.2, 0.2, 2.84),
            )
        objects.append(
            create_mesh_object(
                "VMC_TOWER_WINTER_GARDEN_TRUNKS",
                trunks.vertices,
                trunks.faces,
                materials["trunk"],
                parent,
                "garden",
                smooth=False,
            )
        )

        garden_lights = MeshBuilder()
        for level in range(6):
            elevation = center_y - height / 2 + level * (height / 6) + 4.05
            garden_lights.add_box(
                (center_x + depth - 0.34, elevation, center_z),
                (0.12, width * 0.68, 0.1),
            )
        objects.append(
            create_mesh_object(
                "VMC_TOWER_WINTER_GARDEN_LIGHTS",
                garden_lights.vertices,
                garden_lights.faces,
                materials["light"],
                parent,
                "lights",
                smooth=False,
            )
        )

    return objects


def create_base(
    config: LodConfig,
    materials: dict[str, bpy.types.Material],
    parent: bpy.types.Object,
) -> list[bpy.types.Object]:
    objects: list[bpy.types.Object] = []
    segments = 64 if config.index == 0 else 32 if config.index == 1 else 16
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=segments,
        radius=1,
        depth=8.4,
        location=three_to_blender(0, -55.8, 0),
    )
    atrium = bpy.context.active_object
    atrium.name = "VMC_TOWER_BASE_ATRIUM"
    atrium.scale = (34.8, 25.4, 1)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    atrium.data.materials.append(materials["city_glass"])
    atrium.parent = parent
    atrium["vmc_surface"] = "base"
    atrium["classification"] = CLASSIFICATION
    objects.append(atrium)

    bpy.ops.mesh.primitive_torus_add(
        major_radius=27.0,
        minor_radius=0.48,
        major_segments=segments,
        minor_segments=8 if config.index == 0 else 4,
        location=three_to_blender(0, -50.9, 0),
    )
    canopy = bpy.context.active_object
    canopy.name = "VMC_TOWER_BASE_CANOPY"
    canopy.scale = (1.22, 0.92, 1)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    canopy.data.materials.append(materials["steel"])
    canopy.parent = parent
    canopy["vmc_surface"] = "base"
    canopy["classification"] = CLASSIFICATION
    objects.append(canopy)

    columns = MeshBuilder()
    column_count = 12 if config.index == 0 else 8 if config.index == 1 else 4
    for index in range(column_count):
        angle = index / column_count * math.tau
        columns.add_box(
            (math.cos(angle) * 31.4, -55.5, math.sin(angle) * 23.0),
            (0.34, 0.34, 8.8),
            angle,
        )
    objects.append(
        create_mesh_object(
            "VMC_TOWER_BASE_COLUMNS",
            columns.vertices,
            columns.faces,
            materials["steel"],
            parent,
            "base",
            smooth=False,
        )
    )

    entrance = MeshBuilder()
    entrance_z = -25.65
    entrance.add_box((0, -56.0, entrance_z), (15.2, 0.72, 7.8))
    objects.append(
        create_mesh_object(
            "VMC_TOWER_BASE_ENTRY_GLASS",
            entrance.vertices,
            entrance.faces,
            materials["garden_glass"],
            parent,
            "facade",
            smooth=False,
        )
    )

    entrance_frame = MeshBuilder()
    for x in (-7.6, -3.8, 0.0, 3.8, 7.6):
        entrance_frame.add_box((x, -56.0, entrance_z - 0.42), (0.2, 0.2, 7.8))
    entrance_frame.add_box((0.0, -52.08, entrance_z - 0.42), (15.4, 0.2, 0.22))
    entrance_frame.add_box((0.0, -59.85, entrance_z - 0.42), (15.4, 0.2, 0.22))
    objects.append(
        create_mesh_object(
            "VMC_TOWER_BASE_ENTRY_FRAME",
            entrance_frame.vertices,
            entrance_frame.faces,
            materials["steel"],
            parent,
            "base",
            smooth=False,
        )
    )

    entry_canopy = MeshBuilder()
    entry_canopy.add_box((0.0, -51.5, -31.6), (29.0, 12.2, 0.46))
    objects.append(
        create_mesh_object(
            "VMC_TOWER_BASE_ENTRY_CANOPY",
            entry_canopy.vertices,
            entry_canopy.faces,
            materials["base"],
            parent,
            "base",
            smooth=False,
        )
    )

    if config.include_pergola:
        pergola = MeshBuilder()
        for index in range(11 if config.index == 0 else 7):
            pergola.add_box(
                (-12 + index * (24 / (10 if config.index == 0 else 6)), -51.12, -37.0),
                (0.32, 13.8, 0.34),
            )
        for x in (-11.7, 11.7):
            for z in (-42.0, -31.0):
                pergola.add_box((x, -55.9, z), (0.34, 0.34, 7.6))
        objects.append(
            create_mesh_object(
                "VMC_TOWER_ENTRY_PERGOLA",
                pergola.vertices,
                pergola.faces,
                materials["garden"],
                parent,
                "base",
                smooth=False,
            )
        )

        planters = MeshBuilder()
        for x in (-11.0, -5.5, 5.5, 11.0):
            planters.add_box((x, -59.35, -39.1), (3.4, 2.1, 1.35))
            planters.add_box((x, -57.9, -39.1), (2.8, 1.8, 1.55))
        objects.append(
            create_mesh_object(
                "VMC_TOWER_ENTRY_PLANTERS",
                planters.vertices,
                planters.faces,
                materials["garden"],
                parent,
                "base",
                smooth=False,
            )
        )
    return objects


def make_anchor(
    name: str,
    position: tuple[float, float, float],
    parent: bpy.types.Object,
) -> bpy.types.Object:
    anchor = bpy.data.objects.new(name, None)
    anchor.empty_display_type = "PLAIN_AXES"
    anchor.empty_display_size = 1.2
    anchor.location = three_to_blender(*position)
    anchor.parent = parent
    anchor["classification"] = CLASSIFICATION
    bpy.context.scene.collection.objects.link(anchor)
    return anchor


def build_lod(config: LodConfig) -> tuple[bpy.types.Object, list[bpy.types.Object]]:
    materials = build_materials()
    root = bpy.data.objects.new(f"{ASSET_ID}_LOD{config.index}", None)
    root.empty_display_type = "PLAIN_AXES"
    root["asset_id"] = f"{ASSET_ID}_LOD{config.index}"
    root["classification"] = CLASSIFICATION
    root["source_basis"] = "Public textual facts; no reference image or logo copied"
    root["height_m"] = HEIGHT_M
    root["floor_bands"] = FLOOR_BANDS
    root["floor16_datum_m"] = FLOOR16_DATUM_M
    root["lod"] = config.index
    bpy.context.scene.collection.objects.link(root)
    objects: list[bpy.types.Object] = [root]

    city_center = (-10.4, -10.4)
    prow_center = (11.2, 11.2)
    city = rounded_square(city_center, 40.0, 40.0, config.city_segments)
    prow = river_prow(prow_center, 54.0, 46.0, config.prow_curve_steps, -math.pi / 4)
    city_core = scale_plan(city, city_center, 0.9)
    prow_core = scale_plan(prow, prow_center, 0.9)

    vertices, faces = prism_geometry(
        city_core,
        BASE_ELEVATION_M,
        92.0,
        top_scale=0.965,
        top_shift=(-1.8, -1.2),
        center=city_center,
    )
    city_core_object = create_mesh_object(
        "VMC_TOWER_CITY_CORE", vertices, faces, materials["city_core"], root, "core"
    )
    objects.append(city_core_object)

    vertices, faces = prism_geometry(
        city,
        BASE_ELEVATION_M,
        92.0,
        top_scale=0.97,
        top_shift=(-1.8, -1.2),
        center=city_center,
    )
    city_facade_object = create_mesh_object(
        "VMC_TOWER_CITY_FACADE", vertices, faces, materials["city_glass"], root, "facade"
    )
    add_bevel(city_facade_object, 0.1, config.bevel_segments)
    objects.append(city_facade_object)
    cut_winter_garden_opening((city_core_object, city_facade_object))

    vertices, faces = prism_geometry(
        prow_core,
        BASE_ELEVATION_M,
        88.0,
        top_scale=0.92,
        top_shift=(2.4, 1.6),
        center=prow_center,
    )
    prow_core_object = create_mesh_object(
        "VMC_TOWER_RIVER_PROW_CORE", vertices, faces, materials["prow_core"], root, "core"
    )
    objects.append(prow_core_object)

    vertices, faces = prism_geometry(
        prow,
        BASE_ELEVATION_M,
        88.0,
        top_scale=0.94,
        top_shift=(2.4, 1.6),
        center=prow_center,
    )
    prow_facade_object = create_mesh_object(
        "VMC_TOWER_RIVER_PROW_FACADE",
        vertices,
        faces,
        materials["river_glass"],
        root,
        "facade",
    )
    add_bevel(prow_facade_object, 0.11, config.bevel_segments)
    objects.append(prow_facade_object)

    city_grid = create_facade_grid(
        "VMC_TOWER_CITY_FACADE_GRID",
        city,
        city_center,
        BASE_ELEVATION_M,
        92.0,
        config.floor_bands,
        config.city_vertical_step,
        materials["city_grid"],
        root,
        0.97,
        (-1.8, -1.2),
    )
    prow_grid = create_facade_grid(
        "VMC_TOWER_RIVER_FACADE_BANDS",
        prow,
        prow_center,
        BASE_ELEVATION_M,
        88.0,
        config.floor_bands,
        config.prow_vertical_step,
        materials["aluminum"],
        root,
        0.94,
        (2.4, 1.6),
    )
    objects.extend((city_grid, prow_grid))

    vertices, faces = crown_geometry(
        city,
        92.0,
        92.8,
        TOP_ELEVATION_M,
        high_at_positive_x=False,
    )
    objects.append(
        create_mesh_object(
            "VMC_TOWER_CITY_CROWN", vertices, faces, materials["steel"], root, "crown"
        )
    )

    vertices, faces = crown_geometry(
        prow,
        88.0,
        93.6,
        TOP_ELEVATION_M,
        high_at_positive_x=True,
    )
    objects.append(
        create_mesh_object(
            "VMC_TOWER_RIVER_PROW_CROWN",
            vertices,
            faces,
            materials["river_glass"],
            root,
            "crown",
        )
    )

    objects.extend(create_winter_garden(config, materials, root))
    objects.extend(create_base(config, materials, root))
    if config.include_window_lights:
        objects.append(
            create_window_lights(
                (city[:: max(1, config.city_vertical_step)], prow[:: max(1, config.prow_vertical_step)]),
                BASE_ELEVATION_M,
                88.0,
                materials["light"],
                root,
            )
        )

    objects.extend(
        (
            make_anchor("ANCHOR_FLOOR16", (0.0, FLOOR16_DATUM_M, 0.0), root),
            make_anchor("ANCHOR_SIGN", (-32.2, 87.5, -14.8), root),
            make_anchor("ANCHOR_RIVER_TIP", (48.0, 18.0, 11.2), root),
        )
    )
    return root, objects


def select_objects(objects: Iterable[bpy.types.Object]) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    for object_ in objects:
        object_.select_set(True)
    objects_list = list(objects)
    if objects_list:
        bpy.context.view_layer.objects.active = objects_list[0]


def export_working_glb(config: LodConfig, objects: Sequence[bpy.types.Object]) -> Path:
    output_path = EXPORT_DIR / f"{ASSET_ID}_LOD{config.index}.working.glb"
    bpy.ops.object.select_all(action="DESELECT")
    for object_ in objects:
        object_.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(
        filepath=str(output_path),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_normals=True,
        export_materials="EXPORT",
        export_extras=True,
        export_cameras=False,
        export_lights=False,
    )
    print(f"VMC export LOD{config.index}: {output_path}")
    return output_path


def point_camera(camera: bpy.types.Object, target: tuple[float, float, float]) -> None:
    target_blender = Vector(three_to_blender(*target))
    direction = target_blender - camera.location
    camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def add_preview_rig(materials: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    scene = bpy.context.scene
    # Blender 5.2 exposes Eevee as BLENDER_EEVEE; Blender 4.x used the
    # BLENDER_EEVEE_NEXT identifier. Prefer the runtime-supported enum.
    try:
        scene.render.engine = "BLENDER_EEVEE"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 1120
    scene.render.resolution_y = 760
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.look = "AgX - Medium High Contrast"

    bpy.ops.mesh.primitive_plane_add(size=720, location=three_to_blender(0, -60.3, 0))
    ground = bpy.context.active_object
    ground.name = "PREVIEW_GROUND_NOT_EXPORTED"
    ground.data.materials.append(materials["ground"])

    bpy.ops.object.camera_add(location=three_to_blender(380, 28, 225))
    camera = bpy.context.active_object
    camera.name = "PREVIEW_CAMERA_NOT_EXPORTED"
    camera.data.lens = 42
    camera.data.sensor_width = 36
    camera.data.dof.use_dof = False
    point_camera(camera, (0, 20, 0))
    scene.camera = camera

    bpy.ops.object.light_add(type="SUN", location=three_to_blender(-110, 190, -120))
    sun = bpy.context.active_object
    sun.name = "PREVIEW_SUN_NOT_EXPORTED"
    sun.data.energy = 3.0
    sun.data.angle = math.radians(4)
    sun.rotation_euler = (math.radians(28), math.radians(-24), math.radians(-34))

    bpy.ops.object.light_add(type="AREA", location=three_to_blender(90, 115, 125))
    fill = bpy.context.active_object
    fill.name = "PREVIEW_FILL_NOT_EXPORTED"
    fill.data.energy = 1500
    fill.data.shape = "DISK"
    fill.data.size = 90
    point_camera(fill, (0, 10, 0))

    bpy.ops.object.light_add(type="AREA", location=three_to_blender(-130, 72, 55))
    rim = bpy.context.active_object
    rim.name = "PREVIEW_RIM_NOT_EXPORTED"
    rim.data.energy = 1100
    rim.data.size = 70
    point_camera(rim, (0, 32, 0))

    world = scene.world or bpy.data.worlds.new("VMC_PREVIEW_WORLD")
    scene.world = world
    world.use_nodes = True
    return {"ground": ground, "camera": camera, "sun": sun, "fill": fill, "rim": rim}


def configure_world(color: tuple[float, float, float, float], strength: float) -> None:
    world = bpy.context.scene.world
    if not world or not world.node_tree:
        return
    background = world.node_tree.nodes.get("Background")
    if background:
        background.inputs["Color"].default_value = color
        background.inputs["Strength"].default_value = strength


def render_previews(
    rig: dict[str, bpy.types.Object],
    materials: dict[str, bpy.types.Material],
) -> None:
    scene = bpy.context.scene
    view_layer = bpy.context.view_layer
    camera = rig["camera"]

    camera.location = three_to_blender(380, 28, 225)
    point_camera(camera, (0, 20, 0))
    configure_world((0.29, 0.43, 0.54, 1), 0.42)
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.45
    rig["sun"].data.energy = 2.6
    rig["sun"].data.color = (1.0, 0.82, 0.65)
    rig["fill"].data.energy = 1120
    rig["fill"].data.color = (0.52, 0.7, 1.0)
    rig["rim"].data.energy = 980
    rig["rim"].data.color = (1.0, 0.78, 0.58)
    view_layer.material_override = None
    scene.render.filepath = str(PREVIEW_DIR / f"{ASSET_ID}_LOD0_PBR_DAY_RIVER.png")
    bpy.ops.render.render(write_still=True)

    camera.location = three_to_blender(-360, 30, 220)
    point_camera(camera, (-2, 20, 0))
    configure_world((0.5, 0.57, 0.6, 1), 0.4)
    scene.view_settings.exposure = 0.1
    rig["sun"].data.energy = 2.0
    rig["fill"].data.energy = 760
    rig["rim"].data.energy = 820
    garden_glass = bpy.data.objects.get("VMC_TOWER_WINTER_GARDEN_GLASS")
    if garden_glass:
        # The opaque clay override would turn the transparent closure into a
        # false solid plug. Hide only that closure for the diagnostic render.
        garden_glass.hide_render = True
    view_layer.material_override = materials["clay"]
    scene.render.filepath = str(PREVIEW_DIR / f"{ASSET_ID}_LOD0_CLAY_CITY.png")
    bpy.ops.render.render(write_still=True)

    if garden_glass:
        garden_glass.hide_render = False
    view_layer.material_override = None
    scene.view_settings.exposure = 0.55
    configure_world((0.24, 0.34, 0.4, 1), 0.34)
    rig["sun"].data.energy = 2.25
    rig["fill"].data.energy = 1050
    rig["rim"].data.energy = 900
    scene.render.filepath = str(PREVIEW_DIR / f"{ASSET_ID}_LOD0_PBR_DAY_CITY.png")
    bpy.ops.render.render(write_still=True)

    camera.location = three_to_blender(380, 28, 225)
    point_camera(camera, (0, 20, 0))
    configure_world((0.025, 0.055, 0.11, 1), 0.38)
    scene.view_settings.exposure = 1.45
    rig["sun"].data.energy = 1.0
    rig["sun"].data.color = (0.34, 0.52, 0.82)
    rig["fill"].data.energy = 1450
    rig["fill"].data.color = (0.24, 0.42, 0.66)
    rig["rim"].data.energy = 1520
    rig["rim"].data.color = (1.0, 0.44, 0.16)
    scene.render.filepath = str(PREVIEW_DIR / f"{ASSET_ID}_LOD0_PBR_NIGHT_RIVER.png")
    bpy.ops.render.render(write_still=True)


def configure_scene_metadata() -> None:
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene["asset_id"] = ASSET_ID
    scene["classification"] = CLASSIFICATION
    scene["source_script"] = str(SCRIPT_PATH.relative_to(REPO_ROOT))
    scene["reference_contract"] = "docs/EXTERIOR_REFERENCE.md"
    scene["no_logo_embedded"] = True
    scene["floor16_datum_note"] = "Technical shared-world datum; not a verified architectural level"


def main() -> None:
    ensure_output_dirs()
    clear_scene()
    configure_scene_metadata()

    lod0 = LOD_CONFIGS[0]
    _, lod0_objects = build_lod(lod0)
    materials = build_materials()
    export_working_glb(lod0, lod0_objects)
    rig = add_preview_rig(materials)
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE_PATH), compress=True)
    render_previews(rig, materials)

    for config in LOD_CONFIGS[1:]:
        clear_scene()
        configure_scene_metadata()
        _, objects = build_lod(config)
        export_working_glb(config, objects)

    print(f"VMC source: {SOURCE_PATH}")
    print("VMC golden tower build complete; runtime promotion is a separate audited step.")


if __name__ == "__main__":
    main()
