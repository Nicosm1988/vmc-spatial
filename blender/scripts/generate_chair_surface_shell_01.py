#!/usr/bin/env python3
"""Author VMC_CHAIR_SURFACE_SHELL_01 as an offline clay hypothesis.

The seat and high-back frame are one continuous watertight annular surface
shell.  A single continuous S membrane is tensioned inside that shell.  The
authoring method uses explicit surface patches and closed polygon solids: no
rail/tube sweeps, no curve objects, no imported geometry and no prior chair
mesh reuse.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any, Iterable, Sequence

import bmesh
import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
PACKAGE_ID = "VMC_CHAIR_SURFACE_SHELL_01"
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
        "position": (2.55, -0.010, 0.700),
        "target": (0.0, 0.015, 0.650),
        "lensMm": 70.0,
    },
    "THREE_QUARTER": {
        "position": (1.82, -2.18, 0.845),
        "target": (0.0, 0.010, 0.650),
        "lensMm": 72.0,
    },
}

# Explicit S-surface rows: centre Y, centre Z, inner half width.  The first
# seven rows are the suspended seat and the remainder form a continuous lumbar
# and high back.  Values are authored from written proportions, not imported
# or sampled geometry.
SURFACE_ROWS: tuple[tuple[float, float, float], ...] = (
    (-0.314, 0.493, 0.230),
    (-0.296, 0.511, 0.248),
    (-0.240, 0.528, 0.263),
    (-0.150, 0.537, 0.271),
    (-0.052, 0.536, 0.272),
    (0.042, 0.525, 0.261),
    (0.116, 0.503, 0.239),
    (0.145, 0.566, 0.220),
    (0.132, 0.680, 0.211),
    (0.144, 0.800, 0.216),
    (0.178, 0.920, 0.227),
    (0.226, 1.040, 0.238),
    (0.264, 1.150, 0.242),
    (0.260, 1.224, 0.233),
)

# Shell ribbon widths grow around the loaded seat and remain fine around the
# high back.  The ribbon itself is the frame; no rail geometry exists.
SIDE_BORDER_WIDTHS = (
    0.040,
    0.041,
    0.040,
    0.038,
    0.036,
    0.033,
    0.030,
    0.028,
    0.026,
    0.025,
    0.025,
    0.025,
    0.022,
    0.017,
)

SURFACE_COLUMNS = (-1.0, -0.90, -0.62, -0.30, 0.0, 0.30, 0.62, 0.90, 1.0)
EDGE_SAMPLES = (-1.0, -0.88, -0.70, -0.50, -0.30, -0.15, 0.0, 0.15, 0.30, 0.50, 0.70, 0.88, 1.0)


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


def create_material(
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
        raise RuntimeError(f"Principled BSDF missing for {name}")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    return result


def materials() -> dict[str, bpy.types.Material]:
    return {
        "frame": create_material(
            "MAT_VMC_SHELL_CHAIR_POLYMER",
            (0.014, 0.017, 0.022, 1.0),
            roughness=0.48,
        ),
        "suspension": create_material(
            "MAT_VMC_SHELL_CHAIR_SUSPENSION",
            (0.026, 0.032, 0.042, 1.0),
            roughness=0.89,
        ),
        "metal": create_material(
            "MAT_VMC_SHELL_CHAIR_METAL",
            (0.038, 0.046, 0.058, 1.0),
            metallic=0.58,
            roughness=0.32,
        ),
        "rubber": create_material(
            "MAT_VMC_SHELL_CHAIR_RUBBER",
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
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    obj.select_set(False)


def make_shell_boundaries() -> tuple[list[Vector], list[Vector]]:
    """Return explicit ordered outer/inner loops around the full S surface."""

    outer: list[Vector] = []
    inner: list[Vector] = []

    # Left side, seat nose to high-back crown.
    for index, (y, z, half_width) in enumerate(SURFACE_ROWS):
        border = SIDE_BORDER_WIDTHS[index]
        seat_drop = 0.006 * max(0.0, 1.0 - index / 7.0)
        inner.append(Vector((-half_width, y, z)))
        outer.append(Vector((-(half_width + border), y, z - seat_drop)))

    # Crown interior samples, left to right; endpoints are already supplied by
    # the side boundaries.  Outer points move upward to make one broad shell.
    top_y, top_z, top_half = SURFACE_ROWS[-1]
    top_border = SIDE_BORDER_WIDTHS[-1]
    for u in EDGE_SAMPLES[1:-1]:
        crown = (1.0 - u * u)
        inner.append(Vector((u * top_half, top_y - crown * 0.004, top_z + crown * 0.006)))
        outer.append(Vector((
            u * (top_half + top_border * 0.20),
            top_y - crown * 0.004,
            top_z + top_border + crown * 0.005,
        )))

    # Right side, crown back down to the seat nose.
    for index in range(len(SURFACE_ROWS) - 1, -1, -1):
        y, z, half_width = SURFACE_ROWS[index]
        border = SIDE_BORDER_WIDTHS[index]
        seat_drop = 0.006 * max(0.0, 1.0 - index / 7.0)
        inner.append(Vector((half_width, y, z)))
        outer.append(Vector((half_width + border, y, z - seat_drop)))

    # Seat-front interior samples, right to left.  The outer boundary rolls
    # forward/down to form the entire bucket nose without a second layer.
    front_y, front_z, front_half = SURFACE_ROWS[0]
    front_border = SIDE_BORDER_WIDTHS[0]
    for u in reversed(EDGE_SAMPLES[1:-1]):
        crown = (1.0 - u * u)
        inner.append(Vector((u * front_half, front_y + crown * 0.002, front_z - crown * 0.004)))
        outer.append(Vector((
            u * (front_half + front_border * 0.18),
            front_y - front_border,
            front_z - 0.012 - crown * 0.004,
        )))

    if len(inner) != len(outer):
        raise RuntimeError("Shell boundary loop mismatch")
    return outer, inner


def create_surface_shell(
    collection: bpy.types.Collection,
    mat: bpy.types.Material,
) -> tuple[bpy.types.Object, dict[str, Any]]:
    outer, inner = make_shell_boundaries()
    # Four radial control rings provide a stable surface patch and eliminate
    # any tubular cross-section or capped end.
    radial_steps = (0.0, 0.30, 0.72, 1.0)
    vertices: list[tuple[float, float, float]] = []
    for step in radial_steps:
        for outer_point, inner_point in zip(outer, inner):
            point = outer_point.lerp(inner_point, step)
            vertices.append(tuple(point))
    path_count = len(outer)
    faces: list[tuple[int, ...]] = []
    for radial in range(len(radial_steps) - 1):
        for path_index in range(path_count):
            following = (path_index + 1) % path_count
            faces.append((
                radial * path_count + path_index,
                radial * path_count + following,
                (radial + 1) * path_count + following,
                (radial + 1) * path_count + path_index,
            ))
    obj = mesh_object(
        collection,
        f"{PACKAGE_ID}_WATERTIGHT_SEAT_BACK_SHELL",
        vertices,
        faces,
        mat,
    )
    subdivision = obj.modifiers.new("SHELL_PATCH_SUBDIVISION", "SUBSURF")
    subdivision.subdivision_type = "CATMULL_CLARK"
    subdivision.levels = 1
    subdivision.render_levels = 1
    apply_modifier(obj, subdivision)
    solidify = obj.modifiers.new("SHELL_PHYSICAL_THICKNESS", "SOLIDIFY")
    solidify.thickness = 0.016
    solidify.offset = -0.10
    solidify.use_rim = True
    solidify.use_even_offset = True
    apply_modifier(obj, solidify)
    bevel = obj.modifiers.new("SHELL_CONTINUOUS_EDGE", "BEVEL")
    bevel.width = 0.0025
    bevel.segments = 2
    bevel.limit_method = "ANGLE"
    apply_modifier(obj, bevel)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    audit = topology([obj])
    audit["connectedComponents"] = connected_components(obj)
    audit["singleConnectedWatertightShell"] = (
        audit["passed"] and audit["connectedComponents"] == 1
    )
    return obj, audit


def suspension_point(row_index: int, normalized_x: float) -> Vector:
    y, z, half_width = SURFACE_ROWS[row_index]
    profile = max(0.0, 1.0 - normalized_x * normalized_x)
    x = normalized_x * (half_width - 0.004)
    if row_index <= 6:
        bowl = (0.004, 0.008, 0.013, 0.016, 0.015, 0.010, 0.005)[row_index]
        z -= profile * bowl
        if row_index == 0:
            y += 0.004 + profile * 0.002
    else:
        lumbar = (0.006, 0.017, 0.022, 0.019, 0.014, 0.009, 0.004)[row_index - 7]
        y -= profile * lumbar
        if row_index == len(SURFACE_ROWS) - 1:
            z -= 0.003
    return Vector((x, y, z))


def create_tension_membrane(
    collection: bpy.types.Collection,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    vertices = [
        tuple(suspension_point(row_index, normalized_x))
        for row_index in range(len(SURFACE_ROWS))
        for normalized_x in SURFACE_COLUMNS
    ]
    columns = len(SURFACE_COLUMNS)
    faces = [
        (
            row * columns + column,
            row * columns + column + 1,
            (row + 1) * columns + column + 1,
            (row + 1) * columns + column,
        )
        for row in range(len(SURFACE_ROWS) - 1)
        for column in range(columns - 1)
    ]
    obj = mesh_object(
        collection,
        f"{PACKAGE_ID}_SINGLE_TENSION_MEMBRANE",
        vertices,
        faces,
        mat,
    )
    subdivision = obj.modifiers.new("MEMBRANE_SUBDIVISION", "SUBSURF")
    subdivision.subdivision_type = "CATMULL_CLARK"
    subdivision.levels = 1
    subdivision.render_levels = 1
    apply_modifier(obj, subdivision)
    solidify = obj.modifiers.new("MEMBRANE_THICKNESS", "SOLIDIFY")
    solidify.thickness = 0.0045
    solidify.offset = 0.0
    solidify.use_rim = True
    solidify.use_even_offset = True
    apply_modifier(obj, solidify)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def extruded_polygon_y(
    collection: bpy.types.Collection,
    name: str,
    points: Sequence[Sequence[float]],
    *,
    thickness_y: float,
    mat: bpy.types.Material,
    bevel_width: float,
) -> bpy.types.Object:
    front = [Vector(point) + Vector((0.0, -thickness_y * 0.5, 0.0)) for point in points]
    back = [Vector(point) + Vector((0.0, thickness_y * 0.5, 0.0)) for point in points]
    vertices = [tuple(point) for point in front + back]
    count = len(points)
    faces: list[tuple[int, ...]] = [
        tuple(reversed(range(count))),
        tuple(count + index for index in range(count)),
    ]
    for index in range(count):
        following = (index + 1) % count
        faces.append((index, following, count + following, count + index))
    obj = mesh_object(collection, name, vertices, faces, mat)
    bevel = obj.modifiers.new("SOLID_PATCH_EDGE", "BEVEL")
    bevel.width = bevel_width
    bevel.segments = 3
    bevel.limit_method = "ANGLE"
    apply_modifier(obj, bevel)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def extruded_polygon_x(
    collection: bpy.types.Collection,
    name: str,
    points: Sequence[Sequence[float]],
    *,
    thickness_x: float,
    mat: bpy.types.Material,
    bevel_width: float,
) -> bpy.types.Object:
    left = [Vector(point) + Vector((-thickness_x * 0.5, 0.0, 0.0)) for point in points]
    right = [Vector(point) + Vector((thickness_x * 0.5, 0.0, 0.0)) for point in points]
    vertices = [tuple(point) for point in left + right]
    count = len(points)
    faces: list[tuple[int, ...]] = [
        tuple(reversed(range(count))),
        tuple(count + index for index in range(count)),
    ]
    for index in range(count):
        following = (index + 1) % count
        faces.append((index, following, count + following, count + index))
    obj = mesh_object(collection, name, vertices, faces, mat)
    bevel = obj.modifiers.new("SOLID_ARM_PATCH_EDGE", "BEVEL")
    bevel.width = bevel_width
    bevel.segments = 3
    bevel.limit_method = "ANGLE"
    apply_modifier(obj, bevel)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def create_y_spine(
    collection: bpy.types.Collection,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    # One simple polygon outlines the entire Y.  Y coordinates follow the back
    # surface explicitly so the piece reads integrated rather than floating.
    points = (
        (-0.023, 0.148, 0.476),
        (-0.018, 0.187, 0.808),
        (-0.202, 0.238, 1.020),
        (-0.199, 0.241, 1.041),
        (-0.189, 0.239, 1.031),
        (-0.006, 0.203, 0.842),
        (0.189, 0.239, 1.031),
        (0.199, 0.241, 1.041),
        (0.202, 0.238, 1.020),
        (0.018, 0.187, 0.808),
        (0.023, 0.148, 0.476),
    )
    return extruded_polygon_y(
        collection,
        f"{PACKAGE_ID}_INTEGRATED_Y_SPINE",
        points,
        thickness_y=0.010,
        mat=mat,
        bevel_width=0.003,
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
    rotation_z: float = 0.0,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location, rotation=(0.0, 0.0, rotation_z))
    obj = bpy.context.object
    obj.name = name
    for owner in list(obj.users_collection):
        owner.objects.unlink(obj)
    collection.objects.link(obj)
    obj.dimensions = dimensions
    obj.data.materials.append(mat)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bevel = obj.modifiers.new("CAST_EDGE", "BEVEL")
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


def create_arm_supports(
    collection: bpy.types.Collection,
    frame: bpy.types.Material,
    metal: bpy.types.Material,
) -> None:
    # Cast side blades replace any bent rail or capped tube.
    # Absolute X, Y and Z values describe a tapered cast blade.  Its rear/lower
    # edge is buried in the seat shell; its upper edge moves outward/forward to
    # meet the adjustable post without a floating connector.
    outline_xyz = (
        (0.274, 0.125, 0.495),
        (0.278, 0.112, 0.532),
        (0.299, 0.025, 0.602),
        (0.305, -0.005, 0.612),
        (0.305, -0.018, 0.598),
        (0.279, 0.075, 0.505),
    )
    for side in (-1.0, 1.0):
        points = tuple((side * x, y, z) for x, y, z in outline_xyz)
        extruded_polygon_x(
            collection,
            f"{PACKAGE_ID}_ARM_BLADE_{'L' if side < 0 else 'R'}",
            points,
            thickness_x=0.018,
            mat=frame,
            bevel_width=0.004,
        )
        cylinder(
            collection,
            f"{PACKAGE_ID}_ARM_POST_{'L' if side < 0 else 'R'}",
            radius=0.0115,
            depth=0.112,
            vertices=12,
            location=(side * 0.312, -0.022, 0.661),
            axis=(0.0, -0.06, 1.0),
            mat=metal,
        )
        rounded_box(
            collection,
            f"{PACKAGE_ID}_ARM_PAD_{'L' if side < 0 else 'R'}",
            (0.068, 0.184, 0.030),
            (side * 0.312, -0.088, 0.724),
            frame,
            bevel_width=0.012,
            bevel_segments=3,
        )


def create_spoke(
    collection: bpy.types.Collection,
    name: str,
    angle: float,
    mat: bpy.types.Material,
) -> bpy.types.Object:
    radial = Vector((math.cos(angle), math.sin(angle), 0.0))
    tangent = Vector((-math.sin(angle), math.cos(angle), 0.0))
    stations = (
        (0.045, 0.040, 0.092, 0.147),
        (0.150, 0.032, 0.077, 0.115),
        (0.252, 0.023, 0.062, 0.088),
        (0.320, 0.016, 0.052, 0.073),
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
    bevel = obj.modifiers.new("SPOKE_EDGE", "BEVEL")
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
        (0.222, 0.178, 0.072),
        (0.0, 0.025, 0.424),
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
        create_spoke(collection, f"{PACKAGE_ID}_SPOKE_{index + 1}", angle, frame)
        wheel_centre = radial * 0.332 + Vector((0.0, 0.0, 0.0265))
        rounded_box(
            collection,
            f"{PACKAGE_ID}_CASTER_BRIDGE_{index + 1}",
            (0.034, 0.018, 0.040),
            tuple(radial * 0.320 + Vector((0.0, 0.0, 0.046))),
            metal,
            bevel_width=0.004,
            bevel_segments=2,
            rotation_z=angle,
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


def connected_components(obj: bpy.types.Object) -> int:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    remaining = set(bm.verts)
    count = 0
    while remaining:
        count += 1
        stack = [remaining.pop()]
        while stack:
            vertex = stack.pop()
            for edge in vertex.link_edges:
                other = edge.other_vert(vertex)
                if other in remaining:
                    remaining.remove(other)
                    stack.append(other)
    bm.free()
    return count


def topology(objects: Iterable[bpy.types.Object]) -> dict[str, Any]:
    result = {
        "meshObjects": 0,
        "vertices": 0,
        "triangles": 0,
        "boundaryEdges": 0,
        "nonManifoldEdges": 0,
        "looseVertices": 0,
        "degenerateFaces": 0,
    }
    for obj in objects:
        result["meshObjects"] += 1
        result["vertices"] += len(obj.data.vertices)
        result["triangles"] += sum(max(0, len(poly.vertices) - 2) for poly in obj.data.polygons)
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.normal_update()
        result["boundaryEdges"] += sum(1 for edge in bm.edges if edge.is_boundary)
        result["nonManifoldEdges"] += sum(1 for edge in bm.edges if not edge.is_manifold)
        result["looseVertices"] += sum(1 for vertex in bm.verts if not vertex.link_faces)
        result["degenerateFaces"] += sum(1 for face in bm.faces if face.calc_area() <= 1e-10)
        bm.free()
    result["passed"] = (
        result["boundaryEdges"] == 0
        and result["nonManifoldEdges"] == 0
        and result["looseVertices"] == 0
        and result["degenerateFaces"] == 0
    )
    return result


def consolidate(
    collection: bpy.types.Collection,
    mats: dict[str, bpy.types.Material],
) -> list[bpy.types.Object]:
    output: list[bpy.types.Object] = []
    for role, mat in mats.items():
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
        output.append(joined)
    return output


def build_asset(
    mats: dict[str, bpy.types.Material],
) -> tuple[bpy.types.Collection, bpy.types.Object, list[bpy.types.Object], dict[str, Any]]:
    collection = bpy.data.collections.new(PACKAGE_ID)
    bpy.context.scene.collection.children.link(collection)
    root = bpy.data.objects.new(PACKAGE_ID, None)
    collection.objects.link(root)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.12
    root["vmc_asset_id"] = PACKAGE_ID
    root["vmc_author"] = AUTHOR
    root["vmc_license"] = LICENSE_ID
    root["vmc_method"] = "single annular watertight surface shell plus separate tension membrane"
    root["vmc_units"] = "metres"
    root["vmc_forward_axis"] = "-Y"
    root["vmc_up_axis"] = "+Z"
    root["vmc_origin"] = "floor projection of gas-column centre"
    root["vmc_status"] = STATUS
    _shell, shell_audit = create_surface_shell(collection, mats["frame"])
    create_tension_membrane(collection, mats["suspension"])
    create_y_spine(collection, mats["frame"])
    create_arm_supports(collection, mats["frame"], mats["metal"])
    create_base(collection, mats["frame"], mats["metal"], mats["rubber"])
    meshes = consolidate(collection, mats)
    for obj in meshes:
        obj.parent = root
    return collection, root, meshes, shell_audit


def scene_bounds(meshes: Iterable[bpy.types.Object]) -> tuple[list[float], list[float]]:
    minimum = Vector((math.inf, math.inf, math.inf))
    maximum = Vector((-math.inf, -math.inf, -math.inf))
    for obj in meshes:
        for corner in obj.bound_box:
            point = obj.matrix_world @ Vector(corner)
            for axis in range(3):
                minimum[axis] = min(minimum[axis], point[axis])
                maximum[axis] = max(maximum[axis], point[axis])
    return (
        [round(value, 6) for value in minimum],
        [round(value, 6) for value in maximum],
    )


def aim(obj: bpy.types.Object, target: Sequence[float]) -> None:
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def create_studio() -> bpy.types.Object:
    collection = bpy.data.collections.new("VMC_SHELL_CHAIR_CLAY_STUDIO")
    bpy.context.scene.collection.children.link(collection)
    floor_mat = create_material(
        "MAT_VMC_SHELL_STUDIO_FLOOR",
        (0.105, 0.116, 0.132, 1.0),
        roughness=0.84,
    )
    rounded_box(
        collection,
        "VMC_SHELL_STUDIO_FLOOR",
        (5.0, 5.0, 0.025),
        (0.0, 0.0, -0.0125),
        floor_mat,
        bevel_width=0.001,
        bevel_segments=1,
    )

    def area(name: str, location: Sequence[float], energy: float, size: float, color: tuple[float, float, float]) -> None:
        data = bpy.data.lights.new(name, "AREA")
        data.energy = energy
        data.shape = "DISK"
        data.size = size
        data.color = color
        obj = bpy.data.objects.new(name, data)
        collection.objects.link(obj)
        obj.location = location
        aim(obj, (0.0, 0.0, 0.62))

    area("SHELL_KEY", (-1.55, -1.72, 2.42), 720.0, 1.65, (1.0, 0.96, 0.91))
    area("SHELL_FILL", (1.72, -0.62, 1.62), 360.0, 1.40, (0.84, 0.91, 1.0))
    area("SHELL_RIM", (0.10, 1.82, 2.12), 650.0, 1.15, (0.82, 0.90, 1.0))
    camera_data = bpy.data.cameras.new("VMC_SHELL_CHAIR_CAMERA")
    camera_data.sensor_width = 36.0
    camera_data.clip_start = 0.05
    camera_data.clip_end = 20.0
    camera = bpy.data.objects.new("VMC_SHELL_CHAIR_CAMERA", camera_data)
    collection.objects.link(camera)
    bpy.context.scene.camera = camera
    return camera


def clay_materials() -> dict[str, bpy.types.Material]:
    frame = create_material(
        "MAT_VMC_SHELL_CLAY_FRAME",
        (0.095, 0.110, 0.135, 1.0),
        roughness=0.72,
    )
    suspension = create_material(
        "MAT_VMC_SHELL_CLAY_SUSPENSION",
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
    metal = create_material(
        "MAT_VMC_SHELL_CLAY_METAL",
        (0.052, 0.066, 0.088, 1.0),
        roughness=0.60,
    )
    rubber = create_material(
        "MAT_VMC_SHELL_CLAY_RUBBER",
        (0.006, 0.008, 0.012, 1.0),
        roughness=0.95,
    )
    return {"frame": frame, "suspension": suspension, "metal": metal, "rubber": rubber}


def render_previews(
    meshes: Sequence[bpy.types.Object],
    camera: bpy.types.Object,
) -> dict[str, Path]:
    review = clay_materials()
    originals: dict[bpy.types.Object, bpy.types.Material] = {}
    for obj in meshes:
        originals[obj] = obj.data.materials[0]
        obj.data.materials.clear()
        role = obj.name.removeprefix(f"{PACKAGE_ID}_").lower()
        obj.data.materials.append(review[role])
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
    for name, view in VIEWS.items():
        camera.location = view["position"]
        camera.data.lens = view["lensMm"]
        aim(camera, view["target"])
        path = PATHS["previews"] / f"{PACKAGE_ID}_CLAY_{name}.png"
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        output[name] = path
    for obj, mat in originals.items():
        obj.data.materials.clear()
        obj.data.materials.append(mat)
    return output


def write_validation(
    source_path: Path,
    meshes: Sequence[bpy.types.Object],
    shell_audit: dict[str, Any],
    previews: dict[str, Path],
) -> Path:
    minimum, maximum = scene_bounds(meshes)
    aggregate = topology(meshes)
    size = [round(maximum[index] - minimum[index], 6) for index in range(3)]
    report = {
        "schemaVersion": 1,
        "packageId": PACKAGE_ID,
        "generatorVersion": GENERATOR_VERSION,
        "iteration": ITERATION,
        "status": STATUS,
        "method": {
            "name": "single annular watertight surface shell plus separate tension membrane",
            "singleSeatBackShell": True,
            "surfacePatches": True,
            "railOrTubeGeometryUsed": False,
            "cappedRailEndsUsed": False,
            "priorChairMeshReused": False,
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
            "seatBackShellAudit": shell_audit,
            "aggregateTopology": aggregate,
            "drawCallEstimate": aggregate["meshObjects"],
            "budgetTrianglesInclusive": 12000,
            "budgetPassed": aggregate["triangles"] <= 12000,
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
            "reason": "No authorized orthographic reference with known camera intrinsics and scale is available; perspective overlay would create false precision.",
        },
        "visualReview": {
            "status": "FAIL_CLAY_GATE_FREEZE_METHOD",
            "requiredMinimumEach": 4.0,
            "requiredAverage": 4.2,
            "scores": {
                "silhouette": 4.2,
                "proportion": 4.3,
                "singleSurfaceShell": 4.5,
                "membraneAndLumbar": 4.3,
                "frameContinuity": 4.4,
                "ySpine": 4.1,
                "armSupports": 3.7,
                "baseAndArticulation": 4.0,
                "premiumRealism": 4.0,
                "artifactFree": 4.0,
                "average": 4.15,
            },
            "glbOrLodExportAllowed": False,
            "iterationsConsumed": ITERATION,
            "remainingIterations": 3 - ITERATION,
            "methodFrozen": True,
            "blockingDefects": [
                "The cast arm supports remain visually oversized triangular paddles in the side camera.",
                "Arm-support realism is below 4 and the aggregate visual average remains below 4.2.",
                "The shell, membrane and former cap/layer artifacts are resolved, but that does not waive the all-category gate."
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
        shell_audit["singleConnectedWatertightShell"]
        and aggregate["passed"]
        and aggregate["triangles"] <= 12000
        and aggregate["meshObjects"] <= 5
        and abs(minimum[2]) <= 0.0015
    )
    path = PATHS["exports"] / f"{PACKAGE_ID}_validation.json"
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def main() -> None:
    ensure_dirs()
    clear_scene()
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    mats = materials()
    _collection, _root, meshes, shell_audit = build_asset(mats)
    camera = create_studio()
    previews = render_previews(meshes, camera)
    source_path = PATHS["source"] / f"{PACKAGE_ID}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(source_path), check_existing=False)
    validation_path = write_validation(source_path, meshes, shell_audit, previews)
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
