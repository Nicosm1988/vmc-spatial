"""Build an isolated Control7 analytic tower candidate in real Blender.

Control7 is a method break from the frozen Control6 polygon B-reps.  It keeps
the reviewed GCBA union boundary only at the 0.35 m base, transitions through
the lobby with smoothstep, and then uses one continuous star-shaped analytic
skin made from a rounded-city superellipse and a convex river volume.  The
skin closes with opposing, connected high/low roof fans at the official
159.5/142.6 m anchors.

The six-level winter garden is a real recess: facade faces are omitted between
the audited level 26--31 elevations and replaced by a recessed back, floor,
ceiling and jambs.  ``MASS_JOINT`` is a narrow physical facade reveal on the
continuous skin.  Validation masks are rendered from actual geometry or an
ephemeral copy of the real low-roof face set.  No reference image is imported
into Blender, no PBR/GLB/runtime/public/brand work is performed.

Run from the repository root::

    blender --background --python blender/scripts/build_tower_control7_analytic.py -- --iteration 1
"""

from __future__ import annotations

import argparse
import bmesh
import hashlib
import importlib.util
import json
import math
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Sequence

import bpy
from mathutils import Matrix, Vector


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
CONTROL4_SCRIPT = SCRIPT_PATH.with_name("build_tower_control4_clay.py")
CONTROL6_REGISTRATION = (
    REPO_ROOT / "blender/exports/VMC_TOWER_CONTROL6_BREP_03_registration.json"
)
DATUM_PATH = (
    REPO_ROOT
    / "references/public/gcba/tejido-urbano-torre-extract-epsg32721.geojson"
)
EXPECTED_DATUM_SHA256 = (
    "4cde999474319fd7bd1efddaf76c1a8abe3adb52b2bd20b822ac98657b9ae80a"
)
PREVIEW_DIR = REPO_ROOT / "blender/previews"
EXPORT_DIR = REPO_ROOT / "blender/exports"
SOURCE_DIR = REPO_ROOT / "blender/source"
VIEW_ORDER = ("C4_CITY", "C4_RIVER", "C4_OBLIQUE", "C4_ELEVATED")
CITY_HEIGHT_M = 159.5
RIVER_HEIGHT_M = 142.6
BASE_Z_M = 0.35
LOBBY_TOP_M = 8.1
FLOOR_PITCH_M = RIVER_HEIGHT_M / 36.0
GARDEN_BOTTOM_M = 115.9
GARDEN_TOP_M = GARDEN_BOTTOM_M + FLOOR_PITCH_M * 6.0
CONTOUR_COUNT = 128


def load_control4_module():
    spec = importlib.util.spec_from_file_location(
        "vmc_control7_gcba_helpers", CONTROL4_SCRIPT
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load reviewed datum helpers: {CONTROL4_SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


control4 = load_control4_module()


@dataclass(frozen=True)
class CandidateParameters:
    city_center_x_m: float
    city_center_y_m: float
    city_radius_x_m: float
    city_radius_y_m: float
    city_exponent: float
    river_center_x_m: float
    river_center_y_m: float
    river_radius_x_m: float
    river_radius_y_m: float
    river_exponent: float
    river_prow_taper: float
    body_pressure_x: float
    body_pressure_y: float
    lower_body_axis_scale: float
    lower_body_axis_deg: float
    high_low_split_x_m: float
    roof_transition_half_width_m: float
    roof_axis_deg: float
    high_roof_edge_drop_m: float
    joint_angle_deg: float
    joint_secondary_angle_deg: float
    joint_outset_m: float
    garden_center_y_m: float
    garden_half_span_y_m: float
    garden_front_x_fraction: float
    garden_center_angle_deg: float
    garden_edge_count: int
    garden_depth_m: float


# Each preset is a bounded, auditable Control7 iteration.  Later presets are
# deliberately absent until the preceding real Blender render has been scored.
ITERATION_PARAMETERS: dict[int, CandidateParameters] = {
    1: CandidateParameters(
        city_center_x_m=-8.8,
        city_center_y_m=0.2,
        city_radius_x_m=20.55,
        city_radius_y_m=20.85,
        city_exponent=4.1,
        river_center_x_m=7.7,
        river_center_y_m=-0.1,
        river_radius_x_m=21.65,
        river_radius_y_m=22.05,
        river_exponent=2.35,
        river_prow_taper=0.12,
        body_pressure_x=1.018,
        body_pressure_y=1.018,
        lower_body_axis_scale=1.0,
        lower_body_axis_deg=-45.0,
        high_low_split_x_m=-0.8,
        roof_transition_half_width_m=7.0,
        roof_axis_deg=0.0,
        high_roof_edge_drop_m=0.0,
        joint_angle_deg=121.0,
        joint_secondary_angle_deg=121.0,
        joint_outset_m=0.10,
        garden_center_y_m=-6.2,
        garden_half_span_y_m=10.8,
        garden_front_x_fraction=0.82,
        garden_center_angle_deg=180.0,
        garden_edge_count=0,
        garden_depth_m=5.8,
    ),
    2: CandidateParameters(
        city_center_x_m=-8.8,
        city_center_y_m=8.2,
        city_radius_x_m=20.55,
        city_radius_y_m=19.9,
        city_exponent=4.1,
        river_center_x_m=7.7,
        river_center_y_m=0.0,
        river_radius_x_m=21.65,
        river_radius_y_m=26.0,
        river_exponent=2.35,
        river_prow_taper=0.12,
        body_pressure_x=1.012,
        body_pressure_y=1.012,
        lower_body_axis_scale=1.0,
        lower_body_axis_deg=-45.0,
        high_low_split_x_m=2.0,
        roof_transition_half_width_m=0.0,
        roof_axis_deg=-45.0,
        high_roof_edge_drop_m=9.0,
        joint_angle_deg=121.0,
        joint_secondary_angle_deg=232.0,
        joint_outset_m=0.10,
        garden_center_y_m=-6.2,
        garden_half_span_y_m=10.8,
        garden_front_x_fraction=0.82,
        garden_center_angle_deg=215.0,
        garden_edge_count=18,
        garden_depth_m=5.8,
    ),
    3: CandidateParameters(
        city_center_x_m=-8.8,
        city_center_y_m=8.2,
        city_radius_x_m=20.55,
        city_radius_y_m=19.9,
        city_exponent=4.1,
        river_center_x_m=7.7,
        river_center_y_m=0.0,
        river_radius_x_m=21.65,
        river_radius_y_m=26.0,
        river_exponent=2.35,
        river_prow_taper=0.12,
        body_pressure_x=1.012,
        body_pressure_y=1.012,
        lower_body_axis_scale=1.16,
        lower_body_axis_deg=-45.0,
        high_low_split_x_m=2.0,
        roof_transition_half_width_m=0.0,
        roof_axis_deg=-45.0,
        high_roof_edge_drop_m=9.0,
        joint_angle_deg=121.0,
        joint_secondary_angle_deg=232.0,
        joint_outset_m=-0.08,
        garden_center_y_m=-6.2,
        garden_half_span_y_m=10.8,
        garden_front_x_fraction=0.82,
        garden_center_angle_deg=195.0,
        garden_edge_count=18,
        garden_depth_m=9.5,
    ),
}


@dataclass
class MeshData:
    vertices: list[tuple[float, float, float]]
    faces: list[tuple[int, ...]]
    face_sets: list[str]

    def __init__(self) -> None:
        self.vertices = []
        self.faces = []
        self.face_sets = []

    def vertex(self, point: tuple[float, float, float]) -> int:
        index = len(self.vertices)
        self.vertices.append(point)
        return index

    def face(self, indices: Sequence[int], face_set: str) -> None:
        if len(indices) < 3:
            raise ValueError(f"Face set {face_set} requires at least three vertices")
        self.faces.append(tuple(indices))
        self.face_sets.append(face_set)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--iteration", type=int, choices=tuple(ITERATION_PARAMETERS), default=1)
    script_args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    return parser.parse_args(script_args)


def ensure_directories() -> None:
    for path in (PREVIEW_DIR, EXPORT_DIR, SOURCE_DIR):
        path.mkdir(parents=True, exist_ok=True)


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
    for image in list(bpy.data.images):
        bpy.data.images.remove(image, do_unlink=True)


def polygon_area(points: Sequence[tuple[float, float]]) -> float:
    return 0.5 * sum(
        x0 * y1 - x1 * y0
        for (x0, y0), (x1, y1) in zip(points, (*points[1:], points[0]), strict=True)
    )


def ensure_ccw(points: Sequence[tuple[float, float]]) -> tuple[tuple[float, float], ...]:
    result = tuple(points)
    return result if polygon_area(result) > 0.0 else tuple(reversed(result))


def canonical_shared_boundary(datums) -> tuple[tuple[float, float], ...]:
    city = datums[control4.CITY_ID]
    river = datums[control4.RIVER_ID]
    matches: list[tuple[tuple[float, float], float]] = []
    for city_point in city.points:
        river_point = min(river.points, key=lambda point: math.dist(point, city_point))
        disagreement = math.dist(city_point, river_point)
        if disagreement <= 0.08:
            matches.append(
                (
                    (
                        0.5 * (city_point[0] + river_point[0]),
                        0.5 * (city_point[1] + river_point[1]),
                    ),
                    disagreement,
                )
            )
    matches.sort(key=lambda item: item[0][1])
    unique: list[tuple[tuple[float, float], float]] = []
    for match in matches:
        if not unique or math.dist(match[0], unique[-1][0]) > 0.05:
            unique.append(match)
    if len(unique) != 9:
        raise ValueError(f"Reviewed canonical interface changed: {len(unique)} != 9")
    return tuple(item[0] for item in unique)


def raw_gcba_union_boundary(datums) -> tuple[tuple[float, float], ...]:
    """Return the reviewed exterior union chain with all source corners retained."""

    seam = canonical_shared_boundary(datums)
    city = datums[control4.CITY_ID]
    river = datums[control4.RIVER_ID]
    if len(city.points) != 18 or len(river.points) != 26:
        raise ValueError("Reviewed GCBA feature vertex count changed")
    city_outer = (seam[0], *city.points[2:11], seam[-1])
    river_outer = (seam[0], *reversed(river.points[9:26]), seam[-1])
    boundary = (*city_outer, *tuple(reversed(river_outer))[1:-1])
    return ensure_ccw(boundary)


def densify_closed_preserve_vertices(
    points: Sequence[tuple[float, float]], target_count: int
) -> tuple[tuple[float, float], ...]:
    if target_count < len(points):
        raise ValueError("Densification cannot remove GCBA source vertices")
    closed_edges = list(zip(points, (*points[1:], points[0]), strict=True))
    lengths = [math.dist(start, end) for start, end in closed_edges]
    extras = target_count - len(points)
    exact = [extras * length / sum(lengths) for length in lengths]
    counts = [1 + int(math.floor(value)) for value in exact]
    remaining = target_count - sum(counts)
    order = sorted(
        range(len(points)), key=lambda index: exact[index] - math.floor(exact[index]), reverse=True
    )
    for index in order[:remaining]:
        counts[index] += 1
    result: list[tuple[float, float]] = []
    for (start, end), count in zip(closed_edges, counts, strict=True):
        for index in range(count):
            t = index / count
            result.append(
                (start[0] + (end[0] - start[0]) * t, start[1] + (end[1] - start[1]) * t)
            )
    if len(result) != target_count:
        raise ValueError("Densified GCBA boundary count changed")
    return tuple(result)


def smoothstep01(value: float) -> float:
    t = max(0.0, min(1.0, value))
    return t * t * (3.0 - 2.0 * t)


def angular_distance(first: float, second: float) -> float:
    return abs(math.atan2(math.sin(first - second), math.cos(first - second)))


def superellipse_implicit(
    x: float,
    y: float,
    center_x: float,
    center_y: float,
    radius_x: float,
    radius_y: float,
    exponent: float,
) -> float:
    return (
        abs((x - center_x) / radius_x) ** exponent
        + abs((y - center_y) / radius_y) ** exponent
    ) ** (1.0 / exponent) - 1.0


def analytic_union_implicit(x: float, y: float, parameters: CandidateParameters) -> float:
    city = superellipse_implicit(
        x,
        y,
        parameters.city_center_x_m,
        parameters.city_center_y_m,
        parameters.city_radius_x_m,
        parameters.city_radius_y_m,
        parameters.city_exponent,
    )
    river_x = (x - parameters.river_center_x_m) / parameters.river_radius_x_m
    taper = max(0.72, 1.0 - parameters.river_prow_taper * max(0.0, river_x) ** 2)
    river = superellipse_implicit(
        x,
        y,
        parameters.river_center_x_m,
        parameters.river_center_y_m,
        parameters.river_radius_x_m,
        parameters.river_radius_y_m * taper,
        parameters.river_exponent,
    )
    # Exact union boundary.  Both analytic bodies overlap around the frozen
    # axis, so the result is star-shaped and a single exterior skin.
    return min(city, river)


def analytic_union_contour(
    parameters: CandidateParameters, count: int
) -> tuple[tuple[float, float], ...]:
    points: list[tuple[float, float]] = []
    for index in range(count):
        angle = 2.0 * math.pi * index / count
        direction = (math.cos(angle), math.sin(angle))
        lower = 0.0
        upper = 80.0
        if analytic_union_implicit(0.0, 0.0, parameters) > 0.0:
            raise ValueError("Analytic union must contain the frozen local axis")
        if analytic_union_implicit(direction[0] * upper, direction[1] * upper, parameters) <= 0.0:
            raise ValueError("Analytic union radial bound exceeds 80 m")
        for _ in range(64):
            middle = 0.5 * (lower + upper)
            if analytic_union_implicit(direction[0] * middle, direction[1] * middle, parameters) <= 0.0:
                lower = middle
            else:
                upper = middle
        points.append((direction[0] * lower, direction[1] * lower))
    return ensure_ccw(points)


def rotate_contour_to_nearest(
    contour: Sequence[tuple[float, float]], target: tuple[float, float]
) -> tuple[tuple[float, float], ...]:
    index = min(range(len(contour)), key=lambda item: math.dist(contour[item], target))
    return tuple((*contour[index:], *contour[:index]))


def mix_contours(
    first: Sequence[tuple[float, float]],
    second: Sequence[tuple[float, float]],
    progress: float,
) -> tuple[tuple[float, float], ...]:
    return tuple(
        (
            a[0] + (b[0] - a[0]) * progress,
            a[1] + (b[1] - a[1]) * progress,
        )
        for a, b in zip(first, second, strict=True)
    )


def scale_contour(
    contour: Sequence[tuple[float, float]], scale_x: float, scale_y: float
) -> tuple[tuple[float, float], ...]:
    return tuple((point[0] * scale_x, point[1] * scale_y) for point in contour)


def scale_contour_along_axis(
    contour: Sequence[tuple[float, float]], scale: float, axis_deg: float
) -> tuple[tuple[float, float], ...]:
    angle = math.radians(axis_deg)
    axis = (math.cos(angle), math.sin(angle))
    perpendicular = (-axis[1], axis[0])
    result = []
    for point in contour:
        along = point[0] * axis[0] + point[1] * axis[1]
        across = point[0] * perpendicular[0] + point[1] * perpendicular[1]
        result.append(
            (
                along * scale * axis[0] + across * perpendicular[0],
                along * scale * axis[1] + across * perpendicular[1],
            )
        )
    return tuple(result)


def roof_coordinate(
    point: tuple[float, float], parameters: CandidateParameters
) -> float:
    angle = math.radians(parameters.roof_axis_deg)
    return (
        point[0] * math.cos(angle)
        + point[1] * math.sin(angle)
        - parameters.high_low_split_x_m
    )


def clip_polygon_halfplane(
    points: Sequence[tuple[float, float]],
    signed_value: Callable[[tuple[float, float]], float],
    keep_negative: bool,
) -> tuple[tuple[float, float], ...]:
    """Clip one convex/star-shaped plan by a frozen linear roof split."""

    output: list[tuple[float, float]] = []
    previous = points[-1]
    previous_value = signed_value(previous)
    previous_inside = previous_value <= 1e-9 if keep_negative else previous_value >= -1e-9
    for current in points:
        current_value = signed_value(current)
        current_inside = current_value <= 1e-9 if keep_negative else current_value >= -1e-9
        if current_inside != previous_inside:
            denominator = previous_value - current_value
            if abs(denominator) <= 1e-12:
                raise ValueError("Roof split intersection is numerically ambiguous")
            progress = previous_value / denominator
            output.append(
                (
                    previous[0] + (current[0] - previous[0]) * progress,
                    previous[1] + (current[1] - previous[1]) * progress,
                )
            )
        if current_inside:
            output.append(current)
        previous = current
        previous_value = current_value
        previous_inside = current_inside
    if len(output) < 3:
        raise ValueError("Roof half-plane clipping removed a mass")
    cleaned: list[tuple[float, float]] = []
    for point in output:
        if not cleaned or math.dist(point, cleaned[-1]) > 1e-7:
            cleaned.append(point)
    if len(cleaned) > 1 and math.dist(cleaned[0], cleaned[-1]) <= 1e-7:
        cleaned.pop()
    if len(cleaned) < 3:
        raise ValueError("Roof half-plane clipping collapsed after duplicate cleanup")
    return ensure_ccw(cleaned)


def split_polygon_at_existing_vertices(
    points: Sequence[tuple[float, float]],
    signed_value: Callable[[tuple[float, float]], float],
) -> tuple[
    tuple[tuple[float, float], ...],
    tuple[tuple[float, float], ...],
    tuple[int, int],
]:
    """Split a contour on two existing vertices to keep a watertight T-free B-rep."""

    values = [signed_value(point) for point in points]
    crossings = [
        index
        for index in range(len(points))
        if (values[index] <= 0.0) != (values[(index + 1) % len(points)] <= 0.0)
    ]
    if len(crossings) != 2:
        raise ValueError(f"Roof split must cross the analytic contour twice: {crossings}")
    split_vertices = []
    for index in crossings:
        following = (index + 1) % len(points)
        split_vertices.append(
            index if abs(values[index]) <= abs(values[following]) else following
        )
    first, second = split_vertices
    if first == second:
        raise ValueError("Roof split snapped twice to the same contour vertex")

    def path(start: int, end: int) -> tuple[tuple[float, float], ...]:
        result = [points[start]]
        current = start
        while current != end:
            current = (current + 1) % len(points)
            result.append(points[current])
        return tuple(result)

    first_path = path(first, second)
    second_path = path(second, first)
    if sum(signed_value(point) for point in first_path) / len(first_path) <= 0.0:
        high, low = first_path, second_path
    else:
        high, low = second_path, first_path
    return ensure_ccw(high), ensure_ccw(low), (first, second)


def create_material(
    name: str, color: tuple[float, float, float, float], roughness: float
) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    principled = material.node_tree.nodes.get("Principled BSDF")
    if principled:
        principled.inputs["Base Color"].default_value = color
        principled.inputs["Metallic"].default_value = 0.0
        principled.inputs["Roughness"].default_value = roughness
    return material


def create_mesh_object(
    name: str,
    data: MeshData,
    material: bpy.types.Material,
    parent: bpy.types.Object,
    smooth_face_sets: Iterable[str] = (),
    face_set_materials: dict[str, bpy.types.Material] | None = None,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(f"{name}_MESH")
    mesh.from_pydata(data.vertices, [], data.faces)
    if mesh.validate(verbose=False):
        raise ValueError(f"Blender repaired invalid mesh topology for {name}")
    mesh.update(calc_edges=True)
    probe = bmesh.new()
    probe.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(probe, faces=probe.faces)
    probe.to_mesh(mesh)
    probe.free()
    mesh.update(calc_edges=True)
    mesh.materials.append(material)
    material_indices: dict[str, int] = {}
    for face_set, alternate in (face_set_materials or {}).items():
        if alternate.name not in {item.name for item in mesh.materials}:
            mesh.materials.append(alternate)
        material_indices[face_set] = next(
            index for index, item in enumerate(mesh.materials) if item.name == alternate.name
        )
    smooth = set(smooth_face_sets)
    for polygon, face_set in zip(mesh.polygons, data.face_sets, strict=True):
        polygon.use_smooth = face_set in smooth
        polygon.material_index = material_indices.get(face_set, 0)
    attribute = mesh.attributes.new("VMC_FACE_SET", type="INT", domain="FACE")
    face_set_ids = {name_: index for index, name_ in enumerate(sorted(set(data.face_sets)))}
    for item, face_set in zip(attribute.data, data.face_sets, strict=True):
        item.value = face_set_ids[face_set]
    object_ = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(object_)
    object_.parent = parent
    object_["face_sets"] = json.dumps(dict(Counter(data.face_sets)), sort_keys=True)
    object_["face_set_ids"] = json.dumps(face_set_ids, sort_keys=True)
    object_["runtime_candidate"] = False
    return object_


def build_envelope(
    datums,
    parameters: CandidateParameters,
    material: bpy.types.Material,
    garden_material: bpy.types.Material,
    parent: bpy.types.Object,
) -> tuple[bpy.types.Object, dict[str, object]]:
    raw_boundary = raw_gcba_union_boundary(datums)
    base_contour = densify_closed_preserve_vertices(raw_boundary, CONTOUR_COUNT)
    analytic = analytic_union_contour(parameters, CONTOUR_COUNT)
    analytic = rotate_contour_to_nearest(analytic, base_contour[0])
    pressured = scale_contour(
        analytic, parameters.body_pressure_x, parameters.body_pressure_y
    )
    lower_body = scale_contour_along_axis(
        pressured,
        parameters.lower_body_axis_scale,
        parameters.lower_body_axis_deg,
    )
    rings: list[tuple[float, tuple[tuple[float, float], ...]]] = []
    for z in (BASE_Z_M, 2.7, 5.4, LOBBY_TOP_M):
        progress = smoothstep01((z - BASE_Z_M) / (LOBBY_TOP_M - BASE_Z_M))
        rings.append((z, mix_contours(base_contour, lower_body, progress)))
    rings.extend(
        (
            (32.0, lower_body),
            (80.0, mix_contours(lower_body, pressured, 0.42)),
            (GARDEN_BOTTOM_M, mix_contours(lower_body, pressured, 0.78)),
            (GARDEN_TOP_M, pressured),
            (RIVER_HEIGHT_M, pressured),
        )
    )

    if parameters.garden_edge_count > 0:
        target = math.radians(parameters.garden_center_angle_deg)
        center_index = min(
            range(CONTOUR_COUNT),
            key=lambda index: angular_distance(
                math.atan2(
                    0.5 * (pressured[index][1] + pressured[(index + 1) % CONTOUR_COUNT][1]),
                    0.5 * (pressured[index][0] + pressured[(index + 1) % CONTOUR_COUNT][0]),
                ),
                target,
            ),
        )
        half = parameters.garden_edge_count // 2
        garden_edges = {
            (center_index - half + offset) % CONTOUR_COUNT
            for offset in range(parameters.garden_edge_count)
        }
    else:
        min_x = min(point[0] for point in pressured)
        max_x = max(point[0] for point in pressured)
        front_limit = min_x + (max_x - min_x) * (1.0 - parameters.garden_front_x_fraction)
        garden_edges = {
            index
            for index in range(CONTOUR_COUNT)
            if (
                0.5 * (pressured[index][0] + pressured[(index + 1) % CONTOUR_COUNT][0])
                <= front_limit
                and abs(
                    0.5 * (pressured[index][1] + pressured[(index + 1) % CONTOUR_COUNT][1])
                    - parameters.garden_center_y_m
                )
                <= parameters.garden_half_span_y_m
            )
        }
    if len(garden_edges) < 4:
        raise ValueError(f"Garden aperture is too small: {len(garden_edges)} edges")

    data = MeshData()
    ring_indices: list[list[int]] = []
    for z, contour in rings:
        ring_indices.append([data.vertex((point[0], point[1], z)) for point in contour])

    bottom_center = data.vertex((0.0, 0.0, BASE_Z_M))
    for index in range(CONTOUR_COUNT):
        following = (index + 1) % CONTOUR_COUNT
        data.face((bottom_center, ring_indices[0][following], ring_indices[0][index]), "BOTTOM_CAP")

    for section_index, (lower, upper) in enumerate(
        zip(ring_indices[:-1], ring_indices[1:], strict=True)
    ):
        for edge_index in range(CONTOUR_COUNT):
            if section_index == len(ring_indices) - 3 and edge_index in garden_edges:
                continue
            following = (edge_index + 1) % CONTOUR_COUNT
            data.face(
                (lower[edge_index], lower[following], upper[following], upper[edge_index]),
                "ORGANIC_EXTERIOR_SIDE",
            )

    # Close the omitted facade band inward.  These faces share the exact front
    # aperture vertices with the outer skin, so the garden is one watertight
    # cavity in the same mesh rather than a decorative block layered behind it.
    garden_chain = contiguous_edge_chain(tuple(sorted(garden_edges)), CONTOUR_COUNT)
    garden_boundary = (*garden_chain, (garden_chain[-1] + 1) % CONTOUR_COUNT)
    back_bottom: list[int] = []
    back_top: list[int] = []
    for index in garden_boundary:
        point = pressured[index]
        back_bottom.append(
            data.vertex((point[0] + parameters.garden_depth_m, point[1], GARDEN_BOTTOM_M))
        )
        back_top.append(
            data.vertex((point[0] + parameters.garden_depth_m, point[1], GARDEN_TOP_M))
        )
    front_bottom = [ring_indices[-3][index] for index in garden_boundary]
    front_top = [ring_indices[-2][index] for index in garden_boundary]
    for index in range(len(garden_chain)):
        data.face(
            (back_bottom[index], back_bottom[index + 1], back_top[index + 1], back_top[index]),
            "GARDEN_BACK",
        )
        data.face(
            (front_bottom[index], front_bottom[index + 1], back_bottom[index + 1], back_bottom[index]),
            "GARDEN_FLOOR",
        )
        data.face(
            (front_top[index], back_top[index], back_top[index + 1], front_top[index + 1]),
            "GARDEN_CEILING",
        )
    data.face(
        (front_bottom[0], back_bottom[0], back_top[0], front_top[0]),
        "GARDEN_JAMB",
    )
    data.face(
        (front_bottom[-1], front_top[-1], back_top[-1], back_bottom[-1]),
        "GARDEN_JAMB",
    )

    signed_roof = lambda point: roof_coordinate(point, parameters)
    high_plan, low_plan, transitions = split_polygon_at_existing_vertices(
        pressured, signed_roof
    )
    body_top_lookup = {
        (round(point[0], 9), round(point[1], 9)): index
        for point, index in zip(pressured, ring_indices[-1], strict=True)
    }
    shared_bottom_lookup: dict[tuple[float, float], int] = dict(body_top_lookup)

    def bottom_vertex(point: tuple[float, float]) -> int:
        key = (round(point[0], 9), round(point[1], 9))
        if key not in shared_bottom_lookup:
            shared_bottom_lookup[key] = data.vertex((point[0], point[1], RIVER_HEIGHT_M))
        return shared_bottom_lookup[key]

    low_bottom = [bottom_vertex(point) for point in low_plan]
    high_bottom = [bottom_vertex(point) for point in high_plan]
    data.face(low_bottom, "RIVER_ROOF")

    peak_xy = (0.0, 0.0)
    if roof_coordinate(peak_xy, parameters) > 1e-8:
        raise ValueError("Frozen Control7 roof peak must remain inside the high mass")
    maximum_peak_distance = max(math.dist(point, peak_xy) for point in high_plan)
    high_top = [
        data.vertex(
            (
                point[0],
                point[1],
                CITY_HEIGHT_M
                - parameters.high_roof_edge_drop_m
                * (math.dist(point, peak_xy) / maximum_peak_distance) ** 0.72,
            )
        )
        for point in high_plan
    ]
    high_edge_midpoints = [
        (
            0.5 * (high_plan[index][0] + high_plan[(index + 1) % len(high_plan)][0]),
            0.5 * (high_plan[index][1] + high_plan[(index + 1) % len(high_plan)][1]),
        )
        for index in range(len(high_plan))
    ]
    interface_edge_index = min(
        range(len(high_plan)),
        key=lambda index: abs(signed_roof(high_edge_midpoints[index])),
    )
    for index in range(len(high_plan)):
        following = (index + 1) % len(high_plan)
        midpoint = (
            0.5 * (high_plan[index][0] + high_plan[following][0]),
            0.5 * (high_plan[index][1] + high_plan[following][1]),
        )
        face_set = "CONNECTED_ROOF_SADDLE" if index == interface_edge_index else "CITY_HIGH_SIDE"
        data.face(
            (high_bottom[index], high_bottom[following], high_top[following], high_top[index]),
            face_set,
        )
    high_peak = data.vertex((*peak_xy, CITY_HEIGHT_M))
    for index in range(len(high_plan)):
        following = (index + 1) % len(high_plan)
        data.face((high_peak, high_top[index], high_top[following]), "CITY_HIGH_ROOF")

    envelope = create_mesh_object(
        f"{parent.name.removesuffix('_ROOT')}_CONTINUOUS_ENVELOPE",
        data,
        material,
        parent,
        smooth_face_sets=("ORGANIC_EXTERIOR_SIDE",),
        face_set_materials={
            "GARDEN_BACK": garden_material,
            "GARDEN_FLOOR": garden_material,
            "GARDEN_CEILING": garden_material,
            "GARDEN_JAMB": garden_material,
        },
    )
    envelope["classification"] = parent["classification"]
    envelope["method"] = "analytic radial union; one connected supported skin"
    envelope["exact_gcba_base"] = True
    envelope["garden_face_omission_count"] = len(garden_edges)
    return envelope, {
        "data": data,
        "raw_boundary": raw_boundary,
        "base_contour": base_contour,
        "analytic_contour": analytic,
        "pressured_contour": pressured,
        "lower_body_contour": lower_body,
        "rings": rings,
        "high_plan": high_plan,
        "low_plan": low_plan,
        "garden_edges": tuple(sorted(garden_edges)),
        "garden_chain": garden_chain,
        "garden_boundary_indices": garden_boundary,
        "garden_opening_width_m": sum(
            math.dist(pressured[index], pressured[(index + 1) % CONTOUR_COUNT])
            for index in garden_chain
        ),
        "roof_transition_indices": transitions,
    }


def contiguous_edge_chain(edges: Sequence[int], count: int) -> tuple[int, ...]:
    edge_set = set(edges)
    starts = [edge for edge in edges if (edge - 1) % count not in edge_set]
    if len(starts) != 1:
        raise ValueError(f"Garden aperture must be one contour chain, starts={starts}")
    result = []
    current = starts[0]
    while current in edge_set:
        result.append(current)
        current = (current + 1) % count
    if len(result) != len(edges):
        raise ValueError("Garden aperture edge chain is discontinuous")
    return tuple(result)


def build_river_roof_datum_deck(
    contour: Sequence[tuple[float, float]],
    material: bpy.types.Material,
    parent: bpy.types.Object,
) -> bpy.types.Object:
    """Build the real low-roof structural deck used by ``RIVER_ROOF``.

    The 8 cm closed deck spans the continuous body at the official river roof
    datum.  Its high-mass portion is internal; its low-mass portion is directly
    below the exterior roof.  The semantic pass therefore comes from a saved
    physical roof/deck object, not from a candidate-derived image proxy.
    """

    data = MeshData()
    bottom_z = RIVER_HEIGHT_M - 0.09
    top_z = RIVER_HEIGHT_M - 0.01
    bottom = [data.vertex((point[0], point[1], bottom_z)) for point in contour]
    top = [data.vertex((point[0], point[1], top_z)) for point in contour]
    data.face(tuple(reversed(bottom)), "RIVER_ROOF_DECK_UNDERSIDE")
    data.face(top, "RIVER_ROOF")
    for index in range(len(contour)):
        following = (index + 1) % len(contour)
        data.face((bottom[index], bottom[following], top[following], top[index]), "RIVER_ROOF_DECK_EDGE")
    deck = create_mesh_object(
        f"{parent.name.removesuffix('_ROOT')}_RIVER_ROOF_DATUM_DECK",
        data,
        material,
        parent,
    )
    deck["semantic_pass"] = "RIVER_ROOF"
    deck["physical_structural_deck"] = True
    deck["official_maximum_elevation_m"] = RIVER_HEIGHT_M
    return deck


def build_mass_joint(
    contour: Sequence[tuple[float, float]],
    parameters: CandidateParameters,
    material: bpy.types.Material,
    parent: bpy.types.Object,
) -> tuple[bpy.types.Object, dict[str, object]]:
    angles = [parameters.joint_angle_deg]
    if not math.isclose(
        parameters.joint_secondary_angle_deg,
        parameters.joint_angle_deg,
        abs_tol=1e-6,
    ):
        angles.append(parameters.joint_secondary_angle_deg)
    data = MeshData()
    reports = []
    for angle_deg in angles:
        target_angle = math.radians(angle_deg)
        index = min(
            range(len(contour)),
            key=lambda item: angular_distance(
                math.atan2(contour[item][1], contour[item][0]), target_angle
            ),
        )
        point = Vector(contour[index])
        radial = point.normalized()
        point += radial * parameters.joint_outset_m
        half = 0.075
        bottom = BASE_Z_M
        top = CITY_HEIGHT_M
        start = len(data.vertices)
        for z in (bottom, top):
            for dx, dy in ((-half, -half), (half, -half), (half, half), (-half, half)):
                data.vertex((point.x + dx, point.y + dy, z))
        for face in (
            (0, 3, 2, 1),
            (4, 5, 6, 7),
            (0, 1, 5, 4),
            (1, 2, 6, 5),
            (2, 3, 7, 6),
            (3, 0, 4, 7),
        ):
            data.face(tuple(start + value for value in face), "MASS_JOINT")
        reports.append(
            {
                "contour_index": index,
                "plan_angle_deg_demo": angle_deg,
                "plan_point_m": (point.x, point.y),
            }
        )
    joint = create_mesh_object(
        f"{parent.name.removesuffix('_ROOT')}_MASS_JOINT_REVEALS",
        data,
        material,
        parent,
    )
    joint["semantic_pass"] = "MASS_JOINT"
    joint["physical_facade_reveal"] = True
    joint["reveal_count"] = len(reports)
    joint["runtime_candidate"] = False
    return joint, {"reveals": reports}


def mesh_audit(object_: bpy.types.Object) -> dict[str, object]:
    mesh = object_.data
    probe = bmesh.new()
    probe.from_mesh(mesh)
    non_manifold = sum(1 for edge in probe.edges if not edge.is_manifold)
    components = 0
    remaining = set(probe.verts)
    while remaining:
        components += 1
        stack = [remaining.pop()]
        while stack:
            vertex = stack.pop()
            for edge in vertex.link_edges:
                other = edge.other_vert(vertex)
                if other in remaining:
                    remaining.remove(other)
                    stack.append(other)
    volume = abs(probe.calc_volume(signed=True)) if non_manifold == 0 else None
    probe.free()
    return {
        "vertices": len(mesh.vertices),
        "polygons": len(mesh.polygons),
        "triangles": sum(max(0, len(polygon.vertices) - 2) for polygon in mesh.polygons),
        "non_manifold_edges": non_manifold,
        "degenerate_faces": sum(1 for polygon in mesh.polygons if polygon.area < 1e-8),
        "connected_components": components,
        "closed_volume_m3": round(volume, 6) if volume is not None else None,
    }


def aggregate_bounds(objects: Sequence[bpy.types.Object]) -> dict[str, list[float]]:
    points = [
        object_.matrix_world @ vertex.co
        for object_ in objects
        if object_.type == "MESH"
        for vertex in object_.data.vertices
    ]
    minimum = [min(point[axis] for point in points) for axis in range(3)]
    maximum = [max(point[axis] for point in points) for axis in range(3)]
    return {
        "min_m": [round(value, 6) for value in minimum],
        "max_m": [round(value, 6) for value in maximum],
        "dimensions_m": [round(b - a, 6) for a, b in zip(minimum, maximum, strict=True)],
    }


def point_at(object_: bpy.types.Object, target: tuple[float, float, float]) -> None:
    direction = Vector(target) - object_.location
    object_.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def configure_scene(registration: dict[str, object]) -> dict[str, bpy.types.Object]:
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
    scene.view_settings.exposure = 0.7

    cameras: dict[str, bpy.types.Object] = {}
    for name in VIEW_ORDER:
        contract = registration["views"][name]["camera_contract"]
        camera_data = bpy.data.cameras.new(f"{name}_CONTROL7_DATA")
        camera = bpy.data.objects.new(f"{name}_CONTROL7", camera_data)
        scene.collection.objects.link(camera)
        camera_data.clip_start = float(contract["near_m"])
        camera_data.clip_end = float(contract["far_m"])
        camera_data.sensor_fit = "VERTICAL"
        camera_data.sensor_height = float(contract["sensor_height_mm"])
        camera_data.lens = float(contract["lens_mm"])
        camera_data.dof.use_dof = False
        camera.matrix_world = Matrix(contract["matrix_world_blender_z_up"])
        camera["frozen_control6_camera_contract"] = json.dumps(contract, sort_keys=True)
        cameras[name] = camera
    scene.camera = cameras["C4_CITY"]
    return cameras


def add_preview_rig(materials: dict[str, bpy.types.Material]) -> bpy.types.Object:
    bpy.ops.mesh.primitive_plane_add(size=900.0, location=(0.0, 0.0, -0.28))
    ground = bpy.context.active_object
    ground.name = "C7_PREVIEW_GROUND_ONLY_NO_CONTEXT"
    ground.data.materials.append(materials["ground"])
    ground["preview_only"] = True
    for name, light_type, location, energy, size in (
        ("C7_KEY", "AREA", (-130.0, -170.0, 220.0), 4200.0, 110.0),
        ("C7_FILL", "AREA", (170.0, 80.0, 155.0), 3000.0, 100.0),
        ("C7_RIM", "AREA", (-30.0, 140.0, 185.0), 3200.0, 85.0),
    ):
        bpy.ops.object.light_add(type=light_type, location=location)
        light = bpy.context.active_object
        light.name = name
        light.data.energy = energy
        light.data.shape = "DISK"
        light.data.size = size
        point_at(light, (0.0, 0.0, 82.0))
    bpy.ops.object.light_add(type="SUN", location=(-80.0, -120.0, 220.0))
    sun = bpy.context.active_object
    sun.name = "C7_SUN"
    sun.data.energy = 2.0
    sun.data.angle = math.radians(9.0)
    sun.rotation_euler = (math.radians(24.0), math.radians(-18.0), math.radians(-36.0))
    world = bpy.context.scene.world or bpy.data.worlds.new("C7_CLAY_WORLD")
    bpy.context.scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    if background:
        background.inputs["Color"].default_value = (0.105, 0.12, 0.135, 1.0)
        background.inputs["Strength"].default_value = 0.88
    return ground


def make_mask_material() -> bpy.types.Material:
    material = bpy.data.materials.new("MAT_CONTROL7_VALIDATION_MASK")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    for node in list(nodes):
        nodes.remove(node)
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    emission.inputs["Strength"].default_value = 1.0
    output = nodes.new("ShaderNodeOutputMaterial")
    material.node_tree.links.new(emission.outputs["Emission"], output.inputs["Surface"])
    return material


def semantic_face_copy(
    envelope: bpy.types.Object,
    build_data: dict[str, object],
    parent: bpy.types.Object,
    semantic_name: str,
    face_sets: set[str],
) -> bpy.types.Object:
    source_data: MeshData = build_data["data"]
    selected_faces = [
        face
        for face, face_set in zip(source_data.faces, source_data.face_sets, strict=True)
        if face_set in face_sets
    ]
    if not selected_faces:
        raise ValueError(f"Semantic {semantic_name} has no source faces")
    used = sorted({index for face in selected_faces for index in face})
    remap = {old: new for new, old in enumerate(used)}
    data = MeshData()
    data.vertices = [source_data.vertices[index] for index in used]
    data.faces = [tuple(remap[index] for index in face) for face in selected_faces]
    data.face_sets = [semantic_name] * len(selected_faces)
    semantic = create_mesh_object(
        f"{parent.name.removesuffix('_ROOT')}_{semantic_name}_SEMANTIC_TRANSIENT",
        data,
        envelope.data.materials[0],
        parent,
    )
    semantic["transient_validation_only"] = True
    return semantic


def render_clean(
    asset_id: str,
    cameras: dict[str, bpy.types.Object],
) -> list[str]:
    scene = bpy.context.scene
    outputs = []
    for name in VIEW_ORDER:
        scene.camera = cameras[name]
        path = PREVIEW_DIR / f"{asset_id}_{name}_CLEAN.png"
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        outputs.append(str(path.relative_to(REPO_ROOT)))
    return outputs


def render_mask_set(
    asset_id: str,
    cameras: dict[str, bpy.types.Object],
    ground: bpy.types.Object,
    envelope: bpy.types.Object,
    roof_semantics: Sequence[bpy.types.Object],
    mass_joint: bpy.types.Object,
    garden_semantic: bpy.types.Object,
) -> dict[str, list[str]]:
    scene = bpy.context.scene
    view_layer = bpy.context.view_layer
    mask_material = make_mask_material()
    mesh_objects = [object_ for object_ in scene.objects if object_.type == "MESH"]
    hide_state = {object_: object_.hide_render for object_ in mesh_objects}
    prior_override = view_layer.material_override
    prior_transparent = scene.render.film_transparent
    passes = {
        "EXTERIOR_ALPHA": [envelope],
        "RIVER_ROOF": list(roof_semantics),
        "MASS_JOINT": [mass_joint],
        "GARDEN": [garden_semantic],
    }
    outputs: dict[str, list[str]] = {name: [] for name in passes}
    try:
        scene.render.film_transparent = True
        view_layer.material_override = mask_material
        ground.hide_render = True
        for pass_name, visible in passes.items():
            visible_set = set(visible)
            for object_ in mesh_objects:
                object_.hide_render = object_ not in visible_set
            for view_name in VIEW_ORDER:
                scene.camera = cameras[view_name]
                suffix = "SILHOUETTE" if pass_name == "EXTERIOR_ALPHA" else pass_name
                path = PREVIEW_DIR / f"{asset_id}_{view_name}_{suffix}_MASK.png"
                scene.render.filepath = str(path)
                bpy.ops.render.render(write_still=True)
                outputs[pass_name].append(str(path.relative_to(REPO_ROOT)))
    finally:
        view_layer.material_override = prior_override
        scene.render.film_transparent = prior_transparent
        for object_, hidden in hide_state.items():
            object_.hide_render = hidden
    return outputs


def write_readme(asset_id: str, classification: str) -> None:
    text = bpy.data.texts.new(f"{asset_id}_README")
    text.write(
        "\n".join(
            (
                asset_id,
                classification,
                "Control7 analytic union: rounded city superellipse + convex river volume.",
                "Exact reviewed GCBA union boundary at z=0.35 m; smoothstep lobby transition.",
                "One connected skin with opposing connected 159.5/142.6 m roof fans.",
                "Physical six-level garden recess and physical MASS_JOINT facade reveal.",
                "Dedicated semantic masks derive only from actual geometry/face sets.",
                "No private image, copied CAD/model, PBR, GLB, runtime, public asset, brand or deployment.",
            )
        )
    )


def main() -> None:
    args = parse_args()
    iteration = args.iteration
    parameters = ITERATION_PARAMETERS[iteration]
    asset_id = f"VMC_TOWER_CONTROL7_ANALYTIC_{iteration:02d}"
    classification = (
        f"CONTROL7 ANALYTIC ITERATION {iteration:02d} / GCBA-DERIVED BASE + "
        "ORIGINAL ANALYTIC DEMO / NO VERIFICADO"
    )
    source_blend = SOURCE_DIR / f"{asset_id}.blend"
    validation_path = EXPORT_DIR / f"{asset_id}_validation.json"

    ensure_directories()
    if sha256(DATUM_PATH) != EXPECTED_DATUM_SHA256:
        raise ValueError("Reviewed GCBA datum hash changed; Control7 fails closed")
    registration = json.loads(CONTROL6_REGISTRATION.read_text(encoding="utf-8"))
    datums, _, datum_sha = control4.load_datums()
    if datum_sha != EXPECTED_DATUM_SHA256:
        raise ValueError("Control4 datum loader disagrees with frozen Control7 hash")
    clear_scene()
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.length_unit = "METERS"
    scene.unit_settings.scale_length = 1.0
    scene["asset_id"] = asset_id
    scene["classification"] = classification
    scene["datum_sha256"] = datum_sha
    scene["control7_metric_contract"] = "FROZEN_AXIS_CAMERA_SEMANTIC_V1"
    scene["runtime_integrated"] = False
    scene["pbr_started"] = False
    scene["private_images_used"] = False
    scene["brand_used"] = False

    root = bpy.data.objects.new(f"{asset_id}_ROOT", None)
    scene.collection.objects.link(root)
    root["asset_id"] = asset_id
    root["classification"] = classification
    root["runtime_candidate"] = False
    root["distribution_approved"] = False
    root["metric_gate"] = "PENDING_REAL_RENDER_SCORE"
    root["parameters"] = json.dumps(parameters.__dict__, sort_keys=True)

    materials = {
        "clay": create_material("MAT_C7_ANALYTIC_CLAY", (0.57, 0.61, 0.63, 1.0), 0.57),
        "garden": create_material("MAT_C7_GARDEN_RECESS", (0.10, 0.16, 0.14, 1.0), 0.72),
        "joint": create_material("MAT_C7_MASS_JOINT", (0.16, 0.19, 0.20, 1.0), 0.48),
        "ground": create_material("MAT_C7_GROUND", (0.18, 0.205, 0.225, 1.0), 0.86),
    }
    envelope, build_data = build_envelope(
        datums, parameters, materials["clay"], materials["garden"], root
    )
    river_roof_deck = build_river_roof_datum_deck(
        build_data["pressured_contour"], materials["clay"], root
    )
    joint, joint_data = build_mass_joint(
        build_data["pressured_contour"], parameters, materials["joint"], root
    )
    cameras = configure_scene(registration)
    ground = add_preview_rig(materials)
    write_readme(asset_id, classification)
    clean_outputs = render_clean(asset_id, cameras)
    garden_semantic = semantic_face_copy(
        envelope,
        build_data,
        root,
        "GARDEN",
        {"GARDEN_BACK", "GARDEN_FLOOR", "GARDEN_CEILING", "GARDEN_JAMB"},
    )
    roof_interface_semantic = semantic_face_copy(
        envelope,
        build_data,
        root,
        "RIVER_ROOF_INTERFACE",
        {"CONNECTED_ROOF_SADDLE"},
    )
    mask_outputs = render_mask_set(
        asset_id,
        cameras,
        ground,
        envelope,
        (river_roof_deck, roof_interface_semantic),
        joint,
        garden_semantic,
    )
    bpy.data.objects.remove(garden_semantic, do_unlink=True)
    bpy.data.objects.remove(roof_interface_semantic, do_unlink=True)

    envelope_audit = mesh_audit(envelope)
    river_roof_audit = mesh_audit(river_roof_deck)
    joint_audit = mesh_audit(joint)
    if envelope_audit["connected_components"] != 1:
        raise ValueError(f"Control7 envelope disconnected: {envelope_audit}")
    if envelope_audit["non_manifold_edges"] != 0:
        raise ValueError(f"Control7 envelope not manifold: {envelope_audit}")
    maximum_z = max(vertex.co.z for vertex in envelope.data.vertices)
    if not math.isclose(maximum_z, CITY_HEIGHT_M, abs_tol=1e-6):
        raise ValueError(f"Control7 high anchor changed: {maximum_z}")
    if not build_data["low_plan"] or not math.isclose(
        build_data["rings"][-1][0], RIVER_HEIGHT_M, abs_tol=1e-6
    ):
        raise ValueError("Control7 low roof anchor changed")

    bpy.ops.wm.save_as_mainfile(filepath=str(source_blend), check_existing=False)
    validation = {
        "schema": "vmc.tower.control7.analytic-candidate.v1",
        "asset_id": asset_id,
        "classification": classification,
        "generated_utc": "2026-08-09",
        "iteration": iteration,
        "status": "PENDING_FROZEN_CONTRACT_SCORE",
        "source": {
            "datum_path": str(DATUM_PATH.relative_to(REPO_ROOT)),
            "datum_sha256": datum_sha,
            "dataset_url": control4.SOURCE_URL,
            "license": control4.SOURCE_LICENSE,
            "attribution": control4.SOURCE_ATTRIBUTION,
            "public_multiview_notice": str(control4.PUBLIC_REFERENCE_NOTICE.relative_to(REPO_ROOT)),
            "private_reference_used": False,
            "blocked_geometry_used": False,
            "copied_image_cad_or_model_used": False,
        },
        "contract": {
            "registration_source": str(CONTROL6_REGISTRATION.relative_to(REPO_ROOT)),
            "registration_sha256": sha256(CONTROL6_REGISTRATION),
            "candidate_derived_fit": False,
            "camera_contract_frozen": True,
            "datum_axis_frozen_m": {"x": 0.0, "y": 0.0, "bottom_z": BASE_Z_M, "top_z": CITY_HEIGHT_M},
            "semantic_passes": ["EXTERIOR_ALPHA", "RIVER_ROOF", "MASS_JOINT", "GARDEN"],
            "point_in_polygon": "signed denominator y1-y0 in scorer",
        },
        "parameters_demo_not_survey": parameters.__dict__,
        "geometry": {
            "method": "one continuous radial analytic union skin; GCBA base + smoothstep lobby transition",
            "units": "1 Blender unit = 1 meter",
            "up_axis": "Z",
            "bounds": aggregate_bounds((envelope, river_roof_deck, joint)),
            "envelope": envelope_audit,
            "river_roof_datum_deck": {
                **river_roof_audit,
                "physical_structural_deck": True,
                "semantic_pass": "RIVER_ROOF",
                "maximum_elevation_m": RIVER_HEIGHT_M,
            },
            "garden_recess": {
                "levels": 6,
                "physical_void": True,
                "part_of_continuous_envelope_mesh": True,
                "opening_edge_count": len(build_data["garden_chain"]),
                "opening_width_m": round(build_data["garden_opening_width_m"], 6),
                "face_sets": {
                    name: build_data["data"].face_sets.count(name)
                    for name in ("GARDEN_BACK", "GARDEN_FLOOR", "GARDEN_CEILING", "GARDEN_JAMB")
                },
            },
            "mass_joint": {**joint_audit, **joint_data, "physical_facade_reveal": True},
            "raw_gcba_boundary_source_vertex_count": len(build_data["raw_boundary"]),
            "base_contour_vertex_count": len(build_data["base_contour"]),
            "all_gcba_outer_corners_retained": True,
            "analytic_contour_vertex_count": len(build_data["analytic_contour"]),
            "roof_transition_indices": list(build_data["roof_transition_indices"]),
            "official_height_anchors_m": {"city": CITY_HEIGHT_M, "river": RIVER_HEIGHT_M},
            "garden_elevations_m_demo": {"bottom": GARDEN_BOTTOM_M, "top": round(GARDEN_TOP_M, 6)},
            "facade_or_pbr_built": False,
        },
        "camera_contract": {name: registration["views"][name]["camera_contract"] for name in VIEW_ORDER},
        "artifacts": {
            "source_blend": {"path": str(source_blend.relative_to(REPO_ROOT)), "sha256": sha256(source_blend)},
            "clean_previews": clean_outputs,
            "semantic_masks": mask_outputs,
            "glb_exported": False,
            "runtime_touched": False,
            "public_touched": False,
            "asset_registry_touched": False,
            "brand_or_logo_used": False,
        },
        "gates": {
            "datum_and_camera_contract": "PASS_FROZEN",
            "one_continuous_skin": "PASS_GEOMETRY",
            "physical_garden_26_31": "PASS_GEOMETRY_PENDING_METRIC",
            "dedicated_semantic_passes": "PASS_RENDERED_PENDING_METRIC",
            "quantitative_multiview": "PENDING",
            "independent_visual_review": "BLOCKED_PENDING_QUANTITATIVE_PASS",
            "stage2_pbr": "BLOCKED",
            "glb_lods": "BLOCKED",
            "runtime": "BLOCKED",
            "distribution": "BLOCKED_NOT_APPROVED",
        },
        "known_limits": [
            "Only GCBA base coordinates and the 142.6/159.5 m height anchors are source-grounded; every curved upper-body parameter is an original DEMO hypothesis.",
            "The public photos are validation evidence only and are not loaded, copied or embedded.",
            "No physical-fidelity, official-brand or digital-twin claim is made.",
        ],
    }
    validation_path.write_text(json.dumps(validation, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(validation["geometry"], indent=2, sort_keys=True))
    print(f"Saved {source_blend.relative_to(REPO_ROOT)}")
    print(f"Saved {validation_path.relative_to(REPO_ROOT)}")
    print(f"{asset_id} remains DEMO / NO VERIFICADO and runtime-blocked")


if __name__ == "__main__":
    main()
