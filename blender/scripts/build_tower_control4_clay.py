"""Build the isolated Control4 CLAY tower study in Blender.

Run from the repository root::

    blender --background --python blender/scripts/build_tower_control4_clay.py

Outputs are deliberately offline-only:

* ``blender/source/VMC_TOWER_CONTROL4_CLAY_03.blend``
* fixed-camera clay previews below ``blender/previews/``
* ``blender/exports/VMC_TOWER_CONTROL4_CLAY_03_validation.json``

The GCBA footprint extract is used only as a position, envelope and height
datum.  Both source footprints require explicitly labelled convexification /
planarization before they can serve the Control4 silhouette hypothesis.  The
two variable-section lofts, winter garden, crowns, base and pergola remain
original ``DEMO / NO VERIFICADO`` geometry.  No private photograph, blocked
model, trademark artwork or image texture is loaded or embedded.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

import bmesh
import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
ASSET_ID = "VMC_TOWER_CONTROL4_CLAY_03"
CLASSIFICATION = "CONTROL 4 CLAY ITERATION 3 / GCBA DATUM + DEMO / NO VERIFICADO"
SOURCE_BLEND = REPO_ROOT / f"blender/source/{ASSET_ID}.blend"
PREVIEW_DIR = REPO_ROOT / "blender/previews"
VALIDATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_validation.json"
DATUM_PATH = (
    REPO_ROOT
    / "references/public/gcba/tejido-urbano-torre-extract-epsg32721.geojson"
)
PUBLIC_REFERENCE_NOTICE = (
    REPO_ROOT / "references/public/torre-ypf/control4/ATTRIBUTION.md"
)

CITY_ID = 1_841_515
RIVER_ID = 1_841_514
CITY_HEIGHT_M = 159.5
RIVER_HEIGHT_M = 142.6
CITY_CROWN_BASE_M = 145.2
RIVER_CROWN_BASE_M = 134.8
LOBBY_TOP_M = 8.1
FLOOR_COUNT = 36
FLOOR_PITCH_M = RIVER_HEIGHT_M / FLOOR_COUNT
GARDEN_BOTTOM_M = 115.9
GARDEN_TOP_M = GARDEN_BOTTOM_M + FLOOR_PITCH_M * 6.0
GARDEN_DEPTH_M = 6.4
GARDEN_LEVELS = 6
SOURCE_URL = "https://data.buenosaires.gob.ar/es/dataset/tejido-urbano"
SOURCE_LICENSE = "CC-BY-2.5-AR"
SOURCE_ATTRIBUTION = (
    "Geometría base de huella y altura derivada de Tejido Urbano, GCBA, "
    "CC BY 2.5 AR. Control4 es una adaptación DEMO no verificada."
)

QA_CAMERA_SPECS = {
    "C4_CITY": ((-543.2, -31.3, 36.0), (31.0, 19.8, 20.0), 28.0),
    "C4_RIVER": ((541.4, -31.3, 4.1), (31.0, 19.8, 20.0), 28.0),
    "C4_OBLIQUE": ((-311.9, -50.4, -322.9), (31.0, 16.6, 20.0), 32.0),
    "C4_ELEVATED": ((-367.8, 139.4, 339.0), (31.0, 24.5, 20.0), 30.0),
}


@dataclass(frozen=True)
class Datum:
    feature_id: int
    smp: str
    height_m: float
    points: tuple[tuple[float, float], ...]
    centroid: tuple[float, float]
    bbox: tuple[float, float, float, float]


@dataclass(frozen=True)
class Section:
    z: float
    scale_x: float
    scale_y: float
    twist_deg: float
    shift_x: float
    shift_y: float


CITY_SECTIONS = (
    Section(LOBBY_TOP_M, 1.000, 1.000, 0.0, 0.0, 0.0),
    Section(32.0, 1.004, 1.005, -0.05, 0.05, -0.02),
    Section(64.0, 1.010, 1.002, 0.04, 0.12, -0.04),
    Section(96.0, 1.018, 1.006, 0.09, 0.24, -0.06),
    Section(GARDEN_BOTTOM_M, 1.022, 1.008, 0.12, 0.31, -0.08),
    Section(GARDEN_TOP_M, 1.035, 1.010, 0.16, 0.44, -0.10),
    Section(CITY_CROWN_BASE_M, 1.048, 1.012, 0.19, 0.58, -0.11),
)

RIVER_SECTIONS = (
    Section(LOBBY_TOP_M, 1.000, 1.000, 0.0, 0.0, 0.0),
    Section(32.0, 1.006, 1.004, 0.01, -0.05, 0.02),
    Section(64.0, 1.013, 1.006, 0.03, -0.12, 0.04),
    Section(96.0, 1.022, 1.007, 0.06, -0.21, 0.06),
    Section(120.0, 1.031, 1.008, 0.08, -0.32, 0.08),
    Section(RIVER_CROWN_BASE_M, 1.040, 1.010, 0.11, -0.44, 0.10),
)


class MeshBuilder:
    """Deterministic combined-mesh builder with per-face clay material IDs."""

    def __init__(self) -> None:
        self.vertices: list[tuple[float, float, float]] = []
        self.faces: list[tuple[int, ...]] = []
        self.material_indices: list[int] = []

    def add_face(self, indices: Sequence[int], material_index: int = 0) -> None:
        self.faces.append(tuple(indices))
        self.material_indices.append(material_index)

    def add_box(
        self,
        center: Vector,
        axes: tuple[Vector, Vector, Vector],
        dimensions: tuple[float, float, float],
        material_index: int = 0,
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
        for face in (
            (0, 3, 2, 1),
            (4, 5, 6, 7),
            (0, 1, 5, 4),
            (1, 2, 6, 5),
            (2, 3, 7, 6),
            (3, 0, 4, 7),
        ):
            self.add_face(tuple(start + index for index in face), material_index)

    def add_prism(
        self,
        profile: Sequence[tuple[float, float]],
        bottom: float,
        top: float,
        material_index: int = 0,
    ) -> None:
        start = len(self.vertices)
        count = len(profile)
        self.vertices.extend((x, y, bottom) for x, y in profile)
        self.vertices.extend((x, y, top) for x, y in profile)
        self.add_face(tuple(start + i for i in reversed(range(count))), material_index)
        self.add_face(tuple(start + count + i for i in range(count)), material_index)
        for index in range(count):
            following = (index + 1) % count
            self.add_face(
                (
                    start + index,
                    start + following,
                    start + count + following,
                    start + count + index,
                ),
                material_index,
            )

    def add_vertical_cylinder(
        self,
        center: Vector,
        radius: float,
        height: float,
        segments: int,
        material_index: int = 0,
    ) -> None:
        start = len(self.vertices)
        for elevation in (center.z - height / 2.0, center.z + height / 2.0):
            for index in range(segments):
                angle = math.tau * index / segments
                self.vertices.append(
                    (
                        center.x + math.cos(angle) * radius,
                        center.y + math.sin(angle) * radius,
                        elevation,
                    )
                )
        self.add_face(tuple(start + i for i in reversed(range(segments))), material_index)
        self.add_face(
            tuple(start + segments + i for i in range(segments)), material_index
        )
        for index in range(segments):
            following = (index + 1) % segments
            self.add_face(
                (
                    start + index,
                    start + following,
                    start + segments + following,
                    start + segments + index,
                ),
                material_index,
            )

    def add_beam_between(
        self,
        start: Vector,
        end: Vector,
        width: float,
        depth: float,
        material_index: int = 0,
        radial_origin: Vector | None = None,
    ) -> None:
        axis = end - start
        if axis.length < 0.05:
            return
        vertical_axis = axis.normalized()
        midpoint = (start + end) * 0.5
        origin = radial_origin or Vector((0.0, 0.0, midpoint.z))
        radial = Vector((midpoint.x - origin.x, midpoint.y - origin.y, 0.0))
        if radial.length < 1e-5:
            radial = Vector((1.0, 0.0, 0.0))
        outward = radial - vertical_axis * radial.dot(vertical_axis)
        if outward.length < 1e-5:
            outward = Vector((1.0, 0.0, 0.0))
        outward.normalize()
        tangent = outward.cross(vertical_axis).normalized()
        self.add_box(
            midpoint,
            (tangent, outward, vertical_axis),
            (width, depth, axis.length),
            material_index,
        )


def polygon_area(points: Sequence[tuple[float, float]]) -> float:
    return 0.5 * sum(
        x0 * y1 - x1 * y0
        for (x0, y0), (x1, y1) in zip(
            points, (*points[1:], points[0]), strict=True
        )
    )


def polygon_centroid(points: Sequence[tuple[float, float]]) -> tuple[float, float]:
    area_twice = 2.0 * polygon_area(points)
    if abs(area_twice) < 1e-8:
        return (
            sum(point[0] for point in points) / len(points),
            sum(point[1] for point in points) / len(points),
        )
    factor_x = 0.0
    factor_y = 0.0
    for (x0, y0), (x1, y1) in zip(
        points, (*points[1:], points[0]), strict=True
    ):
        cross = x0 * y1 - x1 * y0
        factor_x += (x0 + x1) * cross
        factor_y += (y0 + y1) * cross
    return factor_x / (3.0 * area_twice), factor_y / (3.0 * area_twice)


def load_datums() -> tuple[dict[int, Datum], dict[str, object], str]:
    raw = DATUM_PATH.read_bytes()
    payload = json.loads(raw.decode("utf-8"))
    if payload.get("crs", {}).get("properties", {}).get("name") != "EPSG:32721":
        raise ValueError("Control4 requires the reviewed EPSG:32721 GCBA extract")
    origin = payload["vmc_local_origin"]
    origin_xy = (float(origin["easting_m"]), float(origin["northing_m"]))
    datums: dict[int, Datum] = {}
    for feature in payload["features"]:
        feature_id = int(feature["id"])
        raw_points = feature["geometry"]["coordinates"][0]
        if raw_points[0] == raw_points[-1]:
            raw_points = raw_points[:-1]
        points = tuple(
            (float(x) - origin_xy[0], float(y) - origin_xy[1])
            for x, y in raw_points
        )
        centroid = polygon_centroid(points)
        datums[feature_id] = Datum(
            feature_id=feature_id,
            smp=str(feature["properties"]["smp"]),
            height_m=float(feature["properties"]["height_m"]),
            points=points,
            centroid=centroid,
            bbox=(
                min(point[0] for point in points),
                min(point[1] for point in points),
                max(point[0] for point in points),
                max(point[1] for point in points),
            ),
        )
    if set(datums) != {CITY_ID, RIVER_ID}:
        raise ValueError("The datum must contain exactly the two reviewed tower features")
    if not math.isclose(datums[CITY_ID].height_m, CITY_HEIGHT_M, abs_tol=1e-6):
        raise ValueError("City datum height changed")
    if not math.isclose(datums[RIVER_ID].height_m, RIVER_HEIGHT_M, abs_tol=1e-6):
        raise ValueError("River datum height changed")
    return datums, payload, hashlib.sha256(raw).hexdigest()


def city_urban_seed(datum: Datum) -> tuple[tuple[float, float], ...]:
    """Planarize the city datum into a compact urban-fronted body.

    The raw GCBA feature is a lens whose minimum-X extent is a point.  At the
    fixed C4_CITY camera that point split the winter garden across two returns
    and made the linear crown read as a gable.  Iteration 3 keeps the datum
    centroid plus X/Y envelope dimensions, but replaces that visible point by
    one minimum-X urban chord.  The opposite side uses beveled returns toward
    the overlap with RIVER.  This is an explicit ``DEMO / NO VERIFICADO``
    planarization, not a claim about survey geometry.

    The chord vertices at +/-11 m are deliberate aperture boundaries: after
    section scaling they retain a 52--55% continuous garden-to-front ratio.
    """
    width_x = datum.bbox[2] - datum.bbox[0]
    width_y = datum.bbox[3] - datum.bbox[1]
    urban_x = -width_x / 2.0
    contact_x = width_x / 2.0
    half_y = width_y / 2.0
    aperture_half = min(11.0, half_y * 0.545)

    points = [
        (urban_x, -half_y),
        (urban_x + width_x * 0.17, -half_y),
        (urban_x + width_x * 0.36, -half_y * 0.86),
        (contact_x - width_x * 0.08, -half_y * 0.58),
        (contact_x, 0.0),
        (contact_x - width_x * 0.08, half_y * 0.58),
        (urban_x + width_x * 0.36, half_y * 0.86),
        (urban_x + width_x * 0.17, half_y),
        (urban_x, half_y),
        (urban_x, half_y * 0.80),
        (urban_x, aperture_half),
        (urban_x, aperture_half / 2.0),
        (urban_x, 0.0),
        (urban_x, -aperture_half / 2.0),
        (urban_x, -aperture_half),
        (urban_x, -half_y * 0.80),
    ]
    centroid = polygon_centroid(points)
    centered = tuple((x - centroid[0], y - centroid[1]) for x, y in points)
    if polygon_area(centered) < 0.0:
        centered = tuple(reversed(centered))
    return centered


def river_compact_seed(datum: Datum) -> tuple[tuple[float, float], ...]:
    """Convexify the river datum into the shallow prow required by the gate.

    GCBA feature 1841514 is a concave half-ring because its inner chain is the
    contact with feature 1841515.  Extruding it alone recreates the rejected
    C/horseshoe.  Control4 therefore keeps its centroid, longitudinal extent
    and river maximum, but replaces that inner chain with a compact back plane.
    The public-gate chord and sagitta are explicit, auditable DEMO values.
    """
    chord_m = 37.6
    sagitta_m = 2.0
    half_chord = chord_m / 2.0
    maximum_x_local = datum.bbox[2] - datum.centroid[0]
    chord_x = maximum_x_local - sagitta_m
    back_x = datum.bbox[0] - datum.centroid[0] + 0.8
    points: list[tuple[float, float]] = [
        (back_x, -half_chord * 0.90),
        (chord_x, -half_chord),
    ]
    for sample in range(1, 18):
        progress = sample / 18.0
        y = -half_chord + chord_m * progress
        normalized_y = y / half_chord
        x = chord_x + sagitta_m * (1.0 - normalized_y * normalized_y)
        points.append((x, y))
    points.extend(((chord_x, half_chord), (back_x, half_chord * 0.90)))
    if polygon_area(points) < 0.0:
        points.reverse()
    return tuple(points)


def interpolate_section(sections: Sequence[Section], z: float) -> Section:
    if z <= sections[0].z:
        section = sections[0]
        return Section(z, section.scale_x, section.scale_y, section.twist_deg, section.shift_x, section.shift_y)
    if z >= sections[-1].z:
        section = sections[-1]
        return Section(z, section.scale_x, section.scale_y, section.twist_deg, section.shift_x, section.shift_y)
    for lower, upper in zip(sections, sections[1:]):
        if lower.z <= z <= upper.z:
            progress = (z - lower.z) / (upper.z - lower.z)
            mix = lambda a, b: a + (b - a) * progress
            return Section(
                z,
                mix(lower.scale_x, upper.scale_x),
                mix(lower.scale_y, upper.scale_y),
                mix(lower.twist_deg, upper.twist_deg),
                mix(lower.shift_x, upper.shift_x),
                mix(lower.shift_y, upper.shift_y),
            )
    raise AssertionError("Section interpolation fell through")


def transform_profile(
    seed: Sequence[tuple[float, float]],
    center: tuple[float, float],
    section: Section,
    base_rotation_deg: float,
) -> tuple[tuple[float, float], ...]:
    angle = math.radians(base_rotation_deg + section.twist_deg)
    cosine = math.cos(angle)
    sine = math.sin(angle)
    output = []
    for x, y in seed:
        scaled_x = x * section.scale_x
        scaled_y = y * section.scale_y
        output.append(
            (
                center[0]
                + section.shift_x
                + scaled_x * cosine
                - scaled_y * sine,
                center[1]
                + section.shift_y
                + scaled_x * sine
                + scaled_y * cosine,
            )
        )
    return tuple(output)


def city_profile(datums: dict[int, Datum], z: float) -> tuple[tuple[float, float], ...]:
    return transform_profile(
        city_urban_seed(datums[CITY_ID]),
        datums[CITY_ID].centroid,
        interpolate_section(CITY_SECTIONS, z),
        0.0,
    )


def river_profile(datums: dict[int, Datum], z: float) -> tuple[tuple[float, float], ...]:
    return transform_profile(
        river_compact_seed(datums[RIVER_ID]),
        datums[RIVER_ID].centroid,
        interpolate_section(RIVER_SECTIONS, z),
        0.0,
    )


def create_group(name: str, parent: bpy.types.Object | None) -> bpy.types.Object:
    group = bpy.data.objects.new(name, None)
    group.empty_display_type = "PLAIN_AXES"
    group.empty_display_size = 1.0
    group.parent = parent
    group["classification"] = CLASSIFICATION
    bpy.context.scene.collection.objects.link(group)
    return group


def make_clay_material(
    name: str, color: tuple[float, float, float, float], roughness: float
) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    diffuse = nodes.new("ShaderNodeBsdfDiffuse")
    diffuse.inputs["Color"].default_value = color
    diffuse.inputs["Roughness"].default_value = roughness
    material.node_tree.links.new(diffuse.outputs["BSDF"], output.inputs["Surface"])
    material.diffuse_color = color
    material["classification"] = CLASSIFICATION
    material["clay_only"] = True
    material["contains_texture"] = False
    return material


def build_materials() -> dict[str, bpy.types.Material]:
    return {
        "city": make_clay_material(
            "MAT_C4_CLAY_CITY_MASS", (0.64, 0.65, 0.65, 1.0), 0.58
        ),
        "river": make_clay_material(
            "MAT_C4_CLAY_RIVER_MASS", (0.36, 0.44, 0.50, 1.0), 0.54
        ),
        "slab": make_clay_material(
            "MAT_C4_CLAY_SLAB_EDGES", (0.78, 0.79, 0.77, 1.0), 0.66
        ),
        "rib": make_clay_material(
            "MAT_C4_CLAY_VERTICAL_RIBS", (0.70, 0.73, 0.74, 1.0), 0.59
        ),
        "recess": make_clay_material(
            "MAT_C4_CLAY_GARDEN_RECESS", (0.065, 0.075, 0.077, 1.0), 0.78
        ),
        "garden_floor": make_clay_material(
            "MAT_C4_CLAY_GARDEN_FLOORS", (0.70, 0.71, 0.68, 1.0), 0.72
        ),
        "lobby": make_clay_material(
            "MAT_C4_CLAY_LOBBY", (0.20, 0.235, 0.245, 1.0), 0.48
        ),
        "pergola": make_clay_material(
            "MAT_C4_CLAY_PERGOLA", (0.80, 0.79, 0.75, 1.0), 0.70
        ),
        "ground": make_clay_material(
            "MAT_C4_CLAY_GROUND_PREVIEW_ONLY", (0.14, 0.15, 0.15, 1.0), 0.90
        ),
    }


def assign_planar_uv(mesh: bpy.types.Mesh) -> None:
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for polygon in mesh.polygons:
        for loop_index in polygon.loop_indices:
            coordinate = mesh.vertices[mesh.loops[loop_index].vertex_index].co
            if abs(polygon.normal.z) > 0.7:
                uv_layer.data[loop_index].uv = (
                    coordinate.x * 0.035,
                    coordinate.y * 0.035,
                )
            else:
                uv_layer.data[loop_index].uv = (
                    (coordinate.x + coordinate.y) * 0.025,
                    coordinate.z * 0.035,
                )


def create_mesh_object(
    name: str,
    builder: MeshBuilder,
    materials: Sequence[bpy.types.Material],
    parent: bpy.types.Object,
    *,
    role: str,
    smooth_verticals: bool = False,
) -> bpy.types.Object:
    if not builder.faces:
        raise ValueError(f"Mesh builder for {name} is empty")
    mesh = bpy.data.meshes.new(f"{name}_MESH")
    mesh.from_pydata(builder.vertices, [], builder.faces)
    if mesh.validate(verbose=False):
        raise ValueError(f"Blender repaired invalid topology in {name}")
    mesh.update(calc_edges=True)
    normal_mesh = bmesh.new()
    normal_mesh.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(normal_mesh, faces=normal_mesh.faces)
    normal_mesh.to_mesh(mesh)
    normal_mesh.free()
    mesh.update(calc_edges=True)
    assign_planar_uv(mesh)
    object_ = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(object_)
    object_.parent = parent
    for material in materials:
        mesh.materials.append(material)
    for polygon, material_index in zip(
        mesh.polygons, builder.material_indices, strict=True
    ):
        polygon.material_index = material_index
        polygon.use_smooth = smooth_verticals and abs(polygon.normal.z) < 0.82
    object_["classification"] = CLASSIFICATION
    object_["vmc_role"] = role
    object_["runtime_candidate"] = False
    return object_


def add_loft_shell(
    profiles: Sequence[tuple[float, tuple[tuple[float, float], ...]]],
    *,
    opening_edges: Sequence[int] = (),
    opening_bottom: float | None = None,
    opening_top: float | None = None,
) -> tuple[MeshBuilder, dict[str, object]]:
    count = len(profiles[0][1])
    if any(len(profile) != count for _, profile in profiles):
        raise ValueError("All loft sections must preserve vertex correspondence")
    builder = MeshBuilder()
    for z, profile in profiles:
        builder.vertices.extend((x, y, z) for x, y in profile)
    builder.add_face(tuple(reversed(range(count))), 0)
    top_start = (len(profiles) - 1) * count
    builder.add_face(tuple(top_start + index for index in range(count)), 0)
    opening_set = set(opening_edges)
    opening_band_index: int | None = None
    for band_index, ((lower_z, _), (upper_z, _)) in enumerate(
        zip(profiles, profiles[1:])
    ):
        if (
            opening_bottom is not None
            and opening_top is not None
            and math.isclose(lower_z, opening_bottom, abs_tol=1e-5)
            and math.isclose(upper_z, opening_top, abs_tol=1e-5)
        ):
            opening_band_index = band_index
        for index in range(count):
            following = (index + 1) % count
            if band_index == opening_band_index and index in opening_set:
                continue
            lower_start = band_index * count
            upper_start = (band_index + 1) * count
            builder.add_face(
                (
                    lower_start + index,
                    lower_start + following,
                    upper_start + following,
                    upper_start + index,
                ),
                0,
            )

    cavity_meta: dict[str, object] = {"opening_edges": list(opening_edges)}
    if opening_edges:
        if opening_band_index is None:
            raise ValueError("Opening elevations must be explicit loft sections")
        ordered = list(opening_edges)
        if ordered != list(range(ordered[0], ordered[-1] + 1)):
            raise ValueError("Garden opening edges must be contiguous and non-wrapping")
        vertex_indices = [*ordered, ordered[-1] + 1]
        lower_z, lower_profile = profiles[opening_band_index]
        upper_z, upper_profile = profiles[opening_band_index + 1]
        lower_center = Vector(polygon_centroid(lower_profile))
        upper_center = Vector(polygon_centroid(upper_profile))
        back_lower_indices: list[int] = []
        back_upper_indices: list[int] = []
        for vertex_index in vertex_indices:
            actual_index = vertex_index % count
            lower_front = Vector(lower_profile[actual_index])
            upper_front = Vector(upper_profile[actual_index])
            lower_inward = (lower_center - lower_front).normalized()
            upper_inward = (upper_center - upper_front).normalized()
            back_lower_indices.append(len(builder.vertices))
            builder.vertices.append(
                (
                    lower_front.x + lower_inward.x * GARDEN_DEPTH_M,
                    lower_front.y + lower_inward.y * GARDEN_DEPTH_M,
                    lower_z,
                )
            )
            back_upper_indices.append(len(builder.vertices))
            builder.vertices.append(
                (
                    upper_front.x + upper_inward.x * GARDEN_DEPTH_M,
                    upper_front.y + upper_inward.y * GARDEN_DEPTH_M,
                    upper_z,
                )
            )
        lower_ring_start = opening_band_index * count
        upper_ring_start = (opening_band_index + 1) * count
        for item_index, edge_index in enumerate(ordered):
            following = (edge_index + 1) % count
            builder.add_face(
                (
                    back_lower_indices[item_index],
                    back_lower_indices[item_index + 1],
                    back_upper_indices[item_index + 1],
                    back_upper_indices[item_index],
                ),
                1,
            )
            builder.add_face(
                (
                    lower_ring_start + edge_index,
                    back_lower_indices[item_index],
                    back_lower_indices[item_index + 1],
                    lower_ring_start + following,
                ),
                1,
            )
            builder.add_face(
                (
                    upper_ring_start + edge_index,
                    upper_ring_start + following,
                    back_upper_indices[item_index + 1],
                    back_upper_indices[item_index],
                ),
                1,
            )
        first = ordered[0]
        last_following = (ordered[-1] + 1) % count
        builder.add_face(
            (
                lower_ring_start + first,
                upper_ring_start + first,
                back_upper_indices[0],
                back_lower_indices[0],
            ),
            1,
        )
        builder.add_face(
            (
                lower_ring_start + last_following,
                back_lower_indices[-1],
                back_upper_indices[-1],
                upper_ring_start + last_following,
            ),
            1,
        )
        cavity_meta.update(
            {
                "opening_bottom_m": lower_z,
                "opening_top_m": upper_z,
                "opening_depth_m_demo": GARDEN_DEPTH_M,
                "back_lower_indices": back_lower_indices,
                "back_upper_indices": back_upper_indices,
            }
        )
    return builder, cavity_meta


def crown_top_heights(
    top_profile: Sequence[tuple[float, float]],
    crown_base: float,
    maximum_height: float,
    high_toward_positive_x: bool,
) -> tuple[float, ...]:
    minimum_x = min(point[0] for point in top_profile)
    maximum_x = max(point[0] for point in top_profile)
    top_heights: list[float] = []
    for x, _ in top_profile:
        progress = (x - minimum_x) / max(maximum_x - minimum_x, 1e-6)
        if not high_toward_positive_x:
            progress = 1.0 - progress
        # Linear height over X makes every top vertex coplanar.  The first-cut
        # smoothstep + center fan produced the rejected dome/gable artifact.
        top_heights.append(
            crown_base + 0.65 + (maximum_height - crown_base - 0.65) * progress
        )
    return tuple(top_heights)


def add_crown_geometry(
    bottom_profile: Sequence[tuple[float, float]],
    top_profile: Sequence[tuple[float, float]],
    crown_base: float,
    maximum_height: float,
    high_toward_positive_x: bool,
) -> MeshBuilder:
    count = len(bottom_profile)
    builder = MeshBuilder()
    builder.vertices.extend((x, y, crown_base) for x, y in bottom_profile)
    top_heights = crown_top_heights(
        top_profile, crown_base, maximum_height, high_toward_positive_x
    )
    builder.vertices.extend(
        (point[0], point[1], elevation)
        for point, elevation in zip(top_profile, top_heights, strict=True)
    )
    builder.add_face(tuple(reversed(range(count))), 0)
    for index in range(count):
        following = (index + 1) % count
        builder.add_face(
            (index, following, count + following, count + index), 0
        )
    builder.add_face(tuple(count + index for index in range(count)), 1)
    return builder


def select_city_garden_edges(
    profile: Sequence[tuple[float, float]], center: tuple[float, float]
) -> tuple[int, ...]:
    projected_width = max(point[1] for point in profile) - min(
        point[1] for point in profile
    )
    target_half_width = projected_width * 0.535 / 2.0
    candidates = []
    for index, (start, end) in enumerate(
        zip(profile, (*profile[1:], profile[0]), strict=True)
    ):
        midpoint_x = (start[0] + end[0]) * 0.5
        midpoint_y = (start[1] + end[1]) * 0.5
        if (
            midpoint_x < center[0] - 8.0
            and abs(midpoint_y - center[1]) <= target_half_width
        ):
            candidates.append(index)
    if len(candidates) < 4:
        raise ValueError("City garden aperture is too narrow")
    if candidates != list(range(candidates[0], candidates[-1] + 1)):
        raise ValueError("City seed ordering produced a wrapping garden aperture")
    return tuple(candidates)


def scaled_profile(
    profile: Sequence[tuple[float, float]], factor: float
) -> tuple[tuple[float, float], ...]:
    center = polygon_centroid(profile)
    return tuple(
        (
            center[0] + (x - center[0]) * factor,
            center[1] + (y - center[1]) * factor,
        )
        for x, y in profile
    )


def build_floor_bands(
    profile_function,
    datums: dict[int, Datum],
    top: float,
    parent: bpy.types.Object,
    material: bpy.types.Material,
    role: str,
    *,
    opening_edges: Sequence[int] = (),
) -> bpy.types.Object:
    builder = MeshBuilder()
    band_elevations = [FLOOR_PITCH_M * index for index in range(1, FLOOR_COUNT + 1)]
    band_elevations = [
        elevation
        for elevation in band_elevations
        if LOBBY_TOP_M + 0.15 < elevation < top - 0.12
    ]
    for elevation in band_elevations:
        profile = scaled_profile(profile_function(datums, elevation), 1.012)
        if opening_edges and GARDEN_BOTTOM_M <= elevation <= GARDEN_TOP_M:
            center = Vector(polygon_centroid(profile))
            for index, (start, end) in enumerate(
                zip(profile, (*profile[1:], profile[0]), strict=True)
            ):
                if index in opening_edges:
                    continue
                add_edge_band_box(
                    builder,
                    Vector(start),
                    Vector(end),
                    center,
                    elevation,
                    material_index=0,
                )
        else:
            builder.add_prism(profile, elevation - 0.09, elevation + 0.09)
    object_ = create_mesh_object(
        f"{ASSET_ID}_{role}_36_BAND_PRESSURE",
        builder,
        (material,),
        parent,
        role=f"{role.lower()}-floor-slab-pressure",
    )
    object_["reference_band_count"] = FLOOR_COUNT
    object_["ordinary_pitch_m"] = FLOOR_PITCH_M
    object_["geometry_is_combined"] = True
    object_["garden_general_bands_clipped"] = bool(opening_edges)
    return object_


def add_edge_band_box(
    builder: MeshBuilder,
    start: Vector,
    end: Vector,
    profile_center: Vector,
    elevation: float,
    *,
    material_index: int,
) -> None:
    tangent_2d = (end - start).normalized()
    midpoint = (start + end) * 0.5
    radial_2d = (midpoint - profile_center).normalized()
    builder.add_box(
        Vector(
            (
                midpoint.x + radial_2d.x * 0.04,
                midpoint.y + radial_2d.y * 0.04,
                elevation,
            )
        ),
        (
            Vector((tangent_2d.x, tangent_2d.y, 0.0)),
            Vector((radial_2d.x, radial_2d.y, 0.0)),
            Vector((0.0, 0.0, 1.0)),
        ),
        ((end - start).length + 0.04, 0.24, 0.16),
        material_index,
    )


def build_crown_modulation(
    bottom_profile: Sequence[tuple[float, float]],
    top_profile: Sequence[tuple[float, float]],
    crown_base: float,
    maximum_height: float,
    high_toward_positive_x: bool,
    parent: bpy.types.Object,
    materials: dict[str, bpy.types.Material],
    role: str,
) -> bpy.types.Object:
    builder = MeshBuilder()
    heights = crown_top_heights(
        top_profile, crown_base, maximum_height, high_toward_positive_x
    )
    elevations = [
        FLOOR_PITCH_M * index
        for index in range(1, FLOOR_COUNT + 2)
        if crown_base + 0.1 < FLOOR_PITCH_M * index < maximum_height - 0.05
    ]
    count = len(bottom_profile)
    for elevation in elevations:
        for index in range(count):
            following = (index + 1) % count
            if elevation >= min(heights[index], heights[following]) - 0.08:
                continue
            start_progress = min(
                1.0,
                (elevation - crown_base) / max(heights[index] - crown_base, 0.1),
            )
            end_progress = min(
                1.0,
                (elevation - crown_base)
                / max(heights[following] - crown_base, 0.1),
            )
            start = Vector(bottom_profile[index]).lerp(
                Vector(top_profile[index]), start_progress
            )
            end = Vector(bottom_profile[following]).lerp(
                Vector(top_profile[following]), end_progress
            )
            center = Vector(polygon_centroid(bottom_profile)).lerp(
                Vector(polygon_centroid(top_profile)),
                (start_progress + end_progress) * 0.5,
            )
            add_edge_band_box(
                builder,
                start,
                end,
                center,
                elevation,
                material_index=0,
            )
    bottom_center = Vector((*polygon_centroid(bottom_profile), crown_base))
    for index in range(count):
        builder.add_beam_between(
            Vector((*bottom_profile[index], crown_base + 0.05)),
            Vector((*top_profile[index], heights[index] - 0.05)),
            width=0.11 if role == "CITY" else 0.08,
            depth=0.16 if role == "CITY" else 0.12,
            material_index=1,
            radial_origin=bottom_center,
        )
    object_ = create_mesh_object(
        f"{ASSET_ID}_{role}_CROWN_CONTINUOUS_MODULATION",
        builder,
        (materials["slab"], materials["rib"]),
        parent,
        role=f"{role.lower()}-crown-bands-ribs-following-planar-roof",
    )
    object_["roof_surface"] = "single coplanar ruled slope"
    object_["opposed_to_other_crown"] = True
    return object_


def build_vertical_ribs(
    profiles: Sequence[tuple[float, tuple[tuple[float, float], ...]]],
    parent: bpy.types.Object,
    material: bpy.types.Material,
    role: str,
    *,
    opening_edges: Sequence[int] = (),
) -> bpy.types.Object:
    builder = MeshBuilder()
    count = len(profiles[0][1])
    opening_vertices = set(opening_edges)
    if opening_edges:
        opening_vertices.add(opening_edges[-1] + 1)
    for vertex_index in range(count):
        for (lower_z, lower_profile), (upper_z, upper_profile) in zip(
            profiles, profiles[1:]
        ):
            if (
                vertex_index in opening_vertices
                and math.isclose(lower_z, GARDEN_BOTTOM_M, abs_tol=1e-5)
                and math.isclose(upper_z, GARDEN_TOP_M, abs_tol=1e-5)
            ):
                continue
            lower = Vector((*lower_profile[vertex_index], lower_z + 0.08))
            upper = Vector((*upper_profile[vertex_index], upper_z - 0.08))
            center = Vector((*polygon_centroid(lower_profile), (lower_z + upper_z) / 2.0))
            builder.add_beam_between(
                lower,
                upper,
                width=0.12 if role == "CITY" else 0.085,
                depth=0.18 if role == "CITY" else 0.13,
                radial_origin=center,
            )
    object_ = create_mesh_object(
        f"{ASSET_ID}_{role}_VERTICAL_MODULATION",
        builder,
        (material,),
        parent,
        role=f"{role.lower()}-distinct-vertical-modulation",
    )
    object_["modulation_family"] = "large urban bays" if role == "CITY" else "fine continuous river mullions"
    return object_


def build_winter_garden(
    datums: dict[int, Datum],
    opening_edges: Sequence[int],
    parent: bpy.types.Object,
    materials: dict[str, bpy.types.Material],
) -> bpy.types.Object:
    group = create_group(f"{ASSET_ID}_WINTER_GARDEN_6_LEVEL_VOID", parent)
    group["level_count"] = GARDEN_LEVELS
    group["bottom_m_demo"] = GARDEN_BOTTOM_M
    group["top_m_demo"] = GARDEN_TOP_M
    group["depth_m_demo"] = GARDEN_DEPTH_M
    group["physical_void_not_texture"] = True
    deck_builder = MeshBuilder()
    frame_builder = MeshBuilder()
    back_grid_builder = MeshBuilder()
    vertical = Vector((0.0, 0.0, 1.0))
    for level in range(GARDEN_LEVELS):
        elevation = GARDEN_BOTTOM_M + FLOOR_PITCH_M * level
        profile = city_profile(datums, elevation)
        start_point = Vector(profile[opening_edges[0]])
        end_point = Vector(profile[(opening_edges[-1] + 1) % len(profile)])
        tangent = (end_point - start_point).normalized()
        center_plan = (start_point + end_point) * 0.5
        inward = (Vector(polygon_centroid(profile)) - center_plan).normalized()
        width = (end_point - start_point).length
        center = center_plan + inward * (0.65 + GARDEN_DEPTH_M * 0.39)
        deck_builder.add_box(
            Vector((center.x, center.y, elevation + 0.03)),
            (
                Vector((tangent.x, tangent.y, 0.0)),
                Vector((inward.x, inward.y, 0.0)),
                Vector((0.0, 0.0, 1.0)),
            ),
            (width * 0.90, GARDEN_DEPTH_M * 0.78, 0.12),
        )
        front_center = center_plan + inward * 0.62
        frame_builder.add_box(
            Vector((front_center.x, front_center.y, elevation + 0.10)),
            (
                Vector((tangent.x, tangent.y, 0.0)),
                Vector((inward.x, inward.y, 0.0)),
                Vector((0.0, 0.0, 1.0)),
            ),
            (width * 0.92, 0.16, 0.14),
        )

    mid_elevation = (GARDEN_BOTTOM_M + GARDEN_TOP_M) * 0.5
    mid_profile = city_profile(datums, mid_elevation)
    start_point = Vector(mid_profile[opening_edges[0]])
    end_point = Vector(mid_profile[(opening_edges[-1] + 1) % len(mid_profile)])
    tangent = (end_point - start_point).normalized()
    center_plan = (start_point + end_point) * 0.5
    inward = (Vector(polygon_centroid(mid_profile)) - center_plan).normalized()
    width = (end_point - start_point).length
    height = GARDEN_TOP_M - GARDEN_BOTTOM_M
    axes = (
        Vector((tangent.x, tangent.y, 0.0)),
        Vector((inward.x, inward.y, 0.0)),
        vertical,
    )
    for point in (start_point, end_point):
        jamb_center = point + inward * 0.48
        frame_builder.add_box(
            Vector((jamb_center.x, jamb_center.y, mid_elevation)),
            axes,
            (0.34, 0.52, height + 0.38),
        )
    for elevation in (GARDEN_BOTTOM_M, GARDEN_TOP_M):
        border_center = center_plan + inward * 0.48
        frame_builder.add_box(
            Vector((border_center.x, border_center.y, elevation)),
            axes,
            (width + 0.32, 0.52, 0.34),
        )

    back_offset = GARDEN_DEPTH_M - 0.24
    back_start = start_point.lerp(end_point, 0.05) + inward * back_offset
    back_end = start_point.lerp(end_point, 0.95) + inward * back_offset
    back_width = (back_end - back_start).length
    back_center = (back_start + back_end) * 0.5
    for division in range(GARDEN_LEVELS + 1):
        elevation = GARDEN_BOTTOM_M + height * division / GARDEN_LEVELS
        back_grid_builder.add_box(
            Vector((back_center.x, back_center.y, elevation)),
            axes,
            (back_width, 0.12, 0.11),
        )
    for division in range(1, 6):
        point = back_start.lerp(back_end, division / 6.0)
        back_grid_builder.add_box(
            Vector((point.x, point.y, mid_elevation)),
            axes,
            (0.11, 0.12, height),
        )

    projected_width = max(point[1] for point in mid_profile) - min(
        point[1] for point in mid_profile
    )
    opening_projected_width = abs(end_point.y - start_point.y)
    group["opening_chord_m_demo"] = width
    group["opening_projected_width_ratio"] = (
        opening_projected_width / projected_width
    )
    group["levels_to_city_max"] = (CITY_HEIGHT_M - GARDEN_TOP_M) / FLOOR_PITCH_M
    floor_object = create_mesh_object(
        f"{ASSET_ID}_GARDEN_SIX_DECKS",
        deck_builder,
        (materials["garden_floor"],),
        group,
        role="six-level-winter-garden-decks",
    )
    floor_object["deck_count"] = GARDEN_LEVELS
    create_mesh_object(
        f"{ASSET_ID}_GARDEN_FRONT_EDGE_FRAMES",
        frame_builder,
        (materials["rib"],),
        group,
        role="winter-garden-front-edge-depth",
    )
    create_mesh_object(
        f"{ASSET_ID}_GARDEN_RECESSED_BACK_GRID",
        back_grid_builder,
        (materials["rib"],),
        group,
        role="winter-garden-recessed-back-grid",
    )
    return group


def build_lobby_and_pergola(
    datums: dict[int, Datum],
    parent: bpy.types.Object,
    materials: dict[str, bpy.types.Material],
) -> None:
    lobby_group = create_group(f"{ASSET_ID}_UNIFIED_LOBBY_BASE", parent)
    city_base = scaled_profile(city_profile(datums, LOBBY_TOP_M), 1.035)
    river_base = scaled_profile(river_profile(datums, LOBBY_TOP_M), 1.025)
    lobby = MeshBuilder()
    lobby.add_prism(city_base, 0.35, LOBBY_TOP_M)
    lobby.add_prism(river_base, 0.35, LOBBY_TOP_M)
    lobby_object = create_mesh_object(
        f"{ASSET_ID}_LOBBY_INTERPENETRATED_BASE",
        lobby,
        (materials["lobby"],),
        lobby_group,
        role="unified-1.96-pitch-lobby-base",
        smooth_verticals=True,
    )
    lobby_object["height_in_floor_pitches"] = LOBBY_TOP_M / FLOOR_PITCH_M

    columns = MeshBuilder()
    for profile in (city_base, river_base):
        for index in range(0, len(profile), max(1, len(profile) // 8)):
            x, y = profile[index]
            columns.add_vertical_cylinder(
                Vector((x, y, LOBBY_TOP_M / 2.0)), 0.28, LOBBY_TOP_M, 12
            )
    create_mesh_object(
        f"{ASSET_ID}_LOBBY_CYLINDRICAL_SUPPORTS",
        columns,
        (materials["pergola"],),
        lobby_group,
        role="lobby-cylindrical-supports",
        smooth_verticals=True,
    )

    pergola_group = create_group(f"{ASSET_ID}_ENTRY_PERGOLA", parent)
    pergola = MeshBuilder()
    vertical = Vector((0.0, 0.0, 1.0))
    axis_x = Vector((1.0, 0.0, 0.0))
    axis_y = Vector((0.0, 1.0, 0.0))
    pergola_center_x = datums[CITY_ID].bbox[0] - 2.8
    pergola_center_y = datums[CITY_ID].centroid[1]
    pergola_z = 5.4
    length_y = 43.0
    depth_x = 18.0
    for x_offset in (-depth_x / 2.0, depth_x / 2.0):
        pergola.add_box(
            Vector((pergola_center_x + x_offset, pergola_center_y, pergola_z)),
            (axis_y, axis_x, vertical),
            (length_y, 0.42, 0.48),
        )
    for slat_index in range(14):
        progress = slat_index / 13.0
        y = pergola_center_y - length_y / 2.0 + progress * length_y
        pergola.add_box(
            Vector((pergola_center_x, y, pergola_z + 0.12)),
            (axis_x, axis_y, vertical),
            (depth_x + 1.8, 0.32, 0.40),
        )
    for y_offset in (-15.5, -5.2, 5.2, 15.5):
        for x_offset in (-depth_x / 2.0 + 1.4, depth_x / 2.0 - 1.4):
            pergola.add_vertical_cylinder(
                Vector(
                    (
                        pergola_center_x + x_offset,
                        pergola_center_y + y_offset,
                        pergola_z / 2.0,
                    )
                ),
                0.34,
                pergola_z,
                14,
            )
    pergola_object = create_mesh_object(
        f"{ASSET_ID}_PERGOLA_BEAMS_AND_COLUMNS",
        pergola,
        (materials["pergola"],),
        pergola_group,
        role="projecting-entry-pergola-with-parallel-beams",
        smooth_verticals=True,
    )
    pergola_object["parallel_beam_count"] = 14
    pergola_object["cylindrical_support_count"] = 8
    pergola_object["connected_to_lobby"] = True
    pergola_object["connection_overlap_m_demo"] = 6.2


def crown_top_profile(
    profile: Sequence[tuple[float, float]],
    shift_x: float,
    shift_y: float,
    scale_x: float,
    scale_y: float,
) -> tuple[tuple[float, float], ...]:
    center = polygon_centroid(profile)
    return tuple(
        (
            center[0] + shift_x + (x - center[0]) * scale_x,
            center[1] + shift_y + (y - center[1]) * scale_y,
        )
        for x, y in profile
    )


def build_asset(
    datums: dict[int, Datum],
    datum_payload: dict[str, object],
    datum_sha256: str,
    materials: dict[str, bpy.types.Material],
) -> tuple[bpy.types.Object, dict[str, object]]:
    root = create_group(ASSET_ID, None)
    root["asset_id"] = ASSET_ID
    root["classification"] = CLASSIFICATION
    root["source"] = SOURCE_URL
    root["source_license"] = SOURCE_LICENSE
    root["source_attribution"] = SOURCE_ATTRIBUTION
    root["source_extract_sha256"] = datum_sha256
    root["source_use"] = (
        "CITY centroid/bbox + DEMO urban planarization; RIVER centroid/bbox/max "
        "+ DEMO convexification; official heights"
    )
    root["geometry_method"] = (
        "GCBA-derived CITY urban-planarized loft + compact GCBA-derived RIVER convex loft"
    )
    root["city_urban_planarization"] = (
        "DEMO / NO VERIFICADO; raw 1841515 lens is not used as the visible shell; "
        "centroid and envelope dimensions retained; minimum-X urban chord is planar"
    )
    root["river_convexification"] = (
        "DEMO / NO VERIFICADO; 37.6 m chord; 2.0 m sagitta; raw 1841514 "
        "concave polygon is not distributed as isolated runtime geometry"
    )
    root["blocked_geometry_copied"] = False
    root["private_reference_used"] = False
    root["image_texture_embedded"] = False
    root["official_logo_embedded"] = False
    root["runtime_integrated"] = False
    root["glb_exported"] = False
    root["distribution_approved"] = False
    root["visual_gate"] = "FAIL / NOT REVIEWED / CLAY ONLY"
    root["city_official_height_m"] = CITY_HEIGHT_M
    root["river_official_height_m"] = RIVER_HEIGHT_M
    root["floor_count_reference"] = FLOOR_COUNT
    root["unit"] = "meter"
    root["up_axis"] = "Z"

    mass_group = create_group(f"{ASSET_ID}_INTERPENETRATING_LOFTS", root)
    facade_group = create_group(f"{ASSET_ID}_FACADE_DEPTH", root)
    crown_group = create_group(f"{ASSET_ID}_OPPOSED_CROWNS", root)

    city_profiles = tuple((section.z, city_profile(datums, section.z)) for section in CITY_SECTIONS)
    river_profiles = tuple((section.z, river_profile(datums, section.z)) for section in RIVER_SECTIONS)
    opening_edges = select_city_garden_edges(
        city_profile(datums, GARDEN_BOTTOM_M), datums[CITY_ID].centroid
    )

    city_builder, cavity_metadata = add_loft_shell(
        city_profiles,
        opening_edges=opening_edges,
        opening_bottom=GARDEN_BOTTOM_M,
        opening_top=GARDEN_TOP_M,
    )
    city_object = create_mesh_object(
        f"{ASSET_ID}_CITY_VARIABLE_SECTION_LOFT",
        city_builder,
        (materials["city"], materials["recess"]),
        mass_group,
        role="rotated-square-city-volume-with-deep-garden-void",
    )
    city_object["gcba_feature_id"] = CITY_ID
    city_object["gcba_official_height_m"] = CITY_HEIGHT_M
    city_object["loft_section_count"] = len(city_profiles)
    city_object["constant_extrusion"] = False
    city_object["gcba_derived_urban_planarization"] = True
    city_object["planarization_verified"] = False
    city_object["raw_1841515_visible_shell_distributed"] = False
    city_object["urban_chord_is_planar"] = True
    city_object["garden_opening_edges"] = json.dumps(cavity_metadata["opening_edges"])

    river_builder, _ = add_loft_shell(river_profiles)
    river_object = create_mesh_object(
        f"{ASSET_ID}_RIVER_VARIABLE_SECTION_LOFT",
        river_builder,
        (materials["river"],),
        mass_group,
        role="compact-shallow-convex-river-prow-variable-loft",
        smooth_verticals=True,
    )
    river_object["gcba_feature_id"] = RIVER_ID
    river_object["gcba_official_height_m"] = RIVER_HEIGHT_M
    river_object["loft_section_count"] = len(river_profiles)
    river_object["constant_extrusion"] = False
    river_object["gcba_derived_convexification"] = True
    river_object["convexification_verified"] = False
    river_object["raw_1841514_isolated_geometry_distributed"] = False
    river_object["river_chord_m_demo"] = 37.6
    river_object["river_sagitta_m_demo"] = 2.0

    city_crown_bottom = city_profile(datums, CITY_CROWN_BASE_M)
    city_crown_top = crown_top_profile(
        city_crown_bottom, shift_x=2.10, shift_y=-0.16, scale_x=1.025, scale_y=0.998
    )
    city_crown = create_mesh_object(
        f"{ASSET_ID}_CITY_CROWN_HIGH_WEST",
        add_crown_geometry(
            city_crown_bottom,
            city_crown_top,
            CITY_CROWN_BASE_M,
            CITY_HEIGHT_M,
            high_toward_positive_x=False,
        ),
        (materials["city"], materials["slab"]),
        crown_group,
        role="city-crown-sloping-high-toward-city",
    )
    city_crown["maximum_height_m"] = CITY_HEIGHT_M
    city_crown["crown_direction"] = "high -X / city"
    city_crown["urban_high_edge_horizontal"] = True

    river_crown_bottom = river_profile(datums, RIVER_CROWN_BASE_M)
    river_crown_top = crown_top_profile(
        river_crown_bottom, shift_x=-2.00, shift_y=0.16, scale_x=1.018, scale_y=0.998
    )
    river_crown = create_mesh_object(
        f"{ASSET_ID}_RIVER_CROWN_HIGH_EAST",
        add_crown_geometry(
            river_crown_bottom,
            river_crown_top,
            RIVER_CROWN_BASE_M,
            RIVER_HEIGHT_M,
            high_toward_positive_x=True,
        ),
        (materials["river"], materials["slab"]),
        crown_group,
        role="river-crown-sloping-high-toward-river",
        smooth_verticals=True,
    )
    river_crown["maximum_height_m"] = RIVER_HEIGHT_M
    river_crown["crown_direction"] = "high +X / river"
    river_crown["upper_overlap_shift_toward_city_m_demo"] = 2.0
    build_crown_modulation(
        city_crown_bottom,
        city_crown_top,
        CITY_CROWN_BASE_M,
        CITY_HEIGHT_M,
        False,
        crown_group,
        materials,
        "CITY",
    )
    build_crown_modulation(
        river_crown_bottom,
        river_crown_top,
        RIVER_CROWN_BASE_M,
        RIVER_HEIGHT_M,
        True,
        crown_group,
        materials,
        "RIVER",
    )

    build_floor_bands(
        city_profile,
        datums,
        CITY_CROWN_BASE_M,
        facade_group,
        materials["slab"],
        "CITY",
        opening_edges=opening_edges,
    )
    build_floor_bands(
        river_profile,
        datums,
        RIVER_CROWN_BASE_M,
        facade_group,
        materials["slab"],
        "RIVER",
    )
    build_vertical_ribs(
        city_profiles,
        facade_group,
        materials["rib"],
        "CITY",
        opening_edges=opening_edges,
    )
    build_vertical_ribs(
        river_profiles,
        facade_group,
        materials["rib"],
        "RIVER",
    )
    build_winter_garden(datums, opening_edges, root, materials)
    build_lobby_and_pergola(datums, root, materials)

    origin_anchor = bpy.data.objects.new("ANCHOR_GCBA_LOCAL_ORIGIN", None)
    origin_anchor.empty_display_type = "ARROWS"
    origin_anchor.empty_display_size = 3.0
    origin_anchor.parent = root
    origin_anchor["classification"] = CLASSIFICATION
    origin_anchor["easting_m"] = datum_payload["vmc_local_origin"]["easting_m"]
    origin_anchor["northing_m"] = datum_payload["vmc_local_origin"]["northing_m"]
    bpy.context.scene.collection.objects.link(origin_anchor)

    return root, {
        "city_profiles": city_profiles,
        "river_profiles": river_profiles,
        "garden_opening_edges": opening_edges,
    }


def clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for collection in (
        bpy.data.meshes,
        bpy.data.curves,
        bpy.data.materials,
        bpy.data.cameras,
        bpy.data.lights,
    ):
        for item in list(collection):
            if item.users == 0:
                collection.remove(item)
    # Blender's startup file may carry a generated ``Viewer Node`` image.  It
    # is not an input, and removing every image datablock makes the no-photo /
    # no-texture invariant directly auditable before the first render.
    for image in list(bpy.data.images):
        bpy.data.images.remove(image, do_unlink=True)


def descendants(root: bpy.types.Object) -> list[bpy.types.Object]:
    output: list[bpy.types.Object] = []
    stack = list(root.children)
    while stack:
        object_ = stack.pop()
        output.append(object_)
        stack.extend(object_.children)
    return output


def world_vertices(object_: bpy.types.Object) -> Iterable[Vector]:
    if object_.type != "MESH":
        return ()
    return (object_.matrix_world @ vertex.co for vertex in object_.data.vertices)


def mesh_metrics(object_: bpy.types.Object) -> dict[str, int]:
    mesh = object_.data
    probe = bmesh.new()
    probe.from_mesh(mesh)
    non_manifold = sum(1 for edge in probe.edges if not edge.is_manifold)
    probe.free()
    return {
        "vertices": len(mesh.vertices),
        "polygons": len(mesh.polygons),
        "triangles": sum(max(0, len(polygon.vertices) - 2) for polygon in mesh.polygons),
        "non_manifold_edges": non_manifold,
        "degenerate_faces": sum(1 for polygon in mesh.polygons if polygon.area < 1e-8),
        "uv_layers": len(mesh.uv_layers),
    }


def projected_mass_widths(
    datums: dict[int, Datum], elevation: float = 80.0
) -> dict[str, object]:
    """Report plan-width proxies in the four immutable QA camera azimuths.

    This is deliberately not an occlusion/render metric.  Profiles at one
    representative elevation are projected onto the horizontal image-right
    axis; the individual span is divided by the union span.  The method makes
    a hidden or end-on massing failure auditable without claiming a pixel gate.
    """
    city = city_profile(datums, elevation)
    river = river_profile(datums, elevation)
    result: dict[str, object] = {}
    for name, (world_position, world_target, _) in QA_CAMERA_SPECS.items():
        camera = Vector(qa_world_to_blender(world_position))
        target = Vector(qa_world_to_blender(world_target))
        forward = Vector((target.x - camera.x, target.y - camera.y))
        forward.normalize()
        image_right = Vector((forward.y, -forward.x))

        def span(profile: Sequence[tuple[float, float]]) -> tuple[float, float, float]:
            values = [Vector(point).dot(image_right) for point in profile]
            return min(values), max(values), max(values) - min(values)

        city_min, city_maximum, city_width = span(city)
        river_min, river_maximum, river_width = span(river)
        union_width = max(city_maximum, river_maximum) - min(city_min, river_min)
        result[name] = {
            "city_width_m": round(city_width, 3),
            "river_width_m": round(river_width, 3),
            "union_width_m": round(union_width, 3),
            "city_to_union_ratio": round(city_width / union_width, 5),
            "river_to_union_ratio": round(river_width / union_width, 5),
        }
    return {
        "elevation_m": elevation,
        "method": (
            "plan profiles projected on each fixed camera horizontal image-right axis; "
            "individual span / union span; ignores vertical perspective and occlusion"
        ),
        "cameras": result,
    }


def crown_coplanarity_residual(object_: bpy.types.Object) -> float:
    """Maximum top-ring residual from the z=a*x+b plane used by Control4."""
    vertices = [object_.matrix_world @ vertex.co for vertex in object_.data.vertices]
    half = len(vertices) // 2
    top = vertices[half:]
    minimum_x = min(vertex.x for vertex in top)
    maximum_x = max(vertex.x for vertex in top)
    low = min(vertex.z for vertex in top)
    high = max(vertex.z for vertex in top)
    slope = (high - low) / max(maximum_x - minimum_x, 1e-9)
    positive = max(top, key=lambda vertex: vertex.x).z > min(
        top, key=lambda vertex: vertex.x
    ).z
    residuals = []
    for vertex in top:
        expected = low + slope * (vertex.x - minimum_x)
        if not positive:
            expected = high - slope * (vertex.x - minimum_x)
        residuals.append(abs(vertex.z - expected))
    return max(residuals)


def validate_asset(
    root: bpy.types.Object,
    build_data: dict[str, object],
    datums: dict[int, Datum],
    datum_sha256: str,
) -> dict[str, object]:
    objects = descendants(root)
    mesh_objects = [object_ for object_ in objects if object_.type == "MESH"]
    if any(object_.modifiers for object_ in mesh_objects):
        raise ValueError("Control4 source cannot retain unapplied modifiers")
    if any(
        token in object_.name.upper()
        for object_ in objects
        for token in ("LOGO", "SIGN", "NEIGHBOR", "SURROUND")
    ):
        raise ValueError("Control4 contains prohibited logo/sign/surrounding geometry")
    if any(tuple(round(value, 8) for value in object_.scale) != (1.0, 1.0, 1.0) for object_ in mesh_objects):
        raise ValueError("All Control4 mesh transforms must be applied")
    if bpy.data.images:
        unexpected = [image.name for image in bpy.data.images if image.name != "Render Result"]
        if unexpected:
            raise ValueError(f"Control4 cannot contain image datablocks: {unexpected}")

    city_crown = bpy.data.objects[f"{ASSET_ID}_CITY_CROWN_HIGH_WEST"]
    river_crown = bpy.data.objects[f"{ASSET_ID}_RIVER_CROWN_HIGH_EAST"]
    city_max = max(vertex.z for vertex in world_vertices(city_crown))
    river_max = max(vertex.z for vertex in world_vertices(river_crown))
    if not math.isclose(city_max, CITY_HEIGHT_M, abs_tol=0.01):
        raise ValueError(f"City maximum {city_max} != {CITY_HEIGHT_M}")
    if not math.isclose(river_max, RIVER_HEIGHT_M, abs_tol=0.01):
        raise ValueError(f"River maximum {river_max} != {RIVER_HEIGHT_M}")

    profile_variation: dict[str, object] = {}
    for role, profiles in (
        ("city", build_data["city_profiles"]),
        ("river", build_data["river_profiles"]),
    ):
        areas = [abs(polygon_area(profile)) for _, profile in profiles]
        centroids = [polygon_centroid(profile) for _, profile in profiles]
        variation = (max(areas) - min(areas)) / (sum(areas) / len(areas))
        drift = max(
            math.dist(centroids[0], centroid) for centroid in centroids[1:]
        )
        if variation < 0.025 or drift < 0.4:
            raise ValueError(f"{role} loft did not preserve variable profiles")
        profile_variation[role] = {
            "section_count": len(profiles),
            "areas_m2": [round(area, 3) for area in areas],
            "area_variation_ratio": round(variation, 5),
            "centroid_drift_m": round(drift, 3),
        }

    per_mesh = {object_.name: mesh_metrics(object_) for object_ in mesh_objects}
    total_triangles = sum(metric["triangles"] for metric in per_mesh.values())
    total_non_manifold = sum(
        metric["non_manifold_edges"] for metric in per_mesh.values()
    )
    total_degenerate = sum(metric["degenerate_faces"] for metric in per_mesh.values())
    uv_missing = [name for name, metric in per_mesh.items() if metric["uv_layers"] == 0]
    if total_non_manifold:
        raise ValueError(f"Control4 has {total_non_manifold} non-manifold edges")
    if total_degenerate:
        raise ValueError(f"Control4 has {total_degenerate} degenerate faces")
    if uv_missing:
        raise ValueError(f"Control4 meshes without UV: {uv_missing}")
    if total_triangles >= 250_000:
        raise ValueError(f"Control4 exceeds visible triangle target: {total_triangles}")
    if len(mesh_objects) >= 200:
        raise ValueError("Control4 exceeds draw-call proxy target")

    garden = bpy.data.objects[f"{ASSET_ID}_WINTER_GARDEN_6_LEVEL_VOID"]
    decks = bpy.data.objects[f"{ASSET_ID}_GARDEN_SIX_DECKS"]
    if garden["level_count"] != GARDEN_LEVELS or decks["deck_count"] != GARDEN_LEVELS:
        raise ValueError("Winter garden must contain exactly six modeled levels")
    garden_width_ratio = float(garden["opening_projected_width_ratio"])
    if not 0.52 <= garden_width_ratio <= 0.55:
        raise ValueError(
            f"Urban-face garden width ratio {garden_width_ratio:.5f} outside 0.52--0.55"
        )

    city_seed = city_urban_seed(datums[CITY_ID])
    minimum_city_x = min(point[0] for point in city_seed)
    urban_chord = [point for point in city_seed if abs(point[0] - minimum_city_x) < 1e-7]
    urban_chord_width = max(point[1] for point in urban_chord) - min(
        point[1] for point in urban_chord
    )
    if len(urban_chord) < 7 or not 39.0 <= urban_chord_width <= 43.0:
        raise ValueError("CITY urban planarization did not preserve the reviewed broad chord")

    city_crown_residual = crown_coplanarity_residual(city_crown)
    river_crown_residual = crown_coplanarity_residual(river_crown)
    if city_crown_residual > 5e-5 or river_crown_residual > 5e-5:
        raise ValueError(
            "Control4 crown top rings are not coplanar ruled slopes: "
            f"city={city_crown_residual:.9f}, river={river_crown_residual:.9f}"
        )

    sagitta_ratio = 2.0 / 37.6
    projected_widths = projected_mass_widths(datums)

    return {
        "asset_id": ASSET_ID,
        "classification": CLASSIFICATION,
        "generated_utc": "2026-08-09",
        "source": {
            "datum_file": str(DATUM_PATH.relative_to(REPO_ROOT)),
            "datum_sha256": datum_sha256,
            "dataset_url": SOURCE_URL,
            "license": SOURCE_LICENSE,
            "attribution": SOURCE_ATTRIBUTION,
            "public_multiview_notice": str(PUBLIC_REFERENCE_NOTICE.relative_to(REPO_ROOT)),
            "private_reference_used": False,
            "blocked_geometry_used": False,
        },
        "geometry": {
            "method": (
                "GCBA-derived CITY urban-planarized variable loft + compact "
                "GCBA-derived RIVER convex variable loft"
            ),
            "units": "1 Blender unit = 1 meter",
            "up_axis": "Z",
            "city_height_m": round(city_max, 3),
            "river_height_m": round(river_max, 3),
            "height_difference_m": round(city_max - river_max, 3),
            "official_datums": {
                str(CITY_ID): {"height_m": datums[CITY_ID].height_m, "smp": datums[CITY_ID].smp},
                str(RIVER_ID): {"height_m": datums[RIVER_ID].height_m, "smp": datums[RIVER_ID].smp},
            },
            "profile_variation": profile_variation,
            "city_urban_planarization": {
                "classification": "DEMO / NO VERIFICADO",
                "raw_feature_id": CITY_ID,
                "raw_lens_used_as_visible_shell": False,
                "method": (
                    "retain source centroid and bbox dimensions; replace minimum-X "
                    "lens point with planar urban chord and beveled contact returns"
                ),
                "urban_chord_width_m": round(urban_chord_width, 3),
                "urban_chord_vertex_count": len(urban_chord),
                "datum_bbox_width_x_m": round(datums[CITY_ID].bbox[2] - datums[CITY_ID].bbox[0], 3),
                "datum_bbox_width_y_m": round(datums[CITY_ID].bbox[3] - datums[CITY_ID].bbox[1], 3),
            },
            "river_convexification": {
                "classification": "DEMO / NO VERIFICADO",
                "raw_feature_id": RIVER_ID,
                "raw_concave_feature_distributed_as_is": False,
                "method": (
                    "retain source centroid, longitudinal envelope and river maximum; "
                    "replace inner horseshoe chain with compact back plane"
                ),
                "chord_m_demo": 37.6,
                "sagitta_m_demo": 2.0,
                "sagitta_to_chord_ratio": round(sagitta_ratio, 6),
            },
            "winter_garden": {
                "levels": GARDEN_LEVELS,
                "bottom_m_demo": GARDEN_BOTTOM_M,
                "top_m_demo": round(GARDEN_TOP_M, 3),
                "depth_m_demo": GARDEN_DEPTH_M,
                "opening_edges": build_data["garden_opening_edges"],
                "opening_chord_m_demo": round(float(garden["opening_chord_m_demo"]), 3),
                "opening_to_urban_front_ratio": round(garden_width_ratio, 6),
                "levels_remaining_to_city_max": round(float(garden["levels_to_city_max"]), 6),
                "physical_void": True,
            },
            "crowns": {
                "city_high_direction": "-X / urban",
                "river_high_direction": "+X / river",
                "city_top_plane_max_residual_m": round(city_crown_residual, 9),
                "river_top_plane_max_residual_m": round(river_crown_residual, 9),
                "upper_profiles_shift_toward_each_other_m_demo": {
                    "city": 2.1,
                    "river": 2.0,
                },
            },
            "projected_mass_widths": projected_widths,
            "floor_band_reference_count": FLOOR_COUNT,
            "floor_pitch_m": round(FLOOR_PITCH_M, 6),
            "mesh_object_count_draw_call_proxy": len(mesh_objects),
            "material_count": len(bpy.data.materials),
            "vertices": sum(metric["vertices"] for metric in per_mesh.values()),
            "triangles": total_triangles,
            "non_manifold_edges": total_non_manifold,
            "degenerate_faces": total_degenerate,
            "meshes_without_uv": uv_missing,
            "per_mesh": per_mesh,
        },
        "gates": {
            "geometry_integrity": "PASS",
            "height_datum": "PASS",
            "variable_section_method": "PASS",
            "city_urban_planarization_technical": "PASS_DEMO_UNVERIFIED",
            "river_sagitta_technical": "PASS_DEMO_UNVERIFIED",
            "crown_coplanarity": "PASS",
            "six_level_garden_depth": "PASS",
            "performance_static_proxy": "PASS",
            "visual_gate": "FAIL_PENDING_INDEPENDENT_REVIEW",
            "pbr_gate": "BLOCKED_CLAY_ONLY",
            "runtime_promotion": "BLOCKED",
            "distribution": "BLOCKED_NOT_APPROVED",
        },
        "known_risks": [
            "Secondary dimensions and exact facade modulation remain unverified.",
            "CITY urban planarization and RIVER convexification are visual hypotheses, not surveyed footprints.",
            "The independent four-camera silhouette and landmark gate is not yet signed off.",
            "The two watertight masses intentionally overlap; a future runtime union strategy must be benchmarked.",
            "Clay previews do not validate glazing, steel, lighting, exposure or WebGL cost.",
            "No GLB, manifest promotion, runtime integration, brand mark or production deployment is authorized.",
        ],
    }


def point_at(object_: bpy.types.Object, target: tuple[float, float, float]) -> None:
    direction = Vector(target) - object_.location
    object_.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def qa_world_to_blender(point: tuple[float, float, float]) -> tuple[float, float, float]:
    """Convert the gate's Y-up runtime frame around O to local Z-up Blender."""
    origin = (31.0, -60.0, 20.0)
    delta = (point[0] - origin[0], point[1] - origin[1], point[2] - origin[2])
    return delta[0], delta[2], delta[1]


def add_camera(
    name: str,
    world_position: tuple[float, float, float],
    world_target: tuple[float, float, float],
    vertical_fov_deg: float,
) -> bpy.types.Object:
    location = qa_world_to_blender(world_position)
    target = qa_world_to_blender(world_target)
    bpy.ops.object.camera_add(location=location)
    camera = bpy.context.active_object
    camera.name = name
    camera.data.name = f"{name}_DATA"
    camera.data.clip_start = 0.1
    camera.data.clip_end = 2_000.0
    camera.data.sensor_fit = "VERTICAL"
    camera.data.sensor_height = 36.0
    camera.data.lens = camera.data.sensor_height / (
        2.0 * math.tan(math.radians(vertical_fov_deg) / 2.0)
    )
    camera.data.dof.use_dof = False
    camera["qa_vertical_fov_deg"] = vertical_fov_deg
    camera["qa_world_position_y_up"] = json.dumps(world_position)
    camera["qa_world_target_y_up"] = json.dumps(world_target)
    camera["qa_frame_conversion"] = "subtract O=(31,-60,20); runtime XYZ -> Blender XZY"
    point_at(camera, target)
    return camera


def configure_preview_scene(
    materials: dict[str, bpy.types.Material],
) -> dict[str, bpy.types.Object]:
    scene = bpy.context.scene
    try:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1600
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = False
    scene.render.use_border = False
    scene.render.use_crop_to_border = False
    try:
        scene.render.image_settings.color_depth = "8"
    except TypeError:
        pass
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    scene.view_settings.exposure = 0.85

    bpy.ops.mesh.primitive_plane_add(size=900.0, location=(0.0, 0.0, -0.28))
    ground = bpy.context.active_object
    ground.name = "C4_PREVIEW_GROUND_ONLY_NO_CONTEXT"
    ground.data.materials.append(materials["ground"])
    ground["preview_only"] = True

    cameras = {
        "C4_CITY": add_camera(
            "C4_CITY",
            (-543.2, -31.3, 36.0),
            (31.0, 19.8, 20.0),
            28.0,
        ),
        "C4_RIVER": add_camera(
            "C4_RIVER",
            (541.4, -31.3, 4.1),
            (31.0, 19.8, 20.0),
            28.0,
        ),
        "C4_OBLIQUE": add_camera(
            "C4_OBLIQUE",
            (-311.9, -50.4, -322.9),
            (31.0, 16.6, 20.0),
            32.0,
        ),
        "C4_ELEVATED": add_camera(
            "C4_ELEVATED",
            (-367.8, 139.4, 339.0),
            (31.0, 24.5, 20.0),
            30.0,
        ),
    }
    scene.camera = cameras["C4_CITY"]

    bpy.ops.object.light_add(type="AREA", location=(-130.0, -170.0, 220.0))
    key = bpy.context.active_object
    key.name = "C4_PREVIEW_KEY"
    key.data.energy = 4_200.0
    key.data.shape = "DISK"
    key.data.size = 110.0
    point_at(key, (0.0, 0.0, 82.0))

    bpy.ops.object.light_add(type="AREA", location=(170.0, 80.0, 155.0))
    fill = bpy.context.active_object
    fill.name = "C4_PREVIEW_FILL"
    fill.data.energy = 3_000.0
    fill.data.shape = "DISK"
    fill.data.size = 100.0
    point_at(fill, (0.0, 0.0, 80.0))

    bpy.ops.object.light_add(type="AREA", location=(-30.0, 140.0, 185.0))
    rim = bpy.context.active_object
    rim.name = "C4_PREVIEW_RIM"
    rim.data.energy = 3_200.0
    rim.data.shape = "DISK"
    rim.data.size = 85.0
    point_at(rim, (0.0, 0.0, 95.0))

    bpy.ops.object.light_add(type="SUN", location=(-80.0, -120.0, 220.0))
    sun = bpy.context.active_object
    sun.name = "C4_PREVIEW_SUN"
    sun.data.energy = 2.2
    sun.data.angle = math.radians(9.0)
    sun.rotation_euler = (
        math.radians(24.0),
        math.radians(-18.0),
        math.radians(-36.0),
    )

    # A side rake is part of the neutral clay diagnostic rig.  It does not add
    # material detail; it only makes the fixed 2.0 m RIVER sagitta legible in
    # the head-on C4_RIVER gate where diffuse frontal light flattened v2.
    bpy.ops.object.light_add(type="AREA", location=(220.0, -185.0, 135.0))
    river_rake = bpy.context.active_object
    river_rake.name = "C4_PREVIEW_RIVER_SAGITTA_RAKE"
    river_rake.data.energy = 2_600.0
    river_rake.data.shape = "DISK"
    river_rake.data.size = 46.0
    point_at(river_rake, (6.0, 0.0, 84.0))

    world = scene.world or bpy.data.worlds.new("C4_CLAY_WORLD")
    scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    if background:
        background.inputs["Color"].default_value = (0.11, 0.125, 0.14, 1.0)
        background.inputs["Strength"].default_value = 0.88
    return cameras


def render_previews(cameras: dict[str, bpy.types.Object]) -> list[str]:
    scene = bpy.context.scene
    outputs = []
    for name in ("C4_CITY", "C4_RIVER", "C4_OBLIQUE", "C4_ELEVATED"):
        scene.camera = cameras[name]
        scene.render.filepath = str(PREVIEW_DIR / f"{ASSET_ID}_{name}_CLEAN.png")
        bpy.ops.render.render(write_still=True)
        outputs.append(str(Path(scene.render.filepath).relative_to(REPO_ROOT)))
    return outputs


def configure_scene_metadata(datum_sha256: str) -> None:
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.length_unit = "METERS"
    scene.unit_settings.scale_length = 1.0
    scene["asset_id"] = ASSET_ID
    scene["classification"] = CLASSIFICATION
    scene["source_blend"] = str(SOURCE_BLEND.relative_to(REPO_ROOT))
    scene["datum_sha256"] = datum_sha256
    scene["projected_crs"] = "EPSG:32721"
    scene["asset_up_axis"] = "Z"
    scene["runtime_up_axis"] = "Y"
    scene["visual_gate"] = "FAIL_PENDING_INDEPENDENT_REVIEW"
    scene["runtime_integrated"] = False
    scene["pbr_started"] = False
    scene["private_images_used"] = False


def write_readme_text() -> None:
    text = bpy.data.texts.new(f"{ASSET_ID}_README")
    text.write(
        "\n".join(
            (
                ASSET_ID,
                CLASSIFICATION,
                "Own variable-section loft geometry; GCBA centroid/envelope/height datum only.",
                "CITY urban planarization and RIVER convexification are DEMO / NO VERIFICADO.",
                "Public multiview references are contrast-only and are not packed.",
                "No private imagery, blocked geometry, logo, PBR lookdev, GLB or runtime integration.",
                "Visual gate remains FAIL until docs/CONTROL4_CLAY_GATE.md passes independently.",
            )
        )
    )


def ensure_directories() -> None:
    SOURCE_BLEND.parent.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    VALIDATION_PATH.parent.mkdir(parents=True, exist_ok=True)


def main() -> None:
    ensure_directories()
    clear_scene()
    datums, datum_payload, datum_sha256 = load_datums()
    configure_scene_metadata(datum_sha256)
    materials = build_materials()
    root, build_data = build_asset(datums, datum_payload, datum_sha256, materials)
    validation = validate_asset(root, build_data, datums, datum_sha256)
    cameras = configure_preview_scene(materials)
    write_readme_text()
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE_BLEND), check_existing=False)
    validation["artifacts"] = {
        "source_blend": str(SOURCE_BLEND.relative_to(REPO_ROOT)),
        "previews": render_previews(cameras),
        "glb_exported": False,
        "runtime_touched": False,
    }
    VALIDATION_PATH.write_text(
        json.dumps(validation, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(validation["geometry"], indent=2, sort_keys=True))
    print(f"Saved {SOURCE_BLEND}")
    print(f"Saved {VALIDATION_PATH}")
    print("Control4 CLAY remains DEMO / NO VERIFICADO and runtime-blocked.")


if __name__ == "__main__":
    main()
