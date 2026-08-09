#!/usr/bin/env python3
"""Generate the VMC modular workstation source, LODs, previews and manifests.

Run from the repository root:

    blender --background --factory-startup \
      --python blender/scripts/generate_workstation_modular.py

The geometry is original and procedural. Reference photographs are never read,
copied, embedded or exported by this script. Dimensions remain DEMO / NO
VERIFICADAS until an approved survey replaces the approximate proportions.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path
from typing import Any, Iterable

import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
DEFAULT_REPO_ROOT = SCRIPT_PATH.parents[2]
GENERATOR_VERSION = "1.1.0"
PACKAGE_ID = "VMC_WORKSTATION_MODULAR_01"
STATUS = "DEMO / NO VERIFICADO"

DESK_WIDTH_M = 1.60
DESK_DEPTH_M = 0.80
DESK_SURFACE_M = 0.75
DIVIDER_HEIGHT_M = 0.38

MONITOR_WIDTH_M = 0.8114
MONITOR_HEIGHT_M = 0.3607
MONITOR_ACTIVE_WIDTH_M = 0.79722
MONITOR_ACTIVE_HEIGHT_M = 0.33372
MONITOR_RADIUS_M = 1.8
MONITOR_SCREEN_CENTER_M = 0.270

ASSETS = (
    {
        "id": "VMC_DESK_1600_MODULAR_01_LOD0",
        "kind": "desk",
        "lod": 0,
        "budget": 10_000,
    },
    {
        "id": "VMC_DESK_1600_MODULAR_01_LOD1",
        "kind": "desk",
        "lod": 1,
        "budget": 10_000,
    },
    {
        "id": "VMC_MONITOR_CURVED_34_01_LOD0",
        "kind": "monitor",
        "lod": 0,
        "budget": 8_000,
    },
    {
        "id": "VMC_MONITOR_CURVED_34_01_LOD1",
        "kind": "monitor",
        "lod": 1,
        "budget": 8_000,
    },
    {
        "id": "VMC_MONITOR_CURVED_34_01_LOD2",
        "kind": "monitor",
        "lod": 2,
        "budget": 301,
        "maxTrianglesInclusive": 300,
        "expectedMeshes": 3,
        "expectedMaterials": 3,
    },
)


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=DEFAULT_REPO_ROOT)
    parser.add_argument("--skip-render", action="store_true")
    parser.add_argument(
        "--only-lod2",
        action="store_true",
        help="Generate the complete source blend but export/report only monitor LOD2.",
    )
    parser.add_argument(
        "--no-meshopt",
        action="store_true",
        help="Export uncompressed working GLBs for compatibility diagnosis.",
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

    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = "METERS"
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 800
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 15
    scene.render.film_transparent = False
    scene.render.use_file_extension = True
    scene.eevee.taa_render_samples = 128
    scene.eevee.shadow_ray_count = 4
    scene.eevee.shadow_pool_size = "1024"

    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    scene.view_settings.exposure = -0.45

    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes.get("Background")
    if background:
        background.inputs["Color"].default_value = (0.018, 0.022, 0.030, 1.0)
        background.inputs["Strength"].default_value = 0.22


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
    emission: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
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
        if emission is not None:
            emission_socket = material_input(bsdf, ("Emission Color", "Emission"))
            strength_socket = material_input(bsdf, ("Emission Strength",))
            if emission_socket:
                emission_socket.default_value = emission
            if strength_socket:
                strength_socket.default_value = emission_strength
    return material


def create_materials() -> dict[str, bpy.types.Material]:
    return {
        "desk_top": create_material(
            "MAT_DESK_LAMINATE_WARM_WHITE",
            (0.84, 0.82, 0.76, 1.0),
            metallic=0.0,
            roughness=0.36,
        ),
        "desk_frame": create_material(
            "MAT_DESK_FRAME_POWDER_WHITE",
            (0.72, 0.72, 0.69, 1.0),
            metallic=0.0,
            roughness=0.31,
        ),
        "divider": create_material(
            "MAT_DIVIDER_ACOUSTIC_BEIGE",
            (0.34, 0.29, 0.12, 1.0),
            metallic=0.0,
            roughness=0.88,
        ),
        "pedestal": create_material(
            "MAT_PEDESTAL_WARM_GREY",
            (0.61, 0.60, 0.56, 1.0),
            metallic=0.0,
            roughness=0.43,
        ),
        "metal": create_material(
            "MAT_HARDWARE_BRUSHED_METAL",
            (0.17, 0.19, 0.21, 1.0),
            metallic=0.82,
            roughness=0.25,
        ),
        "rubber": create_material(
            "MAT_HARDWARE_RUBBER_BLACK",
            (0.012, 0.014, 0.017, 1.0),
            metallic=0.0,
            roughness=0.72,
        ),
        "monitor_shell": create_material(
            "MAT_MONITOR_FRAME_BLACK_POLYMER",
            (0.008, 0.010, 0.014, 1.0),
            metallic=0.0,
            roughness=0.24,
        ),
        "monitor_screen": create_material(
            "MAT_MONITOR_SCREEN_DARK_BLUE",
            (0.002, 0.008, 0.022, 1.0),
            metallic=0.0,
            roughness=0.10,
            emission=(0.004, 0.055, 0.16, 1.0),
            emission_strength=1.25,
        ),
        "monitor_stand": create_material(
            "MAT_MONITOR_STAND_DARK_METAL",
            (0.055, 0.065, 0.075, 1.0),
            metallic=0.74,
            roughness=0.22,
        ),
        "indicator": create_material(
            "MAT_MONITOR_INDICATOR_CYAN",
            (0.0, 0.18, 0.22, 1.0),
            metallic=0.0,
            roughness=0.25,
            emission=(0.0, 0.52, 0.75, 1.0),
            emission_strength=3.0,
        ),
        "studio": create_material(
            "MAT_STUDIO_NEUTRAL",
            (0.11, 0.125, 0.15, 1.0),
            metallic=0.0,
            roughness=0.68,
        ),
        "clay": create_material(
            "MAT_CLAY_REVIEW",
            (0.46, 0.48, 0.50, 1.0),
            metallic=0.0,
            roughness=0.72,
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


def shade_by_angle(obj: bpy.types.Object, angle_degrees: float = 35.0) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_smooth_by_angle(
        angle=math.radians(angle_degrees),
        keep_sharp_edges=True,
    )


def add_bevel(obj: bpy.types.Object, width: float, segments: int) -> None:
    modifier = obj.modifiers.new(name="VMC_BEVEL", type="BEVEL")
    modifier.width = width
    modifier.segments = segments
    modifier.limit_method = "ANGLE"
    modifier.angle_limit = math.radians(30.0)
    modifier.harden_normals = True
    modifier.mark_sharp = True


def rounded_box(
    collection: bpy.types.Collection,
    name: str,
    dimensions: tuple[float, float, float],
    location: tuple[float, float, float],
    material: bpy.types.Material,
    *,
    bevel: float,
    bevel_segments: int,
    rotation_z: float = 0.0,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.name = f"{name}_MESH"
    obj.dimensions = dimensions
    obj.rotation_euler.z = rotation_z
    apply_transforms(obj)
    move_to_collection(obj, collection)
    assign_material(obj, material)
    if bevel > 0.0:
        add_bevel(obj, bevel, bevel_segments)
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
    shade_by_angle(obj, 40.0)
    return obj


def sphere(
    collection: bpy.types.Collection,
    name: str,
    *,
    radius: float,
    segments: int,
    rings: int,
    location: tuple[float, float, float],
    material: bpy.types.Material,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=segments,
        ring_count=rings,
        radius=radius,
        location=location,
    )
    obj = bpy.context.active_object
    obj.name = name
    obj.data.name = f"{name}_MESH"
    apply_transforms(obj)
    move_to_collection(obj, collection)
    assign_material(obj, material)
    shade_by_angle(obj, 60.0)
    return obj


def root_empty(collection: bpy.types.Collection, asset: dict[str, Any]) -> bpy.types.Object:
    root = bpy.data.objects.new(f"{asset['id']}_ROOT", None)
    collection.objects.link(root)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.12
    root["vmc_status"] = STATUS
    root["vmc_units"] = "metres"
    root["vmc_lod"] = int(asset["lod"])
    root["vmc_front"] = "+Z glTF / -Y Blender"
    root["vmc_pivot"] = (
        "floor-centre of 1600x800 footprint"
        if asset["kind"] == "desk"
        else "desk-contact centre of stand base"
    )
    return root


def parent_meshes(collection: bpy.types.Collection, root: bpy.types.Object) -> None:
    for obj in list(collection.objects):
        if obj == root or obj.type != "MESH":
            continue
        world = obj.matrix_world.copy()
        obj.parent = root
        obj.matrix_world = world


def apply_all_modifiers(obj: bpy.types.Object) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for modifier in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=modifier.name)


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
        material_name = obj.data.materials[0].name if obj.data.materials else "NO_MATERIAL"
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


def bar_between_xy(
    collection: bpy.types.Collection,
    name: str,
    start: tuple[float, float],
    end: tuple[float, float],
    z: float,
    width: float,
    height: float,
    material: bpy.types.Material,
    *,
    bevel: float,
    bevel_segments: int,
) -> bpy.types.Object:
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    length = math.hypot(dx, dy)
    return rounded_box(
        collection,
        name,
        (length, width, height),
        ((start[0] + end[0]) * 0.5, (start[1] + end[1]) * 0.5, z),
        material,
        bevel=bevel,
        bevel_segments=bevel_segments,
        rotation_z=math.atan2(dy, dx),
    )


def build_desk(
    asset: dict[str, Any],
    collection: bpy.types.Collection,
    materials: dict[str, bpy.types.Material],
) -> bpy.types.Object:
    asset_id = asset["id"]
    lod = int(asset["lod"])
    segments = 3 if lod == 0 else 1
    root = root_empty(collection, asset)

    rounded_box(
        collection,
        f"{asset_id}_TOP",
        (DESK_WIDTH_M, DESK_DEPTH_M, 0.032),
        (0.0, 0.0, DESK_SURFACE_M - 0.016),
        materials["desk_top"],
        bevel=0.014 if lod == 0 else 0.008,
        bevel_segments=segments,
    )
    rounded_box(
        collection,
        f"{asset_id}_DIVIDER",
        (1.52, 0.036, DIVIDER_HEIGHT_M),
        (0.0, 0.366, 0.97),
        materials["divider"],
        bevel=0.018 if lod == 0 else 0.008,
        bevel_segments=segments,
    )

    post_x = 0.735
    post_y = 0.335
    for x_index, x in enumerate((-post_x, post_x)):
        for y_index, y in enumerate((-post_y, post_y)):
            rounded_box(
                collection,
                f"{asset_id}_FRAME_POST_{x_index}_{y_index}",
                (0.044, 0.044, 0.704),
                (x, y, 0.352),
                materials["desk_frame"],
                bevel=0.006,
                bevel_segments=segments,
            )
        for rail_index, z in enumerate((0.045, 0.690)):
            rounded_box(
                collection,
                f"{asset_id}_FRAME_END_RAIL_{x_index}_{rail_index}",
                (0.044, 0.714, 0.044),
                (x, 0.0, z),
                materials["desk_frame"],
                bevel=0.006,
                bevel_segments=segments,
            )
    rounded_box(
        collection,
        f"{asset_id}_FRAME_REAR_RAIL",
        (1.47, 0.044, 0.044),
        (0.0, 0.335, 0.690),
        materials["desk_frame"],
        bevel=0.006,
        bevel_segments=segments,
    )

    rounded_box(
        collection,
        f"{asset_id}_PEDESTAL_BODY",
        (0.40, 0.55, 0.56),
        (-0.49, 0.02, 0.31),
        materials["pedestal"],
        bevel=0.012 if lod == 0 else 0.006,
        bevel_segments=segments,
    )
    for drawer in range(3):
        rounded_box(
            collection,
            f"{asset_id}_DRAWER_{drawer + 1}",
            (0.354, 0.018, 0.158),
            (-0.49, -0.264, 0.145 + drawer * 0.180),
            materials["pedestal"],
            bevel=0.006 if lod == 0 else 0.003,
            bevel_segments=segments,
        )
        if lod == 0:
            rounded_box(
                collection,
                f"{asset_id}_HANDLE_{drawer + 1}",
                (0.110, 0.018, 0.010),
                (-0.49, -0.279, 0.190 + drawer * 0.180),
                materials["metal"],
                bevel=0.004,
                bevel_segments=2,
            )

    foot_positions = (
        (-post_x, -post_y),
        (-post_x, post_y),
        (post_x, -post_y),
        (post_x, post_y),
    )
    if lod == 0:
        for foot_index, (x, y) in enumerate(foot_positions):
            rounded_box(
                collection,
                f"{asset_id}_FOOT_{foot_index + 1}",
                (0.054, 0.054, 0.012),
                (x, y, 0.006),
                materials["rubber"],
                bevel=0.005,
                bevel_segments=2,
            )
        cylinder(
            collection,
            f"{asset_id}_CABLE_GROMMET",
            radius=0.032,
            depth=0.006,
            vertices=24,
            location=(0.56, 0.27, DESK_SURFACE_M + 0.003),
            axis=(0.0, 0.0, 1.0),
            material=materials["rubber"],
        )

    parent_meshes(collection, root)
    consolidate_by_material(collection, root, asset_id)
    return root


def curved_y(x: float, radius: float) -> float:
    return math.sqrt(radius * radius - x * x) - radius


def add_planar_uv(mesh: bpy.types.Mesh, width: float, height: float) -> None:
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for polygon in mesh.polygons:
        for loop_index in polygon.loop_indices:
            vertex_index = mesh.loops[loop_index].vertex_index
            co = mesh.vertices[vertex_index].co
            uv_layer.data[loop_index].uv = (
                min(1.0, max(0.0, co.x / width + 0.5)),
                min(1.0, max(0.0, co.z / height + 0.5)),
            )


def curved_shell(
    collection: bpy.types.Collection,
    name: str,
    *,
    width: float,
    height: float,
    depth: float,
    center_z: float,
    radius: float,
    segments: int,
    material: bpy.types.Material,
) -> bpy.types.Object:
    vertices: list[tuple[float, float, float]] = []
    faces: list[tuple[int, ...]] = []
    for segment in range(segments + 1):
        x = -width * 0.5 + width * segment / segments
        front_y = curved_y(x, radius)
        vertices.extend(
            (
                (x, front_y, center_z - height * 0.5),
                (x, front_y, center_z + height * 0.5),
                (x, front_y + depth, center_z - height * 0.5),
                (x, front_y + depth, center_z + height * 0.5),
            )
        )

    for segment in range(segments):
        current = segment * 4
        following = current + 4
        faces.extend(
            (
                (current, following, following + 1, current + 1),
                (current + 2, current + 3, following + 3, following + 2),
                (current, current + 2, following + 2, following),
                (current + 1, following + 1, following + 3, current + 3),
            )
        )
    last = segments * 4
    faces.extend(((0, 1, 3, 2), (last, last + 2, last + 3, last + 1)))

    mesh = bpy.data.meshes.new(f"{name}_MESH")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    add_planar_uv(mesh, width, height)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    assign_material(obj, material)
    shade_by_angle(obj, 24.0)
    return obj


def curved_screen(
    collection: bpy.types.Collection,
    name: str,
    *,
    width: float,
    height: float,
    center_z: float,
    radius: float,
    segments: int,
    material: bpy.types.Material,
) -> bpy.types.Object:
    vertices: list[tuple[float, float, float]] = []
    faces: list[tuple[int, ...]] = []
    for segment in range(segments + 1):
        u = segment / segments
        x = (u - 0.5) * width
        y = curved_y(x, radius) - 0.002
        vertices.extend(
            (
                (x, y, center_z - height * 0.5),
                (x, y, center_z + height * 0.5),
            )
        )
    for segment in range(segments):
        lower = segment * 2
        faces.append((lower, lower + 2, lower + 3, lower + 1))

    mesh = bpy.data.meshes.new(f"{name}_MESH")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for polygon in mesh.polygons:
        for loop_index in polygon.loop_indices:
            vertex_index = mesh.loops[loop_index].vertex_index
            column = vertex_index // 2
            is_top = vertex_index % 2
            uv_layer.data[loop_index].uv = (column / segments, float(is_top))
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    assign_material(obj, material)
    shade_by_angle(obj, 16.0)
    return obj


def build_monitor(
    asset: dict[str, Any],
    collection: bpy.types.Collection,
    materials: dict[str, bpy.types.Material],
) -> bpy.types.Object:
    asset_id = asset["id"]
    lod = int(asset["lod"])
    if lod == 0:
        curve_segments = 32
        bevel_segments = 3
        radial_segments = 24
        plate_bevel = 0.010
        structural_bevel = 0.014
        base_bevel = 0.008
    elif lod == 1:
        curve_segments = 10
        bevel_segments = 1
        radial_segments = 12
        plate_bevel = 0.004
        structural_bevel = 0.006
        base_bevel = 0.004
    else:
        # Full-floor LOD: retain the exact outer chords, screen curve, V-base
        # and semantic materials while removing sub-pixel bevel topology.
        curve_segments = 8
        bevel_segments = 1
        radial_segments = 8
        plate_bevel = 0.0
        structural_bevel = 0.0
        base_bevel = 0.0
    base_front_y = -0.0921194719 if lod == 2 else -0.095
    root = root_empty(collection, asset)

    curved_shell(
        collection,
        f"{asset_id}_SHELL",
        width=MONITOR_WIDTH_M,
        height=MONITOR_HEIGHT_M,
        depth=0.034,
        center_z=MONITOR_SCREEN_CENTER_M,
        radius=MONITOR_RADIUS_M,
        segments=curve_segments,
        material=materials["monitor_shell"],
    )
    curved_screen(
        collection,
        f"{asset_id}_SCREEN",
        width=MONITOR_ACTIVE_WIDTH_M,
        height=MONITOR_ACTIVE_HEIGHT_M,
        center_z=MONITOR_SCREEN_CENTER_M,
        radius=MONITOR_RADIUS_M,
        segments=curve_segments,
        material=materials["monitor_screen"],
    )
    cylinder(
        collection,
        f"{asset_id}_REAR_HUB",
        radius=0.086,
        depth=0.045,
        vertices=radial_segments,
        location=(0.0, 0.055, MONITOR_SCREEN_CENTER_M),
        axis=(0.0, 1.0, 0.0),
        material=materials["monitor_shell"],
    )
    rounded_box(
        collection,
        f"{asset_id}_VESA_PLATE",
        (0.120, 0.012, 0.120),
        (0.0, 0.041, MONITOR_SCREEN_CENTER_M),
        materials["monitor_shell"],
        bevel=plate_bevel,
        bevel_segments=bevel_segments,
    )

    rounded_box(
        collection,
        f"{asset_id}_STAND_STEM",
        (0.052, 0.050, 0.205),
        (0.0, 0.055, 0.126),
        materials["monitor_stand"],
        bevel=structural_bevel,
        bevel_segments=bevel_segments,
    )
    rounded_box(
        collection,
        f"{asset_id}_STAND_NECK",
        (0.115, 0.042, 0.060),
        (0.0, 0.052, 0.226),
        materials["monitor_stand"],
        bevel=structural_bevel,
        bevel_segments=bevel_segments,
    )
    bar_between_xy(
        collection,
        f"{asset_id}_BASE_LEFT",
        (0.0, 0.052),
        (-0.155, base_front_y),
        0.013,
        0.038,
        0.022,
        materials["monitor_stand"],
        bevel=base_bevel,
        bevel_segments=bevel_segments,
    )
    bar_between_xy(
        collection,
        f"{asset_id}_BASE_RIGHT",
        (0.0, 0.052),
        (0.155, base_front_y),
        0.013,
        0.038,
        0.022,
        materials["monitor_stand"],
        bevel=base_bevel,
        bevel_segments=bevel_segments,
    )
    rounded_box(
        collection,
        f"{asset_id}_BASE_REAR",
        (0.120, 0.045, 0.022),
        (0.0, 0.055, 0.013),
        materials["monitor_stand"],
        bevel=base_bevel,
        bevel_segments=bevel_segments,
    )

    if lod == 0:
        led_x = 0.351
        sphere(
            collection,
            f"{asset_id}_POWER_INDICATOR",
            radius=0.0032,
            segments=12,
            rings=6,
            location=(
                led_x,
                curved_y(led_x, MONITOR_RADIUS_M) - 0.004,
                MONITOR_SCREEN_CENTER_M - MONITOR_ACTIVE_HEIGHT_M * 0.5 + 0.010,
            ),
            material=materials["indicator"],
        )

    parent_meshes(collection, root)
    consolidate_by_material(collection, root, asset_id)
    return root


def collection_meshes(collection: bpy.types.Collection) -> list[bpy.types.Object]:
    return [obj for obj in collection.all_objects if obj.type == "MESH"]


def component_metrics(collection: bpy.types.Collection) -> dict[str, Any]:
    depsgraph = bpy.context.evaluated_depsgraph_get()
    triangle_count = 0
    vertices_count = 0
    minimum = Vector((math.inf, math.inf, math.inf))
    maximum = Vector((-math.inf, -math.inf, -math.inf))
    materials: set[str] = set()
    transforms_applied = True
    screen_normal = Vector((0.0, 0.0, 0.0))

    for obj in collection_meshes(collection):
        transforms_applied &= all(abs(scale - 1.0) < 1e-6 for scale in obj.scale)
        transforms_applied &= all(abs(angle) < 1e-6 for angle in obj.rotation_euler)
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        mesh.calc_loop_triangles()
        triangle_count += len(mesh.loop_triangles)
        vertices_count += len(mesh.vertices)
        for vertex in mesh.vertices:
            world = evaluated.matrix_world @ vertex.co
            minimum.x = min(minimum.x, world.x)
            minimum.y = min(minimum.y, world.y)
            minimum.z = min(minimum.z, world.z)
            maximum.x = max(maximum.x, world.x)
            maximum.y = max(maximum.y, world.y)
            maximum.z = max(maximum.z, world.z)
        evaluated.to_mesh_clear()
        materials.update(material.name for material in obj.data.materials if material)
        if any(
            material and material.name == "MAT_MONITOR_SCREEN_DARK_BLUE"
            for material in obj.data.materials
        ):
            for polygon in obj.data.polygons:
                screen_normal += polygon.normal * polygon.area

    dimensions = maximum - minimum
    metrics = {
        "triangles": triangle_count,
        "vertices": vertices_count,
        "meshObjects": len(collection_meshes(collection)),
        "materials": sorted(materials),
        "transformsApplied": transforms_applied,
        "boundsBlender": {
            "min": [round(value, 6) for value in minimum],
            "max": [round(value, 6) for value in maximum],
            "dimensions": [round(value, 6) for value in dimensions],
        },
    }
    if screen_normal.length > 0.0:
        screen_normal.normalize()
        metrics["screenAverageNormalBlender"] = [
            round(value, 6) for value in screen_normal
        ]
        metrics["screenFacesUserBlender"] = screen_normal.y < -0.95
    return metrics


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
        use_selection=True,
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
            "Original procedural VMC Spatial Studio asset; DEMO / NO VERIFICADO"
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
    while offset < len(data):
        chunk_length, chunk_type = struct.unpack_from("<II", data, offset)
        start = offset + 8
        end = start + chunk_length
        if end > len(data):
            raise ValueError(f"Truncated GLB chunk: {path}")
        if chunk_type == 0x4E4F534A and document is None:
            document = json.loads(data[start:end].rstrip(b"\x00 \t\r\n"))
        offset = end
    if document is None:
        raise ValueError(f"Missing JSON chunk: {path}")

    accessors = document.get("accessors", [])
    meshes = document.get("meshes", [])
    nodes = document.get("nodes", [])
    scene = document.get("scenes", [])[document.get("scene", 0)]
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
                    position_accessor = accessors[position_index]
                    accessor_min = position_accessor.get("min")
                    accessor_max = position_accessor.get("max")
                    if accessor_min and accessor_max:
                        for axis in range(3):
                            bounds_min[axis] = min(bounds_min[axis], accessor_min[axis])
                            bounds_max[axis] = max(bounds_max[axis], accessor_max[axis])
                accessor_index = primitive.get("indices")
                if accessor_index is None:
                    accessor_index = primitive.get("attributes", {}).get("POSITION")
                count = accessors[accessor_index].get("count", 0)
                mode = primitive.get("mode", 4)
                if mode == 4:
                    triangles += count // 3
                elif mode in (5, 6):
                    triangles += max(0, count - 2)
        for child in node.get("children", []):
            visit(child)

    for node_index in scene.get("nodes", []):
        visit(node_index)

    transforms_applied = all(
        "translation" not in node and "scale" not in node and "rotation" not in node
        for node in nodes
        if isinstance(node.get("mesh"), int)
    )
    root_nodes = [
        node
        for node in nodes
        if isinstance(node.get("name"), str) and node["name"].endswith("_ROOT")
    ]
    root_extras = root_nodes[0].get("extras", {}) if len(root_nodes) == 1 else {}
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
        "maxTextureEdgePx": 0,
        "extensionsUsed": sorted(document.get("extensionsUsed", [])),
        "extensionsRequired": sorted(document.get("extensionsRequired", [])),
        "meshNodeTransformsApplied": transforms_applied,
        "rootNodeCount": len(root_nodes),
        "rootExtras": root_extras,
        "boundsGltf": {
            "min": [round(value, 6) for value in bounds_min],
            "max": [round(value, 6) for value in bounds_max],
            "dimensions": [
                round(bounds_max[axis] - bounds_min[axis], 6) for axis in range(3)
            ],
        },
        "generator": document.get("asset", {}).get("generator"),
        "copyright": document.get("asset", {}).get("copyright"),
    }


def write_manifest(
    repo_root: Path,
    manifest_dir: Path,
    source_path: Path,
    glb_path: Path,
    asset: dict[str, Any],
    glb_metrics: dict[str, Any],
) -> Path:
    path = manifest_dir / f"{asset['id']}.json"
    existing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    generated_files = [
        source_path.relative_to(repo_root).as_posix(),
        SCRIPT_PATH.relative_to(repo_root).as_posix(),
        glb_path.relative_to(repo_root).as_posix(),
    ]
    distribution = {
        "approved": False,
        "approvedBy": None,
        "approvedAt": None,
    }
    if existing and existing.get("distribution", {}).get("approved") is True:
        previous_hash = existing.get("technical", {}).get("sha256")
        if previous_hash != glb_metrics["sha256"]:
            raise RuntimeError(
                f"Refusing to overwrite approved manifest {path.name}: GLB hash changed"
            )
        distribution = existing["distribution"]
        for existing_file in existing.get("source", {}).get("files", []):
            if existing_file not in generated_files:
                generated_files.append(existing_file)

    modifications = [
        "Original procedural Blender geometry authored at 1 unit = 1 metre.",
        "Approximate observable proportions only; classified DEMO / NO VERIFICADO.",
        "Semantic PBR materials; no photographic or external texture embedded.",
        f"LOD {asset['lod']} consolidated by material and exported with applied transforms.",
        "Meshopt compression enabled for the working GLB when supported by the exporter.",
    ]
    if asset["id"] == "VMC_MONITOR_CURVED_34_01_LOD2":
        modifications.append(
            "Full-floor LOD retains frame, screen and stand while targeting <=300 triangles."
        )

    manifest = {
        "$schema": "./asset-manifest.schema.json",
        "schemaVersion": 1,
        "id": asset["id"],
        "source": {
            "author": "VMC Spatial Studio; original procedural asset",
            "url": None,
            "acquiredAt": None,
            "files": generated_files,
            "modifications": modifications,
        },
        "license": {
            "status": "verified",
            "spdx": "LicenseRef-VMC-Project-Original",
            "url": None,
            "attribution": "VMC Spatial Studio; original procedural asset.",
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


def duplicate_hierarchy(
    source_collection: bpy.types.Collection,
    target_collection: bpy.types.Collection,
    *,
    root_offset: tuple[float, float, float],
) -> list[bpy.types.Object]:
    originals = list(source_collection.all_objects)
    copies: dict[bpy.types.Object, bpy.types.Object] = {}
    for original in originals:
        duplicate = original.copy()
        duplicate.name = f"PREVIEW_{original.name}"
        if original.data is not None:
            duplicate.data = original.data
        target_collection.objects.link(duplicate)
        copies[original] = duplicate
    for original, duplicate in copies.items():
        duplicate.parent = copies.get(original.parent)
        duplicate.matrix_parent_inverse = original.matrix_parent_inverse.copy()
        duplicate.matrix_basis = original.matrix_basis.copy()
    roots = [duplicate for original, duplicate in copies.items() if original.parent is None]
    for root in roots:
        root.location += Vector(root_offset)
    return list(copies.values())


def look_at(obj: bpy.types.Object, target: tuple[float, float, float]) -> None:
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def setup_preview_scene(
    collections: dict[str, bpy.types.Collection],
    materials: dict[str, bpy.types.Material],
) -> tuple[
    bpy.types.Collection,
    bpy.types.Collection,
    bpy.types.Collection,
    bpy.types.Object,
    bpy.types.Object,
]:
    preview = create_collection(f"{PACKAGE_ID}_PREVIEW")
    monitor_review = create_collection("VMC_MONITOR_CURVED_34_01_REVIEW")
    monitor_lod2_review = create_collection("VMC_MONITOR_CURVED_34_01_LOD2_REVIEW")
    studio = create_collection(f"{PACKAGE_ID}_STUDIO")
    for collection in collections.values():
        collection.hide_render = True
        collection.hide_viewport = True

    duplicate_hierarchy(
        collections["VMC_DESK_1600_MODULAR_01_LOD0"],
        preview,
        root_offset=(0.0, 0.0, 0.0),
    )
    duplicate_hierarchy(
        collections["VMC_MONITOR_CURVED_34_01_LOD0"],
        preview,
        root_offset=(0.0, 0.095, DESK_SURFACE_M),
    )
    duplicate_hierarchy(
        collections["VMC_MONITOR_CURVED_34_01_LOD0"],
        monitor_review,
        root_offset=(0.0, 0.0, 0.0),
    )
    monitor_review.hide_render = True
    monitor_review.hide_viewport = True
    duplicate_hierarchy(
        collections["VMC_MONITOR_CURVED_34_01_LOD2"],
        monitor_lod2_review,
        root_offset=(0.0, 0.0, 0.0),
    )
    monitor_lod2_review.hide_render = True
    monitor_lod2_review.hide_viewport = True

    rounded_box(
        studio,
        f"{PACKAGE_ID}_STUDIO_FLOOR",
        (10.0, 10.0, 0.04),
        (0.0, 0.0, -0.020),
        materials["studio"],
        bevel=0.0,
        bevel_segments=1,
    )
    rounded_box(
        studio,
        f"{PACKAGE_ID}_STUDIO_BACKDROP",
        (20.0, 0.04, 3.0),
        (0.0, 1.90, 1.480),
        materials["studio"],
        bevel=0.0,
        bevel_segments=1,
    )

    camera_data = bpy.data.cameras.new(f"{PACKAGE_ID}_CAMERA")
    camera_data.lens = 54.0
    camera_data.sensor_width = 36.0
    camera = bpy.data.objects.new(f"{PACKAGE_ID}_CAMERA", camera_data)
    studio.objects.link(camera)
    camera.location = (2.35, -2.85, 1.72)
    look_at(camera, (0.0, 0.04, 0.64))
    bpy.context.scene.camera = camera

    focus = bpy.data.objects.new(f"{PACKAGE_ID}_FOCUS", None)
    studio.objects.link(focus)
    focus.location = (0.0, 0.04, 0.66)
    camera_data.dof.use_dof = True
    camera_data.dof.focus_object = focus
    camera_data.dof.aperture_fstop = 5.6

    lights = (
        ("KEY", "AREA", (1.8, -2.1, 3.2), 720.0, 2.2, (0.0, 0.0, 0.65)),
        ("FILL", "AREA", (-2.2, -1.0, 1.8), 350.0, 2.4, (0.0, 0.0, 0.65)),
        ("RIM", "AREA", (0.8, 1.3, 2.6), 600.0, 1.8, (0.0, 0.1, 0.85)),
    )
    for suffix, light_type, location, energy, size, target in lights:
        light_data = bpy.data.lights.new(f"{PACKAGE_ID}_{suffix}", type=light_type)
        light_data.energy = energy
        light_data.shape = "DISK"
        light_data.size = size
        light = bpy.data.objects.new(f"{PACKAGE_ID}_{suffix}", light_data)
        studio.objects.link(light)
        light.location = location
        look_at(light, target)

    return preview, monitor_review, monitor_lod2_review, camera, focus


def render_previews(
    preview_collection: bpy.types.Collection,
    monitor_review_collection: bpy.types.Collection,
    camera: bpy.types.Object,
    focus: bpy.types.Object,
    preview_dir: Path,
    clay_material: bpy.types.Material,
) -> tuple[Path, Path, Path, Path]:
    scene = bpy.context.scene
    pbr_path = preview_dir / f"{PACKAGE_ID}_PBR.png"
    clay_path = preview_dir / f"{PACKAGE_ID}_CLAY.png"
    monitor_front_path = preview_dir / "VMC_MONITOR_CURVED_34_01_FRONT.png"
    monitor_rear_path = preview_dir / "VMC_MONITOR_CURVED_34_01_REAR.png"

    scene.render.filepath = str(pbr_path)
    bpy.ops.render.render(write_still=True)

    original_materials: dict[bpy.types.Mesh, list[bpy.types.Material]] = {}
    for obj in collection_meshes(preview_collection):
        mesh = obj.data
        if mesh in original_materials:
            continue
        original_materials[mesh] = list(mesh.materials)
        mesh.materials.clear()
        mesh.materials.append(clay_material)

    scene.render.filepath = str(clay_path)
    bpy.ops.render.render(write_still=True)

    for mesh, assigned in original_materials.items():
        mesh.materials.clear()
        for material in assigned:
            mesh.materials.append(material)

    hero_camera_matrix = camera.matrix_world.copy()
    hero_focus_location = focus.location.copy()
    preview_collection.hide_render = True
    preview_collection.hide_viewport = True
    monitor_review_collection.hide_render = False
    monitor_review_collection.hide_viewport = False

    focus.location = (0.0, 0.0, MONITOR_SCREEN_CENTER_M)
    camera.location = (0.82, -1.34, 0.56)
    camera.data.lens = 68.0
    look_at(camera, tuple(focus.location))
    scene.render.filepath = str(monitor_front_path)
    bpy.ops.render.render(write_still=True)

    camera.location = (0.82, 1.34, 0.56)
    look_at(camera, tuple(focus.location))
    scene.render.filepath = str(monitor_rear_path)
    bpy.ops.render.render(write_still=True)

    camera.matrix_world = hero_camera_matrix
    camera.data.lens = 54.0
    focus.location = hero_focus_location
    preview_collection.hide_render = False
    preview_collection.hide_viewport = False
    monitor_review_collection.hide_render = True
    monitor_review_collection.hide_viewport = True
    return pbr_path, clay_path, monitor_front_path, monitor_rear_path


def render_lod2_previews(
    lod2_collection: bpy.types.Collection,
    hidden_collections: Iterable[bpy.types.Collection],
    camera: bpy.types.Object,
    focus: bpy.types.Object,
    preview_dir: Path,
    clay_material: bpy.types.Material,
) -> tuple[Path, Path, Path]:
    scene = bpy.context.scene
    front_path = preview_dir / "VMC_MONITOR_CURVED_34_01_LOD2_FRONT.png"
    rear_path = preview_dir / "VMC_MONITOR_CURVED_34_01_LOD2_REAR.png"
    clay_path = preview_dir / "VMC_MONITOR_CURVED_34_01_LOD2_CLAY.png"
    camera_matrix = camera.matrix_world.copy()
    camera_lens = camera.data.lens
    focus_location = focus.location.copy()

    for collection in hidden_collections:
        collection.hide_render = True
        collection.hide_viewport = True
    lod2_collection.hide_render = False
    lod2_collection.hide_viewport = False

    focus.location = (0.0, 0.0, MONITOR_SCREEN_CENTER_M)
    camera.data.lens = 68.0
    camera.location = (0.82, -1.34, 0.56)
    look_at(camera, tuple(focus.location))
    scene.render.filepath = str(front_path)
    bpy.ops.render.render(write_still=True)

    camera.location = (0.82, 1.34, 0.56)
    look_at(camera, tuple(focus.location))
    scene.render.filepath = str(rear_path)
    bpy.ops.render.render(write_still=True)

    original_materials: dict[bpy.types.Mesh, list[bpy.types.Material]] = {}
    for obj in collection_meshes(lod2_collection):
        mesh = obj.data
        if mesh in original_materials:
            continue
        original_materials[mesh] = list(mesh.materials)
        mesh.materials.clear()
        mesh.materials.append(clay_material)
    camera.location = (0.82, -1.34, 0.56)
    look_at(camera, tuple(focus.location))
    scene.render.filepath = str(clay_path)
    bpy.ops.render.render(write_still=True)
    for mesh, assigned in original_materials.items():
        mesh.materials.clear()
        for material in assigned:
            mesh.materials.append(material)

    lod2_collection.hide_render = True
    lod2_collection.hide_viewport = True
    camera.matrix_world = camera_matrix
    camera.data.lens = camera_lens
    focus.location = focus_location
    return front_path, rear_path, clay_path


def save_source(source_path: Path) -> None:
    bpy.context.scene["vmc_package"] = PACKAGE_ID
    bpy.context.scene["vmc_status"] = STATUS
    bpy.context.scene["vmc_generator"] = SCRIPT_PATH.name
    bpy.context.scene["vmc_generator_version"] = GENERATOR_VERSION
    bpy.context.scene["vmc_units"] = "1 Blender unit = 1 metre"
    bpy.ops.wm.save_as_mainfile(filepath=str(source_path), check_existing=False)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def bounds_match(left: dict[str, Any], right: dict[str, Any], tolerance: float = 1e-5) -> bool:
    return all(
        abs(left[key][axis] - right[key][axis]) <= tolerance
        for key in ("min", "max", "dimensions")
        for axis in range(3)
    )


def main() -> None:
    args = parse_args()
    repo_root = args.repo_root.resolve()
    paths = ensure_directories(repo_root)
    source_path = paths["source"] / f"{PACKAGE_ID}.blend"
    report_path = paths["exports"] / (
        "VMC_MONITOR_CURVED_34_01_LOD2_validation.json"
        if args.only_lod2
        else f"{PACKAGE_ID}_validation.json"
    )
    target_assets = tuple(
        asset
        for asset in ASSETS
        if not args.only_lod2 or asset["id"] == "VMC_MONITOR_CURVED_34_01_LOD2"
    )

    reset_scene()
    materials = create_materials()
    collections: dict[str, bpy.types.Collection] = {}
    source_metrics: dict[str, dict[str, Any]] = {}

    for asset in ASSETS:
        collection = create_collection(asset["id"])
        collections[asset["id"]] = collection
        if asset["kind"] == "desk":
            build_desk(asset, collection, materials)
        else:
            build_monitor(asset, collection, materials)
        source_metrics[asset["id"]] = component_metrics(collection)

    (
        preview_collection,
        monitor_review_collection,
        monitor_lod2_review_collection,
        camera,
        focus,
    ) = setup_preview_scene(collections, materials)
    pbr_path: Path | None = None
    clay_path: Path | None = None
    monitor_front_path: Path | None = None
    monitor_rear_path: Path | None = None
    monitor_lod2_front_path: Path | None = None
    monitor_lod2_rear_path: Path | None = None
    monitor_lod2_clay_path: Path | None = None
    if not args.skip_render:
        if not args.only_lod2:
            pbr_path, clay_path, monitor_front_path, monitor_rear_path = render_previews(
                preview_collection,
                monitor_review_collection,
                camera,
                focus,
                paths["previews"],
                materials["clay"],
            )
        (
            monitor_lod2_front_path,
            monitor_lod2_rear_path,
            monitor_lod2_clay_path,
        ) = render_lod2_previews(
            monitor_lod2_review_collection,
            (preview_collection, monitor_review_collection),
            camera,
            focus,
            paths["previews"],
            materials["clay"],
        )
    save_source(source_path)

    export_records: dict[str, dict[str, Any]] = {}
    manifest_paths: list[Path] = []
    for asset in target_assets:
        glb_path = paths["exports"] / f"{asset['id']}.working.glb"
        export_glb(
            collections[asset["id"]],
            glb_path,
            meshopt=not args.no_meshopt,
        )
        glb_metrics = parse_glb(glb_path)
        manifest_path = write_manifest(
            repo_root,
            paths["manifests"],
            source_path,
            glb_path,
            asset,
            glb_metrics,
        )
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest_paths.append(manifest_path)
        max_triangles = int(asset.get("maxTrianglesInclusive", asset["budget"] - 1))
        checks = {
            "triangleBudget": glb_metrics["triangles"] <= max_triangles,
            "sourceAndExportTrianglesMatch": (
                source_metrics[asset["id"]]["triangles"] == glb_metrics["triangles"]
            ),
            "noEmbeddedImages": glb_metrics["images"] == 0,
            "meshNodeTransformsApplied": glb_metrics["meshNodeTransformsApplied"],
            "meshoptPresent": (
                args.no_meshopt
                or "EXT_meshopt_compression" in glb_metrics["extensionsUsed"]
            ),
            "singleSemanticRoot": glb_metrics["rootNodeCount"] == 1,
            "frontMetadata": (
                glb_metrics["rootExtras"].get("vmc_front")
                == "+Z glTF / -Y Blender"
            ),
            "pivotMetadata": (
                glb_metrics["rootExtras"].get("vmc_pivot")
                == (
                    "floor-centre of 1600x800 footprint"
                    if asset["kind"] == "desk"
                    else "desk-contact centre of stand base"
                )
            ),
            "monitorScreenFacesUser": (
                asset["kind"] != "monitor"
                or source_metrics[asset["id"]].get("screenFacesUserBlender") is True
            ),
        }
        if asset["id"] == "VMC_MONITOR_CURVED_34_01_LOD2":
            reference_source = source_metrics["VMC_MONITOR_CURVED_34_01_LOD1"]
            reference_glb = parse_glb(
                paths["exports"] / "VMC_MONITOR_CURVED_34_01_LOD1.working.glb"
            )
            expected_materials = sorted(
                (
                    "MAT_MONITOR_FRAME_BLACK_POLYMER",
                    "MAT_MONITOR_SCREEN_DARK_BLUE",
                    "MAT_MONITOR_STAND_DARK_METAL",
                )
            )
            expected_mesh_nodes = sorted(
                (
                    "VMC_MONITOR_CURVED_34_01_LOD2_MONITOR_FRAME_BLACK_POLYMER",
                    "VMC_MONITOR_CURVED_34_01_LOD2_MONITOR_SCREEN_DARK_BLUE",
                    "VMC_MONITOR_CURVED_34_01_LOD2_MONITOR_STAND_DARK_METAL",
                )
            )
            checks.update(
                {
                    "exactlyThreeMeshes": (
                        source_metrics[asset["id"]]["meshObjects"]
                        == asset["expectedMeshes"]
                        == glb_metrics["meshes"]
                        == glb_metrics["drawCalls"]
                    ),
                    "exactlyThreeSemanticMaterials": (
                        glb_metrics["materials"] == expected_materials
                        and len(glb_metrics["materials"])
                        == asset["expectedMaterials"]
                    ),
                    "exactSemanticMeshNames": (
                        glb_metrics["meshNodeNames"] == expected_mesh_nodes
                    ),
                    "sameBlenderBoundsAsLod1": bounds_match(
                        source_metrics[asset["id"]]["boundsBlender"],
                        reference_source["boundsBlender"],
                    ),
                    "sameGltfBoundsAsLod1": bounds_match(
                        glb_metrics["boundsGltf"], reference_glb["boundsGltf"]
                    ),
                    "sameRootContractAsLod1": all(
                        glb_metrics["rootExtras"].get(key)
                        == reference_glb["rootExtras"].get(key)
                        for key in ("vmc_status", "vmc_units", "vmc_front", "vmc_pivot")
                    ),
                    "referenceLod1Still412Triangles": reference_glb["triangles"] == 412,
                    "distributionNotApproved": (
                        manifest["distribution"]
                        == {"approved": False, "approvedBy": None, "approvedAt": None}
                    ),
                }
            )

        export_records[asset["id"]] = {
            "kind": asset["kind"],
            "lod": asset["lod"],
            "budgetTrianglesExclusive": asset["budget"],
            "budgetTrianglesInclusive": max_triangles,
            "source": source_metrics[asset["id"]],
            "glb": glb_metrics,
            "files": {
                "glb": glb_path.relative_to(repo_root).as_posix(),
                "manifest": manifest_path.relative_to(repo_root).as_posix(),
            },
            "checks": checks,
        }

    full_floor_projection: dict[str, Any] | None = None
    lod2_record = export_records.get("VMC_MONITOR_CURVED_34_01_LOD2")
    if lod2_record:
        monitor_count = 130
        balanced_with_lod1 = 260_835
        lod1_triangles = 412
        lod2_triangles = lod2_record["glb"]["triangles"]
        projected = (
            balanced_with_lod1
            - lod1_triangles * monitor_count
            + lod2_triangles * monitor_count
        )
        full_floor_projection = {
            "monitorInstances": monitor_count,
            "measuredBalancedWithLod1": balanced_with_lod1,
            "lod1TrianglesPerMonitor": lod1_triangles,
            "lod2TrianglesPerMonitor": lod2_triangles,
            "projectedBalancedWithLod2": projected,
            "requestedProjectionCeiling": 246_275,
            "globalTriangleTarget": 250_000,
            "projectedSavings": balanced_with_lod1 - projected,
            "withinRequestedProjection": projected <= 246_275,
            "withinGlobalTarget": projected < 250_000,
        }
        lod2_record["checks"]["projectedFullFloorWithinRequestedCeiling"] = (
            projected <= 246_275
        )

    preview_record: dict[str, Any] | None = None
    if not args.skip_render:
        preview_record = {
            "renderer": "Blender Eevee",
            "resolution": [1200, 800],
        }
        if pbr_path and clay_path and monitor_front_path and monitor_rear_path:
            preview_record.update(
                {
                    "pbr": pbr_path.relative_to(repo_root).as_posix(),
                    "pbrSha256": sha256(pbr_path),
                    "clay": clay_path.relative_to(repo_root).as_posix(),
                    "claySha256": sha256(clay_path),
                    "monitorFront": monitor_front_path.relative_to(repo_root).as_posix(),
                    "monitorFrontSha256": sha256(monitor_front_path),
                    "monitorRear": monitor_rear_path.relative_to(repo_root).as_posix(),
                    "monitorRearSha256": sha256(monitor_rear_path),
                }
            )
        if (
            monitor_lod2_front_path
            and monitor_lod2_rear_path
            and monitor_lod2_clay_path
        ):
            preview_record.update(
                {
                    "monitorLod2Front": monitor_lod2_front_path.relative_to(
                        repo_root
                    ).as_posix(),
                    "monitorLod2FrontSha256": sha256(monitor_lod2_front_path),
                    "monitorLod2Rear": monitor_lod2_rear_path.relative_to(
                        repo_root
                    ).as_posix(),
                    "monitorLod2RearSha256": sha256(monitor_lod2_rear_path),
                    "monitorLod2Clay": monitor_lod2_clay_path.relative_to(
                        repo_root
                    ).as_posix(),
                    "monitorLod2ClaySha256": sha256(monitor_lod2_clay_path),
                }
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
            "blenderFront": "-Y (visible screen side and user side)",
            "gltfFront": "+Z (visible screen side and user side)",
            "screenSurfaceNormalBlender": "area-weighted average must resolve to -Y",
            "standBaseUserReachBlender": "two V-feet extend toward -Y",
            "deskPivot": "floor centre of 1600x800 footprint",
            "monitorPivot": "desk-contact centre of stand base",
            "monitorMountOffsetBlender": [0.0, 0.095, DESK_SURFACE_M],
        },
        "dimensionsMetres": {
            "deskNominal": [DESK_WIDTH_M, DESK_DEPTH_M, DESK_SURFACE_M],
            "dividerHeight": DIVIDER_HEIGHT_M,
            "monitorOuter": [MONITOR_WIDTH_M, MONITOR_HEIGHT_M],
            "monitorActive": [MONITOR_ACTIVE_WIDTH_M, MONITOR_ACTIVE_HEIGHT_M],
            "monitorCurveRadius": MONITOR_RADIUS_M,
        },
        "previews": preview_record,
        "assets": export_records,
        "fullFloorProjection": full_floor_projection,
        "packageChecks": {
            "allAssetChecksPass": all(
                all(record["checks"].values()) for record in export_records.values()
            ),
            "allBudgetsPass": all(
                record["checks"]["triangleBudget"] for record in export_records.values()
            ),
            "allSourceExportCountsMatch": all(
                record["checks"]["sourceAndExportTrianglesMatch"]
                for record in export_records.values()
            ),
            "noEmbeddedImages": all(
                record["checks"]["noEmbeddedImages"] for record in export_records.values()
            ),
            "allMeshTransformsApplied": all(
                record["checks"]["meshNodeTransformsApplied"]
                for record in export_records.values()
            ),
            "allOrientationContractsPass": all(
                record["checks"]["frontMetadata"]
                and record["checks"]["pivotMetadata"]
                and record["checks"]["monitorScreenFacesUser"]
                for record in export_records.values()
            ),
            "meshoptPresent": all(
                record["checks"]["meshoptPresent"] for record in export_records.values()
            ),
            "lod2DistributionApproved": False,
            "lod2ProjectedWithinRequestedCeiling": (
                full_floor_projection is None
                or full_floor_projection["withinRequestedProjection"]
            ),
        },
        "manifestFiles": [path.relative_to(repo_root).as_posix() for path in manifest_paths],
        "limitations": [
            "Approximate proportions only; no approved physical survey was available.",
            "No chair is included in this package.",
            "The LOD2 working GLB is not promoted to public or runtime.",
        ],
    }
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    failed = [
        asset_id
        for asset_id, record in export_records.items()
        if not all(record["checks"].values())
    ]
    print(json.dumps({"report": str(report_path), "failed": failed}, indent=2))
    if failed:
        raise SystemExit(f"Workstation package validation failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
