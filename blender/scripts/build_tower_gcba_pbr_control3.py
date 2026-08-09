"""Render the third offline geometry control for the GCBA tower candidate.

This is deliberately preview-only. It does not export GLB, write manifests,
save a Blend source, touch runtime code or write below ``public/``.

Run from the repository root:

    blender --background --python blender/scripts/build_tower_gcba_pbr_control3.py

The two GCBA footprints and official heights remain the only verified geometry.
Crowns, facade modulation and the winter-garden construction are project-authored
DEMO / NO VERIFICADO hypotheses based on public-reference contrast only.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Sequence

import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
sys.path.insert(0, str(SCRIPT_PATH.parent))

import build_tower_gcba_pbr as base  # noqa: E402


CONTROL_ID = "VMC_TOWER_GCBA_PBR_CONTROL3"
CLASSIFICATION = "OFFLINE CONTROL 3 / GCBA SOURCE + DEMO / NO VERIFICADO"
PREVIEW_DIR = REPO_ROOT / "blender/previews"

CITY_ID = base.CITY_FEATURE_ID
RIVER_ID = base.RIVER_FEATURE_ID
GARDEN_BOTTOM_M = 110.0
GARDEN_TOP_M = 136.5
GARDEN_DEPTH_M = 5.2
BAND_COUNT = 36
BAND_HEIGHT_M = 142.6 / BAND_COUNT
DETAIL_PROJECTION_M = 0.075

CROWN_BASES = {
    RIVER_ID: 138.3,
    CITY_ID: 154.5,
}


def materials() -> dict[str, bpy.types.Material]:
    output = {
        "city": base.make_principled_material(
            "MAT_CONTROL3_CITY_CURTAIN_WALL",
            (0.07, 0.15, 0.215, 1.0),
            metallic=0.0,
            roughness=0.19,
            coat=0.42,
            coat_roughness=0.09,
        ),
        "river": base.make_principled_material(
            "MAT_CONTROL3_RIVER_CURTAIN_WALL",
            (0.055, 0.155, 0.235, 1.0),
            metallic=0.0,
            roughness=0.12,
            coat=0.62,
            coat_roughness=0.055,
        ),
        "stainless": base.make_principled_material(
            "MAT_CONTROL3_STAINLESS_GRID",
            (0.6, 0.64, 0.66, 1.0),
            metallic=0.78,
            roughness=0.28,
        ),
        "aluminum": base.make_principled_material(
            "MAT_CONTROL3_ALUMINUM_BANDS",
            (0.47, 0.52, 0.55, 1.0),
            metallic=0.78,
            roughness=0.3,
        ),
        "roof": base.make_principled_material(
            "MAT_CONTROL3_COMPACT_ROOF",
            (0.035, 0.047, 0.052, 1.0),
            metallic=0.2,
            roughness=0.48,
        ),
        "bridge": base.make_principled_material(
            "MAT_CONTROL3_CENTRAL_BRIDGE",
            (0.055, 0.075, 0.085, 1.0),
            metallic=0.45,
            roughness=0.36,
        ),
        "recess": base.make_principled_material(
            "MAT_CONTROL3_GARDEN_RECESS",
            (0.018, 0.03, 0.028, 1.0),
            metallic=0.0,
            roughness=0.78,
        ),
        "garden_floor": base.make_principled_material(
            "MAT_CONTROL3_GARDEN_FLOOR",
            (0.045, 0.065, 0.055, 1.0),
            metallic=0.0,
            roughness=0.86,
        ),
        "foliage": base.make_principled_material(
            "MAT_CONTROL3_GARDEN_FOLIAGE",
            (0.035, 0.16, 0.065, 1.0),
            metallic=0.0,
            roughness=0.8,
        ),
        "trunk": base.make_principled_material(
            "MAT_CONTROL3_GARDEN_TRUNK",
            (0.095, 0.055, 0.028, 1.0),
            metallic=0.0,
            roughness=0.92,
        ),
        "ground": base.make_principled_material(
            "MAT_CONTROL3_GROUND_NOT_EXPORTED",
            (0.07, 0.075, 0.076, 1.0),
            metallic=0.0,
            roughness=0.95,
        ),
        "clay": base.make_principled_material(
            "MAT_CONTROL3_CLAY",
            (0.43, 0.45, 0.44, 1.0),
            metallic=0.0,
            roughness=0.72,
        ),
    }
    for material in output.values():
        material["classification"] = CLASSIFICATION
    return output


def garden_edge_indices(feature: base.Footprint) -> tuple[int, ...]:
    anchor_index = min(
        range(len(feature.points)), key=lambda index: feature.points[index][0]
    )
    return tuple(
        index % len(feature.points)
        for index in range(anchor_index - 2, anchor_index + 2)
    )


def edge_vectors(
    start: tuple[float, float], end: tuple[float, float]
) -> tuple[Vector, Vector, Vector, float]:
    start_vector = Vector(start)
    end_vector = Vector(end)
    tangent_2d = (end_vector - start_vector).normalized()
    outward_2d = Vector((tangent_2d.y, -tangent_2d.x))
    return (
        Vector((tangent_2d.x, tangent_2d.y, 0.0)),
        Vector((outward_2d.x, outward_2d.y, 0.0)),
        Vector((0.0, 0.0, 1.0)),
        (end_vector - start_vector).length,
    )


def control_crown_base(feature: base.Footprint) -> float:
    return CROWN_BASES[feature.feature_id]


def control_crown_height(
    feature: base.Footprint, point: tuple[float, float]
) -> float:
    minimum_x = min(value[0] for value in feature.points)
    maximum_x = max(value[0] for value in feature.points)
    progress = (point[0] - minimum_x) / max(maximum_x - minimum_x, 0.001)
    if feature.feature_id == CITY_ID:
        progress = 1.0 - progress
    low_edge = control_crown_base(feature) + 0.6
    return low_edge + (feature.height_m - low_edge) * progress


def body_geometry(
    feature: base.Footprint,
    *,
    opening_edges: set[int],
) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]]]:
    points = feature.points
    count = len(points)
    top = control_crown_base(feature)
    vertices: list[tuple[float, float, float]] = [
        (x, y, 0.0) for x, y in points
    ]
    vertices.extend((x, y, top) for x, y in points)
    faces: list[tuple[int, ...]] = [
        tuple(reversed(range(count))),
        tuple(range(count, count * 2)),
    ]
    for index in range(count):
        next_index = (index + 1) % count
        if index not in opening_edges:
            faces.append((index, next_index, count + next_index, count + index))
            continue
        lower_start = len(vertices)
        vertices.extend(
            (
                (points[index][0], points[index][1], GARDEN_BOTTOM_M),
                (points[next_index][0], points[next_index][1], GARDEN_BOTTOM_M),
                (points[index][0], points[index][1], GARDEN_TOP_M),
                (points[next_index][0], points[next_index][1], GARDEN_TOP_M),
            )
        )
        faces.append((index, next_index, lower_start + 1, lower_start))
        faces.append(
            (
                lower_start + 2,
                lower_start + 3,
                count + next_index,
                count + index,
            )
        )
    return vertices, faces


def crown_geometry(
    feature: base.Footprint,
) -> tuple[
    list[tuple[float, float, float]],
    list[tuple[int, ...]],
    int,
]:
    points = feature.points
    count = len(points)
    bottom = control_crown_base(feature)
    centroid = base.polygon_centroid(points)
    vertices = [(x, y, bottom) for x, y in points]
    vertices.extend((x, y, control_crown_height(feature, (x, y))) for x, y in points)
    center_index = len(vertices)
    vertices.append(
        (
            centroid[0],
            centroid[1],
            control_crown_height(feature, centroid),
        )
    )
    faces: list[tuple[int, ...]] = [tuple(reversed(range(count)))]
    for index in range(count):
        next_index = (index + 1) % count
        faces.append((index, next_index, count + next_index, count + index))
    top_face_start = len(faces)
    for index in range(count):
        next_index = (index + 1) % count
        faces.append((count + index, count + next_index, center_index))
    return vertices, faces, top_face_start


def facade_edges_with_indices(
    feature: base.Footprint,
    other: base.Footprint,
) -> list[tuple[int, tuple[float, float], tuple[float, float]]]:
    output = []
    for index, (start, end) in enumerate(
        zip(feature.points, (*feature.points[1:], feature.points[0]), strict=True)
    ):
        if not base.edge_is_shared(start, end, other):
            output.append((index, start, end))
    return output


def add_band(
    accumulator: base.MeshAccumulator,
    start: Vector,
    end: Vector,
    elevation: float,
    thickness: float,
    depth: float,
) -> None:
    tangent, outward, vertical, length = edge_vectors(
        (start.x, start.y), (end.x, end.y)
    )
    midpoint = (start + end) * 0.5
    center = Vector(
        (
            midpoint.x - outward.x * (depth / 2.0 - DETAIL_PROJECTION_M),
            midpoint.y - outward.y * (depth / 2.0 - DETAIL_PROJECTION_M),
            elevation,
        )
    )
    accumulator.add_box(
        center,
        (tangent, outward, vertical),
        (length + 0.025, depth, thickness),
    )


def add_mullion(
    accumulator: base.MeshAccumulator,
    point: Vector,
    tangent_2d: Vector,
    start_z: float,
    end_z: float,
    *,
    width: float,
    depth: float,
) -> None:
    if end_z <= start_z + 0.2:
        return
    outward_2d = Vector((tangent_2d.y, -tangent_2d.x))
    tangent = Vector((tangent_2d.x, tangent_2d.y, 0.0))
    outward = Vector((outward_2d.x, outward_2d.y, 0.0))
    vertical = Vector((0.0, 0.0, 1.0))
    accumulator.add_box(
        Vector(
            (
                point.x - outward.x * (depth / 2.0 - DETAIL_PROJECTION_M),
                point.y - outward.y * (depth / 2.0 - DETAIL_PROJECTION_M),
                (start_z + end_z) / 2.0,
            )
        ),
        (tangent, outward, vertical),
        (width, depth, end_z - start_z),
    )


def build_facade(
    feature: base.Footprint,
    other: base.Footprint,
    opening_edges: set[int],
    material: bpy.types.Material,
    parent: bpy.types.Object,
) -> bpy.types.Object:
    is_city = feature.feature_id == CITY_ID
    accumulator = base.MeshAccumulator()
    edges = facade_edges_with_indices(feature, other)
    thickness = 0.2 if is_city else 0.115
    depth = 0.25 if is_city else 0.17
    for band_index in range(1, BAND_COUNT + 1):
        elevation = band_index * BAND_HEIGHT_M
        for edge_index, start_tuple, end_tuple in edges:
            minimum_top = min(
                control_crown_height(feature, start_tuple),
                control_crown_height(feature, end_tuple),
            )
            if elevation + thickness / 2.0 >= minimum_top - 0.05:
                continue
            if (
                edge_index in opening_edges
                and GARDEN_BOTTOM_M <= elevation <= GARDEN_TOP_M
            ):
                continue
            add_band(
                accumulator,
                Vector(start_tuple),
                Vector(end_tuple),
                elevation,
                thickness,
                depth,
            )

    target_spacing = 3.7 if is_city else 5.8
    mullion_width = 0.17 if is_city else 0.09
    for edge_index, start_tuple, end_tuple in edges:
        start = Vector(start_tuple)
        end = Vector(end_tuple)
        segment = end - start
        tangent = segment.normalized()
        divisions = max(1, math.ceil(segment.length / target_spacing))
        for sample_index in range(divisions + 1):
            point = start.lerp(end, sample_index / divisions)
            top = control_crown_height(feature, (point.x, point.y)) - 0.08
            if edge_index in opening_edges:
                add_mullion(
                    accumulator,
                    point,
                    tangent,
                    0.08,
                    GARDEN_BOTTOM_M - 0.1,
                    width=mullion_width,
                    depth=depth,
                )
                add_mullion(
                    accumulator,
                    point,
                    tangent,
                    GARDEN_TOP_M + 0.1,
                    top,
                    width=mullion_width,
                    depth=depth,
                )
            else:
                add_mullion(
                    accumulator,
                    point,
                    tangent,
                    0.08,
                    top,
                    width=mullion_width,
                    depth=depth,
                )
    return base.accumulator_object(
        f"{CONTROL_ID}_{'CITY_GRID' if is_city else 'RIVER_BANDS'}",
        accumulator,
        material,
        parent,
        surface="control3-curtain-wall-depth",
    )


def build_central_bridge(
    city: base.Footprint,
    river: base.Footprint,
    material: bpy.types.Material,
    parent: bpy.types.Object,
) -> bpy.types.Object:
    accumulator = base.MeshAccumulator()
    for start_tuple, end_tuple in base.shared_edges(city, river):
        start = Vector(start_tuple)
        end = Vector(end_tuple)
        tangent, outward, vertical, length = edge_vectors(start_tuple, end_tuple)
        midpoint = (start + end) * 0.5
        height = 138.0
        accumulator.add_box(
            Vector((midpoint.x, midpoint.y, height / 2.0)),
            (tangent, outward, vertical),
            (length + 0.12, 1.15, height),
        )
    object_ = base.accumulator_object(
        f"{CONTROL_ID}_CENTRAL_CONTINUITY_BRIDGE",
        accumulator,
        material,
        parent,
        surface="control3-central-continuity-inside-union",
    )
    object_["inside_gcba_union"] = True
    return object_


def build_upper_city_return(
    city: base.Footprint,
    river: base.Footprint,
    material: bpy.types.Material,
    parent: bpy.types.Object,
) -> bpy.types.Object:
    """Dress the city volume where it rises above the river volume at the seam."""
    accumulator = base.MeshAccumulator()
    return_bottom = river.height_m + 0.06
    for start_tuple, end_tuple in base.shared_edges(city, river):
        start = Vector(start_tuple)
        end = Vector(end_tuple)
        segment = end - start
        tangent = segment.normalized()
        minimum_top = min(
            control_crown_height(city, start_tuple),
            control_crown_height(city, end_tuple),
        )
        if minimum_top <= return_bottom + 0.2:
            continue
        divisions = max(1, math.ceil(segment.length / 3.7))
        for sample_index in range(divisions + 1):
            point = start.lerp(end, sample_index / divisions)
            top = control_crown_height(city, (point.x, point.y)) - 0.08
            add_mullion(
                accumulator,
                point,
                tangent,
                return_bottom,
                top,
                width=0.17,
                depth=0.24,
            )
        elevation = return_bottom + 1.8
        while elevation < minimum_top - 0.15:
            add_band(
                accumulator,
                start,
                end,
                elevation,
                0.18,
                0.24,
            )
            elevation += 3.75
    object_ = base.accumulator_object(
        f"{CONTROL_ID}_CITY_UPPER_CONTINUITY_RETURN",
        accumulator,
        material,
        parent,
        surface="control3-upper-city-return-above-river-crown",
    )
    object_["classification"] = CLASSIFICATION
    return object_


def build_garden(
    city: base.Footprint,
    opening_edges: Sequence[int],
    mats: dict[str, bpy.types.Material],
    parent: bpy.types.Object,
) -> bpy.types.Object:
    group = base.create_group(f"{CONTROL_ID}_GARDEN_REAL_FACE_DEMO", parent)
    group["classification"] = CLASSIFICATION
    group["boolean_used"] = False
    group["opening_uses_exact_source_edges"] = True
    group["placement"] = "DEMO / NO VERIFICADO"

    back = base.MeshAccumulator()
    reveals = base.MeshAccumulator()
    frames = base.MeshAccumulator()
    vertical = Vector((0.0, 0.0, 1.0))
    selected = []
    for edge_index in opening_edges:
        next_index = (edge_index + 1) % len(city.points)
        start = Vector(city.points[edge_index])
        end = Vector(city.points[next_index])
        tangent, outward, _, length = edge_vectors(
            city.points[edge_index], city.points[next_index]
        )
        inward = -outward
        midpoint = (start + end) * 0.5
        back_midpoint = midpoint + Vector((inward.x, inward.y)) * GARDEN_DEPTH_M
        back.add_box(
            Vector(
                (
                    back_midpoint.x,
                    back_midpoint.y,
                    (GARDEN_BOTTOM_M + GARDEN_TOP_M) / 2.0,
                )
            ),
            (tangent, outward, vertical),
            (length + 0.05, 0.22, GARDEN_TOP_M - GARDEN_BOTTOM_M),
        )
        reveal_midpoint = midpoint + Vector((inward.x, inward.y)) * GARDEN_DEPTH_M / 2.0
        for elevation in (GARDEN_BOTTOM_M, GARDEN_TOP_M):
            reveals.add_box(
                Vector((reveal_midpoint.x, reveal_midpoint.y, elevation)),
                (tangent, outward, vertical),
                (length + 0.06, GARDEN_DEPTH_M, 0.14),
            )
        frame_midpoint = midpoint + Vector((outward.x, outward.y)) * 0.035
        for elevation in (GARDEN_BOTTOM_M, GARDEN_TOP_M):
            frames.add_box(
                Vector((frame_midpoint.x, frame_midpoint.y, elevation)),
                (tangent, outward, vertical),
                (length + 0.06, 0.18, 0.18),
            )
        selected.append((start, end, tangent, outward, length))

    for point, tangent, outward in (
        (selected[0][0], selected[0][2], selected[0][3]),
        (selected[-1][1], selected[-1][2], selected[-1][3]),
    ):
        inward = -outward
        center_plan = point + Vector((inward.x, inward.y)) * GARDEN_DEPTH_M / 2.0
        reveals.add_box(
            Vector(
                (
                    center_plan.x,
                    center_plan.y,
                    (GARDEN_BOTTOM_M + GARDEN_TOP_M) / 2.0,
                )
            ),
            (outward, tangent, vertical),
            (GARDEN_DEPTH_M, 0.18, GARDEN_TOP_M - GARDEN_BOTTOM_M),
        )

    base.accumulator_object(
        f"{CONTROL_ID}_GARDEN_DARK_BACK",
        back,
        mats["recess"],
        group,
        surface="control3-garden-dark-back",
    )
    base.accumulator_object(
        f"{CONTROL_ID}_GARDEN_RETURNS",
        reveals,
        mats["garden_floor"],
        group,
        surface="control3-garden-contained-returns",
    )
    base.accumulator_object(
        f"{CONTROL_ID}_GARDEN_PERIMETER_FRAME",
        frames,
        mats["stainless"],
        group,
        surface="control3-garden-perimeter-frame",
    )

    trunks = base.MeshAccumulator()
    canopies = base.MeshAccumulator()
    for plant_index in range(6):
        edge_data = selected[plant_index % len(selected)]
        start, end, tangent, outward, _ = edge_data
        progress = 0.26 + 0.24 * (plant_index // len(selected))
        outer_point = start.lerp(end, min(progress, 0.78))
        inward = -outward
        plan = outer_point + Vector((inward.x, inward.y)) * (3.3 + 0.35 * (plant_index % 2))
        trunk_height = 7.0 + (plant_index % 3) * 1.25
        trunks.add_vertical_cylinder(
            Vector(
                (
                    plan.x,
                    plan.y,
                    GARDEN_BOTTOM_M + 0.15 + trunk_height / 2.0,
                )
            ),
            0.13,
            trunk_height,
            7,
        )
        canopies.add_ellipsoid(
            Vector(
                (
                    plan.x,
                    plan.y,
                    GARDEN_BOTTOM_M + trunk_height + 1.0,
                )
            ),
            (1.0, 0.82, 1.35),
            8,
            4,
        )
    base.accumulator_object(
        f"{CONTROL_ID}_GARDEN_TRUNKS",
        trunks,
        mats["trunk"],
        group,
        surface="control3-contained-tall-vegetation",
    )
    base.accumulator_object(
        f"{CONTROL_ID}_GARDEN_CANOPIES",
        canopies,
        mats["foliage"],
        group,
        surface="control3-contained-tall-vegetation",
    )
    return group


def build_control(
    footprints: Sequence[base.Footprint],
    origin: tuple[float, float],
    mats: dict[str, bpy.types.Material],
) -> tuple[bpy.types.Object, tuple[Vector, Vector]]:
    root = base.create_group(CONTROL_ID, None)
    root["classification"] = CLASSIFICATION
    root["preview_only"] = True
    root["glb_exported"] = False
    root["manifest_written"] = False
    root["runtime_integrated"] = False
    root["official_logo_embedded"] = False
    root["surrounding_buildings_included"] = False
    root["source_extract_sha256"] = base.SOURCE_DATA_SHA256
    root["local_origin_easting_m"] = origin[0]
    root["local_origin_northing_m"] = origin[1]

    envelope_group = base.create_group(f"{CONTROL_ID}_CONTINUOUS_ENVELOPES", root)
    facade_group = base.create_group(f"{CONTROL_ID}_CURTAIN_WALL", root)
    by_id = {feature.feature_id: feature for feature in footprints}
    city = by_id[CITY_ID]
    river = by_id[RIVER_ID]
    opening_indices = garden_edge_indices(city)

    for feature in footprints:
        is_city = feature.feature_id == CITY_ID
        opening = set(opening_indices) if is_city else set()
        body_vertices, body_faces = body_geometry(feature, opening_edges=opening)
        body = base.mesh_object(
            f"{CONTROL_ID}_{feature.feature_id}_CLOSED_BODY",
            body_vertices,
            body_faces,
            mats["city" if is_city else "river"],
            envelope_group,
            surface="control3-exact-gcba-envelope-with-local-real-face-opening",
            feature=feature,
        )
        body["classification"] = CLASSIFICATION
        body["boolean_used"] = False
        crown_vertices, crown_faces, top_start = crown_geometry(feature)
        crown = base.mesh_object(
            f"{CONTROL_ID}_{feature.feature_id}_COMPACT_CROWN_DEMO",
            crown_vertices,
            crown_faces[:top_start],
            mats["city" if is_city else "river"],
            envelope_group,
            surface="control3-compact-opposed-crown-demo",
            feature=feature,
        )
        crown["classification"] = CLASSIFICATION
        crown["maximum_height_preserved"] = True
        roof = base.mesh_object(
            f"{CONTROL_ID}_{feature.feature_id}_COMPACT_ROOF_DEMO",
            crown_vertices,
            crown_faces[top_start:],
            mats["roof"],
            envelope_group,
            surface="control3-compact-roof-demo",
            feature=feature,
        )
        roof["classification"] = CLASSIFICATION

    build_central_bridge(city, river, mats["bridge"], envelope_group)
    build_facade(
        city,
        river,
        set(opening_indices),
        mats["stainless"],
        facade_group,
    )
    build_facade(river, city, set(), mats["aluminum"], facade_group)
    build_upper_city_return(city, river, mats["stainless"], facade_group)
    build_garden(city, opening_indices, mats, root)

    anchor = Vector(city.points[opening_indices[0] + 1])
    average_outward = Vector((0.0, 0.0))
    for edge_index in opening_indices:
        next_index = (edge_index + 1) % len(city.points)
        tangent = (
            Vector(city.points[next_index]) - Vector(city.points[edge_index])
        ).normalized()
        average_outward += Vector((tangent.y, -tangent.x))
    return root, (anchor, average_outward.normalized())


def validate_control(
    root: bpy.types.Object,
    footprints: Sequence[base.Footprint],
) -> None:
    objects = base.descendants(root)
    for feature in footprints:
        crown = bpy.data.objects.get(
            f"{CONTROL_ID}_{feature.feature_id}_COMPACT_CROWN_DEMO"
        )
        if crown is None:
            raise ValueError(f"Missing compact crown for {feature.feature_id}")
        maximum = max(vertex.co.z for vertex in crown.data.vertices)
        if not math.isclose(maximum, feature.height_m, abs_tol=1e-5):
            raise ValueError(
                f"Feature {feature.feature_id} max {maximum} != {feature.height_m}"
            )
        crown_xy = [(vertex.co.x, vertex.co.y) for vertex in crown.data.vertices]
        for x, y in feature.points:
            if not any(
                math.isclose(x, vx, abs_tol=1e-5)
                and math.isclose(y, vy, abs_tol=1e-5)
                for vx, vy in crown_xy
            ):
                raise ValueError(f"Feature {feature.feature_id} lost a source vertex")
    if any(object_.modifiers for object_ in objects):
        raise ValueError("Control 3 must not depend on an unapplied or impossible Boolean")
    if any("SIGN" in object_.name or "YPF" in object_.name for object_ in objects):
        raise ValueError("Control 3 intentionally omits generic lettering")
    if any("SURROUND" in object_.name or "NEIGHBOR" in object_.name for object_ in objects):
        raise ValueError("Control 3 cannot contain surrounding buildings")


def point_at(object_: bpy.types.Object, target: tuple[float, float, float]) -> None:
    direction = Vector(target) - object_.location
    object_.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def preview_rig(mats: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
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
    scene.view_settings.exposure = 0.38

    bpy.ops.mesh.primitive_plane_add(size=560.0, location=(0.0, 0.0, -0.22))
    ground = bpy.context.active_object
    ground.name = "CONTROL3_GROUND_ONLY_NO_SURROUNDING_BUILDINGS"
    ground.data.materials.append(mats["ground"])

    bpy.ops.object.camera_add(location=(-320.0, -100.0, 92.0))
    camera = bpy.context.active_object
    camera.name = "CONTROL3_CAMERA_NOT_EXPORTED"
    camera.data.clip_start = 0.1
    camera.data.clip_end = 1_200.0
    camera.data.lens = 50.0
    camera.data.sensor_width = 36.0
    camera.data.dof.use_dof = False
    scene.camera = camera

    bpy.ops.object.light_add(type="SUN", location=(-120.0, -160.0, 230.0))
    sun = bpy.context.active_object
    sun.name = "CONTROL3_SUN_NOT_EXPORTED"
    sun.data.energy = 3.0
    sun.data.angle = math.radians(4.0)
    sun.rotation_euler = (
        math.radians(26.0),
        math.radians(-20.0),
        math.radians(-31.0),
    )

    bpy.ops.object.light_add(type="AREA", location=(-155.0, -105.0, 155.0))
    key = bpy.context.active_object
    key.name = "CONTROL3_KEY_NOT_EXPORTED"
    key.data.energy = 2_050.0
    key.data.shape = "DISK"
    key.data.size = 85.0
    point_at(key, (0.0, 0.0, 80.0))

    bpy.ops.object.light_add(type="AREA", location=(135.0, 105.0, 145.0))
    fill = bpy.context.active_object
    fill.name = "CONTROL3_FILL_NOT_EXPORTED"
    fill.data.energy = 1_100.0
    fill.data.shape = "DISK"
    fill.data.size = 75.0
    point_at(fill, (0.0, 0.0, 78.0))

    world = scene.world or bpy.data.worlds.new("CONTROL3_WORLD")
    scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    if background:
        background.inputs["Color"].default_value = (0.09, 0.15, 0.19, 1.0)
        background.inputs["Strength"].default_value = 0.62
    return {"camera": camera, "sun": sun, "key": key, "fill": fill}


def render_controls(
    rig: dict[str, bpy.types.Object],
    footprints: Sequence[base.Footprint],
    garden_camera_frame: tuple[Vector, Vector],
    clay_material: bpy.types.Material,
) -> None:
    scene = bpy.context.scene
    camera = rig["camera"]
    by_id = {feature.feature_id: feature for feature in footprints}
    city = by_id[CITY_ID]
    river = by_id[RIVER_ID]
    city_center = Vector(base.polygon_centroid(city.points))
    river_center = Vector(base.polygon_centroid(river.points))
    garden_anchor, garden_outward = garden_camera_frame
    garden_tangent = Vector((-garden_outward.y, garden_outward.x))
    city_camera = (
        garden_anchor
        + garden_outward * 350.0
        + garden_tangent * 58.0
    )
    river_anchor = Vector(max(river.points, key=lambda point: point[0]))
    river_outward = (river_anchor - river_center).normalized()
    river_tangent = Vector((-river_outward.y, river_outward.x))
    river_camera = river_anchor + river_outward * 345.0 - river_tangent * 55.0

    views = (
        (
            "PBR_CITY",
            (city_camera.x, city_camera.y, 91.0),
            (city_center.x, city_center.y, 79.0),
            50.0,
            False,
        ),
        (
            "PBR_RIVER",
            (river_camera.x, river_camera.y, 93.0),
            (river_center.x, river_center.y, 78.0),
            50.0,
            False,
        ),
        (
            "PBR_PERSPECTIVE",
            (145.0, -360.0, 128.0),
            (0.0, 0.0, 78.0),
            48.0,
            False,
        ),
        (
            "CLAY_CONTROL",
            (145.0, -360.0, 128.0),
            (0.0, 0.0, 78.0),
            48.0,
            True,
        ),
    )
    view_layer = scene.view_layers[0]
    for label, location, target, lens, clay in views:
        camera.location = location
        camera.data.lens = lens
        point_at(camera, target)
        view_layer.material_override = clay_material if clay else None
        scene.render.filepath = str(PREVIEW_DIR / f"{CONTROL_ID}_LOD0_{label}.png")
        bpy.ops.render.render(write_still=True)
    view_layer.material_override = None


def main() -> None:
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    base.clear_scene()
    footprints, origin = base.load_footprints()
    mats = materials()
    root, camera_frame = build_control(footprints, origin, mats)
    validate_control(root, footprints)
    rig = preview_rig(mats)
    render_controls(rig, footprints, camera_frame, mats["clay"])
    print("Control 3 previews rendered. No GLB, manifest, Blend or runtime artifact written.")


if __name__ == "__main__":
    main()
