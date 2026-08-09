"""Build ``VMC_TOWER_CONTROL6_BREP_01`` as two supported low-poly solids.

Control6 is a clean method break from the failed cage height-fields.  It uses
the two GCBA feature polygons and their nine nominally shared vertex pairs as
the exact base limits.  Above the datum footprint, each solid is described
only by explicit polygon loops and straight loft faces.  There are no Coons
patches, harmonic maps, quadratic fits, splines, floating slabs or undersides.

The upper body is a camera-calibrated DEMO hypothesis: a bilateral-fin city
outline and an explicit circular bow with exact 3.0 m sagitta / 37.6 m chord.
The CITY solid reaches 159.5 m through a contained polygonal crown; the RIVER
solid closes at 142.6 m.  Both solids retain the same vertical GCBA interface
through the low roof.  No Stage 2, PBR, GLB, runtime, publication or logo.
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

import bmesh
import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
CAGE03_SCRIPT = SCRIPT_PATH.with_name("build_tower_control5_cage03.py")
SPEC = importlib.util.spec_from_file_location(
    "vmc_control6_render_audit_helpers", CAGE03_SCRIPT
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load reviewed render helpers from {CAGE03_SCRIPT}")
cage03 = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = cage03
SPEC.loader.exec_module(cage03)
cage02 = cage03.cage02
base = cage03.base


ASSET_ID = "VMC_TOWER_CONTROL6_BREP_01"
CLASSIFICATION = (
    "CONTROL 6 BREP 01 / EXACT GCBA BASE + DISCRETE CAMERA-CALIBRATED LOOPS / "
    "DEMO / NO VERIFICADO"
)
SOURCE_BLEND = REPO_ROOT / f"blender/source/{ASSET_ID}.blend"
PREVIEW_DIR = REPO_ROOT / "blender/previews"
VALIDATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_validation.json"
REGISTRATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_registration.json"

RIVER_SAGITTA_M = 3.0
RIVER_CHORD_M = 37.6
URBAN_FIN_DEPTH_M = 1.80
URBAN_FIN_BAND_RATIO = 0.10
OUTER_VERTEX_COUNT = 33
CROWN_SPRING_M = base.RIVER_HEIGHT_M
CROWN_VERTICAL_START_M = 145.0
CROWN_SCALE_X = 0.45
CROWN_SCALE_Y = 0.68
CROWN_SHIFT_X_M = -0.8
CROWN_SHIFT_Y_M = 0.8

BODY_SECTIONS = (
    (0.35, 0.00),
    (base.LOBBY_DATUM_M, 1.00),
    (32.0, 1.00),
    (64.0, 1.00),
    (base.GARDEN_BOTTOM_M, 1.00),
    (base.COMMON_CAGE_TOP_M, 1.00),
    (base.RIVER_HEIGHT_M, 1.00),
)

CALIBRATION_LANDMARKS = {
    "C4_CITY": {
        "reference_outer_left_x": 0.386,
        "reference_outer_right_x": 0.724,
        "reference_high_crown_left_x": 0.414,
        "reference_high_crown_right_x": 0.690,
        "reference_high_crown_to_outer_width_ratio": 0.816568,
    },
    "C4_RIVER": {
        "reference_outer_left_x": 0.498,
        "reference_outer_right_x": 0.820,
        "reference_high_crown_left_x": 0.614,
        "reference_high_crown_right_x": 0.760,
        "reference_high_crown_to_outer_width_ratio": 0.453416,
    },
    "C4_OBLIQUE": {
        "reference_outer_left_x": 0.154,
        "reference_outer_right_x": 0.816,
        "reference_high_crown_left_x": 0.420,
        "reference_high_crown_right_x": 0.610,
        "reference_high_crown_to_outer_width_ratio": 0.287009,
    },
    "C4_ELEVATED": {
        "reference_outer_left_x": 0.502,
        "reference_outer_right_x": 0.650,
        "reference_high_crown_left_x": 0.550,
        "reference_high_crown_right_x": 0.620,
        "reference_high_crown_to_outer_width_ratio": 0.472973,
    },
}

FACE_SET_MATERIALS = {
    "BOTTOM_CAP": 0,
    "CITY_OUTER_SIDE": 0,
    "RIVER_OUTER_SIDE": 0,
    "SHARED_INTERFACE_SIDE": 0,
    "CITY_CROWN_SKIRT": 0,
    "CITY_HIGH_SIDE": 0,
    "CITY_HIGH_ROOF": 0,
    "RIVER_LOW_ROOF": 0,
}


def override_helper_identity() -> None:
    for module in (cage03, cage02, base):
        module.ASSET_ID = ASSET_ID
        module.CLASSIFICATION = CLASSIFICATION
        module.SOURCE_BLEND = SOURCE_BLEND
        module.PREVIEW_DIR = PREVIEW_DIR
        module.VALIDATION_PATH = VALIDATION_PATH
        module.RIVER_SAGITTA_M = RIVER_SAGITTA_M
        module.RIVER_CHORD_M = RIVER_CHORD_M
    cage03.REGISTRATION_PATH = REGISTRATION_PATH


override_helper_identity()


@dataclass
class PolyBuilder:
    vertices: list[tuple[float, float, float]]
    faces: list[tuple[int, ...]]
    face_sets: list[str]

    def __init__(self) -> None:
        self.vertices = []
        self.faces = []
        self.face_sets = []

    def add_vertex(self, point: tuple[float, float, float]) -> int:
        index = len(self.vertices)
        self.vertices.append(point)
        return index

    def add_face(self, indices: Sequence[int], face_set: str) -> None:
        if len(indices) < 3:
            raise ValueError(f"B-rep face {face_set} requires at least three vertices")
        self.faces.append(tuple(indices))
        self.face_sets.append(face_set)


def canonical_shared_boundary_report(
    datums: dict[int, base.Datum],
) -> dict[str, object]:
    city = datums[base.CITY_ID]
    river = datums[base.RIVER_ID]
    matches: list[dict[str, object]] = []
    for city_index, city_point in enumerate(city.points):
        river_index, river_point = min(
            enumerate(river.points),
            key=lambda item: (Vector(item[1]) - Vector(city_point)).length_squared,
        )
        disagreement = (Vector(river_point) - Vector(city_point)).length
        if disagreement <= 0.08:
            matches.append(
                {
                    "city_index": city_index,
                    "river_index": river_index,
                    "canonical_point": (
                        (city_point[0] + river_point[0]) * 0.5,
                        (city_point[1] + river_point[1]) * 0.5,
                    ),
                    "source_pair_disagreement_m": disagreement,
                }
            )
    matches.sort(key=lambda item: item["canonical_point"][1])
    unique: list[dict[str, object]] = []
    for match in matches:
        if not unique or (
            Vector(match["canonical_point"]) - Vector(unique[-1]["canonical_point"])
        ).length > 0.05:
            unique.append(match)
    if len(unique) != 9:
        raise ValueError(f"Control6 GCBA interface changed: {len(unique)} != 9")
    disagreements = [item["source_pair_disagreement_m"] for item in unique]
    return {
        "points": tuple(item["canonical_point"] for item in unique),
        "matched_vertex_pairs": tuple(
            {
                "city_index": item["city_index"],
                "river_index": item["river_index"],
                "source_pair_disagreement_m": item["source_pair_disagreement_m"],
            }
            for item in unique
        ),
        "source_pair_rms_disagreement_m": math.sqrt(
            sum(value * value for value in disagreements) / len(disagreements)
        ),
        "source_pair_maximum_disagreement_m": max(disagreements),
    }


def allocate_segment_intervals(
    points: Sequence[tuple[float, float]], target_count: int
) -> list[int]:
    segment_count = len(points) - 1
    total_intervals = target_count - 1
    if total_intervals < segment_count:
        raise ValueError("Target count cannot retain every source polyline vertex")
    lengths = [math.dist(start, end) for start, end in zip(points, points[1:])]
    extra_count = total_intervals - segment_count
    total_length = sum(lengths)
    exact_extras = [extra_count * length / total_length for length in lengths]
    extras = [int(math.floor(value)) for value in exact_extras]
    remainder = extra_count - sum(extras)
    order = sorted(
        range(segment_count),
        key=lambda index: (exact_extras[index] - extras[index], lengths[index]),
        reverse=True,
    )
    for index in order[:remainder]:
        extras[index] += 1
    return [1 + value for value in extras]


def densify_polyline_preserve_vertices(
    points: Sequence[tuple[float, float]], target_count: int
) -> tuple[tuple[float, float], ...]:
    intervals = allocate_segment_intervals(points, target_count)
    result = [points[0]]
    for start, end, count in zip(points[:-1], points[1:], intervals, strict=True):
        for index in range(1, count + 1):
            result.append(cage02.mix_point(start, end, index / count))
    if len(result) != target_count:
        raise ValueError(f"Densified path count changed: {len(result)} != {target_count}")
    return tuple(result)


def raw_feature_outer_paths(
    datums: dict[int, base.Datum], seam: Sequence[tuple[float, float]]
) -> dict[str, tuple[tuple[float, float], ...]]:
    city = datums[base.CITY_ID]
    river = datums[base.RIVER_ID]
    if len(city.points) != 18 or len(river.points) != 26:
        raise ValueError("Control6 audited GCBA feature vertex counts changed")
    city_outer_source = (seam[0], *city.points[2:11], seam[-1])
    river_outer_source = (seam[0], *reversed(river.points[9:26]), seam[-1])
    return {
        "city": densify_polyline_preserve_vertices(
            city_outer_source, OUTER_VERTEX_COUNT
        ),
        "river": densify_polyline_preserve_vertices(
            river_outer_source, OUTER_VERTEX_COUNT
        ),
        "city_source": city_outer_source,
        "river_source": river_outer_source,
    }


def manual_offset_chain(
    start: tuple[float, float],
    end: tuple[float, float],
    offsets_y: Sequence[float],
) -> tuple[tuple[float, float], ...]:
    count = len(offsets_y)
    return tuple(
        (
            cage02.mix(start[0], end[0], index / (count - 1)),
            cage02.mix(start[1], end[1], index / (count - 1)) + offset,
        )
        for index, offset in enumerate(offsets_y)
    )


def ideal_city_outer_path(
    datums: dict[int, base.Datum], seam: Sequence[tuple[float, float]]
) -> tuple[tuple[float, float], ...]:
    city = datums[base.CITY_ID]
    urban_lower = (city.bbox[0], city.bbox[1])
    urban_upper = (city.bbox[0], city.bbox[3])
    lower = manual_offset_chain(
        seam[0], urban_lower, (0.0, -0.30, -0.68, -1.02, -1.16, -1.02, -0.68, -0.30, 0.0)
    )
    offsets_x = (
        0.0,
        0.0,
        0.65,
        URBAN_FIN_DEPTH_M,
        URBAN_FIN_DEPTH_M,
        URBAN_FIN_DEPTH_M,
        URBAN_FIN_DEPTH_M,
        URBAN_FIN_DEPTH_M,
        URBAN_FIN_DEPTH_M,
        URBAN_FIN_DEPTH_M,
        URBAN_FIN_DEPTH_M,
        URBAN_FIN_DEPTH_M,
        URBAN_FIN_DEPTH_M,
        URBAN_FIN_DEPTH_M,
        0.65,
        0.0,
        0.0,
    )
    urban = tuple(
        (
            city.bbox[0] + offsets_x[index],
            cage02.mix(city.bbox[1], city.bbox[3], index / 16.0),
        )
        for index in range(17)
    )
    upper = manual_offset_chain(
        urban_upper, seam[-1], (0.0, 0.25, 0.55, 0.82, 0.92, 0.82, 0.55, 0.25, 0.0)
    )
    result = (*lower, *urban[1:], *upper[1:])
    if len(result) != OUTER_VERTEX_COUNT:
        raise ValueError(f"Control6 city outer loop changed: {len(result)}")
    return result


def circular_bow_points(
    lower: tuple[float, float], upper: tuple[float, float], count: int = 17
) -> tuple[tuple[float, float], ...]:
    if not math.isclose(upper[1] - lower[1], RIVER_CHORD_M, abs_tol=1e-9):
        raise ValueError("Control6 bow endpoints changed the 37.6 m chord")
    chord_x = 0.5 * (lower[0] + upper[0])
    center_y = 0.5 * (lower[1] + upper[1])
    radius = RIVER_CHORD_M * RIVER_CHORD_M / (8.0 * RIVER_SAGITTA_M) + 0.5 * RIVER_SAGITTA_M
    center_x = chord_x + RIVER_SAGITTA_M - radius
    result = []
    for index in range(count):
        y = cage02.mix(lower[1], upper[1], index / (count - 1))
        x = center_x + math.sqrt(max(0.0, radius * radius - (y - center_y) ** 2))
        result.append((x, y))
    return tuple(result)


def ideal_river_outer_path(
    datums: dict[int, base.Datum], seam: Sequence[tuple[float, float]]
) -> tuple[tuple[float, float], ...]:
    river = datums[base.RIVER_ID]
    bow_center_y = river.centroid[1]
    bow_chord_x = river.bbox[2] - RIVER_SAGITTA_M
    lower = (bow_chord_x, bow_center_y - 0.5 * RIVER_CHORD_M)
    upper = (bow_chord_x, bow_center_y + 0.5 * RIVER_CHORD_M)
    bow = circular_bow_points(lower, upper)
    lower_shoulder = list(
        manual_offset_chain(
            seam[0], lower, (0.0, -0.42, -0.86, -1.20, -1.38, -1.20, -0.82, -0.36, 0.0)
        )
    )
    lower_tangent = Vector(bow[1]) - Vector(bow[0])
    lower_tangent.normalize()
    lower_shoulder[-2] = tuple(Vector(lower) - lower_tangent * 1.8)

    upper_shoulder = list(
        manual_offset_chain(
            upper, seam[-1], (0.0, 0.38, 0.82, 1.20, 1.42, 1.20, 0.82, 0.38, 0.0)
        )
    )
    upper_tangent = Vector(bow[-1]) - Vector(bow[-2])
    upper_tangent.normalize()
    upper_shoulder[1] = tuple(Vector(upper) + upper_tangent * 1.8)
    result = (*lower_shoulder, *bow[1:], *upper_shoulder[1:])
    if len(result) != OUTER_VERTEX_COUNT:
        raise ValueError(f"Control6 river outer loop changed: {len(result)}")
    return result


def blend_paths(
    first: Sequence[tuple[float, float]],
    second: Sequence[tuple[float, float]],
    progress: float,
) -> tuple[tuple[float, float], ...]:
    return tuple(
        cage02.mix_point(start, end, progress)
        for start, end in zip(first, second, strict=True)
    )


def compose_city_loop(
    outer_lower_to_upper: Sequence[tuple[float, float]],
    seam_lower_to_upper: Sequence[tuple[float, float]],
) -> tuple[tuple[float, float], ...]:
    loop = (
        *outer_lower_to_upper,
        *tuple(reversed(seam_lower_to_upper))[1:-1],
    )
    if len(loop) != OUTER_VERTEX_COUNT + len(seam_lower_to_upper) - 2:
        raise ValueError("Control6 city loop correspondence changed")
    return ensure_ccw(loop)


def compose_river_loop(
    seam_lower_to_upper: Sequence[tuple[float, float]],
    outer_lower_to_upper: Sequence[tuple[float, float]],
) -> tuple[tuple[float, float], ...]:
    loop = (
        *seam_lower_to_upper,
        *tuple(reversed(outer_lower_to_upper))[1:-1],
    )
    if len(loop) != OUTER_VERTEX_COUNT + len(seam_lower_to_upper) - 2:
        raise ValueError("Control6 river loop correspondence changed")
    return ensure_ccw(loop)


def ensure_ccw(
    points: Sequence[tuple[float, float]],
) -> tuple[tuple[float, float], ...]:
    result = tuple(points)
    return result if base.polygon_area(result) > 0.0 else tuple(reversed(result))


def anisotropic_contained_loop(
    points: Sequence[tuple[float, float]],
    scale_x: float,
    scale_y: float,
    shift_x: float,
    shift_y: float,
) -> tuple[tuple[float, float], ...]:
    center = base.polygon_centroid(points)
    return tuple(
        (
            center[0] + (point[0] - center[0]) * scale_x + shift_x,
            center[1] + (point[1] - center[1]) * scale_y + shift_y,
        )
        for point in points
    )


def point_in_polygon(
    point: tuple[float, float], polygon: Sequence[tuple[float, float]]
) -> bool:
    x, y = point
    inside = False
    previous = polygon[-1]
    for current in polygon:
        x0, y0 = previous
        x1, y1 = current
        if (y0 > y) != (y1 > y):
            crossing = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
            if x < crossing:
                inside = not inside
        previous = current
    return inside


def create_loft_solid(
    name: str,
    loops: Sequence[tuple[float, Sequence[tuple[float, float]]]],
    side_face_set: Callable[[int, int, float, float], str],
    top_face_set: str,
    material: bpy.types.Material,
    parent: bpy.types.Object,
) -> tuple[bpy.types.Object, PolyBuilder, list[list[int]]]:
    if len({len(points) for _, points in loops}) != 1:
        raise ValueError(f"{name} loop correspondence is not one-to-one")
    count = len(loops[0][1])
    builder = PolyBuilder()
    loop_indices: list[list[int]] = []
    for z, points in loops:
        loop_indices.append(
            [builder.add_vertex((point[0], point[1], z)) for point in points]
        )

    bottom_center_xy = base.polygon_centroid(loops[0][1])
    bottom_center = builder.add_vertex((*bottom_center_xy, loops[0][0]))
    for index in range(count):
        following = (index + 1) % count
        builder.add_face(
            (bottom_center, loop_indices[0][following], loop_indices[0][index]),
            "BOTTOM_CAP",
        )

    for section_index, (lower, upper) in enumerate(
        zip(loop_indices[:-1], loop_indices[1:], strict=True)
    ):
        lower_z = loops[section_index][0]
        upper_z = loops[section_index + 1][0]
        for edge_index in range(count):
            following = (edge_index + 1) % count
            builder.add_face(
                (
                    lower[edge_index],
                    lower[following],
                    upper[following],
                    upper[edge_index],
                ),
                side_face_set(section_index, edge_index, lower_z, upper_z),
            )

    top_center_xy = base.polygon_centroid(loops[-1][1])
    top_center = builder.add_vertex((*top_center_xy, loops[-1][0]))
    for index in range(count):
        following = (index + 1) % count
        builder.add_face(
            (loop_indices[-1][index], loop_indices[-1][following], top_center),
            top_face_set,
        )

    mesh = bpy.data.meshes.new(f"{name}_MESH")
    mesh.from_pydata(builder.vertices, [], builder.faces)
    if mesh.validate(verbose=False):
        raise ValueError(f"Blender repaired invalid B-rep topology for {name}")
    mesh.update(calc_edges=True)
    normal_mesh = bmesh.new()
    normal_mesh.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(normal_mesh, faces=normal_mesh.faces)
    normal_mesh.to_mesh(mesh)
    normal_mesh.free()
    mesh.update(calc_edges=True)
    base.assign_planar_uv(mesh)

    object_ = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(object_)
    object_.parent = parent
    mesh.materials.append(material)
    for polygon, face_set in zip(mesh.polygons, builder.face_sets, strict=True):
        polygon.material_index = 0
        polygon.use_smooth = face_set == "RIVER_OUTER_SIDE"
    object_["classification"] = CLASSIFICATION
    object_["closed_supported_brep"] = True
    object_["face_sets"] = json.dumps(dict(Counter(builder.face_sets)), sort_keys=True)
    object_["runtime_candidate"] = False
    return object_, builder, loop_indices


def city_side_face_set(
    _: int, edge_index: int, lower_z: float, upper_z: float
) -> str:
    if lower_z >= CROWN_VERTICAL_START_M:
        return "CITY_HIGH_SIDE"
    if lower_z >= CROWN_SPRING_M:
        return "CITY_CROWN_SKIRT"
    return "CITY_OUTER_SIDE" if edge_index < OUTER_VERTEX_COUNT - 1 else "SHARED_INTERFACE_SIDE"


def river_side_face_set(
    _: int, edge_index: int, __: float, ___: float
) -> str:
    return "SHARED_INTERFACE_SIDE" if edge_index < 8 else "RIVER_OUTER_SIDE"


def build_breps(
    datums: dict[int, base.Datum], root: bpy.types.Object
) -> tuple[dict[str, bpy.types.Object], dict[str, object]]:
    seam_report = canonical_shared_boundary_report(datums)
    seam = seam_report["points"]
    raw_paths = raw_feature_outer_paths(datums, seam)
    city_ideal_outer = ideal_city_outer_path(datums, seam)
    river_ideal_outer = ideal_river_outer_path(datums, seam)

    city_body_loops = [
        (
            z,
            compose_city_loop(
                blend_paths(raw_paths["city"], city_ideal_outer, morph), seam
            ),
        )
        for z, morph in BODY_SECTIONS
    ]
    river_loops = [
        (
            z,
            compose_river_loop(
                seam, blend_paths(raw_paths["river"], river_ideal_outer, morph)
            ),
        )
        for z, morph in BODY_SECTIONS
    ]
    city_spring_loop = city_body_loops[-1][1]
    city_crown_loop = anisotropic_contained_loop(
        city_spring_loop,
        CROWN_SCALE_X,
        CROWN_SCALE_Y,
        CROWN_SHIFT_X_M,
        CROWN_SHIFT_Y_M,
    )
    if not all(point_in_polygon(point, city_spring_loop) for point in city_crown_loop):
        raise ValueError("Control6 high crown loop is not supported by the CITY body")
    city_loops = [
        *city_body_loops,
        (CROWN_VERTICAL_START_M, city_crown_loop),
        (base.CITY_HEIGHT_M, city_crown_loop),
    ]

    clay = base.make_clay_material(
        "MAT_CONTROL6_BREP_SINGLE_CLAY", (0.56, 0.60, 0.62, 1.0), 0.58
    )
    city_object, city_builder, city_indices = create_loft_solid(
        f"{ASSET_ID}_CITY_SOLID",
        city_loops,
        city_side_face_set,
        "CITY_HIGH_ROOF",
        clay,
        root,
    )
    river_object, river_builder, river_indices = create_loft_solid(
        f"{ASSET_ID}_RIVER_SOLID",
        river_loops,
        river_side_face_set,
        "RIVER_LOW_ROOF",
        clay,
        root,
    )
    city_object["gcba_feature_id"] = base.CITY_ID
    river_object["gcba_feature_id"] = base.RIVER_ID
    city_object["official_height_m"] = base.CITY_HEIGHT_M
    river_object["official_height_m"] = base.RIVER_HEIGHT_M
    city_object["crown_supported_inside_spring_loop"] = True
    river_object["circular_bow_sagitta_m_demo"] = RIVER_SAGITTA_M

    return {"city": city_object, "river": river_object}, {
        "seam_report": seam_report,
        "seam": seam,
        "raw_paths": raw_paths,
        "city_ideal_outer": city_ideal_outer,
        "river_ideal_outer": river_ideal_outer,
        "city_loops": city_loops,
        "river_loops": river_loops,
        "city_crown_loop": city_crown_loop,
        "city_builder": city_builder,
        "river_builder": river_builder,
        "city_indices": city_indices,
        "river_indices": river_indices,
    }


def mesh_audit(object_: bpy.types.Object) -> dict[str, object]:
    metrics = base.mesh_metrics(object_.data)
    probe = bmesh.new()
    probe.from_mesh(object_.data)
    volume = abs(probe.calc_volume(signed=True))
    probe.free()
    return {**metrics, "closed_volume_m3": round(volume, 6)}


def aggregate_bounds(objects: Sequence[bpy.types.Object]) -> dict[str, object]:
    points = [
        object_.matrix_world @ vertex.co
        for object_ in objects
        for vertex in object_.data.vertices
    ]
    minimum = tuple(min(point[axis] for point in points) for axis in range(3))
    maximum = tuple(max(point[axis] for point in points) for axis in range(3))
    return {
        "min_m": [round(value, 6) for value in minimum],
        "max_m": [round(value, 6) for value in maximum],
        "dimensions_m": [
            round(maximum[axis] - minimum[axis], 6) for axis in range(3)
        ],
    }


def bow_audit(path: Sequence[tuple[float, float]]) -> dict[str, object]:
    # The explicit ideal river path is shoulder(9), bow[1:](16), shoulder[1:](8).
    bow = path[8:25]
    chord = bow[-1][1] - bow[0][1]
    chord_x = 0.5 * (bow[0][0] + bow[-1][0])
    sagitta = max(point[0] for point in bow) - chord_x
    lower_shoulder_direction = Vector(path[8]) - Vector(path[7])
    lower_bow_direction = Vector(path[9]) - Vector(path[8])
    upper_bow_direction = Vector(path[24]) - Vector(path[23])
    upper_shoulder_direction = Vector(path[25]) - Vector(path[24])
    return {
        "construction": "17 explicit samples of one circle; no spline/quadratic fit",
        "chord_m": round(chord, 9),
        "sagitta_m": round(sagitta, 9),
        "lower_polygon_tangent_join_angle_deg": round(
            math.degrees(lower_shoulder_direction.angle(lower_bow_direction)), 9
        ),
        "upper_polygon_tangent_join_angle_deg": round(
            math.degrees(upper_bow_direction.angle(upper_shoulder_direction)), 9
        ),
        "c1_design_guide": True,
        "polygonal_brep_not_analytic_curve": True,
    }


def interface_gap_audit(build_data: dict[str, object]) -> dict[str, object]:
    city_loops = build_data["city_loops"][: len(BODY_SECTIONS)]
    river_loops = build_data["river_loops"]
    gaps = []
    seam_set = build_data["seam"]
    for (city_z, city_loop), (river_z, river_loop) in zip(
        city_loops, river_loops, strict=True
    ):
        if not math.isclose(city_z, river_z, abs_tol=1e-9):
            raise ValueError("Control6 shared interface section heights diverged")
        for point in seam_set:
            city_nearest = min(math.dist(point, candidate) for candidate in city_loop)
            river_nearest = min(math.dist(point, candidate) for candidate in river_loop)
            gaps.extend((city_nearest, river_nearest))
    return {
        "section_count": len(BODY_SECTIONS),
        "segment_count_per_section": len(seam_set) - 1,
        "maximum_plan_gap_m": round(max(gaps), 12),
        "rms_plan_gap_m": round(
            math.sqrt(sum(value * value for value in gaps) / len(gaps)), 12
        ),
        "vertical_through_low_roof": True,
        "duplicate_coplanar_faces_are_brep_interface_only": True,
    }


def projected_width_ratios(
    body_points: Sequence[tuple[float, float]],
    crown_points: Sequence[tuple[float, float]],
) -> dict[str, object]:
    results = {}
    for name, (world_position, world_target, _) in base.QA_CAMERA_SPECS.items():
        camera = Vector(base.qa_world_to_blender(world_position))
        target = Vector(base.qa_world_to_blender(world_target))
        forward = Vector((target.x - camera.x, target.y - camera.y))
        forward.normalize()
        image_right = Vector((forward.y, -forward.x))

        def width(points: Sequence[tuple[float, float]]) -> float:
            values = [Vector(point).dot(image_right) for point in points]
            return max(values) - min(values)

        body_width = width(body_points)
        crown_width = width(crown_points)
        results[name] = {
            "body_width_m": round(body_width, 6),
            "high_crown_width_m": round(crown_width, 6),
            "model_high_crown_to_body_width_ratio": round(
                crown_width / body_width, 6
            ),
            "reference_landmark_ratio": CALIBRATION_LANDMARKS[name][
                "reference_high_crown_to_outer_width_ratio"
            ],
        }
    return results


def validate(
    objects: dict[str, bpy.types.Object],
    build_data: dict[str, object],
    datum_sha256: str,
) -> dict[str, object]:
    audits = {name: mesh_audit(object_) for name, object_ in objects.items()}
    for name, audit in audits.items():
        if audit["connected_components"] != 1:
            raise ValueError(f"Control6 {name} B-rep is disconnected: {audit}")
        if audit["non_manifold_edges"] != 0 or audit["degenerate_faces"] != 0:
            raise ValueError(f"Control6 {name} B-rep is not closed: {audit}")
        if audit["closed_volume_m3"] <= 0.0:
            raise ValueError(f"Control6 {name} B-rep has no supported volume")

    city_max = max(
        (objects["city"].matrix_world @ vertex.co).z
        for vertex in objects["city"].data.vertices
    )
    river_max = max(
        (objects["river"].matrix_world @ vertex.co).z
        for vertex in objects["river"].data.vertices
    )
    if not math.isclose(city_max, base.CITY_HEIGHT_M, abs_tol=1e-4):
        raise ValueError(f"Control6 CITY height changed: {city_max}")
    if not math.isclose(river_max, base.RIVER_HEIGHT_M, abs_tol=1e-4):
        raise ValueError(f"Control6 RIVER height changed: {river_max}")

    bow = bow_audit(build_data["river_ideal_outer"])
    if not math.isclose(bow["chord_m"], RIVER_CHORD_M, abs_tol=1e-6):
        raise ValueError(f"Control6 bow chord changed: {bow}")
    if not math.isclose(bow["sagitta_m"], RIVER_SAGITTA_M, abs_tol=1e-6):
        raise ValueError(f"Control6 bow sagitta changed: {bow}")
    if max(
        bow["lower_polygon_tangent_join_angle_deg"],
        bow["upper_polygon_tangent_join_angle_deg"],
    ) > 1e-6:
        raise ValueError(f"Control6 polygon bow tangent guide changed: {bow}")

    interface = interface_gap_audit(build_data)
    if interface["maximum_plan_gap_m"] > 1e-9:
        raise ValueError(f"Control6 interface no longer coincident: {interface}")

    body_union_points = [
        *build_data["city_loops"][len(BODY_SECTIONS) - 2][1],
        *build_data["river_loops"][len(BODY_SECTIONS) - 2][1],
    ]
    projected = projected_width_ratios(
        body_union_points, build_data["city_crown_loop"]
    )
    source = build_data["seam_report"]
    total_vertices = sum(audit["vertices"] for audit in audits.values())
    total_triangles = sum(audit["triangles"] for audit in audits.values())
    return {
        "asset_id": ASSET_ID,
        "classification": CLASSIFICATION,
        "generated_utc": "2026-08-09",
        "source": {
            "datum_file": str(base.DATUM_PATH.relative_to(REPO_ROOT)),
            "datum_sha256": datum_sha256,
            "dataset_url": base.SOURCE_URL,
            "license": base.SOURCE_LICENSE,
            "attribution": base.SOURCE_ATTRIBUTION,
            "public_multiview_notice": str(
                base.PUBLIC_REFERENCE_NOTICE.relative_to(REPO_ROOT)
            ),
            "private_reference_used": False,
            "blocked_geometry_used": False,
        },
        "geometry": {
            "method": (
                "two closed supported polygon B-reps; exact GCBA base/interface, "
                "explicit discrete section loops and straight loft faces"
            ),
            "forbidden_methods_used": {
                "patches": False,
                "harmonic_parameterization": False,
                "quadratic_fit": False,
                "splines": False,
            },
            "units": "1 Blender unit = 1 meter",
            "up_axis": "Z",
            "mesh_object_count": 2,
            "shared_material_datablock_count": 1,
            "bounds": aggregate_bounds(list(objects.values())),
            "total_vertices": total_vertices,
            "total_triangles": total_triangles,
            "city_solid": audits["city"],
            "river_solid": audits["river"],
            "heights_m": {
                "city_maximum": round(city_max, 3),
                "river_maximum": round(river_max, 3),
                "difference": round(city_max - river_max, 3),
            },
            "exact_gcba_base": {
                "city_source_outer_vertex_count": len(
                    build_data["raw_paths"]["city_source"]
                ),
                "river_source_outer_vertex_count": len(
                    build_data["raw_paths"]["river_source"]
                ),
                "shared_canonical_vertex_count": len(build_data["seam"]),
                "all_source_corners_retained_by_densification": True,
                "source_pair_rms_disagreement_m": round(
                    source["source_pair_rms_disagreement_m"], 6
                ),
                "source_pair_maximum_disagreement_m": round(
                    source["source_pair_maximum_disagreement_m"], 6
                ),
            },
            "shared_vertical_interface": interface,
            "river_bow_demo": bow,
            "bilateral_city_fins_demo": {
                "depth_m": URBAN_FIN_DEPTH_M,
                "band_ratio": URBAN_FIN_BAND_RATIO,
                "two_bands": True,
                "c_or_u_plan": False,
                "dimensions_are_survey": False,
            },
            "city_crown_demo": {
                "spring_height_m": CROWN_SPRING_M,
                "vertical_start_m": CROWN_VERTICAL_START_M,
                "top_height_m": base.CITY_HEIGHT_M,
                "scale_x": CROWN_SCALE_X,
                "scale_y": CROWN_SCALE_Y,
                "shift_x_m": CROWN_SHIFT_X_M,
                "shift_y_m": CROWN_SHIFT_Y_M,
                "contained_by_spring_loop": True,
                "overhang_faces": 0,
                "underside_faces": 0,
                "floating_masses": 0,
                "top_cap": "flat coplanar triangles bounded by explicit loop",
                "dimensions_are_survey": False,
            },
            "calibration_landmarks": CALIBRATION_LANDMARKS,
            "projected_width_calibration": projected,
            "garden_built": False,
            "facade_system_built": False,
        },
        "gates": {
            "exact_gcba_base_and_interface": "PASS",
            "two_closed_supported_breps": "PASS",
            "height_datum": "PASS",
            "river_bow_3_over_37_6": "PASS_DEMO_UNVERIFIED",
            "bilateral_fin_read": "PASS_GEOMETRY_PENDING_VISUAL",
            "no_canopy_underside_cusp_floating_mass": "PASS_GEOMETRY_PENDING_VISUAL",
            "control4_registration": "PENDING_OVERLAYS",
            "independent_visual_gate": "PENDING_GE_4_EACH_AVG_GE_4_2",
            "stage2": "BLOCKED",
            "pbr_gate": "BLOCKED",
            "glb_export": "BLOCKED",
            "runtime_promotion": "BLOCKED",
            "distribution": "BLOCKED_NOT_APPROVED",
        },
        "known_risks": [
            "Only the exact base/interface and official heights are source-grounded; all upper loops and fin/crown dimensions are DEMO calibration hypotheses.",
            "The circular bow is a low-poly C1 design guide with tangent-aligned polygon edges, not an analytic runtime curve or survey claim.",
            "Iteration 01 may require at most two further bounded B-rep calibrations if the four-view gate fails.",
            "No Stage 2, PBR, GLB, runtime integration, logo or deployment is authorized.",
        ],
        "registration": {
            "schema": "vmc.control4.registration.v1",
            "status": "PENDING_OVERLAYS",
            "path": str(REGISTRATION_PATH.relative_to(REPO_ROOT)),
            "envelope_metrics_scoreable": False,
            "full_control4_gate_scoreable": False,
        },
    }


def create_root(datum_sha256: str) -> bpy.types.Object:
    root = bpy.data.objects.new(f"{ASSET_ID}_ROOT", None)
    bpy.context.scene.collection.objects.link(root)
    root["asset_id"] = ASSET_ID
    root["classification"] = CLASSIFICATION
    root["datum_sha256"] = datum_sha256
    root["geometry_method"] = (
        "two closed supported polygon B-reps with discrete section loops"
    )
    root["control5_predecessor"] = (
        "VMC_TOWER_CONTROL5_CAGE_04_02 / FROZEN / BREP METHOD REQUIRED"
    )
    root["runtime_candidate"] = False
    root["visual_gate"] = "PENDING_CONTROL6_BREP01_REVIEW"
    return root


def write_readme_text() -> None:
    text = bpy.data.texts.new(f"{ASSET_ID}_README")
    text.write(
        "\n".join(
            (
                ASSET_ID,
                CLASSIFICATION,
                "Control6 iteration 01: two closed supported low-poly B-rep solids.",
                "Exact GCBA base polygons and nine-pair canonical vertical interface.",
                "Only explicit polygon loops, circle samples and straight loft faces; no patches, harmonic map, quadratic fit or spline.",
                "CITY 159.5 m; RIVER 142.6 m; circular bow guide 3.0/37.6 m; bilateral fin bands.",
                "High crown remains contained by its spring loop: no canopy, underside or floating mass.",
                "No Stage 2, PBR, GLB, runtime integration, publication, logo or deployment.",
            )
        )
    )


def main() -> None:
    base.ensure_directories()
    base.clear_scene()
    datums, _, datum_sha256 = base.load_datums()
    base.configure_scene_metadata(datum_sha256)
    bpy.context.scene["asset_id"] = ASSET_ID
    bpy.context.scene["classification"] = CLASSIFICATION
    bpy.context.scene["source_blend"] = str(SOURCE_BLEND.relative_to(REPO_ROOT))
    bpy.context.scene["geometry_method"] = "CONTROL6_DISCRETE_POLYGON_BREP"
    bpy.context.scene["visual_gate"] = "PENDING_CONTROL6_BREP01_REVIEW"
    root = create_root(datum_sha256)
    objects, build_data = build_breps(datums, root)
    validation = validate(objects, build_data, datum_sha256)
    cameras = base.configure_preview_scene()
    validation["camera_contract"] = cage02.camera_contract(cameras)
    write_readme_text()
    clean_previews = base.render_previews(cameras)
    mask_previews = cage03.render_silhouette_masks(cameras, objects["city"])
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE_BLEND), check_existing=False)
    validation["artifacts"] = {
        "source_blend": str(SOURCE_BLEND.relative_to(REPO_ROOT)),
        "previews_clean": clean_previews,
        "silhouette_masks": mask_previews,
        "registration": str(REGISTRATION_PATH.relative_to(REPO_ROOT)),
        "glb_exported": False,
        "runtime_touched": False,
        "published": False,
        "logo_used": False,
    }
    VALIDATION_PATH.write_text(
        json.dumps(validation, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(validation["geometry"], indent=2, sort_keys=True))
    print(f"Saved {SOURCE_BLEND}")
    print(f"Saved {VALIDATION_PATH}")
    print(f"{ASSET_ID} remains DEMO / NO VERIFICADO and runtime-blocked.")


if __name__ == "__main__":
    main()
