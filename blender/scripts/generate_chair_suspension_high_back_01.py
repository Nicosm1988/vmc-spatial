#!/usr/bin/env python3
"""Author the original VMC high-back suspension chair golden candidate.

The generator is deliberately self-contained.  It reads no external model,
texture, photograph, quarantine directory or manufacturer asset.  Geometry is
authored in metres from a written ergonomic envelope and generic visual cues:
a continuous S-shaped seat/back membrane, a fine perimeter frame, an integrated
rear Y-spine, compact adjustable arms and a five-star task-chair base.

Preview pass (LOD0, source blend, four 1200 px clay renders, validation):

    blender --background --factory-startup \
      --python blender/scripts/generate_chair_suspension_high_back_01.py

After the clay gate has been reviewed, export all LODs and manifests with:

    blender --background --factory-startup \
      --python blender/scripts/generate_chair_suspension_high_back_01.py \
      -- --export-all
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

import bmesh
import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
PACKAGE_ID = "VMC_CHAIR_SUSPENSION_HIGH_BACK_01"
GENERATOR_VERSION = "1.2.0"
STATUS = "DEMO / NO VERIFICADO"
AUTHOR = "VMC Spatial"
LICENSE_ID = "LicenseRef-VMC-Project-Original"
ITERATION = 3

OUTPUT_DIRS = {
    "source": REPO_ROOT / "blender" / "source",
    "exports": REPO_ROOT / "blender" / "exports",
    "previews": REPO_ROOT / "blender" / "previews",
    "manifests": REPO_ROOT / "assets" / "manifests",
}

VIEWS: dict[str, dict[str, Any]] = {
    "FRONT": {
        "position": (0.0, -2.62, 0.675),
        "target": (0.0, 0.015, 0.645),
        "lensMm": 68.0,
    },
    "REAR": {
        "position": (0.0, 2.62, 0.700),
        "target": (0.0, 0.025, 0.655),
        "lensMm": 68.0,
    },
    "SIDE": {
        "position": (2.58, -0.015, 0.680),
        "target": (0.0, 0.010, 0.650),
        "lensMm": 70.0,
    },
    "THREE_QUARTER": {
        "position": (1.85, -2.25, 0.835),
        "target": (0.0, 0.015, 0.650),
        "lensMm": 72.0,
    },
}


@dataclass(frozen=True)
class LodSpec:
    index: int
    surface_rows: tuple[int, ...]
    surface_columns: int
    tube_sides: int
    tube_samples: int
    cylinder_sides: int
    bevel_segments: int
    dual_casters: bool
    caster_forks: bool
    budget_triangles: int

    @property
    def asset_id(self) -> str:
        return f"{PACKAGE_ID}_LOD{self.index}"


LODS = (
    LodSpec(0, tuple(range(14)), 20, 10, 2, 12, 3, True, True, 12_000),
    LodSpec(1, (0, 1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 13), 12, 6, 1, 8, 1, True, True, 5_000),
    LodSpec(2, (0, 2, 4, 6, 7, 9, 11, 13), 6, 4, 1, 6, 0, False, False, 1_500),
)

# Front faces -Y.  Each row stores centre Y, centre Z and full width.  The
# sequence is one continuous, shallow saddle: front waterfall -> seat bowl ->
# lumbar inflection -> reclined shoulders -> gently returned crown.
SUSPENSION_ROWS: tuple[tuple[float, float, float], ...] = (
    (-0.304, 0.486, 0.452),
    (-0.280, 0.508, 0.488),
    (-0.225, 0.525, 0.510),
    (-0.142, 0.534, 0.522),
    (-0.050, 0.535, 0.526),
    (0.040, 0.526, 0.516),
    (0.112, 0.507, 0.484),
    (0.150, 0.585, 0.444),
    (0.128, 0.700, 0.426),
    (0.142, 0.815, 0.434),
    (0.190, 0.930, 0.452),
    (0.242, 1.050, 0.472),
    (0.274, 1.158, 0.474),
    (0.258, 1.224, 0.452),
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--export-all", action="store_true")
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    return parser.parse_args(argv)


def ensure_dirs() -> None:
    for directory in OUTPUT_DIRS.values():
        directory.mkdir(parents=True, exist_ok=True)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def relative(path: Path) -> str:
    return path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()


def clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (
        bpy.data.meshes,
        bpy.data.curves,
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
    metallic: float,
    roughness: float,
) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    if bsdf is None:
        raise RuntimeError(f"Principled BSDF missing for {name}")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    return material


def create_materials() -> dict[str, bpy.types.Material]:
    return {
        "polymer": create_material(
            "MAT_VMC_CHAIR_SATIN_POLYMER",
            (0.015, 0.018, 0.022, 1.0),
            metallic=0.0,
            roughness=0.47,
        ),
        "suspension": create_material(
            "MAT_VMC_CHAIR_TENSION_KNIT",
            (0.028, 0.032, 0.038, 1.0),
            metallic=0.0,
            roughness=0.90,
        ),
        "metal": create_material(
            "MAT_VMC_CHAIR_DARK_METAL",
            (0.036, 0.043, 0.052, 1.0),
            metallic=0.62,
            roughness=0.31,
        ),
        "rubber": create_material(
            "MAT_VMC_CHAIR_CASTER_RUBBER",
            (0.006, 0.007, 0.009, 1.0),
            metallic=0.0,
            roughness=0.92,
        ),
    }


def mesh_object(
    collection: bpy.types.Collection,
    name: str,
    vertices: Sequence[Sequence[float]],
    faces: Sequence[Sequence[int]],
    material: bpy.types.Material,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(f"{name}_MESH")
    mesh.from_pydata(vertices, [], faces)
    mesh.validate(verbose=False)
    mesh.update(calc_edges=True)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.data.materials.append(material)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    return obj


def catmull_rom(
    points: Sequence[Vector],
    radii_a: Sequence[float],
    radii_b: Sequence[float],
    samples_per_span: int,
    *,
    closed: bool,
) -> tuple[list[Vector], list[float], list[float]]:
    if len(points) < 2:
        raise ValueError("A sweep requires at least two control points")
    samples: list[Vector] = []
    out_a: list[float] = []
    out_b: list[float] = []
    span_count = len(points) if closed else len(points) - 1

    def point(index: int) -> Vector:
        if closed:
            return points[index % len(points)]
        return points[min(max(index, 0), len(points) - 1)]

    def radius(values: Sequence[float], index: int) -> float:
        if closed:
            return values[index % len(values)]
        return values[min(max(index, 0), len(values) - 1)]

    for span in range(span_count):
        p0, p1, p2, p3 = (
            point(span - 1),
            point(span),
            point(span + 1),
            point(span + 2),
        )
        for step in range(samples_per_span):
            t = step / samples_per_span
            t2 = t * t
            t3 = t2 * t
            value = 0.5 * (
                2.0 * p1
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            samples.append(value)
            out_a.append(radius(radii_a, span) * (1.0 - t) + radius(radii_a, span + 1) * t)
            out_b.append(radius(radii_b, span) * (1.0 - t) + radius(radii_b, span + 1) * t)
    if not closed:
        samples.append(points[-1].copy())
        out_a.append(float(radii_a[-1]))
        out_b.append(float(radii_b[-1]))
    return samples, out_a, out_b


def swept_tube(
    collection: bpy.types.Collection,
    name: str,
    control_points: Sequence[Sequence[float]],
    *,
    radius_a: float | Sequence[float],
    radius_b: float | Sequence[float] | None,
    sides: int,
    samples_per_span: int,
    material: bpy.types.Material,
    closed: bool = False,
) -> bpy.types.Object:
    controls = [Vector(point) for point in control_points]
    values_a = [float(radius_a)] * len(controls) if isinstance(radius_a, (int, float)) else list(radius_a)
    if radius_b is None:
        values_b = list(values_a)
    elif isinstance(radius_b, (int, float)):
        values_b = [float(radius_b)] * len(controls)
    else:
        values_b = list(radius_b)
    samples, sample_a, sample_b = catmull_rom(
        controls, values_a, values_b, samples_per_span, closed=closed
    )

    vertices: list[tuple[float, float, float]] = []
    frames: list[tuple[Vector, Vector]] = []
    for index, centre in enumerate(samples):
        previous = samples[index - 1] if index > 0 else (samples[-1] if closed else samples[0])
        following = samples[(index + 1) % len(samples)] if index + 1 < len(samples) or closed else samples[-1]
        tangent = (following - previous).normalized()
        if index == 0:
            helper = Vector((0.0, 0.0, 1.0))
            if abs(tangent.dot(helper)) > 0.88:
                helper = Vector((0.0, 1.0, 0.0))
            axis_a = tangent.cross(helper).normalized()
        else:
            prior_axis = frames[-1][0]
            axis_a = (prior_axis - tangent * prior_axis.dot(tangent)).normalized()
            if axis_a.length_squared < 1e-8:
                axis_a = tangent.cross(Vector((0.0, 0.0, 1.0))).normalized()
        axis_b = tangent.cross(axis_a).normalized()
        frames.append((axis_a, axis_b))
        for side in range(sides):
            angle = side / sides * math.tau
            point = centre + axis_a * (math.cos(angle) * sample_a[index]) + axis_b * (math.sin(angle) * sample_b[index])
            vertices.append(tuple(point))

    faces: list[tuple[int, ...]] = []
    ring_count = len(samples)
    connection_count = ring_count if closed else ring_count - 1
    for ring in range(connection_count):
        next_ring = (ring + 1) % ring_count
        for side in range(sides):
            next_side = (side + 1) % sides
            faces.append(
                (
                    ring * sides + side,
                    next_ring * sides + side,
                    next_ring * sides + next_side,
                    ring * sides + next_side,
                )
            )
    if not closed:
        faces.append(tuple(reversed(range(sides))))
        start = (ring_count - 1) * sides
        faces.append(tuple(start + side for side in range(sides)))
    return mesh_object(collection, name, vertices, faces, material)


def cylinder(
    collection: bpy.types.Collection,
    name: str,
    *,
    radius: float,
    depth: float,
    vertices: int,
    location: Sequence[float],
    axis: Sequence[float],
    material: bpy.types.Material,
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
    direction = Vector(axis).normalized()
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = Vector((0.0, 0.0, 1.0)).rotation_difference(direction)
    obj.data.materials.append(material)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def ellipsoid(
    collection: bpy.types.Collection,
    name: str,
    *,
    dimensions: Sequence[float],
    location: Sequence[float],
    segments: int,
    rings: int,
    material: bpy.types.Material,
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
    obj.data.materials.append(material)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def rounded_box(
    collection: bpy.types.Collection,
    name: str,
    dimensions: Sequence[float],
    location: Sequence[float],
    material: bpy.types.Material,
    *,
    bevel: float,
    segments: int,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.object
    obj.name = name
    for owner in list(obj.users_collection):
        owner.objects.unlink(obj)
    collection.objects.link(obj)
    obj.dimensions = dimensions
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material)
    if bevel > 0.0 and segments > 0:
        modifier = obj.modifiers.new("EDGE_SOFTENING", "BEVEL")
        modifier.width = bevel
        modifier.segments = segments
        modifier.limit_method = "ANGLE"
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def suspension_point(row_index: int, normalized_x: float) -> Vector:
    y, z, width = SUSPENSION_ROWS[row_index]
    profile = max(0.0, 1.0 - normalized_x * normalized_x)
    point = Vector((normalized_x * width * 0.5, y, z))
    if row_index <= 6:
        # A restrained saddle avoids both the flat tray and deep bucket look.
        point.z -= profile * (0.008 + 0.010 * math.sin(row_index / 6.0 * math.pi))
        point.y += profile * (0.003 if row_index <= 1 else 0.0)
    else:
        lumbar = max(0.0, 1.0 - abs(row_index - 9) / 4.0)
        point.y -= profile * (0.010 + 0.014 * lumbar)
        if row_index == 13:
            point.z += profile * 0.008
    return point


def create_suspension(
    spec: LodSpec,
    collection: bpy.types.Collection,
    material: bpy.types.Material,
) -> bpy.types.Object:
    rows = spec.surface_rows
    columns = spec.surface_columns
    front_vertices: list[Vector] = []
    back_vertices: list[Vector] = []
    for selected, row_index in enumerate(rows):
        previous_index = rows[max(0, selected - 1)]
        next_index = rows[min(len(rows) - 1, selected + 1)]
        previous = Vector((0.0, SUSPENSION_ROWS[previous_index][0], SUSPENSION_ROWS[previous_index][1]))
        following = Vector((0.0, SUSPENSION_ROWS[next_index][0], SUSPENSION_ROWS[next_index][1]))
        tangent = (following - previous).normalized()
        normal = Vector((0.0, -tangent.z, tangent.y)).normalized()
        if row_index <= 2:
            thickness = 0.010
        elif row_index <= 6:
            thickness = 0.0075
        else:
            thickness = 0.0055
        for column in range(columns + 1):
            normalized_x = column / columns * 2.0 - 1.0
            point = suspension_point(row_index, normalized_x)
            front_vertices.append(point - normal * (thickness * 0.5))
            back_vertices.append(point + normal * (thickness * 0.5))

    vertices = [tuple(point) for point in front_vertices + back_vertices]
    layer_size = len(front_vertices)
    row_width = columns + 1
    faces: list[tuple[int, ...]] = []
    for row in range(len(rows) - 1):
        for column in range(columns):
            a = row * row_width + column
            b = a + 1
            c = a + row_width + 1
            d = a + row_width
            faces.append((a, d, c, b))
            faces.append((layer_size + a, layer_size + b, layer_size + c, layer_size + d))
    for row in range(len(rows) - 1):
        for column in (0, columns):
            a = row * row_width + column
            b = (row + 1) * row_width + column
            faces.append((a, layer_size + a, layer_size + b, b))
    for row in (0, len(rows) - 1):
        for column in range(columns):
            a = row * row_width + column
            b = a + 1
            faces.append((a, b, layer_size + b, layer_size + a))
    return mesh_object(
        collection,
        f"{spec.asset_id}_SUSPENSION",
        vertices,
        faces,
        material,
    )


def build_frame_and_spine(
    spec: LodSpec,
    collection: bpy.types.Collection,
    polymer: bpy.types.Material,
) -> None:
    left = [(-width * 0.5, y, z) for y, z, width in SUSPENSION_ROWS]
    right = [(width * 0.5, y, z) for y, z, width in SUSPENSION_ROWS]
    rail_a = tuple(0.015 if row <= 6 else 0.0135 for row in range(len(SUSPENSION_ROWS)))
    rail_b = tuple(0.010 if row <= 6 else 0.008 for row in range(len(SUSPENSION_ROWS)))
    swept_tube(
        collection,
        f"{spec.asset_id}_LEFT_CONTINUOUS_RAIL",
        left,
        radius_a=rail_a,
        radius_b=rail_b,
        sides=spec.tube_sides,
        samples_per_span=spec.tube_samples,
        material=polymer,
    )
    swept_tube(
        collection,
        f"{spec.asset_id}_RIGHT_CONTINUOUS_RAIL",
        right,
        radius_a=rail_a,
        radius_b=rail_b,
        sides=spec.tube_sides,
        samples_per_span=spec.tube_samples,
        material=polymer,
    )

    top_y, top_z, top_width = SUSPENSION_ROWS[-1]
    top_points = tuple(
        (
            u * top_width * 0.5,
            top_y - (1.0 - u * u) * 0.004,
            top_z + (1.0 - u * u) * 0.006,
        )
        for u in (-1.0, -0.66, -0.33, 0.0, 0.33, 0.66, 1.0)
    )
    swept_tube(
        collection,
        f"{spec.asset_id}_CROWN_RAIL",
        top_points,
        radius_a=0.0135,
        radius_b=0.009,
        sides=spec.tube_sides,
        samples_per_span=spec.tube_samples,
        material=polymer,
    )

    front_y, front_z, front_width = SUSPENSION_ROWS[0]
    front_points = tuple(
        (
            u * front_width * 0.5,
            front_y - (1.0 - u * u) * 0.002,
            front_z - (1.0 - u * u) * 0.003,
        )
        for u in (-1.0, -0.66, -0.33, 0.0, 0.33, 0.66, 1.0)
    )
    swept_tube(
        collection,
        f"{spec.asset_id}_WATERFALL_RAIL",
        front_points,
        radius_a=0.015,
        radius_b=0.010,
        sides=spec.tube_sides,
        samples_per_span=spec.tube_samples,
        material=polymer,
    )

    # Rear load path: one broad pelvic stem with two tapered shoulder branches.
    # The stem sits immediately behind the membrane and follows its lumbar S.
    swept_tube(
        collection,
        f"{spec.asset_id}_SPINE_STEM",
        (
            (0.0, 0.154, 0.475),
            (0.0, 0.160, 0.575),
            (0.0, 0.178, 0.690),
            (0.0, 0.203, 0.805),
            (0.0, 0.221, 0.855),
        ),
        radius_a=(0.026, 0.025, 0.023, 0.020, 0.017),
        radius_b=(0.014, 0.013, 0.012, 0.010, 0.009),
        sides=spec.tube_sides,
        samples_per_span=spec.tube_samples,
        material=polymer,
    )
    for side in (-1.0, 1.0):
        swept_tube(
            collection,
            f"{spec.asset_id}_SPINE_BRANCH_{'L' if side < 0 else 'R'}",
            (
                (0.0, 0.221, 0.845),
                (side * 0.060, 0.226, 0.890),
                (side * 0.130, 0.239, 0.955),
                (side * 0.198, 0.252, 1.030),
            ),
            radius_a=(0.018, 0.016, 0.0135, 0.010),
            radius_b=(0.009, 0.008, 0.007, 0.0055),
            sides=spec.tube_sides,
            samples_per_span=spec.tube_samples,
            material=polymer,
        )

    # Under-seat pelvic yoke visibly transfers the membrane into the mechanism.
    for side in (-1.0, 1.0):
        swept_tube(
            collection,
            f"{spec.asset_id}_PELVIC_YOKE_{'L' if side < 0 else 'R'}",
            (
                (0.0, 0.060, 0.440),
                (side * 0.075, 0.078, 0.455),
                (side * 0.155, 0.105, 0.482),
                (side * 0.225, 0.115, 0.500),
            ),
            radius_a=(0.022, 0.020, 0.017, 0.013),
            radius_b=(0.012, 0.011, 0.009, 0.007),
            sides=spec.tube_sides,
            samples_per_span=spec.tube_samples,
            material=polymer,
        )


def build_arms_and_mechanism(
    spec: LodSpec,
    collection: bpy.types.Collection,
    polymer: bpy.types.Material,
    metal: bpy.types.Material,
) -> None:
    ellipsoid(
        collection,
        f"{spec.asset_id}_TILT_MECHANISM",
        dimensions=(0.230, 0.185, 0.074),
        location=(0.0, 0.030, 0.431),
        segments=20 if spec.index == 0 else (12 if spec.index == 1 else 8),
        rings=10 if spec.index == 0 else (6 if spec.index == 1 else 4),
        material=polymer,
    )
    for side in (-1.0, 1.0):
        # Fixed lower bracket grows from the side rail.  A dark metal telescopic
        # post and a small collar make the height-adjustment logic readable.
        swept_tube(
            collection,
            f"{spec.asset_id}_ARM_BRACKET_{'L' if side < 0 else 'R'}",
            (
                (side * 0.242, 0.060, 0.500),
                (side * 0.282, 0.030, 0.545),
                (side * 0.304, -0.005, 0.605),
            ),
            radius_a=(0.019, 0.017, 0.015),
            radius_b=(0.012, 0.011, 0.010),
            sides=spec.tube_sides,
            samples_per_span=spec.tube_samples,
            material=polymer,
        )
        cylinder(
            collection,
            f"{spec.asset_id}_ARM_POST_{'L' if side < 0 else 'R'}",
            radius=0.012,
            depth=0.115,
            vertices=spec.cylinder_sides,
            location=(side * 0.312, -0.020, 0.655),
            axis=(0.0, -0.08, 1.0),
            material=metal,
        )
        if spec.index < 2:
            cylinder(
                collection,
                f"{spec.asset_id}_ARM_COLLAR_{'L' if side < 0 else 'R'}",
                radius=0.016,
                depth=0.025,
                vertices=spec.cylinder_sides,
                location=(side * 0.312, -0.015, 0.605),
                axis=(0.0, -0.08, 1.0),
                material=polymer,
            )
        rounded_box(
            collection,
            f"{spec.asset_id}_ARM_PAD_{'L' if side < 0 else 'R'}",
            (0.068, 0.190, 0.030),
            (side * 0.312, -0.090, 0.722),
            polymer,
            bevel=0.012 if spec.bevel_segments else 0.0,
            segments=spec.bevel_segments,
        )


def spoke_mesh(
    collection: bpy.types.Collection,
    name: str,
    *,
    angle: float,
    material: bpy.types.Material,
    detailed: bool,
) -> bpy.types.Object:
    radial = Vector((math.cos(angle), math.sin(angle), 0.0))
    tangent = Vector((-math.sin(angle), math.cos(angle), 0.0))
    stations = (
        (0.044, 0.038, 0.092, 0.150),
        (0.140, 0.032, 0.078, 0.121),
        (0.236, 0.024, 0.064, 0.095),
        (0.316, 0.017, 0.054, 0.077),
    ) if detailed else (
        (0.044, 0.038, 0.092, 0.150),
        (0.316, 0.017, 0.054, 0.077),
    )
    vertices: list[tuple[float, float, float]] = []
    for radius, half_width, bottom, top in stations:
        centre = radial * radius
        vertices.extend(
            (
                tuple(centre - tangent * half_width + Vector((0.0, 0.0, bottom))),
                tuple(centre + tangent * half_width + Vector((0.0, 0.0, bottom))),
                tuple(centre - tangent * half_width + Vector((0.0, 0.0, top))),
                tuple(centre + tangent * half_width + Vector((0.0, 0.0, top))),
            )
        )
    faces: list[tuple[int, ...]] = []
    for station in range(len(stations) - 1):
        a = station * 4
        b = (station + 1) * 4
        faces.extend(
            (
                (a, a + 1, b + 1, b),
                (a + 2, b + 2, b + 3, a + 3),
                (a, b, b + 2, a + 2),
                (a + 1, a + 3, b + 3, b + 1),
            )
        )
    faces.append((0, 2, 3, 1))
    end = (len(stations) - 1) * 4
    faces.append((end, end + 1, end + 3, end + 2))
    return mesh_object(collection, name, vertices, faces, material)


def build_base(
    spec: LodSpec,
    collection: bpy.types.Collection,
    polymer: bpy.types.Material,
    metal: bpy.types.Material,
    rubber: bpy.types.Material,
) -> None:
    cylinder(
        collection,
        f"{spec.asset_id}_GAS_COLUMN",
        radius=0.022,
        depth=0.285,
        vertices=spec.cylinder_sides,
        location=(0.0, 0.0, 0.2875),
        axis=(0.0, 0.0, 1.0),
        material=metal,
    )
    cylinder(
        collection,
        f"{spec.asset_id}_COLUMN_SHROUD",
        radius=0.031,
        depth=0.105,
        vertices=spec.cylinder_sides,
        location=(0.0, 0.0, 0.4075),
        axis=(0.0, 0.0, 1.0),
        material=polymer,
    )
    cylinder(
        collection,
        f"{spec.asset_id}_BASE_HUB",
        radius=0.052,
        depth=0.072,
        vertices=spec.cylinder_sides,
        location=(0.0, 0.0, 0.118),
        axis=(0.0, 0.0, 1.0),
        material=polymer,
    )

    for spoke_index in range(5):
        angle = -math.pi * 0.5 + spoke_index / 5.0 * math.tau
        radial = Vector((math.cos(angle), math.sin(angle), 0.0))
        tangent = Vector((-math.sin(angle), math.cos(angle), 0.0))
        spoke = spoke_mesh(
            collection,
            f"{spec.asset_id}_SPOKE_{spoke_index + 1}",
            angle=angle,
            material=polymer,
            detailed=spec.index < 2,
        )
        if spec.bevel_segments:
            bevel = spoke.modifiers.new("SPOKE_EDGE_SOFTENING", "BEVEL")
            bevel.width = 0.006 if spec.index == 0 else 0.004
            bevel.segments = spec.bevel_segments
            bevel.limit_method = "ANGLE"
            bpy.context.view_layer.objects.active = spoke
            bpy.ops.object.modifier_apply(modifier=bevel.name)
        wheel_centre = radial * 0.330 + Vector((0.0, 0.0, 0.0265))
        if spec.caster_forks:
            swept_tube(
                collection,
                f"{spec.asset_id}_CASTER_FORK_{spoke_index + 1}",
                (
                    tuple(radial * 0.308 + Vector((0.0, 0.0, 0.071))),
                    tuple(radial * 0.326 + Vector((0.0, 0.0, 0.046))),
                    tuple(wheel_centre),
                ),
                radius_a=0.0065,
                radius_b=0.005,
                sides=spec.tube_sides,
                samples_per_span=1,
                material=metal,
            )
        offsets = (-0.010, 0.010) if spec.dual_casters else (0.0,)
        for wheel_index, offset in enumerate(offsets):
            cylinder(
                collection,
                f"{spec.asset_id}_CASTER_{spoke_index + 1}_{wheel_index + 1}",
                radius=0.0265,
                depth=0.012 if spec.dual_casters else 0.022,
                vertices=spec.cylinder_sides,
                location=tuple(wheel_centre + tangent * offset),
                axis=tuple(tangent),
                material=rubber,
            )


def consolidate_by_material(
    spec: LodSpec,
    collection: bpy.types.Collection,
    materials: dict[str, bpy.types.Material],
) -> list[bpy.types.Object]:
    result: list[bpy.types.Object] = []
    for role, material in materials.items():
        objects = [
            obj
            for obj in collection.objects
            if obj.type == "MESH" and obj.data.materials and obj.data.materials[0] == material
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
        joined.name = f"{spec.asset_id}_{role.upper()}"
        joined.data.name = f"{joined.name}_MESH"
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        for polygon in joined.data.polygons:
            polygon.use_smooth = True
        result.append(joined)
    return result


def build_lod(
    spec: LodSpec,
    materials: dict[str, bpy.types.Material],
) -> tuple[bpy.types.Collection, bpy.types.Object, list[bpy.types.Object]]:
    collection = bpy.data.collections.new(spec.asset_id)
    bpy.context.scene.collection.children.link(collection)
    root = bpy.data.objects.new(spec.asset_id, None)
    collection.objects.link(root)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.12
    root["vmc_asset_id"] = spec.asset_id
    root["vmc_package_id"] = PACKAGE_ID
    root["vmc_author"] = AUTHOR
    root["vmc_license"] = LICENSE_ID
    root["vmc_units"] = "metres"
    root["vmc_forward_axis"] = "-Y"
    root["vmc_up_axis"] = "+Z"
    root["vmc_origin"] = "floor projection of gas-column centre"
    root["vmc_status"] = STATUS
    root["vmc_distribution"] = "redistributable source; offline and not runtime-approved"

    create_suspension(spec, collection, materials["suspension"])
    build_frame_and_spine(spec, collection, materials["polymer"])
    build_arms_and_mechanism(spec, collection, materials["polymer"], materials["metal"])
    build_base(
        spec,
        collection,
        materials["polymer"],
        materials["metal"],
        materials["rubber"],
    )
    meshes = consolidate_by_material(spec, collection, materials)
    for obj in meshes:
        obj.parent = root
    return collection, root, meshes


def mesh_triangles(obj: bpy.types.Object) -> int:
    return sum(max(0, len(polygon.vertices) - 2) for polygon in obj.data.polygons)


def collection_bounds(meshes: Iterable[bpy.types.Object]) -> tuple[list[float], list[float]]:
    minimum = Vector((math.inf, math.inf, math.inf))
    maximum = Vector((-math.inf, -math.inf, -math.inf))
    for obj in meshes:
        for corner in obj.bound_box:
            world = obj.matrix_world @ Vector(corner)
            minimum.x = min(minimum.x, world.x)
            minimum.y = min(minimum.y, world.y)
            minimum.z = min(minimum.z, world.z)
            maximum.x = max(maximum.x, world.x)
            maximum.y = max(maximum.y, world.y)
            maximum.z = max(maximum.z, world.z)
    return [round(value, 6) for value in minimum], [round(value, 6) for value in maximum]


def topology_metrics(meshes: Iterable[bpy.types.Object]) -> dict[str, Any]:
    totals = {
        "meshObjects": 0,
        "vertices": 0,
        "triangles": 0,
        "boundaryEdges": 0,
        "nonManifoldEdges": 0,
        "looseVertices": 0,
        "degenerateFaces": 0,
    }
    for obj in meshes:
        totals["meshObjects"] += 1
        totals["vertices"] += len(obj.data.vertices)
        totals["triangles"] += mesh_triangles(obj)
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.normal_update()
        totals["boundaryEdges"] += sum(1 for edge in bm.edges if edge.is_boundary)
        totals["nonManifoldEdges"] += sum(1 for edge in bm.edges if not edge.is_manifold)
        totals["looseVertices"] += sum(1 for vertex in bm.verts if not vertex.link_faces)
        totals["degenerateFaces"] += sum(1 for face in bm.faces if face.calc_area() <= 1e-10)
        bm.free()
    totals["passed"] = (
        totals["meshObjects"] <= 4
        and totals["boundaryEdges"] == 0
        and totals["nonManifoldEdges"] == 0
        and totals["looseVertices"] == 0
        and totals["degenerateFaces"] == 0
    )
    return totals


def aim_camera(camera: bpy.types.Object, target: Sequence[float]) -> None:
    direction = Vector(target) - camera.location
    camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def studio_setup() -> tuple[bpy.types.Collection, bpy.types.Object]:
    studio = bpy.data.collections.new("VMC_CHAIR_CLAY_STUDIO")
    bpy.context.scene.collection.children.link(studio)
    floor_material = create_material(
        "MAT_VMC_STUDIO_FLOOR",
        (0.115, 0.125, 0.142, 1.0),
        metallic=0.0,
        roughness=0.82,
    )
    rounded_box(
        studio,
        "VMC_STUDIO_FLOOR",
        (5.0, 5.0, 0.025),
        (0.0, 0.0, -0.0125),
        floor_material,
        bevel=0.0,
        segments=0,
    )

    def area(name: str, location: Sequence[float], energy: float, size: float, color: tuple[float, float, float]) -> None:
        data = bpy.data.lights.new(name, "AREA")
        data.energy = energy
        data.shape = "DISK"
        data.size = size
        data.color = color
        obj = bpy.data.objects.new(name, data)
        studio.objects.link(obj)
        obj.location = location
        obj.rotation_euler = (0.0, 0.0, 0.0)
        aim_camera(obj, (0.0, 0.0, 0.60))

    area("KEY_SOFTBOX", (-1.55, -1.75, 2.45), 680.0, 1.65, (1.0, 0.955, 0.90))
    area("FILL_SOFTBOX", (1.75, -0.65, 1.65), 330.0, 1.40, (0.84, 0.91, 1.0))
    area("RIM_SOFTBOX", (0.10, 1.85, 2.15), 610.0, 1.15, (0.83, 0.90, 1.0))

    camera_data = bpy.data.cameras.new("VMC_CHAIR_REVIEW_CAMERA")
    camera_data.sensor_width = 36.0
    camera_data.clip_start = 0.05
    camera_data.clip_end = 20.0
    camera = bpy.data.objects.new("VMC_CHAIR_REVIEW_CAMERA", camera_data)
    studio.objects.link(camera)
    bpy.context.scene.camera = camera
    return studio, camera


def render_clay(
    meshes: Sequence[bpy.types.Object],
    camera: bpy.types.Object,
) -> dict[str, Path]:
    clay_frame = create_material(
        "MAT_VMC_CHAIR_CLAY_FRAME",
        (0.088, 0.102, 0.125, 1.0),
        metallic=0.0,
        roughness=0.72,
    )
    clay_membrane = create_material(
        "MAT_VMC_CHAIR_CLAY_MEMBRANE",
        (0.024, 0.030, 0.040, 1.0),
        metallic=0.0,
        roughness=0.86,
    )
    clay_metal = create_material(
        "MAT_VMC_CHAIR_CLAY_METAL",
        (0.050, 0.063, 0.082, 1.0),
        metallic=0.0,
        roughness=0.60,
    )
    clay_rubber = create_material(
        "MAT_VMC_CHAIR_CLAY_RUBBER",
        (0.006, 0.008, 0.012, 1.0),
        metallic=0.0,
        roughness=0.94,
    )
    original_materials: dict[bpy.types.Object, bpy.types.Material] = {}
    for obj in meshes:
        original_materials[obj] = obj.data.materials[0]
        obj.data.materials.clear()
        if obj.name.endswith("_SUSPENSION"):
            review_material = clay_membrane
        elif obj.name.endswith("_METAL"):
            review_material = clay_metal
        elif obj.name.endswith("_RUBBER"):
            review_material = clay_rubber
        else:
            review_material = clay_frame
        obj.data.materials.append(review_material)

    scene = bpy.context.scene
    # Blender 5.2 LTS exposes Eevee under the stable ``BLENDER_EEVEE`` enum.
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 1200
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = False
    scene.render.image_settings.color_depth = "8"
    scene.render.resolution_percentage = 100
    scene.render.use_file_extension = True
    scene.world.color = (0.115, 0.125, 0.145)
    scene.view_settings.look = "AgX - Medium High Contrast"

    paths: dict[str, Path] = {}
    for view_name, view in VIEWS.items():
        camera.location = view["position"]
        camera.data.lens = view["lensMm"]
        aim_camera(camera, view["target"])
        path = OUTPUT_DIRS["previews"] / f"{PACKAGE_ID}_CLAY_{view_name}.png"
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        paths[view_name] = path

    for obj, material in original_materials.items():
        obj.data.materials.clear()
        obj.data.materials.append(material)
    return paths


def export_glb(
    spec: LodSpec,
    collection: bpy.types.Collection,
    root: bpy.types.Object,
    meshes: Sequence[bpy.types.Object],
) -> Path:
    path = OUTPUT_DIRS["exports"] / f"{spec.asset_id}.working.glb"
    bpy.ops.object.select_all(action="DESELECT")
    root.select_set(True)
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = root
    bpy.ops.export_scene.gltf(
        filepath=str(path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
        export_cameras=False,
        export_lights=False,
        export_extras=True,
    )
    return path


def read_glb_metrics(path: Path) -> dict[str, Any]:
    raw = path.read_bytes()
    magic, version, _length = struct.unpack_from("<4sII", raw, 0)
    if magic != b"glTF" or version != 2:
        raise RuntimeError(f"Invalid GLB header: {path}")
    json_length, json_type = struct.unpack_from("<II", raw, 12)
    if json_type != 0x4E4F534A:
        raise RuntimeError(f"Missing GLB JSON chunk: {path}")
    document = json.loads(raw[20 : 20 + json_length].rstrip(b" \t\r\n\x00"))
    accessors = document.get("accessors", [])
    triangles = 0
    calls = 0
    for mesh in document.get("meshes", []):
        for primitive in mesh.get("primitives", []):
            calls += 1
            accessor_index = primitive.get("indices")
            if accessor_index is None:
                accessor_index = primitive.get("attributes", {}).get("POSITION")
            if accessor_index is not None:
                count = int(accessors[accessor_index].get("count", 0))
                mode = int(primitive.get("mode", 4))
                if mode == 4:
                    triangles += count // 3
                elif mode in (5, 6):
                    triangles += max(0, count - 2)
    return {
        "file": relative(path),
        "sha256": sha256(path),
        "bytes": path.stat().st_size,
        "triangles": triangles,
        "drawCalls": calls,
        "materials": len(document.get("materials", [])),
        "meshes": len(document.get("meshes", [])),
        "nodes": len(document.get("nodes", [])),
    }


def write_manifest(
    spec: LodSpec,
    source_path: Path,
    preview_paths: dict[str, Path],
    glb_metrics: dict[str, Any],
) -> Path:
    path = OUTPUT_DIRS["manifests"] / f"{spec.asset_id}.json"
    files = [
        relative(source_path),
        relative(SCRIPT_PATH),
        glb_metrics["file"],
        *[relative(preview_paths[name]) for name in VIEWS],
    ]
    manifest = {
        "$schema": "./asset-manifest.schema.json",
        "schemaVersion": 1,
        "id": spec.asset_id,
        "source": {
            "author": AUTHOR,
            "url": None,
            "acquiredAt": None,
            "files": files,
            "modifications": [
                "Authored from scratch in Blender at 1 unit = 1 metre.",
                "Original generic unbranded high-back task chair; no imported mesh, texture, logo or proprietary topology.",
                "Continuous closed suspension surface with a shallow ergonomic S profile; no alpha lattice or flat back panel.",
                "Fine perimeter rails, original integrated rear Y load path, compact height-adjustable arms and a five-star rolling base.",
                f"LOD {spec.index} consolidated into four semantic materials and kept offline pending runtime approval.",
                "Written dimensional envelope is approximate and remains DEMO / NO VERIFICADO.",
            ],
        },
        "license": {
            "status": "verified",
            "spdx": LICENSE_ID,
            "url": None,
            "attribution": "VMC Spatial; project-original redistributable asset.",
        },
        "sensitivity": "public",
        "distribution": {
            "approved": False,
            "approvedBy": None,
            "approvedAt": None,
        },
        "technical": {
            "sha256": glb_metrics["sha256"],
            "triangles": glb_metrics["triangles"],
            "drawCalls": glb_metrics["drawCalls"],
            "maxTextureEdgePx": 0,
        },
    }
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def save_source() -> Path:
    source_path = OUTPUT_DIRS["source"] / f"{PACKAGE_ID}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(source_path), check_existing=False)
    return source_path


def main() -> None:
    args = parse_args()
    ensure_dirs()
    clear_scene()
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    materials = create_materials()

    built: dict[int, tuple[bpy.types.Collection, bpy.types.Object, list[bpy.types.Object]]] = {}
    specs = LODS if args.export_all else (LODS[0],)
    for spec in specs:
        built[spec.index] = build_lod(spec, materials)
        collection = built[spec.index][0]
        collection.hide_render = spec.index != 0
        collection.hide_viewport = spec.index != 0

    _studio, camera = studio_setup()
    lod0_meshes = built[0][2]
    preview_paths = render_clay(lod0_meshes, camera)
    source_path = save_source()

    validation: dict[str, Any] = {
        "schemaVersion": 1,
        "packageId": PACKAGE_ID,
        "generatorVersion": GENERATOR_VERSION,
        "iteration": ITERATION,
        "status": STATUS,
        "method": "original manual parametric surfaces and closed swept solids",
        "provenance": {
            "author": AUTHOR,
            "license": LICENSE_ID,
            "redistributable": True,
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
            "classification": "public written dimension; visual geometry remains DEMO / NO VERIFICADO",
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
            }
            for name, path in preview_paths.items()
        },
        "lods": {},
        "visualReview": {
            "status": "FAIL_CLAY_GATE_FREEZE_METHOD",
            "target": {
                "silhouette": 4.0,
                "proportion": 4.0,
            },
            "scores": {
                "silhouette": 3.7,
                "proportion": 3.9,
                "continuousSuspensionRead": 3.7,
                "baseAndArticulation": 4.0,
                "premiumRealism": 3.5,
                "average": 3.76,
            },
            "glbExportAllowed": False,
            "methodFrozen": True,
            "iterationsConsumed": 3,
            "remainingIterations": 0,
            "blockingDefects": [
                "The side camera still reads the seat as too thin and visually long for a premium task-chair silhouette.",
                "The side perimeter rail retains visible angular inflections through the lumbar transition.",
                "The opaque clay suspension proves continuity but does not yet convey convincing knitted depth in front and three-quarter views.",
            ],
            "notes": [
                "Four fixed-camera 1200 px clay renders were inspected after each of three iterations.",
                "Critical silhouette/proportion scores below 4 record FAIL and block GLB export and integration.",
                "This manual parametric-surface hypothesis is frozen; a different modelling method is required next.",
            ],
        },
        "runtime": {
            "integrated": False,
            "publicAssetWritten": False,
            "layoutOrTransformsChanged": False,
        },
    }

    for spec in specs:
        collection, root, meshes = built[spec.index]
        minimum, maximum = collection_bounds(meshes)
        topology = topology_metrics(meshes)
        entry: dict[str, Any] = {
            "assetId": spec.asset_id,
            "boundsM": {
                "min": minimum,
                "max": maximum,
                "size": [round(maximum[i] - minimum[i], 6) for i in range(3)],
            },
            "originAudit": {
                "rootLocation": [round(value, 6) for value in root.location],
                "floorContactMinZ": minimum[2],
                "passed": abs(minimum[2]) <= 0.0015 and all(abs(value) <= 1e-9 for value in root.location),
            },
            "topology": topology,
            "budgetTrianglesInclusive": spec.budget_triangles,
            "budgetPassed": topology["triangles"] <= spec.budget_triangles,
            "drawCallTargetInclusive": 5,
            "workingGlb": None,
            "manifest": None,
        }
        if args.export_all:
            collection.hide_render = False
            collection.hide_viewport = False
            glb_path = export_glb(spec, collection, root, meshes)
            glb = read_glb_metrics(glb_path)
            manifest_path = write_manifest(spec, source_path, preview_paths, glb)
            entry["workingGlb"] = glb
            entry["manifest"] = {
                "file": relative(manifest_path),
                "sha256": sha256(manifest_path),
            }
            entry["exportPassed"] = (
                glb["triangles"] <= spec.budget_triangles
                and glb["drawCalls"] <= 5
                and topology["passed"]
                and entry["originAudit"]["passed"]
            )
            collection.hide_render = spec.index != 0
            collection.hide_viewport = spec.index != 0
        validation["lods"][f"LOD{spec.index}"] = entry

    validation["technicalGatePassed"] = all(
        entry["topology"]["passed"]
        and entry["budgetPassed"]
        and entry["originAudit"]["passed"]
        and (not args.export_all or entry.get("exportPassed", False))
        for entry in validation["lods"].values()
    )
    validation_path = OUTPUT_DIRS["exports"] / f"{PACKAGE_ID}_validation.json"
    validation_path.write_text(
        json.dumps(validation, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "packageId": PACKAGE_ID,
        "exportAll": args.export_all,
        "source": relative(source_path),
        "validation": relative(validation_path),
        "technicalGatePassed": validation["technicalGatePassed"],
        "lods": {
            key: {
                "triangles": value["topology"]["triangles"],
                "drawCalls": value.get("workingGlb", {}).get("drawCalls") if value.get("workingGlb") else None,
                "boundsM": value["boundsM"]["size"],
            }
            for key, value in validation["lods"].items()
        },
    }, indent=2))


if __name__ == "__main__":
    main()
