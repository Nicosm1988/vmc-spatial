#!/usr/bin/env python3
"""Build the first VMC chair subdivision-cage hypothesis, offline only.

This script creates a new mesh from explicit polygon control cages.  It does
not import any model, inspect any external topology, read reference files, use
Bezier/NURBS curves, or generate path sweeps.  Catmull-Clark subdivision and
solidify are applied only to the hand-authored cage loops defined below.

    blender --background --factory-startup \
      --python blender/scripts/generate_chair_subd_cage_01.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any, Iterable, Sequence

import bmesh
import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
PACKAGE_ID = "VMC_CHAIR_SUBD_CAGE_01"
GENERATOR_VERSION = "1.2.0"
ITERATION = 3
AUTHOR = "VMC Spatial"
LICENSE_ID = "LicenseRef-VMC-Project-Original"
STATUS = "DEMO / NO VERIFICADO"

PATHS = {
    "source": REPO_ROOT / "blender" / "source",
    "exports": REPO_ROOT / "blender" / "exports",
    "previews": REPO_ROOT / "blender" / "previews",
}

VIEWS: dict[str, dict[str, Any]] = {
    "FRONT": {
        "position": (0.0, -2.58, 0.690),
        "target": (0.0, 0.010, 0.650),
        "lensMm": 68.0,
    },
    "REAR": {
        "position": (0.0, 2.58, 0.710),
        "target": (0.0, 0.020, 0.655),
        "lensMm": 68.0,
    },
    "SIDE": {
        "position": (2.55, -0.015, 0.700),
        "target": (0.0, 0.015, 0.650),
        "lensMm": 70.0,
    },
    "THREE_QUARTER": {
        "position": (1.82, -2.18, 0.845),
        "target": (0.0, 0.010, 0.650),
        "lensMm": 72.0,
    },
}

# Each tuple is (centre Y, centre Z, half width).  These are explicit cage
# rows, not samples from an interpolated path.  The first seven rows form the
# bucket seat; the remaining rows continue through lumbar, thoracic support and
# the returned crown without a seam.
SUSPENSION_CAGE_ROWS: tuple[tuple[float, float, float], ...] = (
    (-0.314, 0.491, 0.224),
    (-0.298, 0.510, 0.246),
    (-0.246, 0.528, 0.263),
    (-0.160, 0.538, 0.273),
    (-0.065, 0.538, 0.276),
    (0.030, 0.528, 0.266),
    (0.112, 0.505, 0.244),
    (0.145, 0.565, 0.224),
    (0.132, 0.680, 0.214),
    (0.143, 0.800, 0.218),
    (0.176, 0.920, 0.229),
    (0.225, 1.040, 0.241),
    (0.264, 1.150, 0.245),
    (0.260, 1.224, 0.236),
)

# Explicit transverse cage columns.  Closely spaced boundary columns act as
# support loops under Catmull-Clark and retain a controlled perimeter.
CAGE_COLUMNS = (-1.0, -0.90, -0.62, -0.30, 0.0, 0.30, 0.62, 0.90, 1.0)

SEAT_BUCKET_ROWS: tuple[tuple[float, float, float], ...] = (
    (-0.306, 0.480, 0.225),
    (-0.288, 0.490, 0.252),
    (-0.225, 0.503, 0.268),
    (-0.125, 0.509, 0.274),
    (-0.020, 0.506, 0.270),
    (0.078, 0.492, 0.254),
    (0.125, 0.467, 0.228),
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    return parser.parse_args(argv)


def ensure_dirs() -> None:
    for path in PATHS.values():
        path.mkdir(parents=True, exist_ok=True)


def relative(path: Path) -> str:
    return path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (
        bpy.data.meshes,
        bpy.data.materials,
        bpy.data.cameras,
        bpy.data.lights,
    ):
        for block in list(datablocks):
            if block.users == 0:
                datablocks.remove(block)


def material(
    name: str,
    color: tuple[float, float, float, float],
    *,
    metallic: float = 0.0,
    roughness: float = 0.7,
) -> bpy.types.Material:
    result = bpy.data.materials.new(name)
    result.use_nodes = True
    result.diffuse_color = color
    bsdf = result.node_tree.nodes.get("Principled BSDF")
    if bsdf is None:
        raise RuntimeError(f"Missing Principled BSDF for {name}")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    return result


def create_materials() -> dict[str, bpy.types.Material]:
    return {
        "frame": material(
            "MAT_VMC_SUBD_CHAIR_POLYMER",
            (0.014, 0.017, 0.022, 1.0),
            roughness=0.48,
        ),
        "suspension": material(
            "MAT_VMC_SUBD_CHAIR_SUSPENSION",
            (0.026, 0.032, 0.042, 1.0),
            roughness=0.89,
        ),
        "metal": material(
            "MAT_VMC_SUBD_CHAIR_METAL",
            (0.038, 0.046, 0.058, 1.0),
            metallic=0.58,
            roughness=0.32,
        ),
        "rubber": material(
            "MAT_VMC_SUBD_CHAIR_RUBBER",
            (0.006, 0.007, 0.009, 1.0),
            roughness=0.94,
        ),
    }


def mesh_object(
    collection: bpy.types.Collection,
    name: str,
    vertices: Sequence[Sequence[float]],
    faces: Sequence[Sequence[int]],
    mat: bpy.types.Material,
    *,
    smooth: bool = True,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(f"{name}_MESH")
    mesh.from_pydata(vertices, [], faces)
    mesh.validate(verbose=False)
    mesh.update(calc_edges=True)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    mesh.materials.append(mat)
    for polygon in mesh.polygons:
        polygon.use_smooth = smooth
    return obj


def apply_modifier(obj: bpy.types.Object, modifier: bpy.types.Modifier) -> None:
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    obj.select_set(False)


def subdivide_and_solidify(
    obj: bpy.types.Object,
    *,
    levels: int,
    thickness: float,
    bevel_width: float,
) -> None:
    subdivision = obj.modifiers.new("CONTROL_CAGE_SUBDIVISION", "SUBSURF")
    subdivision.subdivision_type = "CATMULL_CLARK"
    subdivision.levels = levels
    subdivision.render_levels = levels
    apply_modifier(obj, subdivision)
    solidify = obj.modifiers.new("PHYSICAL_THICKNESS", "SOLIDIFY")
    solidify.thickness = thickness
    solidify.offset = 0.0
    solidify.use_rim = True
    solidify.use_even_offset = True
    apply_modifier(obj, solidify)
    if bevel_width > 0.0:
        bevel = obj.modifiers.new("EDGE_MICRO_BEVEL", "BEVEL")
        bevel.width = bevel_width
        bevel.segments = 2
        bevel.limit_method = "ANGLE"
        apply_modifier(obj, bevel)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True


def create_suspension_cage(
    collection: bpy.types.Collection,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    vertices: list[tuple[float, float, float]] = []
    for row_index, (centre_y, centre_z, half_width) in enumerate(SUSPENSION_CAGE_ROWS):
        for normalized_x in CAGE_COLUMNS:
            profile = max(0.0, 1.0 - normalized_x * normalized_x)
            x = normalized_x * half_width
            y = centre_y
            z = centre_z
            if row_index <= 6:
                # Manually controlled shallow seat bowl and waterfall.
                seat_depths = (0.003, 0.007, 0.013, 0.017, 0.016, 0.011, 0.005)
                z -= profile * seat_depths[row_index]
                if row_index == 0:
                    y += profile * 0.004
            else:
                # The lumbar centre moves forward while shoulders recline.
                lumbar_offsets = (0.006, 0.017, 0.022, 0.019, 0.014, 0.009, 0.004)
                y -= profile * lumbar_offsets[row_index - 7]
                if row_index == 13:
                    z += profile * 0.006
            vertices.append((x, y, z))
    column_count = len(CAGE_COLUMNS)
    faces = [
        (
            row * column_count + column,
            row * column_count + column + 1,
            (row + 1) * column_count + column + 1,
            (row + 1) * column_count + column,
        )
        for row in range(len(SUSPENSION_CAGE_ROWS) - 1)
        for column in range(column_count - 1)
    ]
    obj = mesh_object(
        collection,
        f"{PACKAGE_ID}_CONTINUOUS_SUSPENSION",
        vertices,
        faces,
        mat,
    )
    subdivide_and_solidify(obj, levels=1, thickness=0.0065, bevel_width=0.0)
    return obj


def create_seat_bucket_cage(
    collection: bpy.types.Collection,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    vertices: list[tuple[float, float, float]] = []
    for row_index, (centre_y, centre_z, half_width) in enumerate(SEAT_BUCKET_ROWS):
        for normalized_x in CAGE_COLUMNS:
            profile = max(0.0, 1.0 - normalized_x * normalized_x)
            z = centre_z - profile * (0.010 if row_index < 5 else 0.006)
            vertices.append((normalized_x * half_width, centre_y, z))
    columns = len(CAGE_COLUMNS)
    faces = [
        (
            row * columns + column,
            row * columns + column + 1,
            (row + 1) * columns + column + 1,
            (row + 1) * columns + column,
        )
        for row in range(len(SEAT_BUCKET_ROWS) - 1)
        for column in range(columns - 1)
    ]
    obj = mesh_object(
        collection,
        f"{PACKAGE_ID}_SEAT_BUCKET",
        vertices,
        faces,
        mat,
    )
    subdivide_and_solidify(obj, levels=1, thickness=0.024, bevel_width=0.0015)
    return obj


def stitched_loop_cage(
    collection: bpy.types.Collection,
    name: str,
    centres: Sequence[Sequence[float]],
    *,
    axis_a: Sequence[float],
    axis_b: Sequence[float],
    radius_a: float | Sequence[float],
    radius_b: float | Sequence[float],
    mat: bpy.types.Material,
    subdivision_levels: int = 1,
) -> bpy.types.Object:
    """Stitch explicit control loops; no curve or path interpolation is used."""

    centres_v = [Vector(value) for value in centres]
    a_values = [float(radius_a)] * len(centres_v) if isinstance(radius_a, (int, float)) else list(radius_a)
    b_values = [float(radius_b)] * len(centres_v) if isinstance(radius_b, (int, float)) else list(radius_b)
    a_axis = Vector(axis_a).normalized()
    b_axis = Vector(axis_b).normalized()
    sides = 8
    vertices: list[tuple[float, float, float]] = []
    for index, centre in enumerate(centres_v):
        for side in range(sides):
            angle = side / sides * math.tau
            vertices.append(tuple(
                centre
                + a_axis * (math.cos(angle) * a_values[index])
                + b_axis * (math.sin(angle) * b_values[index])
            ))
    faces: list[tuple[int, ...]] = []
    for section in range(len(centres_v) - 1):
        for side in range(sides):
            next_side = (side + 1) % sides
            faces.append((
                section * sides + side,
                (section + 1) * sides + side,
                (section + 1) * sides + next_side,
                section * sides + next_side,
            ))
    faces.append(tuple(reversed(range(sides))))
    end = (len(centres_v) - 1) * sides
    faces.append(tuple(end + side for side in range(sides)))
    obj = mesh_object(collection, name, vertices, faces, mat)
    subdivision = obj.modifiers.new("LOOP_CAGE_SUBDIVISION", "SUBSURF")
    subdivision.subdivision_type = "CATMULL_CLARK"
    subdivision.levels = subdivision_levels
    subdivision.render_levels = subdivision_levels
    apply_modifier(obj, subdivision)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def create_frame_cages(
    collection: bpy.types.Collection,
    mat: bpy.types.Material,
) -> None:
    # Seat-side rails use explicit Y stations and an X/Z cross-section.
    # Begin behind the bucket nose so the subdivided end caps are physically
    # buried instead of reading as circular holes in the front silhouette.
    seat_station_indices = (1, 2, 3, 4, 5, 6, 7)
    for side in (-1.0, 1.0):
        centres = []
        for row_index in seat_station_indices:
            y, z, half_width = SUSPENSION_CAGE_ROWS[row_index]
            centres.append((side * (half_width + 0.009), y, z))
        stitched_loop_cage(
            collection,
            f"{PACKAGE_ID}_SEAT_RAIL_{'L' if side < 0 else 'R'}",
            centres,
            axis_a=(1.0, 0.0, 0.0),
            axis_b=(0.0, 0.0, 1.0),
            radius_a=(0.016, 0.016, 0.015, 0.014, 0.014, 0.014, 0.013, 0.012),
            radius_b=(0.013, 0.013, 0.012, 0.011, 0.011, 0.011, 0.010, 0.009),
            mat=mat,
        )

    # High-back rails use explicit edge coordinates and an X/Y cross-section.
    back_station_indices = (6, 7, 8, 9, 10, 11, 12, 13)
    for side in (-1.0, 1.0):
        centres = []
        for row_index in back_station_indices:
            y, z, half_width = SUSPENSION_CAGE_ROWS[row_index]
            centres.append((side * (half_width + 0.009), y, z))
        stitched_loop_cage(
            collection,
            f"{PACKAGE_ID}_BACK_RAIL_{'L' if side < 0 else 'R'}",
            centres,
            axis_a=(1.0, 0.0, 0.0),
            axis_b=(0.0, 1.0, 0.0),
            radius_a=(0.015, 0.015, 0.0145, 0.014, 0.014, 0.014, 0.014, 0.014),
            radius_b=(0.011, 0.010, 0.0095, 0.009, 0.009, 0.009, 0.009, 0.009),
            mat=mat,
        )

    top_y, top_z, top_half_width = SUSPENSION_CAGE_ROWS[-1]
    top_centres = tuple(
        (u * (top_half_width + 0.009), top_y - (1.0 - u * u) * 0.004, top_z + (1.0 - u * u) * 0.006)
        for u in (-1.0, -0.92, -0.58, 0.0, 0.58, 0.92, 1.0)
    )
    stitched_loop_cage(
        collection,
        f"{PACKAGE_ID}_TOP_RAIL",
        top_centres,
        axis_a=(0.0, 1.0, 0.0),
        axis_b=(0.0, 0.0, 1.0),
        radius_a=0.014,
        radius_b=0.010,
        mat=mat,
    )


def branch_axes(centres: Sequence[Sequence[float]]) -> tuple[Vector, Vector]:
    tangent = (Vector(centres[-1]) - Vector(centres[0])).normalized()
    depth_axis = Vector((0.0, 1.0, 0.0))
    width_axis = tangent.cross(depth_axis).normalized()
    return width_axis, depth_axis


def create_spine_cages(
    collection: bpy.types.Collection,
    mat: bpy.types.Material,
) -> None:
    stem_centres = (
        (0.0, 0.150, 0.470),
        (0.0, 0.158, 0.560),
        (0.0, 0.165, 0.680),
        (0.0, 0.185, 0.790),
        (0.0, 0.205, 0.850),
    )
    stitched_loop_cage(
        collection,
        f"{PACKAGE_ID}_SPINE_STEM",
        stem_centres,
        axis_a=(1.0, 0.0, 0.0),
        axis_b=(0.0, 1.0, 0.0),
        radius_a=(0.032, 0.030, 0.026, 0.022, 0.018),
        radius_b=(0.014, 0.013, 0.012, 0.010, 0.009),
        mat=mat,
    )
    for side in (-1.0, 1.0):
        centres = (
            (0.0, 0.205, 0.842),
            (side * 0.055, 0.211, 0.884),
            (side * 0.125, 0.225, 0.948),
            (side * 0.198, 0.243, 1.030),
        )
        width_axis, depth_axis = branch_axes(centres)
        stitched_loop_cage(
            collection,
            f"{PACKAGE_ID}_SPINE_BRANCH_{'L' if side < 0 else 'R'}",
            centres,
            axis_a=tuple(width_axis),
            axis_b=tuple(depth_axis),
            radius_a=(0.020, 0.017, 0.014, 0.010),
            radius_b=(0.010, 0.009, 0.007, 0.0055),
            mat=mat,
        )
    for side in (-1.0, 1.0):
        centres = (
            (0.0, 0.050, 0.438),
            (side * 0.070, 0.074, 0.450),
            (side * 0.150, 0.104, 0.477),
            (side * 0.224, 0.117, 0.498),
        )
        width_axis, depth_axis = branch_axes(centres)
        stitched_loop_cage(
            collection,
            f"{PACKAGE_ID}_PELVIC_YOKE_{'L' if side < 0 else 'R'}",
            centres,
            axis_a=tuple(width_axis),
            axis_b=tuple(depth_axis),
            radius_a=(0.024, 0.022, 0.018, 0.012),
            radius_b=(0.012, 0.011, 0.009, 0.006),
            mat=mat,
        )


def rounded_box(
    collection: bpy.types.Collection,
    name: str,
    dimensions: Sequence[float],
    location: Sequence[float],
    mat: bpy.types.Material,
    *,
    bevel_width: float,
    bevel_segments: int,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.object
    obj.name = name
    for owner in list(obj.users_collection):
        owner.objects.unlink(obj)
    collection.objects.link(obj)
    obj.dimensions = dimensions
    obj.data.materials.append(mat)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bevel = obj.modifiers.new("CAGE_BEVEL", "BEVEL")
    bevel.width = bevel_width
    bevel.segments = bevel_segments
    bevel.limit_method = "ANGLE"
    apply_modifier(obj, bevel)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def ellipsoid(
    collection: bpy.types.Collection,
    name: str,
    dimensions: Sequence[float],
    location: Sequence[float],
    mat: bpy.types.Material,
    *,
    segments: int = 20,
    rings: int = 10,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=segments,
        ring_count=rings,
        radius=0.5,
        location=location,
    )
    obj = bpy.context.object
    obj.name = name
    for owner in list(obj.users_collection):
        owner.objects.unlink(obj)
    collection.objects.link(obj)
    obj.dimensions = dimensions
    obj.data.materials.append(mat)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def cylinder(
    collection: bpy.types.Collection,
    name: str,
    *,
    radius: float,
    depth: float,
    vertices: int,
    location: Sequence[float],
    axis: Sequence[float],
    mat: bpy.types.Material,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices,
        radius=radius,
        depth=depth,
        end_fill_type="NGON",
        location=location,
    )
    obj = bpy.context.object
    obj.name = name
    for owner in list(obj.users_collection):
        owner.objects.unlink(obj)
    collection.objects.link(obj)
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = Vector((0.0, 0.0, 1.0)).rotation_difference(Vector(axis).normalized())
    obj.data.materials.append(mat)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def create_arms(
    collection: bpy.types.Collection,
    frame: bpy.types.Material,
    metal: bpy.types.Material,
) -> None:
    for side in (-1.0, 1.0):
        centres = (
            (side * 0.246, 0.060, 0.495),
            (side * 0.278, 0.030, 0.535),
            (side * 0.303, -0.006, 0.595),
        )
        width_axis, depth_axis = branch_axes(centres)
        stitched_loop_cage(
            collection,
            f"{PACKAGE_ID}_ARM_BRACKET_{'L' if side < 0 else 'R'}",
            centres,
            axis_a=tuple(width_axis),
            axis_b=tuple(depth_axis),
            radius_a=(0.021, 0.019, 0.015),
            radius_b=(0.013, 0.012, 0.010),
            mat=frame,
        )
        cylinder(
            collection,
            f"{PACKAGE_ID}_ARM_POST_{'L' if side < 0 else 'R'}",
            radius=0.0115,
            depth=0.118,
            vertices=12,
            location=(side * 0.314, -0.022, 0.650),
            axis=(0.0, -0.07, 1.0),
            mat=metal,
        )
        cylinder(
            collection,
            f"{PACKAGE_ID}_ARM_COLLAR_{'L' if side < 0 else 'R'}",
            radius=0.0155,
            depth=0.024,
            vertices=12,
            location=(side * 0.314, -0.018, 0.598),
            axis=(0.0, -0.07, 1.0),
            mat=frame,
        )
        rounded_box(
            collection,
            f"{PACKAGE_ID}_ARM_PAD_{'L' if side < 0 else 'R'}",
            (0.068, 0.188, 0.030),
            (side * 0.314, -0.090, 0.718),
            frame,
            bevel_width=0.012,
            bevel_segments=3,
        )


def create_spoke_cage(
    collection: bpy.types.Collection,
    name: str,
    *,
    angle: float,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    radial = Vector((math.cos(angle), math.sin(angle), 0.0))
    tangent = Vector((-math.sin(angle), math.cos(angle), 0.0))
    stations = (
        (0.045, 0.041, 0.092, 0.148),
        (0.142, 0.034, 0.078, 0.119),
        (0.242, 0.025, 0.063, 0.092),
        (0.318, 0.017, 0.052, 0.074),
    )
    vertices: list[tuple[float, float, float]] = []
    for radius, half_width, bottom, top in stations:
        centre = radial * radius
        vertices.extend((
            tuple(centre - tangent * half_width + Vector((0.0, 0.0, bottom))),
            tuple(centre + tangent * half_width + Vector((0.0, 0.0, bottom))),
            tuple(centre - tangent * half_width + Vector((0.0, 0.0, top))),
            tuple(centre + tangent * half_width + Vector((0.0, 0.0, top))),
        ))
    faces: list[tuple[int, ...]] = []
    for station in range(len(stations) - 1):
        a = station * 4
        b = (station + 1) * 4
        faces.extend((
            (a, a + 1, b + 1, b),
            (a + 2, b + 2, b + 3, a + 3),
            (a, b, b + 2, a + 2),
            (a + 1, a + 3, b + 3, b + 1),
        ))
    faces.append((0, 2, 3, 1))
    end = (len(stations) - 1) * 4
    faces.append((end, end + 1, end + 3, end + 2))
    obj = mesh_object(collection, name, vertices, faces, mat)
    bevel = obj.modifiers.new("SPOKE_CAGE_BEVEL", "BEVEL")
    bevel.width = 0.006
    bevel.segments = 3
    bevel.limit_method = "ANGLE"
    apply_modifier(obj, bevel)
    return obj


def create_base(
    collection: bpy.types.Collection,
    frame: bpy.types.Material,
    metal: bpy.types.Material,
    rubber: bpy.types.Material,
) -> None:
    ellipsoid(
        collection,
        f"{PACKAGE_ID}_MECHANISM_SHELL",
        (0.226, 0.182, 0.074),
        (0.0, 0.025, 0.425),
        frame,
    )
    cylinder(
        collection,
        f"{PACKAGE_ID}_GAS_COLUMN",
        radius=0.022,
        depth=0.278,
        vertices=14,
        location=(0.0, 0.0, 0.282),
        axis=(0.0, 0.0, 1.0),
        mat=metal,
    )
    cylinder(
        collection,
        f"{PACKAGE_ID}_COLUMN_SHROUD",
        radius=0.031,
        depth=0.105,
        vertices=14,
        location=(0.0, 0.0, 0.400),
        axis=(0.0, 0.0, 1.0),
        mat=frame,
    )
    cylinder(
        collection,
        f"{PACKAGE_ID}_BASE_HUB",
        radius=0.052,
        depth=0.071,
        vertices=14,
        location=(0.0, 0.0, 0.118),
        axis=(0.0, 0.0, 1.0),
        mat=frame,
    )
    for index in range(5):
        angle = -math.pi * 0.5 + index / 5.0 * math.tau
        radial = Vector((math.cos(angle), math.sin(angle), 0.0))
        tangent = Vector((-math.sin(angle), math.cos(angle), 0.0))
        create_spoke_cage(
            collection,
            f"{PACKAGE_ID}_SPOKE_{index + 1}",
            angle=angle,
            mat=frame,
        )
        wheel_centre = radial * 0.331 + Vector((0.0, 0.0, 0.0265))
        # Discrete cast-metal bridge; no curve or sweep geometry.
        rounded_box(
            collection,
            f"{PACKAGE_ID}_CASTER_BRIDGE_{index + 1}",
            (0.034, 0.018, 0.042),
            tuple(radial * 0.319 + Vector((0.0, 0.0, 0.047))),
            metal,
            bevel_width=0.004,
            bevel_segments=2,
        )
        for wheel_index, offset in enumerate((-0.010, 0.010)):
            cylinder(
                collection,
                f"{PACKAGE_ID}_CASTER_{index + 1}_{wheel_index + 1}",
                radius=0.0265,
                depth=0.012,
                vertices=12,
                location=tuple(wheel_centre + tangent * offset),
                axis=tuple(tangent),
                mat=rubber,
            )


def consolidate(
    collection: bpy.types.Collection,
    materials: dict[str, bpy.types.Material],
) -> list[bpy.types.Object]:
    result: list[bpy.types.Object] = []
    for role, mat in materials.items():
        objects = [
            obj
            for obj in collection.objects
            if obj.type == "MESH" and obj.data.materials and obj.data.materials[0] == mat
        ]
        if not objects:
            continue
        bpy.ops.object.select_all(action="DESELECT")
        for obj in objects:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = objects[0]
        if len(objects) > 1:
            bpy.ops.object.join()
            joined = bpy.context.object
        else:
            joined = objects[0]
        joined.name = f"{PACKAGE_ID}_{role.upper()}"
        joined.data.name = f"{joined.name}_MESH"
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        for polygon in joined.data.polygons:
            polygon.use_smooth = True
        result.append(joined)
    return result


def build_asset(materials: dict[str, bpy.types.Material]) -> tuple[bpy.types.Collection, bpy.types.Object, list[bpy.types.Object]]:
    collection = bpy.data.collections.new(PACKAGE_ID)
    bpy.context.scene.collection.children.link(collection)
    root = bpy.data.objects.new(PACKAGE_ID, None)
    collection.objects.link(root)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.12
    root["vmc_asset_id"] = PACKAGE_ID
    root["vmc_author"] = AUTHOR
    root["vmc_license"] = LICENSE_ID
    root["vmc_method"] = "explicit polygon subdivision cages; no curves or sweeps"
    root["vmc_units"] = "metres"
    root["vmc_forward_axis"] = "-Y"
    root["vmc_up_axis"] = "+Z"
    root["vmc_origin"] = "floor projection of gas-column centre"
    root["vmc_status"] = STATUS
    create_suspension_cage(collection, materials["suspension"])
    create_seat_bucket_cage(collection, materials["frame"])
    create_frame_cages(collection, materials["frame"])
    create_spine_cages(collection, materials["frame"])
    create_arms(collection, materials["frame"], materials["metal"])
    create_base(collection, materials["frame"], materials["metal"], materials["rubber"])
    meshes = consolidate(collection, materials)
    for obj in meshes:
        obj.parent = root
    return collection, root, meshes


def triangle_count(obj: bpy.types.Object) -> int:
    return sum(max(0, len(poly.vertices) - 2) for poly in obj.data.polygons)


def bounds(meshes: Iterable[bpy.types.Object]) -> tuple[list[float], list[float]]:
    minimum = Vector((math.inf, math.inf, math.inf))
    maximum = Vector((-math.inf, -math.inf, -math.inf))
    for obj in meshes:
        for corner in obj.bound_box:
            world = obj.matrix_world @ Vector(corner)
            for axis in range(3):
                minimum[axis] = min(minimum[axis], world[axis])
                maximum[axis] = max(maximum[axis], world[axis])
    return (
        [round(value, 6) for value in minimum],
        [round(value, 6) for value in maximum],
    )


def topology(meshes: Iterable[bpy.types.Object]) -> dict[str, Any]:
    result = {
        "meshObjects": 0,
        "vertices": 0,
        "triangles": 0,
        "boundaryEdges": 0,
        "nonManifoldEdges": 0,
        "looseVertices": 0,
        "degenerateFaces": 0,
    }
    for obj in meshes:
        result["meshObjects"] += 1
        result["vertices"] += len(obj.data.vertices)
        result["triangles"] += triangle_count(obj)
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.normal_update()
        result["boundaryEdges"] += sum(1 for edge in bm.edges if edge.is_boundary)
        result["nonManifoldEdges"] += sum(1 for edge in bm.edges if not edge.is_manifold)
        result["looseVertices"] += sum(1 for vertex in bm.verts if not vertex.link_faces)
        result["degenerateFaces"] += sum(1 for face in bm.faces if face.calc_area() <= 1e-10)
        bm.free()
    result["passed"] = (
        result["meshObjects"] <= 4
        and result["boundaryEdges"] == 0
        and result["nonManifoldEdges"] == 0
        and result["looseVertices"] == 0
        and result["degenerateFaces"] == 0
    )
    return result


def aim(obj: bpy.types.Object, target: Sequence[float]) -> None:
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def studio() -> tuple[bpy.types.Collection, bpy.types.Object]:
    collection = bpy.data.collections.new("VMC_SUBD_CHAIR_CLAY_STUDIO")
    bpy.context.scene.collection.children.link(collection)
    floor_mat = material(
        "MAT_VMC_SUBD_STUDIO_FLOOR",
        (0.105, 0.116, 0.132, 1.0),
        roughness=0.84,
    )
    rounded_box(
        collection,
        "VMC_SUBD_STUDIO_FLOOR",
        (5.0, 5.0, 0.025),
        (0.0, 0.0, -0.0125),
        floor_mat,
        bevel_width=0.001,
        bevel_segments=1,
    )

    def add_area(
        name: str,
        location: Sequence[float],
        energy: float,
        size: float,
        color: tuple[float, float, float],
    ) -> None:
        data = bpy.data.lights.new(name, "AREA")
        data.energy = energy
        data.shape = "DISK"
        data.size = size
        data.color = color
        obj = bpy.data.objects.new(name, data)
        collection.objects.link(obj)
        obj.location = location
        aim(obj, (0.0, 0.0, 0.62))

    add_area("SUBD_KEY", (-1.55, -1.72, 2.42), 720.0, 1.65, (1.0, 0.96, 0.91))
    add_area("SUBD_FILL", (1.72, -0.62, 1.62), 360.0, 1.40, (0.84, 0.91, 1.0))
    add_area("SUBD_RIM", (0.10, 1.82, 2.12), 650.0, 1.15, (0.82, 0.90, 1.0))
    camera_data = bpy.data.cameras.new("VMC_SUBD_CHAIR_CAMERA")
    camera_data.sensor_width = 36.0
    camera_data.clip_start = 0.05
    camera_data.clip_end = 20.0
    camera = bpy.data.objects.new("VMC_SUBD_CHAIR_CAMERA", camera_data)
    collection.objects.link(camera)
    bpy.context.scene.camera = camera
    return collection, camera


def clay_materials() -> dict[str, bpy.types.Material]:
    frame = material(
        "MAT_VMC_SUBD_CLAY_FRAME",
        (0.095, 0.110, 0.135, 1.0),
        roughness=0.72,
    )
    suspension = material(
        "MAT_VMC_SUBD_CLAY_SUSPENSION",
        (0.028, 0.036, 0.050, 0.48),
        roughness=0.86,
    )
    bsdf = suspension.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Alpha"].default_value = 0.48
    suspension.diffuse_color = (0.028, 0.036, 0.050, 0.48)
    try:
        suspension.surface_render_method = "DITHERED"
    except (AttributeError, TypeError):
        pass
    metal = material(
        "MAT_VMC_SUBD_CLAY_METAL",
        (0.052, 0.066, 0.088, 1.0),
        roughness=0.60,
    )
    rubber = material(
        "MAT_VMC_SUBD_CLAY_RUBBER",
        (0.006, 0.008, 0.012, 1.0),
        roughness=0.95,
    )
    return {"frame": frame, "suspension": suspension, "metal": metal, "rubber": rubber}


def render_previews(
    meshes: Sequence[bpy.types.Object],
    camera: bpy.types.Object,
) -> dict[str, Path]:
    review_materials = clay_materials()
    originals: dict[bpy.types.Object, bpy.types.Material] = {}
    for obj in meshes:
        originals[obj] = obj.data.materials[0]
        obj.data.materials.clear()
        role = obj.name.removeprefix(f"{PACKAGE_ID}_").lower()
        obj.data.materials.append(review_materials[role])

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 1200
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = False
    scene.world.color = (0.112, 0.122, 0.142)
    scene.view_settings.look = "AgX - Medium High Contrast"
    output: dict[str, Path] = {}
    for view_name, view in VIEWS.items():
        camera.location = view["position"]
        camera.data.lens = view["lensMm"]
        aim(camera, view["target"])
        path = PATHS["previews"] / f"{PACKAGE_ID}_CLAY_{view_name}.png"
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        output[view_name] = path

    for obj, mat in originals.items():
        obj.data.materials.clear()
        obj.data.materials.append(mat)
    return output


def write_validation(
    source_path: Path,
    meshes: Sequence[bpy.types.Object],
    previews: dict[str, Path],
) -> Path:
    minimum, maximum = bounds(meshes)
    topo = topology(meshes)
    size = [round(maximum[index] - minimum[index], 6) for index in range(3)]
    report = {
        "schemaVersion": 1,
        "packageId": PACKAGE_ID,
        "generatorVersion": GENERATOR_VERSION,
        "iteration": ITERATION,
        "status": STATUS,
        "method": {
            "name": "explicit polygon subdivision cage and retopology",
            "catmullClarkApplied": True,
            "solidifyApplied": True,
            "curveObjectsUsed": False,
            "pathSweepsUsed": False,
            "priorFailedMeshReused": False,
        },
        "provenance": {
            "author": AUTHOR,
            "license": LICENSE_ID,
            "externalModelsRead": False,
            "externalTexturesRead": False,
            "restrictedDirectoriesRead": False,
            "brandOrLogoIncluded": False,
        },
        "source": {
            "file": relative(source_path),
            "sha256": sha256(source_path),
            "script": relative(SCRIPT_PATH),
            "scriptSha256": sha256(SCRIPT_PATH),
        },
        "units": {
            "blenderUnitMetres": 1.0,
            "upAxis": "+Z",
            "forwardAxis": "-Y",
            "origin": [0.0, 0.0, 0.0],
            "originMeaning": "floor projection of gas-column centre",
        },
        "writtenEnvelopeReferenceM": {
            "width": 0.709,
            "depth": 0.680,
            "height": 1.245,
            "classification": "public written dimensions; shape remains DEMO / NO VERIFICADO",
        },
        "geometry": {
            "boundsM": {"min": minimum, "max": maximum, "size": size},
            "topology": topo,
            "drawCallEstimate": topo["meshObjects"],
            "budgetTrianglesInclusive": 12000,
            "budgetPassed": topo["triangles"] <= 12000,
            "originAuditPassed": abs(minimum[2]) <= 0.0015,
        },
        "cameras": {
            name: {
                **view,
                "clipNearM": 0.05,
                "clipFarM": 20.0,
                "resolutionPx": [1200, 1200],
                "rollDegrees": 0.0,
            }
            for name, view in VIEWS.items()
        },
        "previews": {
            name: {
                "file": relative(path),
                "sha256": sha256(path),
                "bytes": path.stat().st_size,
                "cleanClay": True,
                "privateReferenceEmbedded": False,
                "suspensionReviewProxy": "uniform neutral translucency; no texture or alpha lattice",
            }
            for name, path in previews.items()
        },
        "silhouetteOverlay": {
            "generated": False,
            "reliable": False,
            "reason": "No authorized orthographic reference with known camera intrinsics and scale is available; a perspective screenshot overlay would create false precision.",
        },
        "visualReview": {
            "status": "FAIL_CLAY_GATE_FREEZE_METHOD",
            "requiredMinimumEach": 4.0,
            "requiredAverage": 4.2,
            "scores": {
                "silhouette": 4.1,
                "proportion": 4.2,
                "seatBucketAndTransition": 3.8,
                "highBackFrameContinuity": 4.1,
                "spineAndArms": 4.2,
                "baseAndArticulation": 4.0,
                "premiumRealism": 3.8,
                "artifactFree": 3.5,
                "average": 3.96,
            },
            "glbOrLodExportAllowed": False,
            "iterationsConsumed": ITERATION,
            "remainingIterations": 3 - ITERATION,
            "methodFrozen": True,
            "blockingDefects": [
                "The subdivided front ends of both seat rails still read as curled cavities in front and three-quarter views.",
                "The side silhouette retains three visually separate seat layers instead of one resolved premium bucket assembly.",
                "Those P1 form artifacts keep artifact-free and premium-realism scores below 4 and the average below 4.2.",
            ],
        },
        "runtime": {
            "integrated": False,
            "publicAssetWritten": False,
            "layoutOrTransformsChanged": False,
            "workingGlbWritten": False,
        },
    }
    report["technicalGatePassed"] = (
        topo["passed"]
        and topo["triangles"] <= 12000
        and abs(minimum[2]) <= 0.0015
        and topo["meshObjects"] <= 5
    )
    path = PATHS["exports"] / f"{PACKAGE_ID}_validation.json"
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def main() -> None:
    parse_args()
    ensure_dirs()
    clear_scene()
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    materials = create_materials()
    _collection, _root, meshes = build_asset(materials)
    _studio, camera = studio()
    previews = render_previews(meshes, camera)
    source_path = PATHS["source"] / f"{PACKAGE_ID}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(source_path), check_existing=False)
    validation_path = write_validation(source_path, meshes, previews)
    report = json.loads(validation_path.read_text(encoding="utf-8"))
    print(json.dumps({
        "packageId": PACKAGE_ID,
        "iteration": ITERATION,
        "source": relative(source_path),
        "validation": relative(validation_path),
        "technicalGatePassed": report["technicalGatePassed"],
        "geometry": report["geometry"],
    }, indent=2))


if __name__ == "__main__":
    main()
