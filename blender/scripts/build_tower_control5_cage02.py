"""Build Control5 CAGE_02 as one C1 skin with a continuous Coons crown.

This iteration exists only to test silhouette and the upper embrace in the
four immutable clay cameras.  The 3.0 m river sagitta is a camera-matched
``DEMO / NO VERIFICADO`` hypothesis, not survey evidence.  No garden cavity,
detail, PBR, GLB, runtime mutation or deployment is performed.

The script reuses deterministic audit/render helpers from CAGE_01, while
replacing the entire envelope/topology and validation contract.
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Callable, Sequence

import bmesh
import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
BASE_SCRIPT = SCRIPT_PATH.with_name("build_tower_control5_cage.py")
SPEC = importlib.util.spec_from_file_location("vmc_control5_cage01_base", BASE_SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load Control5 cage helpers from {BASE_SCRIPT}")
base = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = base
SPEC.loader.exec_module(base)


ASSET_ID = "VMC_TOWER_CONTROL5_CAGE_02"
CLASSIFICATION = "CONTROL 5 CAGE 02 / GCBA DATUM + CAMERA-MATCHED DEMO / NO VERIFICADO"
SOURCE_BLEND = REPO_ROOT / f"blender/source/{ASSET_ID}.blend"
PREVIEW_DIR = REPO_ROOT / "blender/previews"
VALIDATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_validation.json"
RIVER_SAGITTA_M = 3.0
RIVER_CHORD_M = 37.6
GRID_SEGMENTS = 12
CITY_EDGE_LOW_M = 157.2
CITY_EDGE_HIGH_M = 159.5
RIVER_EDGE_LOW_M = 142.0
RIVER_EDGE_HIGH_M = 142.6

FACE_SET_MATERIALS = {
    "BOTTOM_CAP": 0,
    "URBAN_FACADE": 0,
    "LOWER_SHOULDER_FACADE": 0,
    "RIVER_BOW_FACADE": 0,
    "UPPER_SHOULDER_FACADE": 0,
    "TOP_COONS_CAP": 0,
}

# The imported helper functions resolve their globals in ``base``.  Override
# all identity/provenance paths before invoking any of them.
base.ASSET_ID = ASSET_ID
base.CLASSIFICATION = CLASSIFICATION
base.SOURCE_BLEND = SOURCE_BLEND
base.PREVIEW_DIR = PREVIEW_DIR
base.VALIDATION_PATH = VALIDATION_PATH
base.RIVER_SAGITTA_M = RIVER_SAGITTA_M
base.FACE_SET_MATERIALS = FACE_SET_MATERIALS


def mix(a: float, b: float, progress: float) -> float:
    return a + (b - a) * progress


def mix_point(
    start: tuple[float, float], end: tuple[float, float], progress: float
) -> tuple[float, float]:
    return mix(start[0], end[0], progress), mix(start[1], end[1], progress)


def bezier_point(
    controls: Sequence[tuple[float, float]], progress: float
) -> tuple[float, float]:
    if len(controls) != 4:
        raise ValueError("Control5 shoulders require cubic Bezier controls")
    inverse = 1.0 - progress
    weights = (
        inverse**3,
        3.0 * inverse * inverse * progress,
        3.0 * inverse * progress * progress,
        progress**3,
    )
    return (
        sum(point[0] * weight for point, weight in zip(controls, weights, strict=True)),
        sum(point[1] * weight for point, weight in zip(controls, weights, strict=True)),
    )


def bezier_derivative(
    controls: Sequence[tuple[float, float]], progress: float
) -> Vector:
    inverse = 1.0 - progress
    first = Vector(controls[1]) - Vector(controls[0])
    second = Vector(controls[2]) - Vector(controls[1])
    third = Vector(controls[3]) - Vector(controls[2])
    return 3.0 * (
        inverse * inverse * first
        + 2.0 * inverse * progress * second
        + progress * progress * third
    )


def boundary_functions(
    datums: dict[int, base.Datum],
) -> dict[str, object]:
    city = datums[base.CITY_ID]
    river = datums[base.RIVER_ID]
    urban_lower = (city.bbox[0], city.bbox[1])
    urban_upper = (city.bbox[0], city.bbox[3])
    union_lower_y = min(city.bbox[1], river.bbox[1])
    union_upper_y = max(city.bbox[3], river.bbox[3])
    bow_center_y = river.centroid[1]
    half_chord = RIVER_CHORD_M / 2.0
    bow_chord_x = river.bbox[2] - RIVER_SAGITTA_M
    river_lower = (bow_chord_x, bow_center_y - half_chord)
    river_upper = (bow_chord_x, bow_center_y + half_chord)

    bow_start_derivative = Vector((4.0 * RIVER_SAGITTA_M, RIVER_CHORD_M))
    bow_end_derivative = Vector((-4.0 * RIVER_SAGITTA_M, RIVER_CHORD_M))
    tangent_scale = 0.06
    lower_controls = (
        urban_lower,
        (urban_lower[0], union_lower_y),
        tuple(Vector(river_lower) - bow_start_derivative * tangent_scale),
        river_lower,
    )
    # ``upper`` is parameterized city->river, while the exterior loop traverses
    # it river->city.  Its endpoint derivative is therefore the negative of the
    # bow derivative, giving one oriented C1/G1 boundary.
    upper_controls = (
        urban_upper,
        (urban_upper[0], union_upper_y),
        tuple(Vector(river_upper) + bow_end_derivative * tangent_scale),
        river_upper,
    )

    def urban(progress: float) -> tuple[float, float]:
        return mix_point(urban_lower, urban_upper, progress)

    def river(progress: float) -> tuple[float, float]:
        centered = 2.0 * progress - 1.0
        return (
            bow_chord_x + RIVER_SAGITTA_M * (1.0 - centered * centered),
            bow_center_y - half_chord + RIVER_CHORD_M * progress,
        )

    def lower(progress: float) -> tuple[float, float]:
        return bezier_point(lower_controls, progress)

    def upper(progress: float) -> tuple[float, float]:
        return bezier_point(upper_controls, progress)

    return {
        "urban": urban,
        "river": river,
        "lower": lower,
        "upper": upper,
        "lower_controls": lower_controls,
        "upper_controls": upper_controls,
        "bow_start_derivative": tuple(bow_start_derivative),
        "bow_end_derivative": tuple(bow_end_derivative),
        "corners": {
            "urban_lower": urban_lower,
            "river_lower": river_lower,
            "urban_upper": urban_upper,
            "river_upper": river_upper,
        },
    }


def coons_point(boundaries: dict[str, object], u: float, v: float) -> tuple[float, float]:
    urban: Callable[[float], tuple[float, float]] = boundaries["urban"]
    river: Callable[[float], tuple[float, float]] = boundaries["river"]
    lower: Callable[[float], tuple[float, float]] = boundaries["lower"]
    upper: Callable[[float], tuple[float, float]] = boundaries["upper"]
    corners: dict[str, tuple[float, float]] = boundaries["corners"]
    urban_point = Vector(urban(v))
    river_point = Vector(river(v))
    lower_point = Vector(lower(u))
    upper_point = Vector(upper(u))
    blended_boundaries = (
        urban_point * (1.0 - u)
        + river_point * u
        + lower_point * (1.0 - v)
        + upper_point * v
    )
    bilinear = (
        Vector(corners["urban_lower"]) * ((1.0 - u) * (1.0 - v))
        + Vector(corners["river_lower"]) * (u * (1.0 - v))
        + Vector(corners["urban_upper"]) * ((1.0 - u) * v)
        + Vector(corners["river_upper"]) * (u * v)
    )
    point = blended_boundaries - bilinear
    return point.x, point.y


def smoothstep(value: float) -> float:
    value = max(0.0, min(1.0, value))
    return value * value * (3.0 - 2.0 * value)


def peaked_smoothstep(value: float, peak: float) -> float:
    if value <= peak:
        return smoothstep(value / max(peak, 1e-9))
    return smoothstep((1.0 - value) / max(1.0 - peak, 1e-9))


def city_edge_height(v: float) -> float:
    # Peak aligns with grid sample 7/12 for an exact, slightly +Y-shifted max.
    return CITY_EDGE_LOW_M + (CITY_EDGE_HIGH_M - CITY_EDGE_LOW_M) * peaked_smoothstep(
        v, 7.0 / GRID_SEGMENTS
    )


def river_edge_height(v: float) -> float:
    return RIVER_EDGE_LOW_M + (RIVER_EDGE_HIGH_M - RIVER_EDGE_LOW_M) * peaked_smoothstep(
        v, 0.5
    )


def effective_u(u: float, v: float) -> float:
    lateral = 2.0 * v - 1.0
    sine = math.sin(math.pi * u)
    return max(
        0.0,
        min(1.0, u - 0.12 * sine * abs(lateral) ** 2 + 0.035 * sine * lateral),
    )


def crown_height(u: float, v: float) -> float:
    transition = smoothstep(effective_u(u, v))
    return mix(city_edge_height(v), river_edge_height(v), transition)


def exterior_loop(boundaries: dict[str, object]) -> tuple[tuple[float, float], ...]:
    lower: Callable[[float], tuple[float, float]] = boundaries["lower"]
    river: Callable[[float], tuple[float, float]] = boundaries["river"]
    upper: Callable[[float], tuple[float, float]] = boundaries["upper"]
    urban: Callable[[float], tuple[float, float]] = boundaries["urban"]
    points = [lower(index / GRID_SEGMENTS) for index in range(GRID_SEGMENTS + 1)]
    points.extend(river(index / GRID_SEGMENTS) for index in range(1, GRID_SEGMENTS + 1))
    points.extend(upper(index / GRID_SEGMENTS) for index in range(GRID_SEGMENTS - 1, -1, -1))
    points.extend(urban(index / GRID_SEGMENTS) for index in range(GRID_SEGMENTS - 1, 0, -1))
    if len(points) != GRID_SEGMENTS * 4:
        raise ValueError(f"Control5 CAGE_02 loop count changed: {len(points)}")
    if base.polygon_area(points) <= 0.0:
        raise ValueError("Control5 CAGE_02 loop orientation is not CCW")
    return tuple(points)


def transform_point(
    point: tuple[float, float],
    seed_center: tuple[float, float],
    section: base.CageSection,
) -> tuple[float, float]:
    return (
        seed_center[0]
        + section.shift_x
        + (point[0] - seed_center[0]) * section.scale_x,
        seed_center[1]
        + section.shift_y
        + (point[1] - seed_center[1]) * section.scale_y,
    )


def union_camera_seed(datums: dict[int, base.Datum]) -> tuple[tuple[float, float], ...]:
    return exterior_loop(boundary_functions(datums))


def face_set_for_edge(index: int) -> str:
    if index < GRID_SEGMENTS:
        return "LOWER_SHOULDER_FACADE"
    if index < GRID_SEGMENTS * 2:
        return "RIVER_BOW_FACADE"
    if index < GRID_SEGMENTS * 3:
        return "UPPER_SHOULDER_FACADE"
    return "URBAN_FACADE"


def one_clay_material() -> tuple[bpy.types.Material, ...]:
    return (
        base.make_clay_material(
            "MAT_C5_CAGE02_SINGLE_CLAY", (0.56, 0.60, 0.62, 1.0), 0.58
        ),
    )


def build_envelope(
    datums: dict[int, base.Datum], parent: bpy.types.Object
) -> tuple[bpy.types.Object, base.MeshBuilder, dict[str, object]]:
    boundaries = boundary_functions(datums)
    seed = exterior_loop(boundaries)
    seed_center = base.polygon_centroid(seed)
    profiles = tuple(
        tuple(transform_point(point, seed_center, section) for point in seed)
        for section in base.CAGE_SECTIONS
    )
    builder = base.MeshBuilder()
    rings: list[list[int]] = []
    for section, profile in zip(base.CAGE_SECTIONS, profiles, strict=True):
        rings.append(
            [builder.add_vertex((x, y, section.z)) for x, y in profile]
        )

    builder.add_tessellated_patch(tuple(reversed(rings[0])), "BOTTOM_CAP")
    for lower_ring, upper_ring in zip(rings, rings[1:]):
        for index in range(len(seed)):
            following = (index + 1) % len(seed)
            builder.add_face(
                (
                    lower_ring[index],
                    lower_ring[following],
                    upper_ring[following],
                    upper_ring[index],
                ),
                face_set_for_edge(index),
            )

    top_section = base.CAGE_SECTIONS[-1]
    grid_indices: list[list[int]] = []
    grid_plan: list[list[tuple[float, float]]] = []
    grid_heights: list[list[float]] = []
    for u_index in range(GRID_SEGMENTS + 1):
        u = u_index / GRID_SEGMENTS
        index_row: list[int] = []
        plan_row: list[tuple[float, float]] = []
        height_row: list[float] = []
        for v_index in range(GRID_SEGMENTS + 1):
            v = v_index / GRID_SEGMENTS
            raw_point = coons_point(boundaries, u, v)
            x, y = transform_point(raw_point, seed_center, top_section)
            z = crown_height(u, v)
            index_row.append(builder.add_vertex((x, y, z)))
            plan_row.append((x, y))
            height_row.append(z)
        grid_indices.append(index_row)
        grid_plan.append(plan_row)
        grid_heights.append(height_row)

    top_loop = [grid_indices[index][0] for index in range(GRID_SEGMENTS + 1)]
    top_loop.extend(grid_indices[GRID_SEGMENTS][index] for index in range(1, GRID_SEGMENTS + 1))
    top_loop.extend(grid_indices[index][GRID_SEGMENTS] for index in range(GRID_SEGMENTS - 1, -1, -1))
    top_loop.extend(grid_indices[0][index] for index in range(GRID_SEGMENTS - 1, 0, -1))
    if len(top_loop) != len(seed):
        raise ValueError("Control5 top/side boundary correspondence changed")

    common_ring = rings[-1]
    for index in range(len(seed)):
        following = (index + 1) % len(seed)
        builder.add_face(
            (
                common_ring[index],
                common_ring[following],
                top_loop[following],
                top_loop[index],
            ),
            face_set_for_edge(index),
        )

    for u_index in range(GRID_SEGMENTS):
        for v_index in range(GRID_SEGMENTS):
            builder.add_face(
                (
                    grid_indices[u_index][v_index],
                    grid_indices[u_index + 1][v_index],
                    grid_indices[u_index + 1][v_index + 1],
                    grid_indices[u_index][v_index + 1],
                ),
                "TOP_COONS_CAP",
            )

    mesh = bpy.data.meshes.new(f"{ASSET_ID}_ENVELOPE_MESH")
    mesh.from_pydata(builder.vertices, [], builder.faces)
    if mesh.validate(verbose=False):
        raise ValueError("Blender repaired invalid Control5 CAGE_02 topology")
    mesh.update(calc_edges=True)
    normal_mesh = bmesh.new()
    normal_mesh.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(normal_mesh, faces=normal_mesh.faces)
    normal_mesh.to_mesh(mesh)
    normal_mesh.free()
    mesh.update(calc_edges=True)
    base.assign_planar_uv(mesh)

    envelope = bpy.data.objects.new(f"{ASSET_ID}_ENVELOPE", mesh)
    bpy.context.scene.collection.objects.link(envelope)
    envelope.parent = parent
    materials = one_clay_material()
    for material in materials:
        mesh.materials.append(material)
    smooth_sets = {
        "LOWER_SHOULDER_FACADE",
        "RIVER_BOW_FACADE",
        "UPPER_SHOULDER_FACADE",
        "TOP_COONS_CAP",
    }
    for polygon, face_set in zip(mesh.polygons, builder.face_sets, strict=True):
        polygon.material_index = 0
        polygon.use_smooth = face_set in smooth_sets

    envelope["classification"] = CLASSIFICATION
    envelope["vmc_role"] = "single-c1-envelope-with-continuous-monotone-coons-crown"
    envelope["single_exterior_skin"] = True
    envelope["material_slot_count"] = 1
    envelope["vertical_crown_riser"] = False
    envelope["crown_valley"] = False
    envelope["river_sagitta_m_demo"] = RIVER_SAGITTA_M
    envelope["river_sagitta_is_survey"] = False
    envelope["winter_garden_built"] = False
    envelope["runtime_candidate"] = False
    envelope["face_sets"] = json.dumps(dict(Counter(builder.face_sets)), sort_keys=True)

    return envelope, builder, {
        "seed": seed,
        "profiles": profiles,
        "boundaries": boundaries,
        "grid_indices": grid_indices,
        "grid_plan": grid_plan,
        "grid_heights": grid_heights,
        "top_loop": top_loop,
    }


def unit_dot(first: Vector, second: Vector) -> float:
    return first.normalized().dot(second.normalized())


def tangency_metrics(boundaries: dict[str, object]) -> dict[str, float]:
    lower_controls = boundaries["lower_controls"]
    upper_controls = boundaries["upper_controls"]
    bow_start = Vector(boundaries["bow_start_derivative"])
    bow_end = Vector(boundaries["bow_end_derivative"])
    lower_start = bezier_derivative(lower_controls, 0.0)
    lower_end = bezier_derivative(lower_controls, 1.0)
    upper_start = bezier_derivative(upper_controls, 0.0)
    upper_end_reversed = -bezier_derivative(upper_controls, 1.0)
    urban_down = Vector((0.0, -1.0))
    return {
        "urban_to_lower_oriented_dot": unit_dot(urban_down, lower_start),
        "lower_to_bow_oriented_dot": unit_dot(lower_end, bow_start),
        "bow_to_upper_oriented_dot": unit_dot(bow_end, upper_end_reversed),
        "upper_to_urban_oriented_dot": unit_dot(-upper_start, urban_down),
    }


def grid_integrity(build_data: dict[str, object]) -> dict[str, object]:
    plan: list[list[tuple[float, float]]] = build_data["grid_plan"]
    heights: list[list[float]] = build_data["grid_heights"]
    minimum_u_dx = min(
        plan[u + 1][v][0] - plan[u][v][0]
        for u in range(GRID_SEGMENTS)
        for v in range(GRID_SEGMENTS + 1)
    )
    minimum_v_dy = min(
        plan[u][v + 1][1] - plan[u][v][1]
        for u in range(GRID_SEGMENTS + 1)
        for v in range(GRID_SEGMENTS)
    )
    cell_areas = []
    for u in range(GRID_SEGMENTS):
        for v in range(GRID_SEGMENTS):
            cell_areas.append(
                base.polygon_area(
                    (
                        plan[u][v],
                        plan[u + 1][v],
                        plan[u + 1][v + 1],
                        plan[u][v + 1],
                    )
                )
            )
    maximum_height_increase = max(
        heights[u + 1][v] - heights[u][v]
        for u in range(GRID_SEGMENTS)
        for v in range(GRID_SEGMENTS + 1)
    )
    return {
        "minimum_u_plan_dx_m": minimum_u_dx,
        "minimum_v_plan_dy_m": minimum_v_dy,
        "minimum_cell_projected_area_m2": min(cell_areas),
        "maximum_height_increase_city_to_river_m": maximum_height_increase,
        "plan_grid_order_preserving": minimum_u_dx > 0.0 and minimum_v_dy > 0.0,
        "all_cell_jacobians_positive": min(cell_areas) > 1e-7,
        "height_monotone_city_to_river": maximum_height_increase <= 1e-7,
        "self_intersection_proxy": (
            "PASS_ORDERED_COONS_GRID" if minimum_u_dx > 0.0 and minimum_v_dy > 0.0 and min(cell_areas) > 1e-7 else "FAIL"
        ),
    }


def face_set_adjacency(
    mesh: bpy.types.Mesh, builder: base.MeshBuilder
) -> dict[str, int]:
    edge_faces: dict[tuple[int, int], list[str]] = defaultdict(list)
    for polygon, face_set in zip(mesh.polygons, builder.face_sets, strict=True):
        vertices = list(polygon.vertices)
        for start, end in zip(vertices, (*vertices[1:], vertices[0]), strict=True):
            edge_faces[tuple(sorted((start, end)))].append(face_set)
    adjacency: Counter[str] = Counter()
    for face_sets in edge_faces.values():
        if len(face_sets) == 2 and face_sets[0] != face_sets[1]:
            adjacency[" <-> ".join(sorted(face_sets))] += 1
    return dict(sorted(adjacency.items()))


def camera_contract(cameras: dict[str, bpy.types.Object]) -> dict[str, object]:
    output: dict[str, object] = {}
    for name, (world_position, world_target, vertical_fov) in base.QA_CAMERA_SPECS.items():
        camera = cameras[name]
        expected_location = Vector(base.qa_world_to_blender(world_position))
        if (camera.location - expected_location).length > 1e-8:
            raise ValueError(f"{name} camera location changed")
        stored_position = tuple(json.loads(camera["qa_world_position_y_up"]))
        stored_target = tuple(json.loads(camera["qa_world_target_y_up"]))
        if stored_position != world_position or stored_target != world_target:
            raise ValueError(f"{name} contractual world pose metadata changed")
        output[name] = {
            "world_position_y_up_m": list(world_position),
            "world_target_y_up_m": list(world_target),
            "blender_position_z_up_m": [round(value, 9) for value in camera.location],
            "blender_target_z_up_m": [round(value, 9) for value in base.qa_world_to_blender(world_target)],
            "vertical_fov_deg": vertical_fov,
            "roll_deg": 0.0,
            "near_m": camera.data.clip_start,
            "far_m": camera.data.clip_end,
            "resolution_px": [1600, 1600],
            "sensor_fit": camera.data.sensor_fit,
            "sensor_height_mm": camera.data.sensor_height,
            "lens_mm": round(camera.data.lens, 9),
            "matrix_world_blender_z_up": [
                [round(value, 9) for value in row] for row in camera.matrix_world
            ],
            "runtime_up": [0.0, 1.0, 0.0],
            "blender_up": [0.0, 0.0, 1.0],
            "frame_conversion": camera["qa_frame_conversion"],
        }
    return output


def object_bounds(object_: bpy.types.Object) -> dict[str, object]:
    local_vertices = [vertex.co.copy() for vertex in object_.data.vertices]
    world_vertices = [object_.matrix_world @ vertex for vertex in local_vertices]

    def summarize(vertices: Sequence[Vector]) -> dict[str, list[float]]:
        minimum = [min(vertex[axis] for vertex in vertices) for axis in range(3)]
        maximum = [max(vertex[axis] for vertex in vertices) for axis in range(3)]
        return {
            "min_m": [round(value, 6) for value in minimum],
            "max_m": [round(value, 6) for value in maximum],
            "dimensions_m": [round(maximum[axis] - minimum[axis], 6) for axis in range(3)],
        }

    return {"local_z_up": summarize(local_vertices), "world_z_up": summarize(world_vertices)}


def validate(
    envelope: bpy.types.Object,
    builder: base.MeshBuilder,
    build_data: dict[str, object],
    datums: dict[int, base.Datum],
    datum_sha256: str,
) -> dict[str, object]:
    metrics = base.mesh_metrics(envelope.data)
    if metrics["non_manifold_edges"] != 0 or metrics["degenerate_faces"] != 0:
        raise ValueError(f"Control5 CAGE_02 topology integrity failed: {metrics}")
    if metrics["connected_components"] != 1:
        raise ValueError("Control5 CAGE_02 must be one connected component")
    if len(envelope.data.materials) != 1:
        raise ValueError("Control5 CAGE_02 must use one clay material")
    if envelope.modifiers:
        raise ValueError("Control5 CAGE_02 cannot retain modifiers")

    grid_indices: list[list[int]] = build_data["grid_indices"]
    vertices = [envelope.matrix_world @ vertex.co for vertex in envelope.data.vertices]
    city_maximum = max(vertices[index].z for index in grid_indices[0])
    river_maximum = max(vertices[index].z for index in grid_indices[-1])
    if not math.isclose(city_maximum, base.CITY_HEIGHT_M, abs_tol=0.001):
        raise ValueError(f"Control5 CITY maximum changed: {city_maximum}")
    if not math.isclose(river_maximum, base.RIVER_HEIGHT_M, abs_tol=0.001):
        raise ValueError(f"Control5 RIVER maximum changed: {river_maximum}")

    integrity = grid_integrity(build_data)
    if not (
        integrity["plan_grid_order_preserving"]
        and integrity["all_cell_jacobians_positive"]
        and integrity["height_monotone_city_to_river"]
    ):
        raise ValueError(f"Control5 cap fold/self-intersection risk: {integrity}")
    top_polygon_indices = [
        index
        for index, face_set in enumerate(builder.face_sets)
        if face_set == "TOP_COONS_CAP"
    ]
    minimum_top_normal_z = min(envelope.data.polygons[index].normal.z for index in top_polygon_indices)
    if minimum_top_normal_z <= 0.45:
        raise ValueError(f"Control5 cap contains near-vertical/reversed faces: {minimum_top_normal_z}")

    tangencies = tangency_metrics(build_data["boundaries"])
    if min(tangencies.values()) < 0.999:
        raise ValueError(f"Control5 plan tangency failed: {tangencies}")
    adjacency = face_set_adjacency(envelope.data, builder)
    required_top_pairs = (
        "LOWER_SHOULDER_FACADE <-> TOP_COONS_CAP",
        "RIVER_BOW_FACADE <-> TOP_COONS_CAP",
        "TOP_COONS_CAP <-> UPPER_SHOULDER_FACADE",
        "TOP_COONS_CAP <-> URBAN_FACADE",
    )
    missing = [pair for pair in required_top_pairs if adjacency.get(pair, 0) < 1]
    if missing:
        raise ValueError(f"Control5 cap is not shared with every skin sector: {missing}")

    seed = build_data["seed"]
    urban_x = min(point[0] for point in seed)
    urban_points = [point for point in seed if abs(point[0] - urban_x) < 1e-7]
    urban_width = max(point[1] for point in urban_points) - min(point[1] for point in urban_points)
    bow_maximum_x = max(point[0] for point in seed)
    bow_chord_x = bow_maximum_x - RIVER_SAGITTA_M
    bow_endpoints = [point for point in seed if abs(point[0] - bow_chord_x) < 1e-5]
    bow_chord = max(point[1] for point in bow_endpoints) - min(point[1] for point in bow_endpoints)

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
            "public_multiview_notice": str(base.PUBLIC_REFERENCE_NOTICE.relative_to(REPO_ROOT)),
            "private_reference_used": False,
            "blocked_geometry_used": False,
        },
        "geometry": {
            "method": "one C1 skin plus one continuous monotone 13x13 Coons crown grid",
            "units": "1 Blender unit = 1 meter",
            "up_axis": "Z",
            "bounds": object_bounds(envelope),
            "mesh_object_count_runtime_candidate": 1,
            "material_slot_count": len(envelope.data.materials),
            "face_sets": dict(sorted(Counter(builder.face_sets).items())),
            "face_set_shared_edge_adjacency": adjacency,
            "continuity": {
                "single_exterior_skin": True,
                "vertical_crown_riser": False,
                "crown_valley": False,
                "connected_components": metrics["connected_components"],
                "non_manifold_edges": metrics["non_manifold_edges"],
                "top_shared_with_all_four_skin_sectors": True,
            },
            "heights_m": {
                "city_regional_maximum": round(city_maximum, 3),
                "city_edge_minimum": CITY_EDGE_LOW_M,
                "river_regional_maximum": round(river_maximum, 3),
                "river_edge_minimum": RIVER_EDGE_LOW_M,
                "official_maximum_difference": round(city_maximum - river_maximum, 3),
            },
            "widths_m": {
                "urban_chord": round(urban_width, 3),
                "river_chord": round(bow_chord, 3),
                "river_sagitta_demo_camera_matched": RIVER_SAGITTA_M,
                "river_sagitta_to_chord_ratio": round(RIVER_SAGITTA_M / bow_chord, 6),
                "river_sagitta_is_survey": False,
                "combined_x_envelope": round(max(point[0] for point in seed) - min(point[0] for point in seed), 3),
                "combined_y_envelope": round(max(point[1] for point in seed) - min(point[1] for point in seed), 3),
            },
            "plan_tangency_oriented_dot": {key: round(value, 9) for key, value in tangencies.items()},
            "coons_cap_integrity": {
                key: round(value, 9) if isinstance(value, float) else value
                for key, value in integrity.items()
            },
            "minimum_top_face_normal_z": round(minimum_top_normal_z, 9),
            "projected_widths": base.projected_widths(build_data["profiles"][4]),
            "garden_landmark_only": {
                "rendered": False,
                "physical_cavity_built": False,
                "landmark_count": 4,
                "bottom_m_demo": base.GARDEN_BOTTOM_M,
                "top_m_demo": round(base.GARDEN_TOP_M, 3),
                "target_width_ratio": base.GARDEN_WIDTH_RATIO,
            },
            **metrics,
        },
        "gates": {
            "geometry_integrity": "PASS",
            "single_skin_continuity": "PASS",
            "plan_c1_tangency": "PASS",
            "coons_cap_no_fold_proxy": "PASS",
            "coons_height_monotonicity": "PASS",
            "height_datum": "PASS",
            "sagitta_camera_match": "PASS_DEMO_UNVERIFIED",
            "visual_gate": "FAIL_PENDING_INDEPENDENT_REVIEW",
            "detail_gate": "BLOCKED_CAGE_ONLY",
            "pbr_gate": "BLOCKED_CAGE_ONLY",
            "runtime_promotion": "BLOCKED",
            "distribution": "BLOCKED_NOT_APPROVED",
        },
        "known_risks": [
            "The C1 outline and Coons crown still require independent four-camera silhouette review.",
            "The 3.0 m sagitta is a camera-matched DEMO hypothesis after 2.0 m failed visually; it is not survey evidence.",
            "The ordered-grid/Jacobian audit proves no fold in this cage parameterization, not architectural fidelity.",
            "Winter garden, base, pergola and facade modulation are intentionally absent.",
            "No PBR, GLB, runtime integration, brand mark or deployment is authorized.",
        ],
    }


ORIGINAL_CREATE_ROOT = base.create_root


def create_root(datum_sha256: str) -> bpy.types.Object:
    root = ORIGINAL_CREATE_ROOT(datum_sha256)
    root["classification"] = CLASSIFICATION
    root["geometry_method"] = (
        "one C1 GCBA-union-derived envelope with a continuous monotone Coons crown; "
        "single clay material; no vertical split"
    )
    root["control5_predecessor"] = "VMC_TOWER_CONTROL5_CAGE_01 / VISUAL FAIL"
    root["cage01_sagitta_m_visual_fail"] = 2.0
    root["cage02_sagitta_m_demo"] = RIVER_SAGITTA_M
    root["cage02_sagitta_is_survey"] = False
    return root


def write_readme_text() -> None:
    text = bpy.data.texts.new(f"{ASSET_ID}_README")
    text.write(
        "\n".join(
            (
                ASSET_ID,
                CLASSIFICATION,
                "One C1 exterior skin and one continuous monotone Coons crown; one clay material.",
                "3.0 m / 37.6 m river sagitta is a camera-matched DEMO hypothesis, not survey.",
                "No vertical crown riser, valley, overlapping full solids or chromatic split.",
                "Four garden landmarks are hidden guides; cavity/detail are intentionally absent.",
                "No private imagery, blocked geometry, PBR, GLB, runtime integration or deployment.",
                "Visual gate remains FAIL pending independent four-camera review.",
            )
        )
    )


def main() -> None:
    base.ensure_directories()
    base.clear_scene()
    datums, _, datum_sha256 = base.load_datums()
    base.configure_scene_metadata(datum_sha256)
    root = create_root(datum_sha256)
    envelope, builder, build_data = build_envelope(datums, root)
    guides = base.create_garden_guides(root, datums)
    if len(guides) != 4 or any(not guide.hide_render for guide in guides):
        raise ValueError("Control5 CAGE_02 garden guides must stay hidden")
    validation = validate(envelope, builder, build_data, datums, datum_sha256)
    cameras = base.configure_preview_scene()
    validation["camera_contract"] = camera_contract(cameras)
    write_readme_text()
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE_BLEND), check_existing=False)
    validation["artifacts"] = {
        "source_blend": str(SOURCE_BLEND.relative_to(REPO_ROOT)),
        "previews": base.render_previews(cameras),
        "glb_exported": False,
        "runtime_touched": False,
    }
    VALIDATION_PATH.write_text(
        json.dumps(validation, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(validation["geometry"], indent=2, sort_keys=True))
    print(f"Saved {SOURCE_BLEND}")
    print(f"Saved {VALIDATION_PATH}")
    print("Control5 CAGE_02 remains DEMO / NO VERIFICADO and runtime-blocked.")


base.union_camera_seed = union_camera_seed
base.build_clay_materials = one_clay_material


if __name__ == "__main__":
    main()
