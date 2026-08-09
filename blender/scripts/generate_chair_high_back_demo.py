#!/usr/bin/env python3
"""Build the original VMC high-back suspension chair DEMO package.

Run from the repository root:

    blender --background --factory-startup \
      --python blender/scripts/generate_chair_high_back_demo.py

The generator is intentionally self-contained. It never opens or imports the
restricted manufacturer reference, user photographs, or quarantine assets.
Geometry, the small woven alpha pattern and all preview lighting are generated
procedurally in Blender. The result remains DEMO / NO VERIFICADO and is kept
offline until visual, legal and WebGL review explicitly approve it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path
from typing import Any, Iterable, Sequence

import bpy
from mathutils import Matrix, Vector


SCRIPT_PATH = Path(__file__).resolve()
DEFAULT_REPO_ROOT = SCRIPT_PATH.parents[2]
GENERATOR_VERSION = "1.0.1"
PACKAGE_ID = "VMC_CHAIR_HIGH_BACK_DEMO_01"
STATUS = "DEMO / NO VERIFICADO"

# This matches the authored chair-seat anchors in
# performanceInteriorLayout.ts. Asset geometry is stored relative to this
# anchor, so a future GLB adapter can reuse position and rotation verbatim.
# The legacy chairSeats scale belongs to the old seat-box primitive and must
# never be applied to this complete chair asset; its root scale is always 1.
SEAT_ANCHOR_HEIGHT_M = 0.49
NOMINAL_HEIGHT_M = 1.245
WOVEN_TEXTURE_SIZE = 64
CHAIR_INSTANCE_COUNT = 176

ASSETS = (
    {
        "id": f"{PACKAGE_ID}_LOD0",
        "lod": 0,
        "budgetTrianglesInclusive": 6000,
        "surfaceRows": tuple(range(11)),
        "surfaceColumns": 10,
        "tubeSides": 8,
        "cylinderSides": 12,
        "bevelSegments": 2,
        "dualCasters": True,
        "casterForks": True,
    },
    {
        "id": f"{PACKAGE_ID}_LOD1",
        "lod": 1,
        "budgetTrianglesInclusive": 1800,
        "surfaceRows": (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10),
        "surfaceColumns": 6,
        "tubeSides": 6,
        "cylinderSides": 8,
        "bevelSegments": 1,
        "dualCasters": False,
        "casterForks": True,
    },
    {
        "id": f"{PACKAGE_ID}_LOD2",
        "lod": 2,
        "budgetTrianglesInclusive": 700,
        "surfaceRows": (0, 1, 3, 4, 5, 7, 9, 10),
        "surfaceColumns": 3,
        "tubeSides": 4,
        "cylinderSides": 6,
        "bevelSegments": 0,
        "dualCasters": False,
        "casterForks": False,
    },
)

# Original approximate silhouette controls, expressed in metres in Blender
# floor coordinates. Front is -Y; glTF/Three front becomes +Z.
SUSPENSION_ROWS = (
    (-0.292, 0.500, 0.420),
    (-0.246, 0.518, 0.492),
    (-0.135, 0.528, 0.525),
    (0.005, 0.518, 0.540),
    (0.142, 0.502, 0.505),
    (0.202, 0.566, 0.462),
    (0.222, 0.705, 0.450),
    (0.245, 0.862, 0.455),
    (0.265, 1.018, 0.452),
    (0.270, 1.158, 0.428),
    (0.245, 1.225, 0.382),
)

MATERIAL_NAMES = (
    "MAT_CHAIR_FRAME_BLACK_POLYMER",
    "MAT_CHAIR_SUSPENSION_MESH",
    "MAT_CHAIR_DARK_METAL",
    "MAT_CHAIR_CASTER_RUBBER",
)


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=DEFAULT_REPO_ROOT)
    parser.add_argument("--skip-render", action="store_true")
    parser.add_argument(
        "--no-meshopt",
        action="store_true",
        help="Export plain GLBs only for compatibility diagnosis.",
    )
    return parser.parse_args(argv)


def ensure_directories(repo_root: Path) -> dict[str, Path]:
    paths = {
        "source": repo_root / "blender" / "source",
        "exports": repo_root / "blender" / "exports",
        "previews": repo_root / "blender" / "previews",
        "manifests": repo_root / "assets" / "manifests",
    }
    for path in paths.values():
        path.mkdir(parents=True, exist_ok=True)
    return paths


def reset_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for collection in list(bpy.data.collections):
        bpy.data.collections.remove(collection)
    for material in list(bpy.data.materials):
        bpy.data.materials.remove(material)
    for image in list(bpy.data.images):
        if image.name != "Render Result":
            bpy.data.images.remove(image)

    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = "METERS"
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 768
    scene.render.resolution_y = 768
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 18
    scene.render.film_transparent = False
    scene.render.use_file_extension = True
    scene.view_settings.exposure = -0.25
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass

    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes.get("Background")
    if background:
        background.inputs["Color"].default_value = (0.035, 0.043, 0.055, 1.0)
        background.inputs["Strength"].default_value = 0.20


def create_collection(name: str) -> bpy.types.Collection:
    collection = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(collection)
    return collection


def move_to_collection(obj: bpy.types.Object, collection: bpy.types.Collection) -> None:
    for owner in list(obj.users_collection):
        owner.objects.unlink(obj)
    collection.objects.link(obj)


def material_input(bsdf: bpy.types.Node, names: Iterable[str]) -> Any | None:
    for name in names:
        socket = bsdf.inputs.get(name)
        if socket is not None:
            return socket
    return None


def create_material(
    name: str,
    color: tuple[float, float, float, float],
    *,
    metallic: float,
    roughness: float,
) -> bpy.types.Material:
    material = bpy.data.materials.new(name=name)
    material.use_nodes = True
    material.diffuse_color = color
    material.metallic = metallic
    material.roughness = roughness
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        material_input(bsdf, ("Base Color",)).default_value = color
        material_input(bsdf, ("Metallic",)).default_value = metallic
        material_input(bsdf, ("Roughness",)).default_value = roughness
        ior_level = material_input(bsdf, ("IOR Level", "Specular IOR Level"))
        if ior_level is not None and metallic < 0.1:
            ior_level.default_value = 0.24
    return material


def create_woven_image() -> bpy.types.Image:
    image = bpy.data.images.new(
        "VMC_CHAIR_WOVEN_ALPHA_64",
        width=WOVEN_TEXTURE_SIZE,
        height=WOVEN_TEXTURE_SIZE,
        alpha=True,
        float_buffer=False,
    )
    pixels: list[float] = []
    for y in range(WOVEN_TEXTURE_SIZE):
        for x in range(WOVEN_TEXTURE_SIZE):
            warp = x % 8 in (0, 1)
            weft = y % 10 in (0, 1)
            diagonal = (x + y * 2) % 23 == 0
            thread = warp or weft or diagonal
            shade = 0.022 if thread else 0.003
            alpha = 1.0 if thread else 0.0
            pixels.extend((shade, shade * 1.04, shade * 1.10, alpha))
    image.pixels.foreach_set(pixels)
    image.alpha_mode = "STRAIGHT"
    image.pack()
    return image


def create_mesh_material(image: bpy.types.Image) -> bpy.types.Material:
    material = create_material(
        "MAT_CHAIR_SUSPENSION_MESH",
        (0.025, 0.028, 0.032, 1.0),
        metallic=0.0,
        roughness=0.82,
    )
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    texture = nodes.new("ShaderNodeTexImage")
    texture.name = "VMC_ORIGINAL_WOVEN_ALPHA"
    texture.image = image
    texture.interpolation = "Linear"
    links.new(texture.outputs["Color"], material_input(bsdf, ("Base Color",)))
    links.new(texture.outputs["Alpha"], material_input(bsdf, ("Alpha",)))
    material.use_backface_culling = False
    material.alpha_threshold = 0.4
    try:
        material.blend_method = "CLIP"
    except (AttributeError, TypeError):
        material.surface_render_method = "DITHERED"
    return material


def create_materials() -> dict[str, bpy.types.Material]:
    woven_image = create_woven_image()
    return {
        "frame": create_material(
            "MAT_CHAIR_FRAME_BLACK_POLYMER",
            (0.005, 0.006, 0.008, 1.0),
            metallic=0.0,
            roughness=0.48,
        ),
        "mesh": create_mesh_material(woven_image),
        "metal": create_material(
            "MAT_CHAIR_DARK_METAL",
            (0.030, 0.035, 0.043, 1.0),
            metallic=0.78,
            roughness=0.38,
        ),
        "rubber": create_material(
            "MAT_CHAIR_CASTER_RUBBER",
            (0.008, 0.009, 0.011, 1.0),
            metallic=0.0,
            roughness=0.84,
        ),
        "studio": create_material(
            "MAT_CHAIR_STUDIO_FLOOR",
            (0.12, 0.135, 0.16, 1.0),
            metallic=0.0,
            roughness=0.68,
        ),
        "clay": create_material(
            "MAT_CHAIR_CLAY_REVIEW",
            (0.22, 0.235, 0.255, 1.0),
            metallic=0.0,
            roughness=0.74,
        ),
    }


def assign_material(obj: bpy.types.Object, material: bpy.types.Material) -> None:
    obj.data.materials.clear()
    obj.data.materials.append(material)


def apply_transforms(obj: bpy.types.Object, *, include_location: bool = False) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(
        location=include_location,
        rotation=True,
        scale=True,
    )


def shade_by_angle(obj: bpy.types.Object, angle_degrees: float = 40.0) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_smooth_by_angle(
        angle=math.radians(angle_degrees),
        keep_sharp_edges=True,
    )


def add_bevel(obj: bpy.types.Object, width: float, segments: int) -> None:
    if width <= 0.0 or segments <= 0:
        return
    modifier = obj.modifiers.new(name="VMC_BEVEL", type="BEVEL")
    modifier.width = width
    modifier.segments = segments
    modifier.limit_method = "ANGLE"
    modifier.angle_limit = math.radians(28.0)
    modifier.harden_normals = True


def rounded_box(
    collection: bpy.types.Collection,
    name: str,
    dimensions: tuple[float, float, float],
    location: tuple[float, float, float],
    material: bpy.types.Material,
    *,
    bevel: float,
    bevel_segments: int,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.name = f"{name}_MESH"
    obj.dimensions = dimensions
    apply_transforms(obj)
    move_to_collection(obj, collection)
    assign_material(obj, material)
    add_bevel(obj, bevel, bevel_segments)
    if bevel_segments:
        shade_by_angle(obj)
    return obj


def cylinder(
    collection: bpy.types.Collection,
    name: str,
    *,
    radius: float,
    depth: float,
    vertices: int,
    location: tuple[float, float, float],
    axis: tuple[float, float, float],
    material: bpy.types.Material,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices,
        radius=radius,
        depth=depth,
        end_fill_type="NGON",
        location=location,
    )
    obj = bpy.context.active_object
    obj.name = name
    obj.data.name = f"{name}_MESH"
    direction = Vector(axis).normalized()
    obj.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
    apply_transforms(obj)
    move_to_collection(obj, collection)
    assign_material(obj, material)
    shade_by_angle(obj, 48.0)
    return obj


def mesh_object(
    collection: bpy.types.Collection,
    name: str,
    vertices: Sequence[Sequence[float]],
    faces: Sequence[Sequence[int]],
    material: bpy.types.Material,
    *,
    uvs_by_vertex: Sequence[tuple[float, float]] | None = None,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(f"{name}_MESH")
    mesh.from_pydata(vertices, [], faces)
    mesh.validate(verbose=False)
    mesh.update(calc_edges=True)
    if uvs_by_vertex:
        uv_layer = mesh.uv_layers.new(name="UVMap")
        for loop in mesh.loops:
            uv_layer.data[loop.index].uv = uvs_by_vertex[loop.vertex_index]
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    assign_material(obj, material)
    return obj


def tube_path(
    collection: bpy.types.Collection,
    name: str,
    points: Sequence[Sequence[float]],
    *,
    radii: float | Sequence[float],
    sides: int,
    material: bpy.types.Material,
) -> bpy.types.Object:
    path = [Vector(point) for point in points]
    radius_values = (
        [float(radii)] * len(path)
        if isinstance(radii, (float, int))
        else [float(value) for value in radii]
    )
    vertices: list[tuple[float, float, float]] = []
    faces: list[tuple[int, ...]] = []
    uvs: list[tuple[float, float]] = []

    for index, point in enumerate(path):
        if index == 0:
            tangent = (path[1] - point).normalized()
        elif index == len(path) - 1:
            tangent = (point - path[index - 1]).normalized()
        else:
            tangent = (path[index + 1] - path[index - 1]).normalized()
        reference = Vector((1.0, 0.0, 0.0))
        if abs(tangent.dot(reference)) > 0.88:
            reference = Vector((0.0, 0.0, 1.0))
        normal_a = tangent.cross(reference).normalized()
        normal_b = tangent.cross(normal_a).normalized()
        for side in range(sides):
            angle = side / sides * math.tau
            offset = (
                normal_a * math.cos(angle) + normal_b * math.sin(angle)
            ) * radius_values[index]
            vertex = point + offset
            vertices.append(tuple(vertex))
            uvs.append((side / sides, index / max(1, len(path) - 1)))

    for segment in range(len(path) - 1):
        for side in range(sides):
            next_side = (side + 1) % sides
            a = segment * sides + side
            b = segment * sides + next_side
            c = (segment + 1) * sides + next_side
            d = (segment + 1) * sides + side
            faces.append((a, b, c, d))

    start_center = len(vertices)
    vertices.append(tuple(path[0]))
    uvs.append((0.5, 0.0))
    end_center = len(vertices)
    vertices.append(tuple(path[-1]))
    uvs.append((0.5, 1.0))
    for side in range(sides):
        next_side = (side + 1) % sides
        faces.append((start_center, next_side, side))
        end_a = (len(path) - 1) * sides + side
        end_b = (len(path) - 1) * sides + next_side
        faces.append((end_center, end_a, end_b))

    obj = mesh_object(
        collection,
        name,
        vertices,
        faces,
        material,
        uvs_by_vertex=uvs,
    )
    shade_by_angle(obj, 55.0)
    return obj


def make_suspension(
    asset: dict[str, Any],
    collection: bpy.types.Collection,
    material: bpy.types.Material,
) -> bpy.types.Object:
    row_indices = tuple(int(value) for value in asset["surfaceRows"])
    columns = int(asset["surfaceColumns"])
    thickness = 0.007 if asset["lod"] == 0 else 0.009
    outer: list[tuple[float, float, float]] = []
    inner: list[tuple[float, float, float]] = []
    uv_rows: list[tuple[float, float]] = []

    for selected_index, row_index in enumerate(row_indices):
        y, z, width = SUSPENSION_ROWS[row_index]
        previous = SUSPENSION_ROWS[row_indices[max(0, selected_index - 1)]]
        following = SUSPENSION_ROWS[
            row_indices[min(len(row_indices) - 1, selected_index + 1)]
        ]
        tangent = Vector((0.0, following[0] - previous[0], following[1] - previous[1]))
        tangent.normalize()
        normal = Vector((0.0, -tangent.z, tangent.y)).normalized()
        for column in range(columns + 1):
            u = column / columns
            normalized_x = u * 2.0 - 1.0
            profile = 1.0 - normalized_x * normalized_x
            point = Vector((normalized_x * width * 0.5, y, z))
            if row_index <= 4:
                point.z -= profile * 0.012
            else:
                point.y -= profile * 0.013
            outer.append(tuple(point + normal * (thickness * 0.5)))
            inner.append(tuple(point - normal * (thickness * 0.5)))
            uv_rows.append((u * 10.0, selected_index / max(1, len(row_indices) - 1) * 22.0))

    vertices = outer + inner
    uvs = uv_rows + uv_rows
    row_width = columns + 1
    layer_size = len(outer)
    faces: list[tuple[int, ...]] = []
    for row in range(len(row_indices) - 1):
        for column in range(columns):
            a = row * row_width + column
            b = a + 1
            c = a + row_width + 1
            d = a + row_width
            faces.append((a, b, c, d))
            faces.append((layer_size + d, layer_size + c, layer_size + b, layer_size + a))

    for row in range(len(row_indices) - 1):
        for column in (0, columns):
            a = row * row_width + column
            b = (row + 1) * row_width + column
            faces.append((a, b, layer_size + b, layer_size + a))
    for row in (0, len(row_indices) - 1):
        for column in range(columns):
            a = row * row_width + column
            b = a + 1
            faces.append((a, layer_size + a, layer_size + b, b))

    obj = mesh_object(
        collection,
        f"{asset['id']}_CONTINUOUS_SUSPENSION",
        vertices,
        faces,
        material,
        uvs_by_vertex=uvs,
    )
    shade_by_angle(obj, 62.0)
    return obj


def build_perimeter_and_spine(
    asset: dict[str, Any],
    collection: bpy.types.Collection,
    material: bpy.types.Material,
) -> None:
    row_indices = tuple(int(value) for value in asset["surfaceRows"])
    sides = int(asset["tubeSides"])
    radius = 0.0145 if asset["lod"] < 2 else 0.016
    left_path = []
    right_path = []
    for row_index in row_indices:
        y, z, width = SUSPENSION_ROWS[row_index]
        left_path.append((-width * 0.5, y, z))
        right_path.append((width * 0.5, y, z))
    tube_path(
        collection,
        f"{asset['id']}_FRAME_LEFT",
        left_path,
        radii=radius,
        sides=sides,
        material=material,
    )
    tube_path(
        collection,
        f"{asset['id']}_FRAME_RIGHT",
        right_path,
        radii=radius,
        sides=sides,
        material=material,
    )
    tube_path(
        collection,
        f"{asset['id']}_FRAME_FRONT_RAIL",
        (left_path[0], right_path[0]),
        radii=radius,
        sides=sides,
        material=material,
    )
    tube_path(
        collection,
        f"{asset['id']}_FRAME_TOP_RAIL",
        (left_path[-1], right_path[-1]),
        radii=radius,
        sides=sides,
        material=material,
    )

    # Distinct original Y-spine: a short central support splits below shoulder
    # height and lands on the rear perimeter without copying reference topology.
    tube_path(
        collection,
        f"{asset['id']}_Y_SPINE_CENTRE",
        ((0.0, 0.245, 0.475), (0.0, 0.292, 0.710), (0.0, 0.305, 0.835)),
        radii=(0.027, 0.022, 0.018),
        sides=sides,
        material=material,
    )
    for side in (-1.0, 1.0):
        tube_path(
            collection,
            f"{asset['id']}_Y_SPINE_BRANCH_{'L' if side < 0 else 'R'}",
            (
                (0.0, 0.305, 0.835),
                (side * 0.105, 0.302, 0.925),
                (side * 0.215, 0.285, 1.025),
            ),
            radii=(0.019, 0.016, 0.014),
            sides=sides,
            material=material,
        )


def build_arms_and_mechanism(
    asset: dict[str, Any],
    collection: bpy.types.Collection,
    frame_material: bpy.types.Material,
) -> None:
    sides = int(asset["tubeSides"])
    bevel_segments = int(asset["bevelSegments"])
    for side in (-1.0, 1.0):
        tube_path(
            collection,
            f"{asset['id']}_ADJUSTABLE_ARM_POST_{'L' if side < 0 else 'R'}",
            (
                (side * 0.245, 0.075, 0.475),
                (side * 0.285, 0.035, 0.610),
                (side * 0.310, -0.020, 0.730),
            ),
            radii=(0.020, 0.018, 0.016),
            sides=sides,
            material=frame_material,
        )
        rounded_box(
            collection,
            f"{asset['id']}_ARM_PAD_{'L' if side < 0 else 'R'}",
            (0.083, 0.245, 0.035),
            (side * 0.310, -0.065, 0.755),
            frame_material,
            bevel=0.012 if bevel_segments else 0.0,
            bevel_segments=bevel_segments,
        )

    rounded_box(
        collection,
        f"{asset['id']}_TILT_MECHANISM_SHELL",
        (0.285, 0.255, 0.082),
        (0.0, 0.018, 0.435),
        frame_material,
        bevel=0.025 if bevel_segments else 0.0,
        bevel_segments=bevel_segments,
    )


def spoke_prism(
    collection: bpy.types.Collection,
    name: str,
    *,
    angle: float,
    material: bpy.types.Material,
) -> bpy.types.Object:
    radial = Vector((math.sin(angle), math.cos(angle), 0.0))
    tangent = Vector((math.cos(angle), -math.sin(angle), 0.0))
    inner = radial * 0.052
    outer = radial * 0.315
    inner_half_width = 0.040
    outer_half_width = 0.018
    inner_bottom = 0.067
    inner_top = 0.098
    outer_bottom = 0.043
    outer_top = 0.063
    vertices = (
        tuple(inner - tangent * inner_half_width + Vector((0, 0, inner_bottom))),
        tuple(inner + tangent * inner_half_width + Vector((0, 0, inner_bottom))),
        tuple(outer + tangent * outer_half_width + Vector((0, 0, outer_bottom))),
        tuple(outer - tangent * outer_half_width + Vector((0, 0, outer_bottom))),
        tuple(inner - tangent * inner_half_width + Vector((0, 0, inner_top))),
        tuple(inner + tangent * inner_half_width + Vector((0, 0, inner_top))),
        tuple(outer + tangent * outer_half_width + Vector((0, 0, outer_top))),
        tuple(outer - tangent * outer_half_width + Vector((0, 0, outer_top))),
    )
    faces = (
        (0, 1, 2, 3),
        (4, 7, 6, 5),
        (0, 4, 5, 1),
        (1, 5, 6, 2),
        (2, 6, 7, 3),
        (3, 7, 4, 0),
    )
    return mesh_object(collection, name, vertices, faces, material)


def build_base_and_casters(
    asset: dict[str, Any],
    collection: bpy.types.Collection,
    metal_material: bpy.types.Material,
    rubber_material: bpy.types.Material,
) -> None:
    cylinder_sides = int(asset["cylinderSides"])
    tube_sides = int(asset["tubeSides"])
    cylinder(
        collection,
        f"{asset['id']}_GAS_LIFT",
        radius=0.030,
        depth=0.302,
        vertices=cylinder_sides,
        location=(0.0, 0.0, 0.274),
        axis=(0.0, 0.0, 1.0),
        material=metal_material,
    )
    cylinder(
        collection,
        f"{asset['id']}_BASE_HUB",
        radius=0.058,
        depth=0.092,
        vertices=cylinder_sides,
        location=(0.0, 0.0, 0.108),
        axis=(0.0, 0.0, 1.0),
        material=metal_material,
    )

    for spoke_index in range(5):
        angle = spoke_index / 5.0 * math.tau
        radial = Vector((math.sin(angle), math.cos(angle), 0.0))
        tangent = Vector((math.cos(angle), -math.sin(angle), 0.0))
        spoke_prism(
            collection,
            f"{asset['id']}_SPOKE_{spoke_index + 1}",
            angle=angle,
            material=metal_material,
        )
        if asset["casterForks"]:
            tube_path(
                collection,
                f"{asset['id']}_CASTER_FORK_{spoke_index + 1}",
                (
                    tuple(radial * 0.302 + Vector((0, 0, 0.058))),
                    tuple(radial * 0.330 + Vector((0, 0, 0.035))),
                ),
                radii=0.010,
                sides=tube_sides,
                material=metal_material,
            )

        wheel_center = radial * 0.330 + Vector((0.0, 0.0, 0.032))
        offsets = (-0.018, 0.018) if asset["dualCasters"] else (0.0,)
        for wheel_index, offset in enumerate(offsets):
            location = wheel_center + tangent * offset
            cylinder(
                collection,
                f"{asset['id']}_CASTER_{spoke_index + 1}_{wheel_index + 1}",
                radius=0.032,
                depth=0.022 if asset["dualCasters"] else 0.040,
                vertices=cylinder_sides,
                location=tuple(location),
                axis=tuple(tangent),
                material=rubber_material,
            )


def root_empty(
    collection: bpy.types.Collection,
    asset: dict[str, Any],
) -> bpy.types.Object:
    root = bpy.data.objects.new(f"{asset['id']}_ROOT", None)
    collection.objects.link(root)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.12
    root["vmc_status"] = STATUS
    root["vmc_units"] = "metres"
    root["vmc_lod"] = int(asset["lod"])
    root["vmc_front"] = "+Z glTF / -Y Blender"
    root["vmc_pivot"] = "chair-seat anchor, 0.49 m above caster contact plane"
    root["vmc_layout_transform_contract"] = (
        "reuse chairSeats position and rotation; ignore legacy seat-box scale"
    )
    root["vmc_root_scale"] = [1.0, 1.0, 1.0]
    root["vmc_branding"] = "none; original generic DEMO asset"
    return root


def apply_all_modifiers(obj: bpy.types.Object) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for modifier in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=modifier.name)


def ensure_planar_uv(obj: bpy.types.Object) -> None:
    mesh = obj.data
    if mesh.uv_layers:
        return
    uv_layer = mesh.uv_layers.new(name="UVMap")
    if not mesh.vertices:
        return
    xs = [vertex.co.x for vertex in mesh.vertices]
    zs = [vertex.co.z for vertex in mesh.vertices]
    minimum_x, maximum_x = min(xs), max(xs)
    minimum_z, maximum_z = min(zs), max(zs)
    width = max(1e-6, maximum_x - minimum_x)
    height = max(1e-6, maximum_z - minimum_z)
    for loop in mesh.loops:
        co = mesh.vertices[loop.vertex_index].co
        uv_layer.data[loop.index].uv = (
            (co.x - minimum_x) / width,
            (co.z - minimum_z) / height,
        )


def consolidate_by_material(
    collection: bpy.types.Collection,
    root: bpy.types.Object,
    asset_id: str,
) -> None:
    meshes = [obj for obj in collection.objects if obj.type == "MESH"]
    for obj in meshes:
        apply_all_modifiers(obj)
        apply_transforms(obj, include_location=True)

    grouped: dict[str, list[bpy.types.Object]] = {}
    for obj in meshes:
        material_name = obj.data.materials[0].name
        grouped.setdefault(material_name, []).append(obj)

    for material_name, objects in grouped.items():
        bpy.ops.object.select_all(action="DESELECT")
        for obj in objects:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = objects[0]
        if len(objects) > 1:
            bpy.ops.object.join()
        joined = bpy.context.active_object
        bpy.ops.object.material_slot_remove_unused()
        suffix = material_name.removeprefix("MAT_")
        joined.name = f"{asset_id}_{suffix}"
        joined.data.name = f"{joined.name}_MESH"
        joined.parent = root
        apply_transforms(joined, include_location=True)
        # Convert floor-authored geometry to the exact seat anchor used by the
        # current layout. Object transforms remain identity.
        joined.data.transform(Matrix.Translation((0.0, 0.0, -SEAT_ANCHOR_HEIGHT_M)))
        ensure_planar_uv(joined)
        joined.data.validate(verbose=False)
        joined.data.update(calc_edges=True)


def build_chair(
    asset: dict[str, Any],
    collection: bpy.types.Collection,
    materials: dict[str, bpy.types.Material],
) -> bpy.types.Object:
    root = root_empty(collection, asset)
    make_suspension(asset, collection, materials["mesh"])
    build_perimeter_and_spine(asset, collection, materials["frame"])
    build_arms_and_mechanism(asset, collection, materials["frame"])
    build_base_and_casters(
        asset,
        collection,
        materials["metal"],
        materials["rubber"],
    )
    consolidate_by_material(collection, root, asset["id"])
    return root


def collection_meshes(collection: bpy.types.Collection) -> list[bpy.types.Object]:
    return [obj for obj in collection.all_objects if obj.type == "MESH"]


def component_metrics(collection: bpy.types.Collection) -> dict[str, Any]:
    triangle_count = 0
    vertex_count = 0
    minimum = Vector((math.inf, math.inf, math.inf))
    maximum = Vector((-math.inf, -math.inf, -math.inf))
    materials: set[str] = set()
    transforms_applied = True
    for obj in collection_meshes(collection):
        transforms_applied = transforms_applied and all(
            abs(value) <= 1e-6 for value in obj.location
        )
        transforms_applied = transforms_applied and all(
            abs(value) <= 1e-6 for value in obj.rotation_euler
        )
        transforms_applied = transforms_applied and all(
            abs(value - 1.0) <= 1e-6 for value in obj.scale
        )
        mesh = obj.data
        mesh.calc_loop_triangles()
        triangle_count += len(mesh.loop_triangles)
        vertex_count += len(mesh.vertices)
        # Read the baked vertices rather than Object.bound_box. Blender may
        # retain the pre-data.transform bound box until a depsgraph refresh,
        # while the exported accessors already contain the correct anchor-space
        # coordinates.
        for vertex in mesh.vertices:
            world = obj.matrix_world @ vertex.co
            minimum.x = min(minimum.x, world.x)
            minimum.y = min(minimum.y, world.y)
            minimum.z = min(minimum.z, world.z)
            maximum.x = max(maximum.x, world.x)
            maximum.y = max(maximum.y, world.y)
            maximum.z = max(maximum.z, world.z)
        materials.update(material.name for material in mesh.materials if material)
    dimensions = maximum - minimum
    return {
        "triangles": triangle_count,
        "vertices": vertex_count,
        "meshObjects": len(collection_meshes(collection)),
        "materials": sorted(materials),
        "transformsApplied": transforms_applied,
        "boundsBlenderAnchorSpace": {
            "min": [round(value, 6) for value in minimum],
            "max": [round(value, 6) for value in maximum],
            "dimensions": [round(value, 6) for value in dimensions],
        },
        "floorContactZ": round(minimum.z + SEAT_ANCHOR_HEIGHT_M, 6),
        "heightFromFloor": round(dimensions.z, 6),
    }


def select_collection(collection: bpy.types.Collection) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    collection.hide_render = False
    collection.hide_viewport = False
    for obj in collection.all_objects:
        obj.hide_set(False)
        obj.hide_viewport = False
        obj.select_set(True)
    roots = [obj for obj in collection.objects if obj.parent is None]
    bpy.context.view_layer.objects.active = roots[0] if roots else collection.all_objects[0]


def export_glb(
    collection: bpy.types.Collection,
    destination: Path,
    *,
    meshopt: bool,
) -> None:
    select_collection(collection)
    bpy.ops.export_scene.gltf(
        filepath=str(destination),
        check_existing=False,
        export_format="GLB",
        # Exporting the named semantic collection is stable across fresh
        # Blender processes. Selection export can inherit view-layer ordering
        # and produced byte-different (though geometrically equal) LOD1 GLBs.
        use_selection=False,
        collection=collection.name,
        export_apply=True,
        export_yup=True,
        export_texcoords=True,
        export_normals=True,
        export_tangents=False,
        export_materials="EXPORT",
        export_extras=True,
        export_cameras=False,
        export_lights=False,
        export_animations=False,
        export_shared_accessors=True,
        export_meshopt_compression_enable=meshopt,
        export_meshopt_extension="EXT_meshopt_compression",
        export_copyright=(
            "Original procedural VMC Spatial chair; DEMO / NO VERIFICADO"
        ),
    )
    collection.hide_render = True
    collection.hide_viewport = True


def parse_glb(path: Path) -> dict[str, Any]:
    data = path.read_bytes()
    if len(data) < 20 or data[:4] != b"glTF":
        raise ValueError(f"Invalid GLB header: {path}")
    version, declared_length = struct.unpack_from("<II", data, 4)
    if version != 2 or declared_length != len(data):
        raise ValueError(f"Invalid GLB v2 length: {path}")

    offset = 12
    document: dict[str, Any] | None = None
    binary = b""
    while offset < len(data):
        chunk_length, chunk_type = struct.unpack_from("<II", data, offset)
        start = offset + 8
        end = start + chunk_length
        if end > len(data):
            raise ValueError(f"Truncated GLB chunk: {path}")
        if chunk_type == 0x4E4F534A and document is None:
            document = json.loads(data[start:end].rstrip(b"\x00 \t\r\n"))
        elif chunk_type == 0x004E4942:
            binary = data[start:end]
        offset = end
    if document is None:
        raise ValueError(f"Missing JSON chunk: {path}")

    accessors = document.get("accessors", [])
    meshes = document.get("meshes", [])
    nodes = document.get("nodes", [])
    scenes = document.get("scenes", [])
    scene = scenes[document.get("scene", 0)]
    triangles = 0
    primitives = 0
    bounds_min = [math.inf, math.inf, math.inf]
    bounds_max = [-math.inf, -math.inf, -math.inf]
    visited: set[int] = set()

    def visit(node_index: int) -> None:
        nonlocal triangles, primitives
        if node_index in visited:
            return
        visited.add(node_index)
        node = nodes[node_index]
        mesh_index = node.get("mesh")
        if isinstance(mesh_index, int):
            for primitive in meshes[mesh_index].get("primitives", []):
                primitives += 1
                position_index = primitive.get("attributes", {}).get("POSITION")
                if isinstance(position_index, int):
                    accessor = accessors[position_index]
                    for axis in range(3):
                        bounds_min[axis] = min(bounds_min[axis], accessor["min"][axis])
                        bounds_max[axis] = max(bounds_max[axis], accessor["max"][axis])
                accessor_index = primitive.get("indices", position_index)
                count = accessors[accessor_index].get("count", 0)
                mode = primitive.get("mode", 4)
                triangles += count // 3 if mode == 4 else max(0, count - 2)
        for child in node.get("children", []):
            visit(child)

    for node_index in scene.get("nodes", []):
        visit(node_index)

    maximum_texture_edge = 0
    for image in document.get("images", []):
        view_index = image.get("bufferView")
        if not isinstance(view_index, int):
            continue
        view = document["bufferViews"][view_index]
        start = int(view.get("byteOffset", 0))
        end = start + int(view["byteLength"])
        payload = binary[start:end]
        if payload.startswith(b"\x89PNG\r\n\x1a\n") and len(payload) >= 24:
            width, height = struct.unpack_from(">II", payload, 16)
            maximum_texture_edge = max(maximum_texture_edge, width, height)

    root_nodes = [
        node
        for node in nodes
        if isinstance(node.get("name"), str) and node["name"].endswith("_ROOT")
    ]
    mesh_node_transforms_applied = all(
        "translation" not in node and "scale" not in node and "rotation" not in node
        for node in nodes
        if isinstance(node.get("mesh"), int)
    )
    return {
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "triangles": triangles,
        "drawCalls": primitives,
        "meshes": len(meshes),
        "nodes": len(nodes),
        "materials": sorted(
            material.get("name", "") for material in document.get("materials", [])
        ),
        "meshNodeNames": sorted(
            node.get("name", "")
            for node in nodes
            if isinstance(node.get("mesh"), int)
        ),
        "images": len(document.get("images", [])),
        "maxTextureEdgePx": maximum_texture_edge,
        "extensionsUsed": sorted(document.get("extensionsUsed", [])),
        "extensionsRequired": sorted(document.get("extensionsRequired", [])),
        "meshNodeTransformsApplied": mesh_node_transforms_applied,
        "rootNodeCount": len(root_nodes),
        "rootExtras": root_nodes[0].get("extras", {}) if len(root_nodes) == 1 else {},
        "boundsGltfAnchorSpace": {
            "min": [round(value, 6) for value in bounds_min],
            "max": [round(value, 6) for value in bounds_max],
            "dimensions": [
                round(bounds_max[axis] - bounds_min[axis], 6) for axis in range(3)
            ],
        },
        "generator": document.get("asset", {}).get("generator"),
        "copyright": document.get("asset", {}).get("copyright"),
    }


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def duplicate_for_preview(
    source_collection: bpy.types.Collection,
    target_collection: bpy.types.Collection,
) -> list[bpy.types.Object]:
    duplicates: list[bpy.types.Object] = []
    for original in collection_meshes(source_collection):
        duplicate = original.copy()
        duplicate.data = original.data.copy()
        duplicate.name = f"PREVIEW_{original.name}"
        duplicate.parent = None
        duplicate.location.z += SEAT_ANCHOR_HEIGHT_M
        target_collection.objects.link(duplicate)
        duplicates.append(duplicate)
    return duplicates


def look_at(obj: bpy.types.Object, target: tuple[float, float, float]) -> None:
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def setup_preview_scene(
    asset_collections: dict[str, bpy.types.Collection],
    materials: dict[str, bpy.types.Material],
) -> tuple[dict[str, bpy.types.Collection], bpy.types.Object]:
    for collection in asset_collections.values():
        collection.hide_render = True
        collection.hide_viewport = True

    preview_collections: dict[str, bpy.types.Collection] = {}
    for asset in ASSETS:
        preview = create_collection(f"{asset['id']}_PREVIEW")
        duplicate_for_preview(asset_collections[asset["id"]], preview)
        preview.hide_render = True
        preview.hide_viewport = True
        preview_collections[asset["id"]] = preview
    studio = create_collection(f"{PACKAGE_ID}_STUDIO")
    rounded_box(
        studio,
        f"{PACKAGE_ID}_STUDIO_FLOOR",
        (8.0, 8.0, 0.04),
        (0.0, 0.0, -0.02),
        materials["studio"],
        bevel=0.0,
        bevel_segments=0,
    )

    camera_data = bpy.data.cameras.new(f"{PACKAGE_ID}_CAMERA")
    camera_data.lens = 58.0
    camera_data.sensor_width = 36.0
    camera = bpy.data.objects.new(f"{PACKAGE_ID}_CAMERA", camera_data)
    studio.objects.link(camera)
    bpy.context.scene.camera = camera

    lights = (
        ("KEY", (-2.25, -2.55, 3.05), 520.0, 2.3, (0.0, 0.0, 0.68)),
        ("FILL", (2.45, -0.80, 2.05), 300.0, 2.6, (0.0, 0.0, 0.62)),
        ("RIM", (0.30, 2.35, 2.75), 680.0, 2.0, (0.0, 0.10, 0.82)),
        ("TOP", (0.0, 0.0, 3.6), 340.0, 2.5, (0.0, 0.0, 0.55)),
    )
    for suffix, location, energy, size, target in lights:
        data = bpy.data.lights.new(f"{PACKAGE_ID}_{suffix}", type="AREA")
        data.energy = energy
        data.shape = "DISK"
        data.size = size
        light = bpy.data.objects.new(f"{PACKAGE_ID}_{suffix}", data)
        studio.objects.link(light)
        light.location = location
        look_at(light, target)
    return preview_collections, camera


def render_previews(
    preview_collections: dict[str, bpy.types.Collection],
    camera: bpy.types.Object,
    preview_dir: Path,
    clay_material: bpy.types.Material,
) -> dict[str, Path]:
    views = {
        "FRONT": (0.0, -2.70, 0.72),
        "REAR": (0.0, 2.70, 0.72),
        "SIDE": (2.70, 0.0, 0.72),
        "THREE_QUARTER": (-1.82, -2.15, 0.95),
    }
    target = (0.0, 0.0, 0.63)
    scene = bpy.context.scene
    results: dict[str, Path] = {}

    for asset in ASSETS:
        preview_collection = preview_collections[asset["id"]]
        for candidate in preview_collections.values():
            candidate.hide_render = candidate != preview_collection
            candidate.hide_viewport = candidate != preview_collection
        for pass_name in ("PBR", "CLAY"):
            originals: dict[bpy.types.Mesh, list[bpy.types.Material]] = {}
            if pass_name == "CLAY":
                for obj in collection_meshes(preview_collection):
                    originals[obj.data] = list(obj.data.materials)
                    obj.data.materials.clear()
                    obj.data.materials.append(clay_material)
            for view_name, location in views.items():
                camera.location = location
                camera.data.lens = 58.0 if view_name != "THREE_QUARTER" else 54.0
                look_at(camera, target)
                path = preview_dir / f"{asset['id']}_{pass_name}_{view_name}.png"
                scene.render.filepath = str(path)
                bpy.ops.render.render(write_still=True)
                results[
                    f"lod{asset['lod']}_{pass_name.lower()}_{view_name.lower()}"
                ] = path
            for mesh, assigned in originals.items():
                mesh.materials.clear()
                for material in assigned:
                    mesh.materials.append(material)
    for collection in preview_collections.values():
        collection.hide_render = True
        collection.hide_viewport = True
    return results


def save_source(source_path: Path) -> None:
    scene = bpy.context.scene
    scene["vmc_package"] = PACKAGE_ID
    scene["vmc_status"] = STATUS
    scene["vmc_generator"] = SCRIPT_PATH.name
    scene["vmc_generator_version"] = GENERATOR_VERSION
    scene["vmc_units"] = "1 Blender unit = 1 metre"
    scene["vmc_front"] = "-Y Blender / +Z glTF"
    scene["vmc_runtime_anchor"] = (
        "chair-seat anchor 0.49 m above floor; reuse layout position/rotation "
        "and force complete-chair root scale [1,1,1]"
    )
    bpy.ops.wm.save_as_mainfile(filepath=str(source_path), check_existing=False)


def write_manifest(
    repo_root: Path,
    manifest_dir: Path,
    source_path: Path,
    glb_path: Path,
    preview_paths: dict[str, Path],
    asset: dict[str, Any],
    glb_metrics: dict[str, Any],
) -> Path:
    path = manifest_dir / f"{asset['id']}.json"
    existing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    distribution = {"approved": False, "approvedBy": None, "approvedAt": None}
    if existing and existing.get("distribution", {}).get("approved") is True:
        if existing.get("technical", {}).get("sha256") != glb_metrics["sha256"]:
            raise RuntimeError(f"Refusing to overwrite changed approved asset: {path}")
        distribution = existing["distribution"]

    generated_files = [
        source_path.relative_to(repo_root).as_posix(),
        SCRIPT_PATH.relative_to(repo_root).as_posix(),
        glb_path.relative_to(repo_root).as_posix(),
        *[
            preview.relative_to(repo_root).as_posix()
            for preview in preview_paths.values()
        ],
    ]
    manifest = {
        "$schema": "./asset-manifest.schema.json",
        "schemaVersion": 1,
        "id": asset["id"],
        "source": {
            "author": "VMC Spatial Studio; original procedural DEMO asset",
            "url": None,
            "acquiredAt": None,
            "files": generated_files,
            "modifications": [
                "Authored from scratch by a deterministic Blender script at 1 unit = 1 metre.",
                "Generic unbranded high-back chair; no logos, manufacturer mesh or manufacturer texture embedded.",
                "Restricted user photos and the private manufacturer GLB are not read, imported or referenced by the generator.",
                "Approximate visual proportions only; measurements and SKU remain DEMO / NO VERIFICADO.",
                "Continuous suspension sheet, thin perimeter frame, original rear Y-spine, adjustable-arm approximation, gas lift and five-spoke caster base.",
                f"LOD {asset['lod']} consolidated into four semantic PBR materials for future instancing review.",
                "Original 64 px woven alpha pattern generated in Blender and embedded in the GLB.",
                "Runtime adaptation contract: reuse chairSeats position and rotation, set complete-chair root scale to [1,1,1], and ignore legacy seat-box scale [0.5,0.09,0.48].",
            ],
        },
        "license": {
            "status": "verified",
            "spdx": "LicenseRef-VMC-Project-Original",
            "url": None,
            "attribution": "VMC Spatial Studio; original procedural DEMO asset.",
        },
        "sensitivity": "public",
        "distribution": distribution,
        "technical": {
            "sha256": glb_metrics["sha256"],
            "triangles": glb_metrics["triangles"],
            "drawCalls": glb_metrics["drawCalls"],
            "maxTextureEdgePx": glb_metrics["maxTextureEdgePx"],
        },
    }
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def close_enough(left: float, right: float, tolerance: float = 0.012) -> bool:
    return abs(left - right) <= tolerance


def main() -> None:
    args = parse_args()
    repo_root = args.repo_root.resolve()
    paths = ensure_directories(repo_root)
    source_path = paths["source"] / f"{PACKAGE_ID}.blend"
    report_path = paths["exports"] / f"{PACKAGE_ID}_validation.json"

    reset_scene()
    materials = create_materials()
    collections: dict[str, bpy.types.Collection] = {}
    source_metrics: dict[str, dict[str, Any]] = {}
    for asset in ASSETS:
        collection = create_collection(asset["id"])
        collections[asset["id"]] = collection
        build_chair(asset, collection, materials)
        source_metrics[asset["id"]] = component_metrics(collection)

    preview_collections, camera = setup_preview_scene(collections, materials)
    preview_paths: dict[str, Path] = {}
    if not args.skip_render:
        preview_paths = render_previews(
            preview_collections,
            camera,
            paths["previews"],
            materials["clay"],
        )
    save_source(source_path)

    records: dict[str, Any] = {}
    manifest_paths: list[Path] = []
    for asset in ASSETS:
        glb_path = paths["exports"] / f"{asset['id']}.working.glb"
        export_glb(
            collections[asset["id"]],
            glb_path,
            meshopt=not args.no_meshopt,
        )
        metrics = parse_glb(glb_path)
        manifest_path = write_manifest(
            repo_root,
            paths["manifests"],
            source_path,
            glb_path,
            preview_paths,
            asset,
            metrics,
        )
        manifest_paths.append(manifest_path)
        source = source_metrics[asset["id"]]
        expected_mesh_names = sorted(
            f"{asset['id']}_{name.removeprefix('MAT_')}" for name in MATERIAL_NAMES
        )
        checks = {
            "triangleBudget": metrics["triangles"] <= asset["budgetTrianglesInclusive"],
            "sourceAndExportTrianglesMatch": source["triangles"] == metrics["triangles"],
            "exactlyFourSemanticMeshes": (
                source["meshObjects"] == metrics["meshes"] == metrics["drawCalls"] == 4
            ),
            "exactSemanticMaterials": metrics["materials"] == sorted(MATERIAL_NAMES),
            "exactSemanticMeshNames": metrics["meshNodeNames"] == expected_mesh_names,
            "meshNodeTransformsApplied": metrics["meshNodeTransformsApplied"],
            "singleSemanticRoot": metrics["rootNodeCount"] == 1,
            "frontMetadata": metrics["rootExtras"].get("vmc_front") == "+Z glTF / -Y Blender",
            "anchorMetadata": "chair-seat anchor" in metrics["rootExtras"].get("vmc_pivot", ""),
            "unitRootScaleMetadata": metrics["rootExtras"].get("vmc_root_scale") == [1.0, 1.0, 1.0],
            "legacyScaleExplicitlyRejected": (
                metrics["rootExtras"].get("vmc_layout_transform_contract")
                == "reuse chairSeats position and rotation; ignore legacy seat-box scale"
            ),
            "statusMetadata": metrics["rootExtras"].get("vmc_status") == STATUS,
            "floorContactAtZeroAfterLayoutAnchor": close_enough(source["floorContactZ"], 0.0, 0.002),
            "heightPlausible": 1.20 <= source["heightFromFloor"] <= 1.28,
            "singleGeneratedTexture": metrics["images"] == 1,
            "textureWithinBudget": metrics["maxTextureEdgePx"] <= WOVEN_TEXTURE_SIZE,
            "meshoptPresent": (
                args.no_meshopt or "EXT_meshopt_compression" in metrics["extensionsUsed"]
            ),
        }
        records[asset["id"]] = {
            "lod": asset["lod"],
            "budgetTrianglesInclusive": asset["budgetTrianglesInclusive"],
            "source": source,
            "glb": metrics,
            "files": {
                "glb": glb_path.relative_to(repo_root).as_posix(),
                "manifest": manifest_path.relative_to(repo_root).as_posix(),
            },
            "projectedAt176Instances": {
                "triangles": metrics["triangles"] * CHAIR_INSTANCE_COUNT,
                "instancedDrawCalls": metrics["drawCalls"],
                "naiveDrawCallsWithoutInstancing": metrics["drawCalls"] * CHAIR_INSTANCE_COUNT,
            },
            "checks": checks,
        }

    lod_triangles = [records[asset["id"]]["glb"]["triangles"] for asset in ASSETS]
    preview_report = (
        {
            key: {
                "file": path.relative_to(repo_root).as_posix(),
                "sha256": sha256(path),
                "bytes": path.stat().st_size,
            }
            for key, path in preview_paths.items()
        }
        if preview_paths
        else None
    )
    report = {
        "schemaVersion": 1,
        "packageId": PACKAGE_ID,
        "status": STATUS,
        "generator": {
            "script": SCRIPT_PATH.relative_to(repo_root).as_posix(),
            "version": GENERATOR_VERSION,
            "blender": bpy.app.version_string,
        },
        "source": {
            "blend": source_path.relative_to(repo_root).as_posix(),
            "sha256": sha256(source_path),
        },
        "orientation": {
            "units": "metres",
            "blenderFront": "-Y (user side)",
            "gltfFront": "+Z (user side)",
            "runtimeAnchor": "chair seat anchor; 0.49 m above caster contact plane",
            "layoutCompatibility": (
                "Reuse each layout.chairSeats position and rotation directly, but set the "
                "complete-chair GLB root scale to [1,1,1]. Never apply the legacy seat-box "
                "scale [0.5,0.09,0.48]. Row rotation 0 faces local +Z; opposing row "
                "rotation PI remains opposite."
            ),
        },
        "referenceBoundary": {
            "restrictedEvidenceEmbedded": False,
            "manufacturerGeometryImportedByGenerator": False,
            "manufacturerTexturesImportedByGenerator": False,
            "brandingOrLogos": False,
            "caveat": (
                "Only general visual/proportional observations informed the generic DEMO brief; "
                "the generator has no dependency on private evidence and creates independent topology."
            ),
        },
        "dimensionsTargetMetres": {
            "seatAnchorHeight": SEAT_ANCHOR_HEIGHT_M,
            "nominalOverallHeight": NOMINAL_HEIGHT_M,
            "approximateOverallWidth": 0.724,
            "approximateOverallDepth": 0.724,
        },
        "materials": list(MATERIAL_NAMES),
        "previews": preview_report,
        "assets": records,
        "manifests": [path.relative_to(repo_root).as_posix() for path in manifest_paths],
        "packageChecks": {
            "allAssetChecksPass": all(
                all(record["checks"].values()) for record in records.values()
            ),
            "lodTrianglesStrictlyDecrease": lod_triangles[0] > lod_triangles[1] > lod_triangles[2],
            "lod0Within6000": lod_triangles[0] <= 6000,
            "lod1Within1800": lod_triangles[1] <= 1800,
            "lod2Within700": lod_triangles[2] <= 700,
            "completeReviewPreviewsForEveryLod": (
                args.skip_render or len(preview_paths) == len(ASSETS) * 8
            ),
            "distributionRemainsOffline": all(
                json.loads(path.read_text(encoding="utf-8"))["distribution"]["approved"] is False
                for path in manifest_paths
            ),
        },
        "integrationStatus": (
            "OFFLINE ONLY: no runtime, public, AssetRegistry or layout integration performed."
        ),
    }
    report["packageChecks"]["allPackageChecksPass"] = all(
        report["packageChecks"].values()
    )
    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    if not report["packageChecks"]["allPackageChecksPass"]:
        raise RuntimeError(
            "Chair package validation failed; inspect "
            f"{report_path.relative_to(repo_root)}"
        )
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
