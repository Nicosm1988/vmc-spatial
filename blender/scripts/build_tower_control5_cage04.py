"""Build Control5 CAGE_04 with two explicit crown patches in one manifold.

This is a deliberate method change after freezing CAGE_03.  The audited C1
outer loop, shallow urban fin setbacks and convex river bow are retained, but
the single Coons height-field crown is removed.  Two separately parameterized
top patches meet along a curved GCBA-seam-guided join.  Their duplicated high
and low join vertices are bridged by one shared step wall, producing a single
watertight mesh rather than overlapping solids.

Only the GCBA footprint/height datum is verified.  Crown slopes, setbacks and
the camera match remain ``DEMO / NO VERIFICADO``.  No garden, facade system,
base detail, PBR, GLB, runtime mutation or deployment is performed.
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
CAGE03_SCRIPT = SCRIPT_PATH.with_name("build_tower_control5_cage03.py")
SPEC = importlib.util.spec_from_file_location("vmc_control5_cage03_frozen", CAGE03_SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load frozen CAGE_03 helpers from {CAGE03_SCRIPT}")
cage03 = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = cage03
SPEC.loader.exec_module(cage03)
cage02 = cage03.cage02
base = cage03.base


ASSET_ID = "VMC_TOWER_CONTROL5_CAGE_04"
CLASSIFICATION = (
    "CONTROL 5 CAGE 04 / GCBA DATUM + DUAL-PATCH CAMERA-MATCHED DEMO / NO VERIFICADO"
)
SOURCE_BLEND = REPO_ROOT / f"blender/source/{ASSET_ID}.blend"
PREVIEW_DIR = REPO_ROOT / "blender/previews"
VALIDATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_validation.json"
REGISTRATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_registration.json"

V_SEGMENTS = 24
PATCH_U_SEGMENTS = 12
RIVER_SAGITTA_M = 3.0
RIVER_CHORD_M = 37.6
CITY_PEAK_V = 17.0 / V_SEGMENTS
RIVER_PEAK_V = 7.0 / V_SEGMENTS

# Explicit high crown patch.  Its verified maximum is the GCBA city height;
# all other values are controlled DEMO silhouette hypotheses.
CITY_OUTER_LOW_M = 155.8
CITY_OUTER_HIGH_M = 159.5
CITY_JOIN_LOW_M = 150.8
CITY_JOIN_HIGH_M = 157.6

# Explicit low crown patch.  Its verified maximum is the GCBA river height.
RIVER_JOIN_LOW_M = 139.0
RIVER_JOIN_HIGH_M = 142.2
RIVER_OUTER_LOW_M = 140.3
RIVER_OUTER_HIGH_M = 142.6

FACE_SET_MATERIALS = {
    "BOTTOM_CAP": 0,
    "URBAN_FACADE": 0,
    "LOWER_SHOULDER_FACADE": 0,
    "RIVER_BOW_FACADE": 0,
    "UPPER_SHOULDER_FACADE": 0,
    "CITY_CROWN_SIDE": 0,
    "RIVER_CROWN_SIDE": 0,
    "CITY_CROWN_PATCH": 0,
    "RIVER_CROWN_PATCH": 0,
    "CROWN_JOIN_STEP": 0,
}


def override_identity() -> None:
    for module in (cage03, cage02, base):
        module.ASSET_ID = ASSET_ID
        module.CLASSIFICATION = CLASSIFICATION
        module.SOURCE_BLEND = SOURCE_BLEND
        module.PREVIEW_DIR = PREVIEW_DIR
        module.VALIDATION_PATH = VALIDATION_PATH
        module.RIVER_SAGITTA_M = RIVER_SAGITTA_M
        module.RIVER_CHORD_M = RIVER_CHORD_M
        module.FACE_SET_MATERIALS = FACE_SET_MATERIALS


override_identity()


def boundary_functions(datums: dict[int, base.Datum]) -> dict[str, object]:
    # Frozen CAGE_03 plan: continuous city front, 1.45 m shallow fin setbacks,
    # C1 shoulders and the 3.0 m convex river bow.
    return cage03.boundary_functions(datums)


def coons_point(
    boundaries: dict[str, object], u: float, v: float
) -> tuple[float, float]:
    return cage02.coons_point(boundaries, u, v)


def shared_datum_seam(datums: dict[int, base.Datum]) -> tuple[tuple[float, float], ...]:
    city = datums[base.CITY_ID]
    river = datums[base.RIVER_ID]
    matches: list[tuple[float, float]] = []
    for city_point in city.points:
        nearest = min(river.points, key=lambda point: Vector(point).__sub__(Vector(city_point)).length)
        if (Vector(nearest) - Vector(city_point)).length <= 0.08:
            matches.append(
                (
                    (city_point[0] + nearest[0]) * 0.5,
                    (city_point[1] + nearest[1]) * 0.5,
                )
            )
    matches.sort(key=lambda point: point[1])
    unique: list[tuple[float, float]] = []
    for point in matches:
        if not unique or (Vector(point) - Vector(unique[-1])).length > 0.05:
            unique.append(point)
    if len(unique) < 8:
        raise ValueError(f"GCBA shared seam extraction changed: {len(unique)} points")
    return tuple(unique)


def interpolate_polyline_y(
    points: Sequence[tuple[float, float]], progress: float
) -> tuple[float, float]:
    minimum_y = points[0][1]
    maximum_y = points[-1][1]
    target_y = cage02.mix(minimum_y, maximum_y, progress)
    for start, end in zip(points, points[1:], strict=True):
        if start[1] <= target_y <= end[1]:
            local = (target_y - start[1]) / max(end[1] - start[1], 1e-9)
            return cage02.mix_point(start, end, local)
    return points[-1]


def nearest_row_u(
    boundaries: dict[str, object], v: float, target: tuple[float, float]
) -> float:
    best_u = 0.5
    best_distance = float("inf")
    # Dense deterministic search is sufficient for this audit cage and avoids
    # introducing an optimizer dependency into Blender.
    for index in range(2001):
        u = index / 2000.0
        point = Vector(coons_point(boundaries, u, v))
        distance = (point - Vector(target)).length_squared
        if distance < best_distance:
            best_distance = distance
            best_u = u
    return best_u


def seam_join_model(
    boundaries: dict[str, object], seam: Sequence[tuple[float, float]]
) -> dict[str, object]:
    anchors = {}
    for name, v in (("lower", 0.0), ("middle", 0.5), ("upper", 1.0)):
        target = interpolate_polyline_y(seam, v)
        anchors[name] = {
            "v": v,
            "target": target,
            "u": nearest_row_u(boundaries, v, target),
        }
    u0 = anchors["lower"]["u"]
    umid = anchors["middle"]["u"]
    u1 = anchors["upper"]["u"]
    control = 2.0 * umid - 0.5 * (u0 + u1)
    control = max(0.05, min(0.95, control))

    def join_u(v: float) -> float:
        inverse = 1.0 - v
        value = inverse * inverse * u0 + 2.0 * inverse * v * control + v * v * u1
        return max(0.18, min(0.82, value))

    residuals = []
    for point in seam:
        v = (point[1] - seam[0][1]) / max(seam[-1][1] - seam[0][1], 1e-9)
        fitted = Vector(coons_point(boundaries, join_u(v), v))
        residuals.append((fitted - Vector(point)).length)
    return {
        "join_u": join_u,
        "anchors": anchors,
        "quadratic_control_u": control,
        "datum_point_count": len(seam),
        "rms_plan_residual_m": math.sqrt(sum(value * value for value in residuals) / len(residuals)),
        "maximum_plan_residual_m": max(residuals),
    }


def exterior_loop(
    boundaries: dict[str, object], join_u: Callable[[float], float]
) -> tuple[tuple[float, float], ...]:
    lower_join = join_u(0.0)
    upper_join = join_u(1.0)
    points = [
        coons_point(boundaries, lower_join * index / PATCH_U_SEGMENTS, 0.0)
        for index in range(PATCH_U_SEGMENTS + 1)
    ]
    points.extend(
        coons_point(
            boundaries,
            lower_join + (1.0 - lower_join) * index / PATCH_U_SEGMENTS,
            0.0,
        )
        for index in range(1, PATCH_U_SEGMENTS + 1)
    )
    points.extend(
        coons_point(boundaries, 1.0, index / V_SEGMENTS)
        for index in range(1, V_SEGMENTS + 1)
    )
    points.extend(
        coons_point(
            boundaries,
            upper_join + (1.0 - upper_join) * index / PATCH_U_SEGMENTS,
            1.0,
        )
        for index in range(PATCH_U_SEGMENTS - 1, -1, -1)
    )
    points.extend(
        coons_point(boundaries, upper_join * index / PATCH_U_SEGMENTS, 1.0)
        for index in range(PATCH_U_SEGMENTS - 1, -1, -1)
    )
    points.extend(
        coons_point(boundaries, 0.0, index / V_SEGMENTS)
        for index in range(V_SEGMENTS - 1, 0, -1)
    )
    expected = 4 * V_SEGMENTS
    if len(points) != expected:
        raise ValueError(f"CAGE_04 exterior loop count changed: {len(points)} != {expected}")
    if base.polygon_area(points) <= 0.0:
        raise ValueError("CAGE_04 exterior loop must remain CCW")
    return tuple(points)


def union_camera_seed(datums: dict[int, base.Datum]) -> tuple[tuple[float, float], ...]:
    boundaries = boundary_functions(datums)
    seam_model = seam_join_model(boundaries, shared_datum_seam(datums))
    return exterior_loop(boundaries, seam_model["join_u"])


base.union_camera_seed = union_camera_seed


def peak(value: float, location: float) -> float:
    return cage02.peaked_smoothstep(value, location)


def city_outer_height(v: float) -> float:
    return CITY_OUTER_LOW_M + (CITY_OUTER_HIGH_M - CITY_OUTER_LOW_M) * peak(
        v, CITY_PEAK_V
    )


def city_join_height(v: float) -> float:
    return CITY_JOIN_LOW_M + (CITY_JOIN_HIGH_M - CITY_JOIN_LOW_M) * peak(
        v, CITY_PEAK_V
    )


def river_join_height(v: float) -> float:
    return RIVER_JOIN_LOW_M + (RIVER_JOIN_HIGH_M - RIVER_JOIN_LOW_M) * peak(
        v, RIVER_PEAK_V
    )


def river_outer_height(v: float) -> float:
    return RIVER_OUTER_LOW_M + (RIVER_OUTER_HIGH_M - RIVER_OUTER_LOW_M) * peak(
        v, RIVER_PEAK_V
    )


def city_patch_height(s: float, v: float) -> float:
    return cage02.mix(city_outer_height(v), city_join_height(v), cage02.smoothstep(s))


def river_patch_height(s: float, v: float) -> float:
    return cage02.mix(river_join_height(v), river_outer_height(v), cage02.smoothstep(s))


def one_clay_material() -> tuple[bpy.types.Material, ...]:
    return (
        base.make_clay_material(
            "MAT_C5_CAGE04_SINGLE_CLAY", (0.56, 0.60, 0.62, 1.0), 0.58
        ),
    )


def face_set_for_body_edge(index: int) -> str:
    if index < V_SEGMENTS:
        return "LOWER_SHOULDER_FACADE"
    if index < 2 * V_SEGMENTS:
        return "RIVER_BOW_FACADE"
    if index < 3 * V_SEGMENTS:
        return "UPPER_SHOULDER_FACADE"
    return "URBAN_FACADE"


def transform_profile(
    seed: Sequence[tuple[float, float]],
    seed_center: tuple[float, float],
    section: base.CageSection,
) -> tuple[tuple[float, float], ...]:
    return tuple(
        cage02.transform_point(point, seed_center, section) for point in seed
    )


def add_quad_grid(
    builder: base.MeshBuilder, grid: Sequence[Sequence[int]], face_set: str
) -> None:
    for u in range(len(grid) - 1):
        for v in range(len(grid[0]) - 1):
            builder.add_face(
                (grid[u][v], grid[u + 1][v], grid[u + 1][v + 1], grid[u][v + 1]),
                face_set,
            )


def build_envelope(
    datums: dict[int, base.Datum], parent: bpy.types.Object
) -> tuple[bpy.types.Object, base.MeshBuilder, dict[str, object]]:
    boundaries = boundary_functions(datums)
    datum_seam = shared_datum_seam(datums)
    seam_model = seam_join_model(boundaries, datum_seam)
    join_u: Callable[[float], float] = seam_model["join_u"]
    seed = exterior_loop(boundaries, join_u)
    seed_center = base.polygon_centroid(seed)
    profiles = tuple(
        transform_profile(seed, seed_center, section) for section in base.CAGE_SECTIONS
    )
    builder = base.MeshBuilder()
    rings: list[list[int]] = []
    for section, profile in zip(base.CAGE_SECTIONS, profiles, strict=True):
        rings.append([builder.add_vertex((x, y, section.z)) for x, y in profile])

    # The seam-guided split redistributes collinear shoulder samples.  A
    # deterministic center fan gives every authored bottom perimeter edge
    # exactly one cap neighbour without asking the generic ear clipper to infer
    # ears across those redistributed landmarks.
    bottom_center_xy = base.polygon_centroid(profiles[0])
    bottom_center = builder.add_vertex((*bottom_center_xy, base.CAGE_SECTIONS[0].z))
    for index in range(len(seed)):
        following = (index + 1) % len(seed)
        builder.add_face((bottom_center, rings[0][following], rings[0][index]), "BOTTOM_CAP")
    for lower_ring, upper_ring in zip(rings, rings[1:]):
        for index in range(len(seed)):
            following = (index + 1) % len(seed)
            builder.add_face(
                (lower_ring[index], lower_ring[following], upper_ring[following], upper_ring[index]),
                face_set_for_body_edge(index),
            )

    top_section = base.CAGE_SECTIONS[-1]
    city_grid: list[list[int]] = []
    river_grid: list[list[int]] = []
    city_plan: list[list[tuple[float, float]]] = []
    river_plan: list[list[tuple[float, float]]] = []
    city_heights: list[list[float]] = []
    river_heights: list[list[float]] = []
    for s_index in range(PATCH_U_SEGMENTS + 1):
        s = s_index / PATCH_U_SEGMENTS
        city_index_row: list[int] = []
        river_index_row: list[int] = []
        city_plan_row: list[tuple[float, float]] = []
        river_plan_row: list[tuple[float, float]] = []
        city_height_row: list[float] = []
        river_height_row: list[float] = []
        for v_index in range(V_SEGMENTS + 1):
            v = v_index / V_SEGMENTS
            join = join_u(v)
            city_raw = coons_point(boundaries, join * s, v)
            river_raw = coons_point(boundaries, join + (1.0 - join) * s, v)
            city_xy = cage02.transform_point(city_raw, seed_center, top_section)
            river_xy = cage02.transform_point(river_raw, seed_center, top_section)
            city_z = city_patch_height(s, v)
            river_z = river_patch_height(s, v)
            city_index_row.append(builder.add_vertex((*city_xy, city_z)))
            river_index_row.append(builder.add_vertex((*river_xy, river_z)))
            city_plan_row.append(city_xy)
            river_plan_row.append(river_xy)
            city_height_row.append(city_z)
            river_height_row.append(river_z)
        city_grid.append(city_index_row)
        river_grid.append(river_index_row)
        city_plan.append(city_plan_row)
        river_plan.append(river_plan_row)
        city_heights.append(city_height_row)
        river_heights.append(river_height_row)

    common = rings[-1]
    n = PATCH_U_SEGMENTS
    v_count = V_SEGMENTS

    # Lower exterior: city patch, then low patch.  The final city ngon retains
    # the low join vertex so the common->low and low->high edges are each shared
    # by exactly two faces.
    for s in range(n - 1):
        builder.add_face(
            (common[s], common[s + 1], city_grid[s + 1][0], city_grid[s][0]),
            "CITY_CROWN_SIDE",
        )
    builder.add_face(
        (
            common[n - 1],
            common[n],
            river_grid[0][0],
            city_grid[n][0],
            city_grid[n - 1][0],
        ),
        "CITY_CROWN_SIDE",
    )
    for s in range(n):
        builder.add_face(
            (
                common[n + s],
                common[n + s + 1],
                river_grid[s + 1][0],
                river_grid[s][0],
            ),
            "RIVER_CROWN_SIDE",
        )

    # River exterior, lower to upper.
    for v in range(v_count):
        builder.add_face(
            (
                common[2 * n + v],
                common[2 * n + v + 1],
                river_grid[n][v + 1],
                river_grid[n][v],
            ),
            "RIVER_CROWN_SIDE",
        )

    # Upper exterior traverses river->join->city.  The first high face mirrors
    # the lower five-sided closure around the step endpoint.
    upper_river_corner = 2 * n + v_count
    upper_join = upper_river_corner + n
    for s in range(n, 0, -1):
        current = upper_river_corner + (n - s)
        following = current + 1
        builder.add_face(
            (
                common[current],
                common[following],
                river_grid[s - 1][v_count],
                river_grid[s][v_count],
            ),
            "RIVER_CROWN_SIDE",
        )
    builder.add_face(
        (
            common[upper_join],
            common[upper_join + 1],
            city_grid[n - 1][v_count],
            city_grid[n][v_count],
            river_grid[0][v_count],
        ),
        "CITY_CROWN_SIDE",
    )
    for s in range(n - 1, 0, -1):
        current = upper_join + (n - s)
        following = current + 1
        builder.add_face(
            (common[current], common[following], city_grid[s - 1][v_count], city_grid[s][v_count]),
            "CITY_CROWN_SIDE",
        )

    # Urban exterior, upper to lower, with wrap to loop index zero.
    urban_upper = upper_join + n
    for v in range(v_count, 0, -1):
        current = urban_upper + (v_count - v)
        following = 0 if v == 1 else current + 1
        builder.add_face(
            (common[current], common[following], city_grid[0][v - 1], city_grid[0][v]),
            "CITY_CROWN_SIDE",
        )

    add_quad_grid(builder, city_grid, "CITY_CROWN_PATCH")
    add_quad_grid(builder, river_grid, "RIVER_CROWN_PATCH")
    for v in range(v_count):
        builder.add_face(
            (
                river_grid[0][v],
                river_grid[0][v + 1],
                city_grid[n][v + 1],
                city_grid[n][v],
            ),
            "CROWN_JOIN_STEP",
        )

    mesh = bpy.data.meshes.new(f"{ASSET_ID}_ENVELOPE_MESH")
    mesh.from_pydata(builder.vertices, [], builder.faces)
    if mesh.validate(verbose=False):
        raise ValueError("Blender repaired invalid CAGE_04 topology")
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
    for material in one_clay_material():
        mesh.materials.append(material)
    smooth_sets = {
        "LOWER_SHOULDER_FACADE",
        "RIVER_BOW_FACADE",
        "UPPER_SHOULDER_FACADE",
        "CITY_CROWN_PATCH",
        "RIVER_CROWN_PATCH",
    }
    for polygon, face_set in zip(mesh.polygons, builder.face_sets, strict=True):
        polygon.material_index = 0
        polygon.use_smooth = face_set in smooth_sets

    envelope["classification"] = CLASSIFICATION
    envelope["vmc_role"] = "single-manifold-envelope-with-two-explicit-crown-patches-and-shared-step"
    envelope["single_exterior_skin"] = True
    envelope["overlapping_complete_solids"] = False
    envelope["explicit_crown_patch_count"] = 2
    envelope["shared_crown_step"] = True
    envelope["single_coons_height_field"] = False
    envelope["urban_fin_visible_ratio_demo"] = cage03.URBAN_FIN_VISIBLE_RATIO
    envelope["winter_garden_built"] = False
    envelope["runtime_candidate"] = False
    envelope["face_sets"] = json.dumps(dict(Counter(builder.face_sets)), sort_keys=True)

    return envelope, builder, {
        "seed": seed,
        "profiles": profiles,
        "boundaries": boundaries,
        "datum_seam": datum_seam,
        "seam_model": seam_model,
        "city_grid": city_grid,
        "river_grid": river_grid,
        "city_plan": city_plan,
        "river_plan": river_plan,
        "city_heights": city_heights,
        "river_heights": river_heights,
    }


def face_set_adjacency(mesh: bpy.types.Mesh, builder: base.MeshBuilder) -> dict[str, int]:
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


def patch_integrity(
    plan: Sequence[Sequence[tuple[float, float]]],
    heights: Sequence[Sequence[float]],
) -> dict[str, object]:
    cell_areas = []
    for u in range(len(plan) - 1):
        for v in range(len(plan[0]) - 1):
            cell_areas.append(
                base.polygon_area((plan[u][v], plan[u + 1][v], plan[u + 1][v + 1], plan[u][v + 1]))
            )
    return {
        "minimum_projected_cell_area_m2": min(cell_areas),
        "maximum_projected_cell_area_m2": max(cell_areas),
        "all_projected_jacobians_positive": min(cell_areas) > 1e-7,
        "minimum_height_m": min(min(row) for row in heights),
        "maximum_height_m": max(max(row) for row in heights),
    }


def projected_patch_shares(build_data: dict[str, object]) -> dict[str, object]:
    city_points = [point for row in build_data["city_plan"] for point in row]
    river_points = [point for row in build_data["river_plan"] for point in row]
    combined = [*city_points, *river_points]
    cameras = {}
    for name, (world_position, world_target, _) in base.QA_CAMERA_SPECS.items():
        camera = Vector(base.qa_world_to_blender(world_position))
        target = Vector(base.qa_world_to_blender(world_target))
        forward = Vector((target.x - camera.x, target.y - camera.y))
        forward.normalize()
        image_right = Vector((forward.y, -forward.x))

        def width(points: Sequence[tuple[float, float]]) -> float:
            values = [Vector(point).dot(image_right) for point in points]
            return max(values) - min(values)

        total = width(combined)
        city = width(city_points)
        river = width(river_points)
        cameras[name] = {
            "combined_width_m": round(total, 6),
            "city_patch_width_m": round(city, 6),
            "river_patch_width_m": round(river, 6),
            "city_patch_to_combined_ratio": round(city / total, 6),
            "river_patch_to_combined_ratio": round(river / total, 6),
        }
    return {
        "method": "plan vertices of each explicit crown patch projected on fixed-camera image-right axis",
        "cameras": cameras,
    }


def object_bounds(object_: bpy.types.Object) -> dict[str, object]:
    return cage02.object_bounds(object_)


def create_root(datum_sha256: str) -> bpy.types.Object:
    root = base.create_root(datum_sha256)
    root["classification"] = CLASSIFICATION
    root["geometry_method"] = (
        "single manifold outer skin; two explicit GCBA-seam-guided crown patches "
        "and one shared watertight step wall"
    )
    root["control5_predecessor"] = "VMC_TOWER_CONTROL5_CAGE_03 / FROZEN AVG 3.28"
    root["explicit_crown_patch_count"] = 2
    root["single_coons_height_field"] = False
    root["winter_garden_built"] = False
    root["visual_gate"] = "FAIL_PENDING_INDEPENDENT_CAGE04_REVIEW"
    return root


def validate(
    envelope: bpy.types.Object,
    builder: base.MeshBuilder,
    build_data: dict[str, object],
    datum_sha256: str,
) -> dict[str, object]:
    metrics = base.mesh_metrics(envelope.data)
    if metrics["non_manifold_edges"] != 0 or metrics["degenerate_faces"] != 0:
        probe = bmesh.new()
        probe.from_mesh(envelope.data)
        offenders = [
            {
                "vertices": [
                    [round(value, 5) for value in vertex.co]
                    for vertex in edge.verts
                ],
                "linked_faces": len(edge.link_faces),
            }
            for edge in probe.edges
            if not edge.is_manifold
        ]
        probe.free()
        raise ValueError(
            f"CAGE_04 topology integrity failed: {metrics}; offenders={offenders[:40]}"
        )
    if metrics["connected_components"] != 1:
        raise ValueError("CAGE_04 must remain one connected component")
    if len(envelope.data.materials) != 1 or envelope.modifiers:
        raise ValueError("CAGE_04 requires one clay material and no modifiers")

    city_grid = build_data["city_grid"]
    river_grid = build_data["river_grid"]
    world_vertices = [envelope.matrix_world @ vertex.co for vertex in envelope.data.vertices]
    city_max = max(world_vertices[index].z for row in city_grid for index in row)
    river_max = max(world_vertices[index].z for row in river_grid for index in row)
    if not math.isclose(city_max, base.CITY_HEIGHT_M, abs_tol=0.001):
        raise ValueError(f"CAGE_04 city height changed: {city_max}")
    if not math.isclose(river_max, base.RIVER_HEIGHT_M, abs_tol=0.001):
        raise ValueError(f"CAGE_04 river height changed: {river_max}")

    city_integrity = patch_integrity(build_data["city_plan"], build_data["city_heights"])
    river_integrity = patch_integrity(build_data["river_plan"], build_data["river_heights"])
    if not city_integrity["all_projected_jacobians_positive"]:
        raise ValueError(f"CAGE_04 city patch folded: {city_integrity}")
    if not river_integrity["all_projected_jacobians_positive"]:
        raise ValueError(f"CAGE_04 river patch folded: {river_integrity}")

    step_gaps = [
        build_data["city_heights"][-1][v] - build_data["river_heights"][0][v]
        for v in range(V_SEGMENTS + 1)
    ]
    if min(step_gaps) <= 0.0:
        raise ValueError(f"CAGE_04 shared step inverted: {step_gaps}")

    adjacency = face_set_adjacency(envelope.data, builder)
    required = (
        "CITY_CROWN_PATCH <-> CROWN_JOIN_STEP",
        "CROWN_JOIN_STEP <-> RIVER_CROWN_PATCH",
        "CITY_CROWN_SIDE <-> CROWN_JOIN_STEP",
        "CITY_CROWN_SIDE <-> RIVER_CROWN_SIDE",
    )
    missing = [name for name in required if adjacency.get(name, 0) < 1]
    if missing:
        raise ValueError(f"CAGE_04 shared join adjacency failed: {missing}; {adjacency}")

    top_sets = {"CITY_CROWN_PATCH", "RIVER_CROWN_PATCH"}
    top_indices = [i for i, name in enumerate(builder.face_sets) if name in top_sets]
    minimum_top_normal_z = min(envelope.data.polygons[index].normal.z for index in top_indices)
    if minimum_top_normal_z <= 0.42:
        raise ValueError(f"CAGE_04 crown patch too steep/reversed: {minimum_top_normal_z}")

    join_u: Callable[[float], float] = build_data["seam_model"]["join_u"]
    join_samples = [join_u(index / V_SEGMENTS) for index in range(V_SEGMENTS + 1)]
    shares = projected_patch_shares(build_data)
    for camera_name in ("C4_OBLIQUE", "C4_ELEVATED"):
        camera_metrics = shares["cameras"][camera_name]
        if min(
            camera_metrics["city_patch_to_combined_ratio"],
            camera_metrics["river_patch_to_combined_ratio"],
        ) < 0.15:
            raise ValueError(f"CAGE_04 patch share below 15% in {camera_name}: {camera_metrics}")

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
            "method": (
                "one manifold body and two explicit 13x25 crown patches bridged by "
                "one shared curved vertical step; no single Coons crown height field"
            ),
            "units": "1 Blender unit = 1 meter",
            "up_axis": "Z",
            "bounds": object_bounds(envelope),
            "mesh_object_count_runtime_candidate": 1,
            "material_slot_count": 1,
            "face_sets": dict(sorted(Counter(builder.face_sets).items())),
            "face_set_shared_edge_adjacency": adjacency,
            "continuity": {
                "single_exterior_skin": True,
                "explicit_crown_patch_count": 2,
                "single_coons_height_field": False,
                "shared_join_step": True,
                "overlapping_complete_solids": False,
                "connected_components": metrics["connected_components"],
                "non_manifold_edges": metrics["non_manifold_edges"],
            },
            "heights_m": {
                "city_regional_maximum": round(city_max, 3),
                "river_regional_maximum": round(river_max, 3),
                "official_maximum_difference": round(city_max - river_max, 3),
                "shared_step_gap_minimum": round(min(step_gaps), 3),
                "shared_step_gap_maximum": round(max(step_gaps), 3),
            },
            "outer_plan": {
                "urban_front_continuous": True,
                "urban_c_or_u_plan": False,
                "urban_setback_depth_m_demo": cage03.URBAN_SETBACK_DEPTH_M,
                "urban_fin_visible_ratio_demo": cage03.URBAN_FIN_VISIBLE_RATIO,
                "river_chord_m": RIVER_CHORD_M,
                "river_sagitta_m_demo": RIVER_SAGITTA_M,
                "river_sagitta_ratio": round(RIVER_SAGITTA_M / RIVER_CHORD_M, 6),
            },
            "shared_join": {
                "guide": "quadratic fit to shared GCBA footprint seam in the frozen C1 cage parameterization",
                "datum_point_count": build_data["seam_model"]["datum_point_count"],
                "u_lower": round(join_samples[0], 6),
                "u_middle": round(join_samples[V_SEGMENTS // 2], 6),
                "u_upper": round(join_samples[-1], 6),
                "quadratic_control_u": round(build_data["seam_model"]["quadratic_control_u"], 6),
                "rms_plan_residual_m": round(build_data["seam_model"]["rms_plan_residual_m"], 6),
                "maximum_plan_residual_m": round(build_data["seam_model"]["maximum_plan_residual_m"], 6),
                "join_is_survey": False,
                "datum_used_as_shape_guide": True,
            },
            "city_patch_integrity": {
                key: round(value, 9) if isinstance(value, float) else value
                for key, value in city_integrity.items()
            },
            "river_patch_integrity": {
                key: round(value, 9) if isinstance(value, float) else value
                for key, value in river_integrity.items()
            },
            "minimum_top_patch_normal_z": round(minimum_top_normal_z, 9),
            "projected_patch_shares": shares,
            "garden_landmark_only": {
                "rendered": False,
                "physical_cavity_built": False,
                "landmark_count": 4,
                "reason": "CAGE_04 remains envelope-only until independent crown/duality score >=4 per view and >=4.2 average",
            },
            **metrics,
        },
        "gates": {
            "geometry_integrity": "PASS",
            "single_skin_continuity": "PASS",
            "explicit_dual_crown_topology": "PASS",
            "height_datum": "PASS",
            "river_sagitta_camera_match": "PASS_DEMO_UNVERIFIED",
            "urban_fin_band": "PASS_DEMO_UNVERIFIED",
            "projected_dual_patch_share": "PASS_DEMO_UNVERIFIED",
            "control4_registration": "PENDING_OVERLAYS",
            "independent_visual_gate": "FAIL_PENDING_REVIEW_GE_4_EACH_AVG_GE_4_2",
            "detail_gate": "BLOCKED_ENVELOPE_ONLY",
            "pbr_gate": "BLOCKED_ENVELOPE_ONLY",
            "runtime_promotion": "BLOCKED",
            "distribution": "BLOCKED_NOT_APPROVED",
        },
        "known_risks": [
            "The explicit crown patch slopes and step heights are DEMO camera-match hypotheses, not measured architecture.",
            "The GCBA shared seam guides the join curve, but the fitted cage join is not a survey claim.",
            "The outer envelope still lacks the physical garden, facade systems, base and pergola by gate order.",
            "No PBR, GLB, runtime integration, brand mark or deployment is authorized.",
        ],
        "registration": {
            "schema": "vmc.control4.registration.v1",
            "status": "PENDING_OVERLAYS",
            "path": str(REGISTRATION_PATH.relative_to(REPO_ROOT)),
            "scoreable": False,
        },
    }


def write_readme_text() -> None:
    text = bpy.data.texts.new(f"{ASSET_ID}_README")
    text.write(
        "\n".join(
            (
                ASSET_ID,
                CLASSIFICATION,
                "One manifold body; two explicit crown patches and one shared curved step wall.",
                "CAGE_03 single Coons height-field crown is removed, not modified.",
                "Frozen C1 outer loop, 8% urban fin bands and convex 3.0/37.6 m DEMO bow retained.",
                "GCBA shared footprint seam guides, but does not survey, the crown join.",
                "No garden, facade systems, detail, PBR, GLB, runtime integration or deployment.",
                "Independent gate requires >=4 each view and >=4.2 average before Stage 2.",
            )
        )
    )


def main() -> None:
    base.ensure_directories()
    base.clear_scene()
    datums, _, datum_sha256 = base.load_datums()
    base.configure_scene_metadata(datum_sha256)
    bpy.context.scene["visual_gate"] = "FAIL_PENDING_INDEPENDENT_CAGE04_REVIEW"
    root = create_root(datum_sha256)
    envelope, builder, build_data = build_envelope(datums, root)
    guides = base.create_garden_guides(root, datums)
    if len(guides) != 4 or any(not guide.hide_render for guide in guides):
        raise ValueError("CAGE_04 garden guides must stay hidden")
    validation = validate(envelope, builder, build_data, datum_sha256)
    cameras = base.configure_preview_scene()
    validation["camera_contract"] = cage02.camera_contract(cameras)
    write_readme_text()
    clean_previews = base.render_previews(cameras)
    mask_previews = cage03.render_silhouette_masks(cameras, envelope)
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE_BLEND), check_existing=False)
    validation["artifacts"] = {
        "source_blend": str(SOURCE_BLEND.relative_to(REPO_ROOT)),
        "previews_clean": clean_previews,
        "silhouette_masks": mask_previews,
        "registration": str(REGISTRATION_PATH.relative_to(REPO_ROOT)),
        "glb_exported": False,
        "runtime_touched": False,
    }
    VALIDATION_PATH.write_text(
        json.dumps(validation, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(validation["geometry"], indent=2, sort_keys=True))
    print(f"Saved {SOURCE_BLEND}")
    print(f"Saved {VALIDATION_PATH}")
    print("CAGE_04 remains DEMO / NO VERIFICADO and runtime-blocked.")


if __name__ == "__main__":
    main()
