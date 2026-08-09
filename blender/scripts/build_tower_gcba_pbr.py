"""Build the offline GCBA-grounded PBR tower candidate.

Run from the repository root:

    blender --background --python blender/scripts/build_tower_gcba_pbr.py
    node tools/optimize-tower-gcba-pbr.mjs

This script deliberately writes raw GLBs to a temporary directory, a review
source blend and fixed-camera previews. It never writes to ``public/`` or the
runtime registry.

Verified geometry facts:
  - GCBA Tejido Urbano feature 1841514 / SMP 98-005L-001 / 142.6 m.
  - GCBA Tejido Urbano feature 1841515 / SMP 98-005L-002 / 159.5 m.
  - Exact projected footprint vertices from the reviewed EPSG:32721 extract.

Facade modulation, opposed crowns, winter-garden placement and lettering are
project-authored DEMO / NO VERIFICADO interpretations informed only by the
public reference matrix in docs/PHASE_2_EXTERIOR.md. No photograph, bitmap,
SVG, official logo, CAD/BIM or private reference is embedded.
"""

from __future__ import annotations

import math
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

import bmesh
import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
sys.path.insert(0, str(SCRIPT_PATH.parent))

from build_tower_gcba_silhouette import (  # noqa: E402
    FEATURE_FACTS,
    Footprint,
    SOURCE_DATA,
    SOURCE_DATA_SHA256,
    load_footprints,
    polygon_centroid,
)


ASSET_STEM = "VMC_TOWER_GCBA_PBR_01"
CLASSIFICATION = "GCBA SOURCE + DEMO / NO VERIFICADO PBR ADAPTATION"
SOURCE_BLEND = REPO_ROOT / f"blender/source/{ASSET_STEM}.blend"
PREVIEW_DIR = REPO_ROOT / "blender/previews"
RAW_EXPORT_DIR = Path(
    os.environ.get("VMC_GCBA_PBR_RAW_DIR", "/tmp/vmc-tower-gcba-pbr-raw")
)

CITY_FEATURE_ID = 1_841_515
RIVER_FEATURE_ID = 1_841_514
REFERENCE_BAND_COUNT = 36
REFERENCE_BAND_HEIGHT_M = FEATURE_FACTS[RIVER_FEATURE_ID]["height_m"] / REFERENCE_BAND_COUNT
GARDEN_BOTTOM_M = 110.0
GARDEN_TOP_M = 136.5
GARDEN_WIDTH_M = 18.0
GARDEN_CUT_DEPTH_M = 14.0
GARDEN_FRONT_RECESS_M = 8.45
GARDEN_BACK_RECESS_M = 13.1
FACADE_DETAIL_PROJECTION_M = 0.035

PUBLIC_REFERENCE_URLS = (
    "https://data.buenosaires.gob.ar/es/dataset/tejido-urbano",
    "https://www.criba.com.ar/obras-emblematicas/7-sede-corporativa-ypf",
    "https://www.skyscrapercenter.com/building/torre-repsol-ypf/3358",
    "https://commons.wikimedia.org/wiki/File:Torre_YPF_perfil.jpg",
)


@dataclass(frozen=True)
class LodSpec:
    level: int
    band_stride: int
    city_vertical_stride: int
    river_vertical_stride: int
    garden_plants: int
    canopy_segments: int
    canopy_rings: int


LOD_SPECS = (
    LodSpec(0, 1, 1, 1, 18, 8, 4),
    LodSpec(1, 2, 2, 2, 9, 6, 3),
    LodSpec(2, 4, 4, 4, 3, 5, 2),
)


@dataclass(frozen=True)
class GardenFrame:
    anchor: Vector
    outward: Vector
    tangent: Vector
    yaw: float


class MeshAccumulator:
    """Small deterministic mesh builder used to merge repeated facade detail."""

    def __init__(self) -> None:
        self.vertices: list[tuple[float, float, float]] = []
        self.faces: list[tuple[int, ...]] = []

    def add_box(
        self,
        center: Vector,
        axes: tuple[Vector, Vector, Vector],
        dimensions: tuple[float, float, float],
    ) -> None:
        normalized = tuple(axis.normalized() for axis in axes)
        half = tuple(value / 2.0 for value in dimensions)
        start = len(self.vertices)
        for sx, sy, sz in (
            (-1, -1, -1),
            (1, -1, -1),
            (1, 1, -1),
            (-1, 1, -1),
            (-1, -1, 1),
            (1, -1, 1),
            (1, 1, 1),
            (-1, 1, 1),
        ):
            point = (
                center
                + normalized[0] * half[0] * sx
                + normalized[1] * half[1] * sy
                + normalized[2] * half[2] * sz
            )
            self.vertices.append((point.x, point.y, point.z))
        self.faces.extend(
            (
                (start + 0, start + 3, start + 2, start + 1),
                (start + 4, start + 5, start + 6, start + 7),
                (start + 0, start + 1, start + 5, start + 4),
                (start + 1, start + 2, start + 6, start + 5),
                (start + 2, start + 3, start + 7, start + 6),
                (start + 3, start + 0, start + 4, start + 7),
            )
        )

    def add_vertical_cylinder(
        self,
        center: Vector,
        radius: float,
        height: float,
        segments: int,
    ) -> None:
        start = len(self.vertices)
        bottom = center.z - height / 2.0
        top = center.z + height / 2.0
        for z in (bottom, top):
            for index in range(segments):
                angle = math.tau * index / segments
                self.vertices.append(
                    (
                        center.x + math.cos(angle) * radius,
                        center.y + math.sin(angle) * radius,
                        z,
                    )
                )
        self.faces.append(tuple(start + index for index in reversed(range(segments))))
        self.faces.append(tuple(start + segments + index for index in range(segments)))
        for index in range(segments):
            next_index = (index + 1) % segments
            self.faces.append(
                (
                    start + index,
                    start + next_index,
                    start + segments + next_index,
                    start + segments + index,
                )
            )

    def add_ellipsoid(
        self,
        center: Vector,
        radii: tuple[float, float, float],
        segments: int,
        rings: int,
    ) -> None:
        start = len(self.vertices)
        self.vertices.append((center.x, center.y, center.z + radii[2]))
        for ring in range(1, rings + 1):
            polar = math.pi * ring / (rings + 1)
            sin_polar = math.sin(polar)
            for segment in range(segments):
                azimuth = math.tau * segment / segments
                self.vertices.append(
                    (
                        center.x + radii[0] * sin_polar * math.cos(azimuth),
                        center.y + radii[1] * sin_polar * math.sin(azimuth),
                        center.z + radii[2] * math.cos(polar),
                    )
                )
        bottom_index = len(self.vertices)
        self.vertices.append((center.x, center.y, center.z - radii[2]))
        for segment in range(segments):
            next_segment = (segment + 1) % segments
            self.faces.append((start, start + 1 + segment, start + 1 + next_segment))
        for ring in range(rings - 1):
            current = start + 1 + ring * segments
            following = current + segments
            for segment in range(segments):
                next_segment = (segment + 1) % segments
                self.faces.append(
                    (
                        current + segment,
                        following + segment,
                        following + next_segment,
                        current + next_segment,
                    )
                )
        last_ring = start + 1 + (rings - 1) * segments
        for segment in range(segments):
            next_segment = (segment + 1) % segments
            self.faces.append(
                (last_ring + segment, bottom_index, last_ring + next_segment)
            )


def ensure_output_directories() -> None:
    SOURCE_BLEND.parent.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    RAW_EXPORT_DIR.mkdir(parents=True, exist_ok=True)


def clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for data_collection in (
        bpy.data.meshes,
        bpy.data.curves,
        bpy.data.materials,
        bpy.data.cameras,
        bpy.data.lights,
    ):
        for item in list(data_collection):
            if item.users == 0:
                data_collection.remove(item)


def make_principled_material(
    name: str,
    color: tuple[float, float, float, float],
    *,
    metallic: float,
    roughness: float,
    coat: float = 0.0,
    coat_roughness: float = 0.1,
    emission_color: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    material = bpy.data.materials.new(name=name)
    material.use_nodes = True
    material.diffuse_color = color
    material.metallic = metallic
    material.roughness = roughness
    principled = material.node_tree.nodes.get("Principled BSDF")
    if principled:
        values = {
            "Base Color": color,
            "Metallic": metallic,
            "Roughness": roughness,
            "IOR": 1.5,
            "Coat Weight": coat,
            "Coat Roughness": coat_roughness,
        }
        if emission_color is not None:
            values["Emission Color"] = emission_color
            values["Emission Strength"] = emission_strength
        for input_name, value in values.items():
            socket = principled.inputs.get(input_name)
            if socket is not None:
                socket.default_value = value
    material["vmc_pbr_plausible"] = True
    material["classification"] = CLASSIFICATION
    return material


def build_materials() -> dict[str, bpy.types.Material]:
    return {
        "city_glass": make_principled_material(
            "MAT_TOWER_CITY_GLASS_DIELECTRIC",
            (0.145, 0.235, 0.3, 1.0),
            metallic=0.0,
            roughness=0.2,
            coat=0.42,
            coat_roughness=0.08,
        ),
        "river_glass": make_principled_material(
            "MAT_TOWER_RIVER_GLASS_REFLECTIVE_DIELECTRIC",
            (0.105, 0.285, 0.405, 1.0),
            metallic=0.0,
            roughness=0.115,
            coat=0.68,
            coat_roughness=0.045,
        ),
        "stainless": make_principled_material(
            "MAT_TOWER_STAINLESS_GRID",
            (0.69, 0.73, 0.75, 1.0),
            metallic=0.78,
            roughness=0.22,
            coat=0.15,
        ),
        "aluminum": make_principled_material(
            "MAT_TOWER_ALUMINUM_BANDS",
            (0.62, 0.68, 0.71, 1.0),
            metallic=0.74,
            roughness=0.29,
        ),
        "seam": make_principled_material(
            "MAT_TOWER_INTERLOCK_SPINE",
            (0.065, 0.075, 0.08, 1.0),
            metallic=0.7,
            roughness=0.3,
        ),
        "garden_recess": make_principled_material(
            "MAT_TOWER_GARDEN_RECESS",
            (0.035, 0.052, 0.047, 1.0),
            metallic=0.0,
            roughness=0.68,
        ),
        "garden_floor": make_principled_material(
            "MAT_TOWER_GARDEN_FLOOR",
            (0.045, 0.06, 0.052, 1.0),
            metallic=0.0,
            roughness=0.78,
        ),
        "foliage": make_principled_material(
            "MAT_TOWER_GARDEN_FOLIAGE_PROXY",
            (0.055, 0.19, 0.085, 1.0),
            metallic=0.0,
            roughness=0.75,
        ),
        "trunk": make_principled_material(
            "MAT_TOWER_GARDEN_TRUNK_PROXY",
            (0.12, 0.075, 0.038, 1.0),
            metallic=0.0,
            roughness=0.9,
        ),
        "sign": make_principled_material(
            "MAT_TOWER_SIGN_GENERIC_WHITE",
            (0.92, 0.95, 0.96, 1.0),
            metallic=0.05,
            roughness=0.25,
            coat=0.3,
            emission_color=(0.36, 0.43, 0.5, 1.0),
            emission_strength=0.32,
        ),
        "ground": make_principled_material(
            "MAT_PREVIEW_GROUND_NOT_EXPORTED",
            (0.055, 0.062, 0.064, 1.0),
            metallic=0.0,
            roughness=0.94,
        ),
        "clay": make_principled_material(
            "MAT_TOWER_CLAY_CONTROL",
            (0.48, 0.5, 0.49, 1.0),
            metallic=0.0,
            roughness=0.7,
        ),
    }


def mesh_object(
    name: str,
    vertices: Sequence[tuple[float, float, float]],
    faces: Sequence[Sequence[int]],
    material: bpy.types.Material,
    parent: bpy.types.Object,
    *,
    surface: str,
    feature: Footprint | None = None,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(f"{name}_MESH")
    mesh.from_pydata(vertices, [], faces)
    mesh.validate(verbose=False)
    mesh.update(calc_edges=True)
    normal_mesh = bmesh.new()
    normal_mesh.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(normal_mesh, faces=normal_mesh.faces)
    normal_mesh.to_mesh(mesh)
    normal_mesh.free()
    object_ = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(object_)
    object_.data.materials.append(material)
    object_.parent = parent
    object_["vmc_surface"] = surface
    object_["classification"] = CLASSIFICATION
    if feature:
        object_["gcba_feature_id"] = feature.feature_id
        object_["gcba_smp"] = feature.smp
        object_["gcba_official_height_m"] = feature.height_m
        object_["vmc_role"] = feature.role
    return object_


def accumulator_object(
    name: str,
    accumulator: MeshAccumulator,
    material: bpy.types.Material,
    parent: bpy.types.Object,
    *,
    surface: str,
) -> bpy.types.Object:
    if not accumulator.faces:
        raise ValueError(f"Accumulator {name} is empty")
    return mesh_object(
        name,
        accumulator.vertices,
        accumulator.faces,
        material,
        parent,
        surface=surface,
    )


def create_group(name: str, parent: bpy.types.Object | None) -> bpy.types.Object:
    group = bpy.data.objects.new(name, None)
    group.empty_display_type = "PLAIN_AXES"
    group.empty_display_size = 1.0
    group.parent = parent
    group["classification"] = CLASSIFICATION
    bpy.context.scene.collection.objects.link(group)
    return group


def prism_geometry(
    footprint: Sequence[tuple[float, float]], bottom: float, top: float
) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]]]:
    count = len(footprint)
    vertices = [(x, y, bottom) for x, y in footprint]
    vertices.extend((x, y, top) for x, y in footprint)
    faces: list[tuple[int, ...]] = [
        tuple(reversed(range(count))),
        tuple(range(count, count * 2)),
    ]
    for index in range(count):
        next_index = (index + 1) % count
        faces.append((index, next_index, count + next_index, count + index))
    return vertices, faces


def crown_base(feature: Footprint) -> float:
    return feature.height_m - (14.0 if feature.feature_id == RIVER_FEATURE_ID else 18.0)


def crown_height_at(feature: Footprint, point: tuple[float, float]) -> float:
    minimum_x = min(value[0] for value in feature.points)
    maximum_x = max(value[0] for value in feature.points)
    progress = (point[0] - minimum_x) / max(maximum_x - minimum_x, 0.001)
    if feature.feature_id == CITY_FEATURE_ID:
        progress = 1.0 - progress
    base = crown_base(feature)
    eased = progress * progress * (3.0 - 2.0 * progress)
    return base + 0.9 + (feature.height_m - base - 0.9) * eased


def crown_geometry(
    feature: Footprint,
) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]]]:
    bottom = crown_base(feature)
    count = len(feature.points)
    vertices = [(x, y, bottom) for x, y in feature.points]
    vertices.extend(
        (x, y, crown_height_at(feature, (x, y))) for x, y in feature.points
    )
    faces: list[tuple[int, ...]] = [
        tuple(reversed(range(count))),
        tuple(range(count, count * 2)),
    ]
    for index in range(count):
        next_index = (index + 1) % count
        faces.append((index, next_index, count + next_index, count + index))
    return vertices, faces


def distance_to_segment(
    point: Vector, start: Vector, end: Vector
) -> float:
    segment = end - start
    if segment.length_squared < 1e-12:
        return (point - start).length
    progress = max(0.0, min(1.0, (point - start).dot(segment) / segment.length_squared))
    return (point - (start + segment * progress)).length


def edge_is_shared(
    start: tuple[float, float],
    end: tuple[float, float],
    other: Footprint,
) -> bool:
    midpoint = (Vector(start) + Vector(end)) * 0.5
    return min(
        distance_to_segment(midpoint, Vector(other_start), Vector(other_end))
        for other_start, other_end in zip(
            other.points, (*other.points[1:], other.points[0]), strict=True
        )
    ) < 0.08


def outer_edges(
    feature: Footprint, other: Footprint
) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    return [
        (start, end)
        for start, end in zip(
            feature.points, (*feature.points[1:], feature.points[0]), strict=True
        )
        if not edge_is_shared(start, end, other)
    ]


def shared_edges(
    feature: Footprint, other: Footprint
) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    return [
        (start, end)
        for start, end in zip(
            feature.points, (*feature.points[1:], feature.points[0]), strict=True
        )
        if edge_is_shared(start, end, other)
    ]


def garden_frame(feature: Footprint) -> GardenFrame:
    centroid = Vector(polygon_centroid(feature.points))
    anchor = Vector(min(feature.points, key=lambda point: point[0]))
    outward = (anchor - centroid).normalized()
    tangent = Vector((-outward.y, outward.x))
    return GardenFrame(
        anchor=anchor,
        outward=outward,
        tangent=tangent,
        yaw=math.atan2(tangent.y, tangent.x),
    )


def segment_intersects_garden(
    start: Vector,
    end: Vector,
    frame: GardenFrame,
) -> bool:
    local_start = (start - frame.anchor).dot(frame.tangent)
    local_end = (end - frame.anchor).dot(frame.tangent)
    minimum = min(local_start, local_end)
    maximum = max(local_start, local_end)
    return maximum >= -GARDEN_WIDTH_M / 2.0 and minimum <= GARDEN_WIDTH_M / 2.0


def apply_garden_cut(
    mass: bpy.types.Object,
    feature: Footprint,
    frame: GardenFrame,
    recess_material: bpy.types.Material,
) -> None:
    center_plan = frame.anchor - frame.outward * (GARDEN_CUT_DEPTH_M / 2.0 - 0.8)
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(
            center_plan.x,
            center_plan.y,
            (GARDEN_BOTTOM_M + GARDEN_TOP_M) / 2.0,
        ),
    )
    cutter = bpy.context.active_object
    cutter.name = "VMC_BUILD_ONLY_GARDEN_CUTTER"
    cutter.dimensions = (
        GARDEN_WIDTH_M,
        GARDEN_CUT_DEPTH_M,
        GARDEN_TOP_M - GARDEN_BOTTOM_M,
    )
    cutter.rotation_euler.z = frame.yaw
    bpy.context.view_layer.objects.active = cutter
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    bpy.context.view_layer.objects.active = mass
    modifier = mass.modifiers.new(name="VMC_GARDEN_RECESS_BOOLEAN_DEMO", type="BOOLEAN")
    modifier.operation = "DIFFERENCE"
    modifier.solver = "EXACT"
    modifier.object = cutter
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    bpy.data.objects.remove(cutter, do_unlink=True)

    normal_mesh = bmesh.new()
    normal_mesh.from_mesh(mass.data)
    bmesh.ops.recalc_face_normals(normal_mesh, faces=normal_mesh.faces)
    normal_mesh.to_mesh(mass.data)
    normal_mesh.free()
    mass.data.materials.append(recess_material)
    for polygon in mass.data.polygons:
        center = sum(
            (mass.data.vertices[index].co for index in polygon.vertices),
            Vector((0.0, 0.0, 0.0)),
        ) / len(polygon.vertices)
        local = Vector((center.x, center.y)) - frame.anchor
        in_garden_zone = (
            GARDEN_BOTTOM_M - 0.2 <= center.z <= GARDEN_TOP_M + 0.2
            and abs(local.dot(frame.tangent)) <= GARDEN_WIDTH_M / 2.0 + 0.3
            and -GARDEN_CUT_DEPTH_M - 0.3 <= local.dot(frame.outward) <= 0.8
        )
        polygon.material_index = 1 if in_garden_zone else 0
        polygon.use_smooth = abs(polygon.normal.z) < 0.25 and not in_garden_zone
    while mass.data.uv_layers:
        mass.data.uv_layers.remove(mass.data.uv_layers[0])
    mass.data.update(calc_edges=True)
    mass["garden_void_integrated_boolean"] = True
    mass["garden_bottom_m_demo"] = GARDEN_BOTTOM_M
    mass["garden_top_m_demo"] = GARDEN_TOP_M
    mass["garden_level_count_demo"] = 6


def edge_basis(
    start: Vector, end: Vector
) -> tuple[Vector, Vector, Vector, float]:
    tangent_2d = (end - start).normalized()
    outward_2d = Vector((tangent_2d.y, -tangent_2d.x))
    tangent = Vector((tangent_2d.x, tangent_2d.y, 0.0))
    outward = Vector((outward_2d.x, outward_2d.y, 0.0))
    vertical = Vector((0.0, 0.0, 1.0))
    return tangent, outward, vertical, (end - start).length


def add_edge_band(
    accumulator: MeshAccumulator,
    start: Vector,
    end: Vector,
    elevation: float,
    *,
    thickness: float,
    depth: float,
) -> None:
    tangent, outward, vertical, length = edge_basis(start, end)
    midpoint = (start + end) * 0.5
    center = Vector(
        (
            midpoint.x - outward.x * (depth / 2.0 - FACADE_DETAIL_PROJECTION_M),
            midpoint.y - outward.y * (depth / 2.0 - FACADE_DETAIL_PROJECTION_M),
            elevation,
        )
    )
    accumulator.add_box(center, (tangent, outward, vertical), (length, depth, thickness))


def add_vertical_segment(
    accumulator: MeshAccumulator,
    point: Vector,
    tangent_2d: Vector,
    start_z: float,
    end_z: float,
    *,
    width: float,
    depth: float,
) -> None:
    if end_z - start_z <= 0.2:
        return
    outward_2d = Vector((tangent_2d.y, -tangent_2d.x))
    tangent = Vector((tangent_2d.x, tangent_2d.y, 0.0))
    outward = Vector((outward_2d.x, outward_2d.y, 0.0))
    vertical = Vector((0.0, 0.0, 1.0))
    center = Vector(
        (
            point.x - outward.x * (depth / 2.0 - FACADE_DETAIL_PROJECTION_M),
            point.y - outward.y * (depth / 2.0 - FACADE_DETAIL_PROJECTION_M),
            (start_z + end_z) / 2.0,
        )
    )
    accumulator.add_box(
        center,
        (tangent, outward, vertical),
        (width, depth, end_z - start_z),
    )


def build_facade_details(
    feature: Footprint,
    other: Footprint,
    spec: LodSpec,
    material: bpy.types.Material,
    parent: bpy.types.Object,
    frame: GardenFrame,
) -> bpy.types.Object:
    accumulator = MeshAccumulator()
    is_city = feature.feature_id == CITY_FEATURE_ID
    edges = outer_edges(feature, other)
    band_thickness = 0.18 if is_city else 0.115
    band_depth = 0.22 if is_city else 0.15

    for band_index in range(1, REFERENCE_BAND_COUNT + 1, spec.band_stride):
        elevation = band_index * REFERENCE_BAND_HEIGHT_M
        for start_tuple, end_tuple in edges:
            start = Vector(start_tuple)
            end = Vector(end_tuple)
            minimum_top = min(
                crown_height_at(feature, start_tuple),
                crown_height_at(feature, end_tuple),
            )
            if elevation + band_thickness / 2.0 >= minimum_top - 0.05:
                continue
            if (
                is_city
                and GARDEN_BOTTOM_M <= elevation <= GARDEN_TOP_M
                and segment_intersects_garden(start, end, frame)
            ):
                continue
            add_edge_band(
                accumulator,
                start,
                end,
                elevation,
                thickness=band_thickness,
                depth=band_depth,
            )

    target_spacing = 3.7 if is_city else 5.7
    vertical_stride = (
        spec.city_vertical_stride if is_city else spec.river_vertical_stride
    )
    for edge_index, (start_tuple, end_tuple) in enumerate(edges):
        start = Vector(start_tuple)
        end = Vector(end_tuple)
        segment = end - start
        divisions = max(1, math.ceil(segment.length / target_spacing))
        tangent = segment.normalized()
        garden_edge = is_city and segment_intersects_garden(start, end, frame)
        for sample_index in range(divisions + 1):
            global_index = edge_index * 32 + sample_index
            if global_index % vertical_stride != 0 and sample_index not in (0, divisions):
                continue
            progress = sample_index / divisions
            point = start.lerp(end, progress)
            point_tuple = (point.x, point.y)
            top = crown_height_at(feature, point_tuple) - 0.08
            within_opening = (
                garden_edge
                and abs((point - frame.anchor).dot(frame.tangent))
                <= GARDEN_WIDTH_M / 2.0
            )
            width = 0.16 if is_city else 0.095
            depth = 0.22 if is_city else 0.14
            if within_opening:
                add_vertical_segment(
                    accumulator,
                    point,
                    tangent,
                    0.08,
                    GARDEN_BOTTOM_M - 0.1,
                    width=width,
                    depth=depth,
                )
                add_vertical_segment(
                    accumulator,
                    point,
                    tangent,
                    GARDEN_TOP_M + 0.1,
                    top,
                    width=width,
                    depth=depth,
                )
            else:
                add_vertical_segment(
                    accumulator,
                    point,
                    tangent,
                    0.08,
                    top,
                    width=width,
                    depth=depth,
                )

    role = "CITY_STAINLESS_GRID" if is_city else "RIVER_ALUMINUM_BANDS"
    object_ = accumulator_object(
        f"VMC_TOWER_FACADE_{role}_LOD{spec.level}",
        accumulator,
        material,
        parent,
        surface="city-glass-stainless-grid" if is_city else "river-reflective-glass-aluminum",
    )
    object_["reference_band_design_count"] = REFERENCE_BAND_COUNT
    object_["lod_band_stride"] = spec.band_stride
    object_["outer_face_follows_gcba_envelope"] = True
    return object_


def build_interlock_spine(
    city: Footprint,
    river: Footprint,
    material: bpy.types.Material,
    parent: bpy.types.Object,
    spec: LodSpec,
) -> bpy.types.Object:
    accumulator = MeshAccumulator()
    for edge_index, (start_tuple, end_tuple) in enumerate(shared_edges(city, river)):
        if edge_index % max(1, spec.level + 1) != 0:
            continue
        start = Vector(start_tuple)
        end = Vector(end_tuple)
        tangent, outward, vertical, length = edge_basis(start, end)
        midpoint = (start + end) * 0.5
        height = min(crown_base(city), crown_base(river)) - 0.2
        accumulator.add_box(
            Vector((midpoint.x, midpoint.y, height / 2.0)),
            (tangent, outward, vertical),
            (length + 0.06, 0.28, height),
        )
    object_ = accumulator_object(
        f"VMC_TOWER_INTERLOCK_SPINE_LOD{spec.level}",
        accumulator,
        material,
        parent,
        surface="shared-interlock-spine-demo",
    )
    object_["inside_union_footprints"] = True
    return object_


def build_garden(
    city: Footprint,
    frame: GardenFrame,
    spec: LodSpec,
    materials: dict[str, bpy.types.Material],
    parent: bpy.types.Object,
) -> bpy.types.Object:
    group = create_group(f"VMC_TOWER_GARDEN_26_31_DEMO_LOD{spec.level}", parent)
    group["semantic_role"] = "winter-garden-recess"
    group["placement"] = "DEMO / NO VERIFICADO"
    group["six_level_public_reference"] = True
    group["proxy_vegetation_species_claim"] = False

    tangent_3d = Vector((frame.tangent.x, frame.tangent.y, 0.0))
    outward_3d = Vector((frame.outward.x, frame.outward.y, 0.0))
    vertical = Vector((0.0, 0.0, 1.0))

    recess = MeshAccumulator()
    back_plan = frame.anchor - frame.outward * GARDEN_BACK_RECESS_M
    recess.add_box(
        Vector(
            (
                back_plan.x,
                back_plan.y,
                (GARDEN_BOTTOM_M + GARDEN_TOP_M) / 2.0,
            )
        ),
        (tangent_3d, outward_3d, vertical),
        (GARDEN_WIDTH_M - 0.7, 0.28, GARDEN_TOP_M - GARDEN_BOTTOM_M - 0.3),
    )
    accumulator_object(
        f"VMC_TOWER_GARDEN_RECESS_BACK_LOD{spec.level}",
        recess,
        materials["garden_recess"],
        group,
        surface="garden-integrated-back-wall",
    )

    floors = MeshAccumulator()
    floor_pitch = (GARDEN_TOP_M - GARDEN_BOTTOM_M) / 6.0
    floor_plan = frame.anchor - frame.outward * (
        (GARDEN_FRONT_RECESS_M + GARDEN_BACK_RECESS_M) / 2.0
    )
    for level in range(7):
        elevation = GARDEN_BOTTOM_M + floor_pitch * level
        floors.add_box(
            Vector((floor_plan.x, floor_plan.y, elevation)),
            (tangent_3d, outward_3d, vertical),
            (
                GARDEN_WIDTH_M - 0.9,
                GARDEN_BACK_RECESS_M - GARDEN_FRONT_RECESS_M - 0.35,
                0.075,
            ),
        )
    accumulator_object(
        f"VMC_TOWER_GARDEN_SIX_LEVEL_SHELVES_LOD{spec.level}",
        floors,
        materials["garden_floor"],
        group,
        surface="garden-contained-six-level-shelves",
    )

    frame_accumulator = MeshAccumulator()
    opening_center = frame.anchor - frame.outward * GARDEN_FRONT_RECESS_M
    for local_u in (-GARDEN_WIDTH_M / 2.0, GARDEN_WIDTH_M / 2.0):
        plan = opening_center + frame.tangent * local_u
        frame_accumulator.add_box(
            Vector((plan.x, plan.y, (GARDEN_BOTTOM_M + GARDEN_TOP_M) / 2.0)),
            (tangent_3d, outward_3d, vertical),
            (0.2, 0.14, GARDEN_TOP_M - GARDEN_BOTTOM_M),
        )
    for elevation in (GARDEN_BOTTOM_M, GARDEN_TOP_M):
        frame_accumulator.add_box(
            Vector((opening_center.x, opening_center.y, elevation)),
            (tangent_3d, outward_3d, vertical),
            (GARDEN_WIDTH_M, 0.14, 0.2),
        )
    accumulator_object(
        f"VMC_TOWER_GARDEN_INTEGRATED_FRAME_LOD{spec.level}",
        frame_accumulator,
        materials["stainless"],
        group,
        surface="garden-integrated-opening-frame",
    )

    trunks = MeshAccumulator()
    canopies = MeshAccumulator()
    for plant_index in range(spec.garden_plants):
        level = plant_index % 6
        column = plant_index // 6
        columns = max(1, math.ceil(spec.garden_plants / 6))
        u = -GARDEN_WIDTH_M * 0.34 + (
            (column + 0.5) / columns
        ) * GARDEN_WIDTH_M * 0.68
        depth = GARDEN_FRONT_RECESS_M + 0.72 + ((plant_index * 7) % 5) * 0.72
        floor_z = GARDEN_BOTTOM_M + floor_pitch * level + 0.16
        plan = frame.anchor + frame.tangent * u - frame.outward * depth
        trunk_height = min(1.7, floor_pitch * 0.42)
        trunks.add_vertical_cylinder(
            Vector((plan.x, plan.y, floor_z + trunk_height / 2.0)),
            0.09,
            trunk_height,
            max(5, spec.canopy_segments),
        )
        canopies.add_ellipsoid(
            Vector((plan.x, plan.y, floor_z + 2.45)),
            (0.72, 0.58, min(1.05, floor_pitch * 0.25)),
            spec.canopy_segments,
            spec.canopy_rings,
        )
    accumulator_object(
        f"VMC_TOWER_GARDEN_TRUNKS_PROXY_LOD{spec.level}",
        trunks,
        materials["trunk"],
        group,
        surface="contained-vegetation-proxy-trunks",
    )
    accumulator_object(
        f"VMC_TOWER_GARDEN_CANOPIES_PROXY_LOD{spec.level}",
        canopies,
        materials["foliage"],
        group,
        surface="contained-vegetation-proxy-canopies",
    )
    return group


def add_sign_stroke(
    accumulator: MeshAccumulator,
    frame: GardenFrame,
    center_u: float,
    base_z: float,
    start: tuple[float, float],
    end: tuple[float, float],
    width: float,
) -> None:
    du = end[0] - start[0]
    dz = end[1] - start[1]
    length = math.hypot(du, dz)
    tangent = Vector((frame.tangent.x, frame.tangent.y, 0.0))
    outward = Vector((frame.outward.x, frame.outward.y, 0.0))
    vertical = Vector((0.0, 0.0, 1.0))
    axis_line = tangent * (du / length) + vertical * (dz / length)
    axis_width = tangent * (-dz / length) + vertical * (du / length)
    midpoint_u = center_u + (start[0] + end[0]) / 2.0
    midpoint_z = base_z + (start[1] + end[1]) / 2.0
    center_plan = frame.anchor + frame.tangent * midpoint_u + frame.outward * 0.11
    accumulator.add_box(
        Vector((center_plan.x, center_plan.y, midpoint_z)),
        (axis_line, axis_width, outward),
        (length, width, 0.18),
    )


def build_generic_ypf_sign(
    frame: GardenFrame,
    spec: LodSpec,
    material: bpy.types.Material,
    parent: bpy.types.Object,
) -> bpy.types.Object:
    group = create_group(f"VMC_TOWER_SIGN_YPF_DEMO_LOD{spec.level}", parent)
    group["semantic_role"] = "facade-lettering"
    group["lettering_method"] = "project-authored generic block strokes"
    group["official_logo_asset"] = False
    group["bitmap_or_svg_embedded"] = False
    group["identity_exact"] = False
    group["placement"] = "DEMO / NO VERIFICADO upper city-facing skin"
    group["public_reference_context"] = PUBLIC_REFERENCE_URLS[3]

    accumulator = MeshAccumulator()
    center_u = -3.65
    base_z = 146.0
    width = 0.3
    strokes = (
        ((0.0, 3.2), (1.0, 1.85)),
        ((2.0, 3.2), (1.0, 1.85)),
        ((1.0, 1.85), (1.0, 0.0)),
        ((2.75, 0.0), (2.75, 3.2)),
        ((2.75, 3.2), (4.55, 3.2)),
        ((2.75, 1.75), (4.35, 1.75)),
        ((4.45, 1.75), (4.45, 3.2)),
        ((5.35, 0.0), (5.35, 3.2)),
        ((5.35, 3.2), (7.25, 3.2)),
        ((5.35, 1.72), (6.95, 1.72)),
    )
    for start, end in strokes:
        add_sign_stroke(accumulator, frame, center_u, base_z, start, end, width)
    mesh = accumulator_object(
        f"VMC_TOWER_SIGN_GENERIC_BLOCK_LETTERS_LOD{spec.level}",
        accumulator,
        material,
        group,
        surface="generic-lettering-geometry-demo",
    )
    mesh["reads"] = "YPF"
    mesh["trademark_authorization"] = "not provided"
    return group


def configure_root_metadata(
    root: bpy.types.Object,
    spec: LodSpec,
    origin: tuple[float, float],
) -> None:
    root["asset_id"] = f"{ASSET_STEM}_LOD{spec.level}"
    root["asset_family"] = ASSET_STEM
    root["lod"] = spec.level
    root["classification"] = CLASSIFICATION
    root["source_dataset"] = "GCBA Tejido Urbano"
    root["source_extract"] = str(SOURCE_DATA.relative_to(REPO_ROOT))
    root["source_extract_sha256"] = SOURCE_DATA_SHA256
    root["source_crs"] = "EPSG:4326"
    root["projected_crs"] = "EPSG:32721"
    root["local_origin_easting_m"] = origin[0]
    root["local_origin_northing_m"] = origin[1]
    root["license"] = "CC-BY-2.5-AR"
    root["license_url"] = "https://creativecommons.org/licenses/by/2.5/ar/"
    root["gcba_feature_1841514_height_m"] = 142.6
    root["gcba_feature_1841515_height_m"] = 159.5
    root["reference_band_design_count"] = REFERENCE_BAND_COUNT
    root["facade_band_stride"] = spec.band_stride
    root["surrounding_buildings_included"] = False
    root["photographs_embedded"] = False
    root["private_reference_embedded"] = False
    root["official_logo_embedded"] = False
    root["public_reference_urls"] = " | ".join(PUBLIC_REFERENCE_URLS)
    root["no_gcba_endorsement"] = True
    root["runtime_approved"] = False


def build_asset(
    footprints: Sequence[Footprint],
    origin: tuple[float, float],
    spec: LodSpec,
    materials: dict[str, bpy.types.Material],
) -> tuple[bpy.types.Object, GardenFrame]:
    root = create_group(f"{ASSET_STEM}_LOD{spec.level}", None)
    root.empty_display_size = 2.0
    configure_root_metadata(root, spec, origin)
    envelope_group = create_group(
        f"VMC_TOWER_OFFICIAL_GCBA_ENVELOPES_LOD{spec.level}", root
    )
    envelope_group["semantic_role"] = "official-footprint-height-envelope"

    by_id = {feature.feature_id: feature for feature in footprints}
    city = by_id[CITY_FEATURE_ID]
    river = by_id[RIVER_FEATURE_ID]
    frame = garden_frame(city)

    for feature in footprints:
        is_city = feature.feature_id == CITY_FEATURE_ID
        material = materials["city_glass" if is_city else "river_glass"]
        body_vertices, body_faces = prism_geometry(
            feature.points, 0.0, crown_base(feature)
        )
        body = mesh_object(
            f"VMC_TOWER_GCBA_{feature.feature_id}_BODY_LOD{spec.level}",
            body_vertices,
            body_faces,
            material,
            envelope_group,
            surface="exact-gcba-footprint-body",
            feature=feature,
        )
        if is_city:
            apply_garden_cut(body, feature, frame, materials["garden_recess"])
        else:
            for polygon in body.data.polygons:
                polygon.use_smooth = abs(polygon.normal.z) < 0.25

        crown_vertices, crown_faces = crown_geometry(feature)
        crown = mesh_object(
            f"VMC_TOWER_GCBA_{feature.feature_id}_OPPOSED_CROWN_DEMO_LOD{spec.level}",
            crown_vertices,
            crown_faces,
            material,
            envelope_group,
            surface="exact-gcba-footprint-opposed-crown-demo",
            feature=feature,
        )
        for polygon in crown.data.polygons:
            polygon.use_smooth = abs(polygon.normal.z) < 0.25
        crown["maximum_height_preserved"] = True
        crown["crown_geometry"] = "DEMO / NO VERIFICADO smoothstep opposed slope"

    facade_group = create_group(f"VMC_TOWER_FACADE_SYSTEMS_LOD{spec.level}", root)
    facade_group["semantic_role"] = "coherent-two-volume-curtain-wall"
    build_facade_details(
        city,
        river,
        spec,
        materials["stainless"],
        facade_group,
        frame,
    )
    build_facade_details(
        river,
        city,
        spec,
        materials["aluminum"],
        facade_group,
        frame,
    )
    build_interlock_spine(city, river, materials["seam"], facade_group, spec)
    build_garden(city, frame, spec, materials, root)
    build_generic_ypf_sign(frame, spec, materials["sign"], root)
    return root, frame


def descendants(root: bpy.types.Object) -> list[bpy.types.Object]:
    output = [root]
    for child in root.children:
        output.extend(descendants(child))
    return output


def select_objects(objects: Iterable[bpy.types.Object]) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    selected = list(objects)
    for object_ in selected:
        object_.select_set(True)
    if selected:
        bpy.context.view_layer.objects.active = selected[0]


def export_raw_glb(root: bpy.types.Object, spec: LodSpec) -> Path:
    output = RAW_EXPORT_DIR / f"{ASSET_STEM}_LOD{spec.level}.raw.glb"
    select_objects(descendants(root))
    bpy.ops.export_scene.gltf(
        filepath=str(output),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_normals=True,
        export_materials="EXPORT",
        export_extras=True,
        export_cameras=False,
        export_lights=False,
    )
    return output


def point_at(object_: bpy.types.Object, target: tuple[float, float, float]) -> None:
    direction = Vector(target) - object_.location
    object_.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def configure_preview_scene(
    materials: dict[str, bpy.types.Material],
) -> dict[str, bpy.types.Object]:
    scene = bpy.context.scene
    try:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1400
    scene.render.resolution_y = 1000
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = False
    scene.render.use_border = False
    scene.render.use_crop_to_border = False
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    scene.view_settings.exposure = 0.62

    bpy.ops.mesh.primitive_plane_add(size=560.0, location=(0.0, 0.0, -0.22))
    ground = bpy.context.active_object
    ground.name = "PREVIEW_GROUND_ONLY_NO_SURROUNDING_BUILDINGS"
    ground.data.materials.append(materials["ground"])

    bpy.ops.object.camera_add(location=(-220.0, -210.0, 105.0))
    camera = bpy.context.active_object
    camera.name = "PREVIEW_CAMERA_FIXED_NOT_EXPORTED"
    camera.data.clip_start = 0.1
    camera.data.clip_end = 1_200.0
    camera.data.lens = 52.0
    camera.data.sensor_width = 36.0
    camera.data.dof.use_dof = False
    scene.camera = camera

    bpy.ops.object.light_add(type="SUN", location=(-120.0, -150.0, 220.0))
    sun = bpy.context.active_object
    sun.name = "PREVIEW_SUN_FIXED_NOT_EXPORTED"
    sun.data.energy = 3.15
    sun.data.angle = math.radians(4.5)
    sun.rotation_euler = (
        math.radians(25.0),
        math.radians(-18.0),
        math.radians(-34.0),
    )

    bpy.ops.object.light_add(type="AREA", location=(-145.0, -100.0, 150.0))
    key = bpy.context.active_object
    key.name = "PREVIEW_KEY_FIXED_NOT_EXPORTED"
    key.data.energy = 1_850.0
    key.data.shape = "DISK"
    key.data.size = 90.0
    point_at(key, (0.0, 0.0, 82.0))

    bpy.ops.object.light_add(type="AREA", location=(125.0, 95.0, 135.0))
    fill = bpy.context.active_object
    fill.name = "PREVIEW_FILL_FIXED_NOT_EXPORTED"
    fill.data.energy = 1_350.0
    fill.data.shape = "DISK"
    fill.data.size = 80.0
    point_at(fill, (0.0, 0.0, 78.0))

    world = scene.world or bpy.data.worlds.new("VMC_TOWER_PBR_PREVIEW_WORLD")
    scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    if background:
        background.inputs["Color"].default_value = (0.12, 0.19, 0.235, 1.0)
        background.inputs["Strength"].default_value = 0.7
    return {
        "camera": camera,
        "ground": ground,
        "sun": sun,
        "key": key,
        "fill": fill,
    }


def river_view_frame(feature: Footprint) -> GardenFrame:
    centroid = Vector(polygon_centroid(feature.points))
    anchor = Vector(max(feature.points, key=lambda point: point[0]))
    outward = (anchor - centroid).normalized()
    tangent = Vector((-outward.y, outward.x))
    return GardenFrame(anchor, outward, tangent, math.atan2(tangent.y, tangent.x))


def render_previews(
    rig: dict[str, bpy.types.Object],
    footprints: Sequence[Footprint],
    city_frame: GardenFrame,
    clay_material: bpy.types.Material,
    *,
    control_only: bool = False,
) -> None:
    scene = bpy.context.scene
    camera = rig["camera"]
    by_id = {feature.feature_id: feature for feature in footprints}
    city = by_id[CITY_FEATURE_ID]
    river = by_id[RIVER_FEATURE_ID]
    river_frame = river_view_frame(river)
    city_center = Vector(polygon_centroid(city.points))
    river_center = Vector(polygon_centroid(river.points))

    city_location_2d = city_frame.anchor + city_frame.outward * 360.0 + city_frame.tangent * 68.0
    river_location_2d = river_frame.anchor + river_frame.outward * 350.0 - river_frame.tangent * 58.0
    views = (
        (
            "LOD0_PBR_CITY",
            (city_location_2d.x, city_location_2d.y, 91.0),
            (city_center.x, city_center.y, 79.0),
            50.0,
            False,
        ),
        (
            "LOD0_PBR_RIVER",
            (river_location_2d.x, river_location_2d.y, 94.0),
            (river_center.x, river_center.y, 78.0),
            50.0,
            False,
        ),
        (
            "LOD0_PBR_PERSPECTIVE",
            (0.0, -380.0, 128.0),
            (0.0, 0.0, 78.0),
            48.0,
            False,
        ),
        (
            "LOD0_CLAY_CONTROL",
            (0.0, -380.0, 128.0),
            (0.0, 0.0, 78.0),
            48.0,
            True,
        ),
    )
    requested_label = os.environ.get("VMC_GCBA_PBR_PREVIEW_LABEL")
    if requested_label:
        views = tuple(view for view in views if view[0] == requested_label)
        if not views:
            raise ValueError(f"Unknown preview label: {requested_label}")
    elif control_only:
        views = views[:1]
    view_layer = scene.view_layers[0]
    for label, location, target, lens, clay in views:
        camera.location = location
        camera.data.lens = lens
        point_at(camera, target)
        view_layer.material_override = clay_material if clay else None
        scene.render.filepath = str(PREVIEW_DIR / f"{ASSET_STEM}_{label}.png")
        bpy.ops.render.render(write_still=True)
    view_layer.material_override = None


def configure_scene_metadata(origin: tuple[float, float], spec: LodSpec) -> None:
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene["asset_id"] = f"{ASSET_STEM}_LOD{spec.level}"
    scene["asset_family"] = ASSET_STEM
    scene["classification"] = CLASSIFICATION
    scene["source_script"] = str(SCRIPT_PATH.relative_to(REPO_ROOT))
    scene["source_extract"] = str(SOURCE_DATA.relative_to(REPO_ROOT))
    scene["source_extract_sha256"] = SOURCE_DATA_SHA256
    scene["source_dataset"] = "GCBA Tejido Urbano"
    scene["source_license"] = "CC-BY-2.5-AR"
    scene["source_license_url"] = "https://creativecommons.org/licenses/by/2.5/ar/"
    scene["projected_crs"] = "EPSG:32721"
    scene["local_origin_easting_m"] = origin[0]
    scene["local_origin_northing_m"] = origin[1]
    scene["reference_band_design_count"] = REFERENCE_BAND_COUNT
    scene["surrounding_buildings_included"] = False
    scene["official_logo_embedded"] = False
    scene["runtime_approved"] = False


def validate_geometry(
    root: bpy.types.Object,
    footprints: Sequence[Footprint],
    frame: GardenFrame,
    spec: LodSpec,
) -> None:
    bpy.context.view_layer.update()
    objects = descendants(root)
    for feature in footprints:
        body_name = f"VMC_TOWER_GCBA_{feature.feature_id}_BODY_LOD{spec.level}"
        crown_name = (
            f"VMC_TOWER_GCBA_{feature.feature_id}_OPPOSED_CROWN_DEMO_LOD{spec.level}"
        )
        body = bpy.data.objects.get(body_name)
        crown = bpy.data.objects.get(crown_name)
        if body is None or crown is None:
            raise ValueError(f"Missing official envelope objects for {feature.feature_id}")
        maximum_z = max(vertex.co.z for vertex in crown.data.vertices)
        if not math.isclose(maximum_z, feature.height_m, abs_tol=1e-5):
            raise ValueError(
                f"Feature {feature.feature_id} crown max {maximum_z} != {feature.height_m}"
            )
        for x, y in feature.points:
            if not any(
                math.isclose(vertex.co.x, x, abs_tol=1e-5)
                and math.isclose(vertex.co.y, y, abs_tol=1e-5)
                for vertex in crown.data.vertices
            ):
                raise ValueError(
                    f"Feature {feature.feature_id} lost exact source point {(x, y)}"
                )

    city_mass = bpy.data.objects.get(
        f"VMC_TOWER_GCBA_{CITY_FEATURE_ID}_BODY_LOD{spec.level}"
    )
    if city_mass is None or not city_mass.get("garden_void_integrated_boolean"):
        raise ValueError("Integrated winter-garden boolean is missing")
    sign_group = bpy.data.objects.get(f"VMC_TOWER_SIGN_YPF_DEMO_LOD{spec.level}")
    if sign_group is None or sign_group.get("official_logo_asset") is not False:
        raise ValueError("Generic semantic sign node is missing or misclassified")
    if any("SURROUND" in object_.name or "NEIGHBOR" in object_.name for object_ in objects):
        raise ValueError("Surrounding building geometry is forbidden in this candidate")

    garden_group = bpy.data.objects.get(
        f"VMC_TOWER_GARDEN_26_31_DEMO_LOD{spec.level}"
    )
    if garden_group is None:
        raise ValueError("Garden semantic group is missing")
    for object_ in descendants(garden_group):
        if object_.type != "MESH":
            continue
        for vertex in object_.data.vertices:
            point = object_.matrix_world @ vertex.co
            local = Vector((point.x, point.y)) - frame.anchor
            if local.dot(frame.outward) > 0.2:
                raise ValueError(f"Garden proxy protrudes outside facade: {object_.name}")
            if not (GARDEN_BOTTOM_M - 0.2 <= point.z <= GARDEN_TOP_M + 0.2):
                raise ValueError(f"Garden proxy exceeds vertical recess: {object_.name}")


def main() -> None:
    ensure_output_directories()
    footprints, origin = load_footprints()
    raw_outputs: list[Path] = []
    try:
        bpy.context.preferences.filepaths.save_version = 0
    except AttributeError:
        pass

    control_only = os.environ.get("VMC_GCBA_PBR_CONTROL_ONLY") == "1"
    specs = LOD_SPECS[:1] if control_only else LOD_SPECS
    for spec in specs:
        clear_scene()
        configure_scene_metadata(origin, spec)
        materials = build_materials()
        root, frame = build_asset(footprints, origin, spec, materials)
        validate_geometry(root, footprints, frame, spec)
        raw_outputs.append(export_raw_glb(root, spec))
        if spec.level == 0:
            if os.environ.get("VMC_GCBA_PBR_SKIP_PREVIEWS") != "1":
                rig = configure_preview_scene(materials)
                render_previews(
                    rig,
                    footprints,
                    frame,
                    materials["clay"],
                    control_only=control_only,
                )
            bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE_BLEND), compress=True)

    print(f"VMC GCBA PBR source: {SOURCE_BLEND}")
    for output in raw_outputs:
        print(f"VMC GCBA PBR raw GLB: {output}")
    print("Offline PBR candidate complete; optimization and runtime promotion remain separate.")


if __name__ == "__main__":
    main()
