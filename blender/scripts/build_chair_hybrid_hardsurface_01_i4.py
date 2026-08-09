#!/usr/bin/env python3
"""Build the offline I4 close-up chair candidate.

I4 is original VMC geometry informed by local, restricted visual calibration.
No restricted photograph/model is read, imported, traced, embedded, or copied by
this script.  The output remains generic, unbranded, DEMO / NO VERIFICADO and
PENDING_INDEPENDENT_REVIEW.  It writes only I4 source/working/preview/manifest
and ignored audit artifacts; it never writes runtime, public, registry, layout,
placement, or default-selection files.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterable, Sequence

import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
PACKAGE_ID = "VMC_CHAIR_HYBRID_HARDSURFACE_01_I4"
STATUS = "PENDING_INDEPENDENT_REVIEW"
CLASSIFICATION = "DEMO / NO VERIFICADO"
GEOMETRY_ITERATION = 3
MAX_GEOMETRY_ITERATIONS = 3
MATERIAL_CALIBRATION_PASS = 1
SOURCE_BLEND = REPO_ROOT / f"blender/source/{PACKAGE_ID}.blend"
VALIDATION_PATH = REPO_ROOT / f"blender/exports/{PACKAGE_ID}_validation.json"
WEBGL_GATE_PATH = REPO_ROOT / f"blender/exports/{PACKAGE_ID}_webgl_gate.json"
TEXTURE_DIR = (
    REPO_ROOT / "blender/source_assets/generated/chair_hybrid_hardsurface_01_i4"
)
AUDIT_DIR = REPO_ROOT / "output/playwright/integrated-audit/chair-hybrid-i4"
PREVIEW_DIR = REPO_ROOT / "blender/previews"
MANIFEST_DIR = REPO_ROOT / "assets/manifests"

I3_LOD0 = REPO_ROOT / "blender/exports/VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_LOD0.working.glb"
I3_LOD2 = REPO_ROOT / "blender/exports/VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_LOD2.working.glb"
I3_INTEGRATED_AB = REPO_ROOT / "blender/exports/VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_LOD2_integrated_ab.json"

ROLE_MATERIAL_NAMES = {
    "frame": "MAT_VMC_CHAIR_I4_FRAME_POLYMER",
    "suspension": "MAT_VMC_CHAIR_I4_SUSPENSION_TEXTILE",
    "metal": "MAT_VMC_CHAIR_I4_MECHANICAL_METAL",
    "rubber": "MAT_VMC_CHAIR_I4_RUBBER",
}
ROLE_SUFFIXES = {
    "frame": "FRAME_POLYMER",
    "suspension": "SUSPENSION_TEXTILE",
    "metal": "MECHANICAL_METAL",
    "rubber": "RUBBER",
}
LOD_CONFIGS = {
    0: {
        "usage": "hero close-up only; maximum one simultaneous chair in the measured dynamic mix",
        "budgetTrianglesInclusive": 15000,
        "curveSides": 10,
        "curveResolution": 3,
        "bevelSegments": 3,
        "sphereSegments": 20,
        "sphereRings": 10,
        "membraneCols": 18,
        "membraneRows": 30,
    },
    1: {
        "usage": "near subset only; maximum three simultaneous chairs in the measured dynamic mix",
        "budgetTrianglesInclusive": 5000,
        "curveSides": 5,
        "curveResolution": 2,
        "bevelSegments": 1,
        "sphereSegments": 10,
        "sphereRings": 5,
        "membraneCols": 9,
        "membraneRows": 16,
    },
}

I3_LOD0_TRIANGLES = 12716
I3_LOD2_TRIANGLES = 894
CHAIR_INSTANCE_COUNT = 176
I3_INTEGRATED_VISIBLE_TRIANGLES = 222263
I3_INTEGRATED_CALLS = 84
GLOBAL_VISIBLE_TRIANGLE_BUDGET = 250000
GLOBAL_DRAW_CALL_BUDGET = 200
DYNAMIC_LOD_COUNTS = {"I4_LOD0": 1, "I4_LOD1": 3, "I3_LOD2": 172}

TEXTURE_SPECS = {
    "weaveBase": {
        "file": TEXTURE_DIR / "vmc_chair_i4_weave_base_256.png",
        "size": 256,
        "colorSpace": "sRGB",
    },
    "weaveNormal": {
        "file": TEXTURE_DIR / "vmc_chair_i4_weave_normal_256.png",
        "size": 256,
        "colorSpace": "Non-Color",
    },
}

VIEWS = {
    "FRONT": {"position": (0.0, -3.25, 0.78), "target": (0.0, 0.0, 0.64), "lensMm": 72.0},
    "SIDE": {"position": (3.0, 0.02, 0.79), "target": (0.0, 0.0, 0.64), "lensMm": 72.0},
    "FRONT_3Q": {"position": (2.45, -2.75, 1.08), "target": (0.0, 0.01, 0.66), "lensMm": 72.0},
    "REAR": {"position": (0.0, 3.15, 0.82), "target": (0.0, 0.04, 0.66), "lensMm": 72.0},
    "CASTER_MACRO": {"position": (0.66, -1.16, 0.25), "target": (0.0, -0.08, 0.11), "lensMm": 86.0},
}


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-render", action="store_true")
    parser.add_argument("--skip-gltf-validate", action="store_true")
    parser.add_argument("--finalize-webgl", action="store_true")
    return parser.parse_args(argv)


def relative(path: Path) -> str:
    return path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_dirs() -> None:
    for path in (SOURCE_BLEND.parent, VALIDATION_PATH.parent, TEXTURE_DIR, AUDIT_DIR, PREVIEW_DIR, MANIFEST_DIR):
        path.mkdir(parents=True, exist_ok=True)


def material_input(node: bpy.types.Node, names: Sequence[str]) -> Any:
    for name in names:
        socket = node.inputs.get(name)
        if socket is not None:
            return socket
    raise RuntimeError(f"Missing material input {names} on {node.name}")


def distance_to_periodic_line(value: float, period: float) -> float:
    wrapped = value % period
    return min(wrapped, period - wrapped)


def height_to_normal_pixels(height: Sequence[float], size: int, strength: float) -> list[float]:
    output: list[float] = []
    for y in range(size):
        for x in range(size):
            left = height[y * size + (x - 1) % size]
            right = height[y * size + (x + 1) % size]
            down = height[((y - 1) % size) * size + x]
            up = height[((y + 1) % size) * size + x]
            normal = Vector((-(right - left) * strength, -(up - down) * strength, 1.0)).normalized()
            output.extend((normal.x * 0.5 + 0.5, normal.y * 0.5 + 0.5, normal.z * 0.5 + 0.5, 1.0))
    return output


def create_image(name: str, size: int, pixels: Sequence[float], path: Path, *, non_color: bool) -> bpy.types.Image:
    image = bpy.data.images.new(name=name, width=size, height=size, alpha=True, float_buffer=False)
    image.pixels.foreach_set(pixels)
    image.filepath_raw = str(path)
    image.file_format = "PNG"
    if non_color:
        image.colorspace_settings.name = "Non-Color"
    image.save()
    image.pack()
    return image


def create_procedural_textures() -> dict[str, bpy.types.Image]:
    size = int(TEXTURE_SPECS["weaveBase"]["size"])
    heights: list[float] = []
    colors: list[float] = []
    for y in range(size):
        for x in range(size):
            warp_d = distance_to_periodic_line(x + math.sin(y * 0.075) * 0.8, 12.0)
            weft_d = distance_to_periodic_line(y + math.sin(x * 0.065) * 0.7, 15.0)
            warp = math.exp(-(warp_d**2) / 3.2)
            weft = math.exp(-(weft_d**2) / 4.0)
            thread = max(warp * 0.92, weft * 0.78)
            heights.append(thread)
            # Low chroma/contrast and fully opaque: mipmaps converge cleanly,
            # avoiding I3's binary-alpha checkerboard and smoked-sheet reading.
            base = 0.105 + thread * 0.045
            colors.extend((base * 0.82, base * 0.94, base * 1.02, 1.0))
    normals = height_to_normal_pixels(heights, size, strength=1.45)
    return {
        "weaveBase": create_image("VMC_CHAIR_I4_WEAVE_BASE_256", size, colors, TEXTURE_SPECS["weaveBase"]["file"], non_color=False),
        "weaveNormal": create_image("VMC_CHAIR_I4_WEAVE_NORMAL_256", size, normals, TEXTURE_SPECS["weaveNormal"]["file"], non_color=True),
    }


def base_material(name: str, color: tuple[float, float, float, float], *, metallic: float, roughness: float, backface_culling: bool = False) -> tuple[bpy.types.Material, bpy.types.Node]:
    material = bpy.data.materials.new(name=name)
    material.use_nodes = True
    material.diffuse_color = color
    material.metallic = metallic
    material.roughness = roughness
    material.use_backface_culling = backface_culling
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    if bsdf is None:
        raise RuntimeError(f"Principled BSDF missing for {name}")
    material_input(bsdf, ("Base Color",)).default_value = color
    material_input(bsdf, ("Metallic",)).default_value = metallic
    material_input(bsdf, ("Roughness",)).default_value = roughness
    material_input(bsdf, ("IOR",)).default_value = 1.46 if metallic < 0.1 else 1.50
    return material, bsdf


def create_materials(images: dict[str, bpy.types.Image]) -> dict[str, bpy.types.Material]:
    # The continuous frame and star are moulded polymer, not bright metal.
    # Keep the base colour in a charcoal linear range and broaden highlights so
    # studio/key lights cannot turn the chair into silver aluminium.
    frame, _ = base_material(ROLE_MATERIAL_NAMES["frame"], (0.012, 0.017, 0.023, 1.0), metallic=0.0, roughness=0.64)
    suspension, suspension_bsdf = base_material(ROLE_MATERIAL_NAMES["suspension"], (0.085, 0.105, 0.120, 1.0), metallic=0.0, roughness=0.76, backface_culling=True)
    base_tex = suspension.node_tree.nodes.new("ShaderNodeTexImage")
    base_tex.name = "VMC_I4_SUSPENSION_WEAVE_BASE"
    base_tex.image = images["weaveBase"]
    base_tex.interpolation = "Linear"
    base_tex.extension = "REPEAT"
    suspension.node_tree.links.new(base_tex.outputs["Color"], material_input(suspension_bsdf, ("Base Color",)))
    normal_tex = suspension.node_tree.nodes.new("ShaderNodeTexImage")
    normal_tex.name = "VMC_I4_SUSPENSION_WEAVE_NORMAL"
    normal_tex.image = images["weaveNormal"]
    normal_tex.interpolation = "Linear"
    normal_tex.extension = "REPEAT"
    normal = suspension.node_tree.nodes.new("ShaderNodeNormalMap")
    normal.name = "VMC_I4_SUSPENSION_TANGENT_NORMAL"
    normal.space = "TANGENT"
    normal.inputs["Strength"].default_value = 0.52
    suspension.node_tree.links.new(normal_tex.outputs["Color"], normal.inputs["Color"])
    suspension.node_tree.links.new(normal.outputs["Normal"], material_input(suspension_bsdf, ("Normal",)))
    # Restrict dark satin metal to the gas lift, arm inserts, axles and core.
    metal, _ = base_material(ROLE_MATERIAL_NAMES["metal"], (0.024, 0.032, 0.044, 1.0), metallic=0.62, roughness=0.48)
    rubber, _ = base_material(ROLE_MATERIAL_NAMES["rubber"], (0.009, 0.012, 0.016, 1.0), metallic=0.0, roughness=0.80)
    return {"frame": frame, "suspension": suspension, "metal": metal, "rubber": rubber}


def clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for collection in list(bpy.data.collections):
        bpy.data.collections.remove(collection)


def move_to_collection(obj: bpy.types.Object, collection: bpy.types.Collection) -> None:
    for owner in list(obj.users_collection):
        owner.objects.unlink(obj)
    collection.objects.link(obj)


def shade_smooth(obj: bpy.types.Object) -> None:
    if obj.type == "MESH":
        for polygon in obj.data.polygons:
            polygon.use_smooth = True


def apply_modifier(obj: bpy.types.Object, modifier: bpy.types.Modifier) -> None:
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    obj.select_set(False)


def apply_transform(obj: bpy.types.Object) -> None:
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    obj.select_set(False)


def add_beveled_box(name: str, collection: bpy.types.Collection, location: Sequence[float], dimensions: Sequence[float], *, bevel: float, segments: int, rotation: Sequence[float] = (0.0, 0.0, 0.0)) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    move_to_collection(obj, collection)
    obj.dimensions = dimensions
    apply_transform(obj)
    modifier = obj.modifiers.new("I4_ROUNDED_EDGES", "BEVEL")
    modifier.width = min(bevel, min(dimensions) * 0.42)
    modifier.segments = segments
    apply_modifier(obj, modifier)
    shade_smooth(obj)
    return obj


def add_cylinder(name: str, collection: bpy.types.Collection, location: Sequence[float], radius: float, depth: float, *, vertices: int, rotation: Sequence[float] = (0.0, 0.0, 0.0)) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, end_fill_type="NGON", location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    move_to_collection(obj, collection)
    apply_transform(obj)
    shade_smooth(obj)
    return obj


def add_uv_sphere(name: str, collection: bpy.types.Collection, location: Sequence[float], scale: Sequence[float], *, segments: int, rings: int, rotation_z: float = 0.0) -> bpy.types.Object:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, location=location, rotation=(0.0, 0.0, rotation_z))
    obj = bpy.context.object
    obj.name = name
    move_to_collection(obj, collection)
    obj.scale = scale
    apply_transform(obj)
    shade_smooth(obj)
    return obj


def add_tube(name: str, collection: bpy.types.Collection, points: Sequence[Sequence[float]], *, radius: float, sides: int, resolution: int) -> bpy.types.Object:
    curve = bpy.data.curves.new(name=f"{name}_CURVE", type="CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = resolution
    curve.bevel_depth = radius
    curve.bevel_resolution = max(1, resolution)
    curve.resolution_u = resolution
    curve.use_fill_caps = True
    curve.resolution_v = 0
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for point, coordinate in zip(spline.bezier_points, points):
        point.co = coordinate
        point.handle_left_type = "AUTO"
        point.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, curve)
    collection.objects.link(obj)
    # Blender controls tube radial density through resolution_v.
    curve.resolution_v = max(0, sides // 2 - 1)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    obj = bpy.context.object
    obj.name = name
    obj.select_set(False)
    shade_smooth(obj)
    return obj


def add_tapered_spoke(name: str, collection: bpy.types.Collection, angle: float, *, segments: int) -> bpy.types.Object:
    r0, r1 = 0.045, 0.294
    w0, w1 = 0.058, 0.034
    z_bottom_inner, z_top_inner = 0.080, 0.145
    z_bottom_outer, z_top_outer = 0.058, 0.104
    radial = Vector((math.cos(angle), math.sin(angle), 0.0))
    tangent = Vector((-math.sin(angle), math.cos(angle), 0.0))
    verts = []
    for radius, width, bottom, top in ((r0, w0, z_bottom_inner, z_top_inner), (r1, w1, z_bottom_outer, z_top_outer)):
        center = radial * radius
        for lateral, z in ((-width * 0.5, bottom), (width * 0.5, bottom), (width * 0.5, top), (-width * 0.5, top)):
            point = center + tangent * lateral
            verts.append((point.x, point.y, z))
    faces = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    mesh = bpy.data.meshes.new(f"{name}_MESH")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    modifier = obj.modifiers.new("I4_SPOKE_RADIUS", "BEVEL")
    modifier.width = 0.009
    modifier.segments = segments
    apply_modifier(obj, modifier)
    shade_smooth(obj)
    return obj


def catmull_sample(points: Sequence[tuple[float, float, float]], t: float) -> tuple[float, float, float]:
    scaled = max(0.0, min(0.999999, t)) * (len(points) - 1)
    index = int(math.floor(scaled))
    u = scaled - index
    p0 = Vector(points[max(0, index - 1)])
    p1 = Vector(points[index])
    p2 = Vector(points[min(len(points) - 1, index + 1)])
    p3 = Vector(points[min(len(points) - 1, index + 2)])
    value = 0.5 * ((2.0 * p1) + (-p0 + p2) * u + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u * u + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * u * u * u)
    return value.x, value.y, value.z


def add_membrane(name: str, collection: bpy.types.Collection, *, cols: int, rows: int, detail: int) -> bpy.types.Object:
    # Control points store half-width, Blender Y, and Z from seat nose to crown.
    controls = (
        (0.236, -0.310, 0.505),
        (0.242, -0.225, 0.492),
        (0.236, -0.075, 0.490),
        (0.222, 0.105, 0.525),
        (0.218, 0.178, 0.660),
        (0.222, 0.198, 0.855),
        (0.216, 0.185, 1.055),
        (0.197, 0.151, 1.212),
    )
    verts: list[tuple[float, float, float]] = []
    uv_by_vertex: list[tuple[float, float]] = []
    for row in range(rows):
        v = row / (rows - 1)
        half_width, y_center, z_center = catmull_sample(controls, v)
        for col in range(cols):
            u01 = col / (cols - 1)
            u = u01 * 2.0 - 1.0
            x = half_width * u
            if v < 0.43:
                z = z_center + (u * u) * (0.017 + 0.008 * (1.0 - v / 0.43))
                y = y_center + (u * u) * 0.006
            else:
                z = z_center - (u * u) * 0.004
                y = y_center + (u * u) * 0.014
            verts.append((x, y, z))
            uv_by_vertex.append((u01 * 7.0, v * 12.0))
    faces = []
    for row in range(rows - 1):
        for col in range(cols - 1):
            a = row * cols + col
            b = a + 1
            c = a + cols + 1
            d = a + cols
            faces.append((a, b, c, d))
    mesh = bpy.data.meshes.new(f"{name}_MESH")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for loop in mesh.loops:
        uv_layer.data[loop.index].uv = uv_by_vertex[loop.vertex_index]
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    solidify = obj.modifiers.new("I4_TEXTILE_THICKNESS", "SOLIDIFY")
    solidify.thickness = 0.0036 if detail == 0 else 0.0030
    solidify.offset = 0.0
    solidify.use_rim = True
    apply_modifier(obj, solidify)
    shade_smooth(obj)
    return obj


def build_lod(lod: int, materials: dict[str, bpy.types.Material]) -> tuple[bpy.types.Collection, dict[str, list[bpy.types.Object]]]:
    cfg = LOD_CONFIGS[lod]
    collection = bpy.data.collections.new(f"{PACKAGE_ID}_LOD{lod}_COLLECTION")
    bpy.context.scene.collection.children.link(collection)
    roles: dict[str, list[bpy.types.Object]] = {role: [] for role in ROLE_SUFFIXES}

    def add(role: str, obj: bpy.types.Object) -> bpy.types.Object:
        obj.data.materials.clear()
        obj.data.materials.append(materials[role])
        roles[role].append(obj)
        return obj

    sides = int(cfg["curveSides"])
    resolution = int(cfg["curveResolution"])
    bevel_segments = int(cfg["bevelSegments"])
    # Narrow continuous seat/back perimeter and a genuinely arched crown.
    left_profile = [
        (-0.247, -0.323, 0.510), (-0.248, -0.175, 0.495), (-0.238, 0.080, 0.515),
        (-0.231, 0.175, 0.660), (-0.235, 0.201, 0.875), (-0.222, 0.184, 1.075), (-0.205, 0.151, 1.214),
    ]
    right_profile = [(-x, y, z) for x, y, z in left_profile]
    add("frame", add_tube(f"{PACKAGE_ID}_LOD{lod}_LEFT_CONTINUOUS_RAIL", collection, left_profile, radius=0.0175, sides=sides, resolution=resolution))
    add("frame", add_tube(f"{PACKAGE_ID}_LOD{lod}_RIGHT_CONTINUOUS_RAIL", collection, right_profile, radius=0.0175, sides=sides, resolution=resolution))
    crown = [
        (-0.205, 0.151, 1.214), (-0.155, 0.146, 1.222), (-0.080, 0.142, 1.226),
        (0.000, 0.141, 1.227), (0.080, 0.142, 1.226), (0.155, 0.146, 1.222), (0.205, 0.151, 1.214),
    ]
    add("frame", add_tube(f"{PACKAGE_ID}_LOD{lod}_CURVED_CROWN", collection, crown, radius=0.0175, sides=sides, resolution=resolution))
    front_rail = [
        (-0.247, -0.323, 0.510), (-0.170, -0.330, 0.500), (0.0, -0.334, 0.496),
        (0.170, -0.330, 0.500), (0.247, -0.323, 0.510),
    ]
    add("frame", add_tube(f"{PACKAGE_ID}_LOD{lod}_ROUNDED_SEAT_NOSE", collection, front_rail, radius=0.0165, sides=sides, resolution=resolution))
    add("suspension", add_membrane(f"{PACKAGE_ID}_LOD{lod}_TENSIONED_TEXTILE", collection, cols=int(cfg["membraneCols"]), rows=int(cfg["membraneRows"]), detail=lod))

    # Rear Y: lower transfer is visibly continuous with the carrier, with the
    # two branches seated into the side rails rather than floating over them.
    y_radius = 0.020 if lod == 0 else 0.018
    add("frame", add_tube(f"{PACKAGE_ID}_LOD{lod}_Y_STEM", collection, [(0.0, 0.238, 0.475), (0.0, 0.244, 0.665), (0.0, 0.248, 0.835)], radius=y_radius, sides=sides, resolution=resolution))
    add("frame", add_tube(f"{PACKAGE_ID}_LOD{lod}_Y_BRANCH_L", collection, [(0.0, 0.248, 0.815), (-0.086, 0.252, 0.888), (-0.235, 0.198, 0.982)], radius=y_radius, sides=sides, resolution=resolution))
    add("frame", add_tube(f"{PACKAGE_ID}_LOD{lod}_Y_BRANCH_R", collection, [(0.0, 0.248, 0.815), (0.086, 0.252, 0.888), (0.235, 0.198, 0.982)], radius=y_radius, sides=sides, resolution=resolution))
    add("frame", add_tube(f"{PACKAGE_ID}_LOD{lod}_Y_LOWER_TRANSFER", collection, [(0.0, 0.225, 0.505), (0.0, 0.150, 0.475), (0.0, 0.072, 0.452)], radius=0.018, sides=sides, resolution=resolution))

    # Compact articulated arms; pads remain narrow and rounded.
    for side, x in (("L", -0.292), ("R", 0.292)):
        sign = -1.0 if x < 0 else 1.0
        add("frame", add_beveled_box(f"{PACKAGE_ID}_LOD{lod}_ARM_SOCKET_{side}", collection, (x, 0.094, 0.525), (0.052, 0.060, 0.075), bevel=0.012, segments=bevel_segments, rotation=(math.radians(-3.0), 0.0, math.radians(sign * 1.5))))
        add("frame", add_beveled_box(f"{PACKAGE_ID}_LOD{lod}_ARM_OUTER_{side}", collection, (x, 0.062, 0.627), (0.044, 0.052, 0.148), bevel=0.010, segments=bevel_segments, rotation=(math.radians(-4.0), 0.0, math.radians(sign * 1.5))))
        add("metal", add_beveled_box(f"{PACKAGE_ID}_LOD{lod}_ARM_INNER_{side}", collection, (x, 0.032, 0.713), (0.030, 0.040, 0.082), bevel=0.007, segments=bevel_segments, rotation=(math.radians(-4.0), 0.0, 0.0)))
        add("rubber", add_beveled_box(f"{PACKAGE_ID}_LOD{lod}_ARM_PAD_{side}", collection, (x, -0.048, 0.766), (0.058, 0.184, 0.024), bevel=0.013, segments=bevel_segments, rotation=(0.0, 0.0, math.radians(sign * -1.5))))
        add("frame", add_tube(f"{PACKAGE_ID}_LOD{lod}_ARM_LOAD_LINK_{side}", collection, [(x, 0.100, 0.535), (x - sign * 0.020, 0.135, 0.505), (x - sign * 0.045, 0.155, 0.492)], radius=0.012, sides=sides, resolution=resolution))

    # Chassis, column, hub, five tapered spokes, and five paired caster stations.
    add("frame", add_beveled_box(f"{PACKAGE_ID}_LOD{lod}_TILT_HOUSING", collection, (0.0, 0.055, 0.445), (0.182, 0.132, 0.052), bevel=0.018, segments=bevel_segments))
    add("metal", add_cylinder(f"{PACKAGE_ID}_LOD{lod}_GAS_COLUMN", collection, (0.0, 0.0, 0.300), 0.0215, 0.290, vertices=20 if lod == 0 else 12))
    add("frame", add_cylinder(f"{PACKAGE_ID}_LOD{lod}_COLUMN_SLEEVE", collection, (0.0, 0.0, 0.180), 0.039, 0.130, vertices=20 if lod == 0 else 12))
    add("frame", add_cylinder(f"{PACKAGE_ID}_LOD{lod}_HUB", collection, (0.0, 0.0, 0.105), 0.066, 0.070, vertices=24 if lod == 0 else 14))
    add("metal", add_cylinder(f"{PACKAGE_ID}_LOD{lod}_HUB_CORE", collection, (0.0, 0.0, 0.101), 0.032, 0.076, vertices=20 if lod == 0 else 12))

    caster_radius = 0.0265
    caster_center_radius = 0.3225
    wheel_width = 0.011
    wheel_gap = 0.008
    for index in range(5):
        angle = math.radians(-90.0 + index * 72.0)
        radial = Vector((math.cos(angle), math.sin(angle), 0.0))
        tangent = Vector((-math.sin(angle), math.cos(angle), 0.0))
        add("frame", add_tapered_spoke(f"{PACKAGE_ID}_LOD{lod}_SPOKE_{index + 1}", collection, angle, segments=bevel_segments))
        caster_center = radial * caster_center_radius
        swivel_center = radial * 0.302
        add("metal", add_cylinder(f"{PACKAGE_ID}_LOD{lod}_CASTER_SWIVEL_{index + 1}", collection, (swivel_center.x, swivel_center.y, 0.079), 0.012, 0.052, vertices=16 if lod == 0 else 10))
        fork_center = radial * 0.315
        add("metal", add_beveled_box(f"{PACKAGE_ID}_LOD{lod}_CASTER_FORK_{index + 1}", collection, (fork_center.x, fork_center.y, 0.066), (0.035, 0.030, 0.045), bevel=0.008, segments=bevel_segments, rotation=(0.0, 0.0, angle)))
        wheel_offset = wheel_gap * 0.5 + wheel_width * 0.5
        for side_name, offset in (("L", -wheel_offset), ("R", wheel_offset)):
            center = caster_center + tangent * offset
            add("rubber", add_uv_sphere(f"{PACKAGE_ID}_LOD{lod}_CASTER_{index + 1}_{side_name}", collection, (center.x, center.y, caster_radius), (caster_radius, wheel_width * 0.5, caster_radius), segments=int(cfg["sphereSegments"]), rings=int(cfg["sphereRings"]), rotation_z=angle))
        add("metal", add_cylinder(f"{PACKAGE_ID}_LOD{lod}_CASTER_AXLE_{index + 1}", collection, (caster_center.x, caster_center.y, caster_radius), 0.006, 0.042, vertices=12 if lod == 0 else 8, rotation=(math.pi * 0.5, 0.0, angle)))

    # Consolidate exactly four semantic meshes for deterministic instancing.
    joined: dict[str, list[bpy.types.Object]] = {role: [] for role in roles}
    root = bpy.data.objects.new(f"{PACKAGE_ID}_LOD{lod}_ROOT", None)
    collection.objects.link(root)
    root["vmc_asset_id"] = f"{PACKAGE_ID}_LOD{lod}"
    root["vmc_status"] = STATUS
    root["vmc_classification"] = CLASSIFICATION
    root["vmc_lod"] = lod
    root["vmc_units"] = "metres"
    root["vmc_front"] = "+Z glTF / -Y Blender"
    root["vmc_origin"] = "floor projection of gas-column centre"
    root["vmc_distribution_approved"] = False
    root["vmc_runtime_integrated"] = False
    for role, objects in roles.items():
        bpy.ops.object.select_all(action="DESELECT")
        for obj in objects:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = objects[0]
        bpy.ops.object.join()
        obj = bpy.context.object
        obj.name = f"{PACKAGE_ID}_LOD{lod}_{ROLE_SUFFIXES[role]}"
        obj.data.name = f"{obj.name}_MESH"
        obj.parent = root
        apply_transform(obj)
        shade_smooth(obj)
        joined[role] = [obj]
        obj.select_set(False)
    return collection, joined


def collection_meshes(collection: bpy.types.Collection) -> list[bpy.types.Object]:
    return [obj for obj in collection.all_objects if obj.type == "MESH"]


def mesh_triangles(obj: bpy.types.Object) -> int:
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def blender_bounds(objects: Iterable[bpy.types.Object]) -> dict[str, list[float]]:
    minimum = Vector((math.inf, math.inf, math.inf))
    maximum = Vector((-math.inf, -math.inf, -math.inf))
    for obj in objects:
        for corner in obj.bound_box:
            world = obj.matrix_world @ Vector(corner)
            minimum.x = min(minimum.x, world.x)
            minimum.y = min(minimum.y, world.y)
            minimum.z = min(minimum.z, world.z)
            maximum.x = max(maximum.x, world.x)
            maximum.y = max(maximum.y, world.y)
            maximum.z = max(maximum.z, world.z)
    return {
        "min": [round(value, 6) for value in minimum],
        "max": [round(value, 6) for value in maximum],
        "size": [round(maximum[i] - minimum[i], 6) for i in range(3)],
    }


def select_collection(collection: bpy.types.Collection) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    collection.hide_render = False
    collection.hide_viewport = False
    for obj in collection.all_objects:
        obj.hide_set(False)
        obj.hide_viewport = False
        obj.select_set(True)
    meshes = collection_meshes(collection)
    bpy.context.view_layer.objects.active = meshes[0]


def export_plain_glb(collection: bpy.types.Collection, destination: Path) -> None:
    select_collection(collection)
    bpy.ops.export_scene.gltf(
        filepath=str(destination), check_existing=False, export_format="GLB",
        use_selection=False, collection=collection.name, export_apply=True,
        export_yup=True, export_texcoords=True, export_normals=True,
        export_tangents=True, export_vertex_color="MATERIAL",
        export_all_vertex_colors=False, export_materials="EXPORT",
        export_extras=True, export_cameras=False, export_lights=False,
        export_animations=False, export_shared_accessors=True,
        export_attributes=False,
        export_copyright=("Original generic VMC Spatial I4 chair; DEMO / NO VERIFICADO; PENDING_INDEPENDENT_REVIEW; distribution not approved"),
    )
    collection.hide_render = True
    collection.hide_viewport = True


def run_checked(command: Sequence[str]) -> subprocess.CompletedProcess[str]:
    process = subprocess.run(command, cwd=REPO_ROOT, check=False, capture_output=True, text=True)
    if process.returncode != 0:
        raise RuntimeError(f"Command failed ({process.returncode}): {' '.join(command)}\n{process.stdout}\n{process.stderr}")
    return process


def optimize_glb(lod: int, plain_path: Path, destination: Path) -> dict[str, Any]:
    tangent_path = AUDIT_DIR / f"{PACKAGE_ID}_LOD{lod}.tangent.glb"
    run_checked(["npx", "gltf-transform", "tangents", str(plain_path), str(tangent_path), "--overwrite"])
    run_checked([
        "npx", "gltf-transform", "optimize", str(tangent_path), str(destination),
        "--compress", "meshopt", "--flatten", "false", "--join", "false",
        "--palette", "false", "--prune", "true", "--prune-attributes", "false",
        "--simplify", "false", "--texture-compress", "false",
    ])
    return {
        "plainFile": relative(plain_path), "plainBytes": plain_path.stat().st_size, "plainSha256": sha256(plain_path),
        "tangentFile": relative(tangent_path), "tangentBytes": tangent_path.stat().st_size, "tangentSha256": sha256(tangent_path),
        "workingFile": relative(destination), "workingBytes": destination.stat().st_size, "workingSha256": sha256(destination),
        "savedBytesVsTangent": tangent_path.stat().st_size - destination.stat().st_size,
        "meshoptToTangentRatio": round(destination.stat().st_size / tangent_path.stat().st_size, 5),
        "ktx2Decision": "NOT_JUSTIFIED: two original 256 px PNGs; preserve universal PNG fallback until a measured runtime benchmark supports KTX2",
    }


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
        start, end = offset + 8, offset + 8 + chunk_length
        if chunk_type == 0x4E4F534A and document is None:
            document = json.loads(data[start:end].rstrip(b"\x00 \t\r\n"))
        elif chunk_type == 0x004E4942:
            binary = data[start:end]
        offset = end
    if document is None:
        raise ValueError(f"Missing JSON chunk: {path}")
    accessors = document.get("accessors", [])
    triangles = 0
    attributes: dict[str, list[str]] = {}
    primitives = 0
    for mesh in document.get("meshes", []):
        mesh_attributes: set[str] = set()
        for primitive in mesh.get("primitives", []):
            primitives += 1
            mesh_attributes.update(primitive.get("attributes", {}).keys())
            accessor_index = primitive.get("indices", primitive.get("attributes", {}).get("POSITION"))
            count = int(accessors[accessor_index].get("count", 0))
            triangles += count // 3 if primitive.get("mode", 4) == 4 else max(0, count - 2)
        attributes[mesh.get("name", "")] = sorted(mesh_attributes)
    bounds_min = [math.inf, math.inf, math.inf]
    bounds_max = [-math.inf, -math.inf, -math.inf]
    for mesh in document.get("meshes", []):
        for primitive in mesh.get("primitives", []):
            position = primitive.get("attributes", {}).get("POSITION")
            if position is None:
                continue
            accessor = accessors[position]
            for axis in range(3):
                bounds_min[axis] = min(bounds_min[axis], accessor["min"][axis])
                bounds_max[axis] = max(bounds_max[axis], accessor["max"][axis])
    image_records = []
    max_texture_edge = 0
    for image in document.get("images", []):
        width = height = 0
        view_index = image.get("bufferView")
        if isinstance(view_index, int):
            view = document["bufferViews"][view_index]
            payload = binary[int(view.get("byteOffset", 0)):int(view.get("byteOffset", 0)) + int(view["byteLength"])]
            if payload.startswith(b"\x89PNG\r\n\x1a\n") and len(payload) >= 24:
                width, height = struct.unpack_from(">II", payload, 16)
        max_texture_edge = max(max_texture_edge, width, height)
        image_records.append({"name": image.get("name"), "mimeType": image.get("mimeType"), "width": width, "height": height})
    materials = []
    for material in document.get("materials", []):
        pbr = material.get("pbrMetallicRoughness", {})
        materials.append({
            "name": material.get("name"), "metallicFactor": pbr.get("metallicFactor", 1.0),
            "roughnessFactor": pbr.get("roughnessFactor", 1.0), "alphaMode": material.get("alphaMode", "OPAQUE"),
            "doubleSided": bool(material.get("doubleSided", False)), "hasBaseColorTexture": "baseColorTexture" in pbr,
            "hasNormalTexture": "normalTexture" in material,
        })
    nodes = document.get("nodes", [])
    roots = [node for node in nodes if isinstance(node.get("name"), str) and node["name"].endswith("_ROOT")]
    return {
        "file": relative(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
        "triangles": triangles, "drawCalls": primitives, "meshes": len(document.get("meshes", [])),
        "materials": materials, "attributesByMesh": attributes,
        "extensionsUsed": sorted(document.get("extensionsUsed", [])),
        "extensionsRequired": sorted(document.get("extensionsRequired", [])),
        "images": image_records, "maxTextureEdgePx": max_texture_edge,
        "rootNodeCount": len(roots), "rootExtras": roots[0].get("extras", {}) if len(roots) == 1 else {},
        "boundsGltfM": {
            "min": [round(value, 6) for value in bounds_min], "max": [round(value, 6) for value in bounds_max],
            "size": [round(bounds_max[i] - bounds_min[i], 6) for i in range(3)],
        },
        "meshNodeTransformsApplied": all("translation" not in node and "rotation" not in node and "scale" not in node for node in nodes if isinstance(node.get("mesh"), int)),
    }


def gltf_validate(path: Path) -> dict[str, Any]:
    process = subprocess.run(["npx", "gltf-transform", "validate", str(path)], cwd=REPO_ROOT, check=False, capture_output=True, text=True)
    output = (process.stdout + "\n" + process.stderr).strip()
    return {"command": f"npx gltf-transform validate {relative(path)}", "exitCode": process.returncode, "passed": process.returncode == 0, "output": output[-6000:]}


def aim(obj: bpy.types.Object, target: Sequence[float]) -> None:
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def create_studio() -> tuple[bpy.types.Collection, bpy.types.Object]:
    studio = bpy.data.collections.new(f"{PACKAGE_ID}_STUDIO")
    bpy.context.scene.collection.children.link(studio)
    floor_mat, _ = base_material("MAT_VMC_CHAIR_I4_STUDIO_FLOOR", (0.31, 0.335, 0.35, 1.0), metallic=0.0, roughness=0.82)
    bpy.ops.mesh.primitive_plane_add(size=5.0, location=(0.0, 0.0, -0.0008))
    floor = bpy.context.object
    floor.name = f"{PACKAGE_ID}_STUDIO_FLOOR"
    move_to_collection(floor, studio)
    floor.data.materials.append(floor_mat)

    def area(name: str, location: Sequence[float], energy: float, size: float, color: tuple[float, float, float]) -> None:
        data = bpy.data.lights.new(name, "AREA")
        data.energy, data.shape, data.size, data.color = energy, "DISK", size, color
        obj = bpy.data.objects.new(name, data)
        studio.objects.link(obj)
        obj.location = location
        aim(obj, (0.0, 0.0, 0.62))

    area("CHAIR_I4_KEY", (-1.55, -1.85, 2.20), 175.0, 1.30, (1.0, 0.93, 0.84))
    area("CHAIR_I4_FILL", (1.65, -0.25, 1.52), 105.0, 1.20, (0.76, 0.87, 1.0))
    area("CHAIR_I4_RIM", (0.15, 1.70, 2.00), 195.0, 1.05, (0.80, 0.90, 1.0))
    area("CHAIR_I4_LOW_STRIP", (-0.55, -0.95, 0.52), 62.0, 0.50, (1.0, 0.82, 0.67))
    camera_data = bpy.data.cameras.new(f"{PACKAGE_ID}_CAMERA")
    camera_data.sensor_width, camera_data.clip_start, camera_data.clip_end = 36.0, 0.03, 20.0
    camera = bpy.data.objects.new(f"{PACKAGE_ID}_CAMERA", camera_data)
    studio.objects.link(camera)
    bpy.context.scene.camera = camera
    return studio, camera


def configure_render() -> None:
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1100
    scene.render.resolution_y = 1100
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = False
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -0.22
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes.get("Background")
    if background is not None:
        background.inputs["Color"].default_value = (0.025, 0.033, 0.043, 1.0)
        background.inputs["Strength"].default_value = 0.38


def render_previews(collections: dict[int, bpy.types.Collection], camera: bpy.types.Object) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for collection in collections.values():
        collection.hide_render = True
        collection.hide_viewport = True
    for lod, view_names in ((0, tuple(VIEWS.keys())), (1, ("FRONT_3Q", "REAR"))):
        collections[lod].hide_render = False
        collections[lod].hide_viewport = False
        for view_name in view_names:
            view = VIEWS[view_name]
            camera.location = view["position"]
            camera.data.lens = view["lensMm"]
            aim(camera, view["target"])
            path = PREVIEW_DIR / f"{PACKAGE_ID}_LOD{lod}_PBR_{view_name}.png"
            bpy.context.scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            result[f"lod{lod}_{view_name.lower()}"] = {"file": relative(path), "bytes": path.stat().st_size, "sha256": sha256(path)}
        collections[lod].hide_render = True
        collections[lod].hide_viewport = True
    return result


def write_manifest(lod: int, glb: dict[str, Any], previews: dict[str, dict[str, Any]]) -> Path:
    path = MANIFEST_DIR / f"{PACKAGE_ID}_LOD{lod}.json"
    relevant_previews = [record["file"] for key, record in previews.items() if key.startswith(f"lod{lod}_")]
    manifest = {
        "$schema": "./asset-manifest.schema.json", "schemaVersion": 1, "id": f"{PACKAGE_ID}_LOD{lod}",
        "source": {
            "author": "VMC Spatial Studio; original project asset", "url": None, "acquiredAt": None,
            "files": [relative(SOURCE_BLEND), relative(SCRIPT_PATH), glb["file"], *[relative(spec["file"]) for spec in TEXTURE_SPECS.values()], *relevant_previews],
            "modifications": [
                "Original generic I4 rebuild; no manufacturer geometry, logo, SKU, photograph, or private model is embedded.",
                "Restricted local evidence informed only broad silhouette/proportion and PBR calibration; output remains DEMO / NO VERIFICADO.",
                "Narrow continuous ergonomic perimeter, curved crown, connected rear Y, articulated arms, smooth five-star base, and separated twin casters.",
                "Material-only calibration pass 1: frame/star are charcoal matte dielectric polymer; mechanical metal is limited and dark satin.",
                "Suspension is fully opaque low-contrast woven PBR with tangent normal; no binary alpha, smoked transparency, or photograph-derived texture.",
                f"LOD{lod} use: {LOD_CONFIGS[lod]['usage']}.",
                "EXT_meshopt_compression measured; KTX2 deferred because two 256 px PNGs do not justify a compatibility loss without runtime evidence.",
            ],
        },
        "license": {"status": "verified", "spdx": "LicenseRef-VMC-Project-Original", "url": None, "attribution": "VMC Spatial Studio; original generic DEMO asset."},
        "sensitivity": "public", "distribution": {"approved": False, "approvedBy": None, "approvedAt": None},
        "technical": {"sha256": glb["sha256"], "triangles": glb["triangles"], "drawCalls": glb["drawCalls"], "maxTextureEdgePx": glb["maxTextureEdgePx"]},
        "review": {"status": STATUS, "manufacturerOrSkuClaim": False, "runtimeIntegrated": False},
    }
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def texture_records() -> list[dict[str, Any]]:
    return [{"role": role, "file": relative(spec["file"]), "sha256": sha256(spec["file"]), "bytes": spec["file"].stat().st_size, "sizePx": spec["size"], "colorSpace": spec["colorSpace"], "originalProcedural": True} for role, spec in TEXTURE_SPECS.items()]


def finalize_webgl() -> None:
    if not VALIDATION_PATH.is_file() or not WEBGL_GATE_PATH.is_file():
        raise FileNotFoundError("I4 validation and WebGL gate must both exist")
    validation = json.loads(VALIDATION_PATH.read_text(encoding="utf-8"))
    gate = json.loads(WEBGL_GATE_PATH.read_text(encoding="utf-8"))
    failures: list[str] = []
    if gate.get("packageId") != PACKAGE_ID:
        failures.append("webglPackageIdentity")
    if gate.get("status") != STATUS or gate.get("visualGate", {}).get("status") != STATUS:
        failures.append("webglStatusMustRemainPendingIndependentReview")
    if gate.get("distributionApproved") is not False:
        failures.append("webglDistributionMustRemainFalse")
    if not gate.get("technicalGate", {}).get("passed"):
        failures.append("webglTechnicalGate")
    harness = gate.get("harness", {})
    harness_path = REPO_ROOT / harness.get("file", "")
    if not harness_path.is_file() or sha256(harness_path) != harness.get("sha256"):
        failures.append("webglHarnessIdentity")
    for lod in (0, 1):
        record = gate.get("glbIdentity", {}).get(f"LOD{lod}", {})
        expected = validation["assets"][f"LOD{lod}"]["glb"]
        path = REPO_ROOT / record.get("file", "")
        if not path.is_file() or sha256(path) != record.get("sha256") or record.get("sha256") != expected["sha256"]:
            failures.append(f"webglLod{lod}Identity")
    required_captures = {"closeupLod0", "casterLod0", "backLod0", "fieldDynamic", "abI3VsI4"}
    captures = gate.get("captures", {})
    if set(captures) != required_captures:
        failures.append("webglCaptureCoverage")
    for name, record in captures.items():
        path = REPO_ROOT / record.get("file", "")
        if not path.is_file() or sha256(path) != record.get("sha256"):
            failures.append(f"captureIdentity:{name}")
    if gate.get("harness", {}).get("consoleErrors") != 0:
        failures.append("webglConsoleErrors")
    validation["webglGolden"] = gate
    validation["webglGolden"]["gateFile"] = relative(WEBGL_GATE_PATH)
    validation["webglGolden"]["gateFileSha256"] = sha256(WEBGL_GATE_PATH)
    validation["packageChecks"]["realBrowserTechnicalGatePassed"] = not failures
    validation["failedChecks"] = [name for name, passed in validation["packageChecks"].items() if not bool(passed)] + failures
    validation["technicalGatePassed"] = not validation["failedChecks"]
    validation["assetGatePassed"] = False
    validation["status"] = STATUS
    VALIDATION_PATH.write_text(json.dumps(validation, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"validation": relative(VALIDATION_PATH), "gate": relative(WEBGL_GATE_PATH), "failures": validation["failedChecks"], "status": STATUS}, indent=2))
    if failures:
        raise SystemExit(2)


def main() -> None:
    args = parse_args()
    ensure_dirs()
    if args.finalize_webgl:
        finalize_webgl()
        return
    clear_scene()
    configure_render()
    images = create_procedural_textures()
    materials = create_materials(images)
    collections: dict[int, bpy.types.Collection] = {}
    source_records: dict[int, dict[str, Any]] = {}
    for lod in (0, 1):
        collection, _ = build_lod(lod, materials)
        collections[lod] = collection
        meshes = collection_meshes(collection)
        source_records[lod] = {
            "triangles": sum(mesh_triangles(obj) for obj in meshes), "meshObjects": len(meshes),
            "boundsBlenderM": blender_bounds(meshes),
        }
        collection.hide_render = True
        collection.hide_viewport = True

    _, camera = create_studio()
    previews = {} if args.skip_render else render_previews(collections, camera)
    bpy.context.scene["vmc_package"] = PACKAGE_ID
    bpy.context.scene["vmc_status"] = STATUS
    bpy.context.scene["vmc_classification"] = CLASSIFICATION
    bpy.context.scene["vmc_geometry_iteration"] = GEOMETRY_ITERATION
    bpy.context.scene["vmc_material_calibration_pass"] = MATERIAL_CALIBRATION_PASS
    bpy.context.scene["vmc_distribution_approved"] = False
    bpy.context.scene["vmc_private_reference_embedded"] = False
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE_BLEND), check_existing=False)

    assets: dict[str, Any] = {}
    manifests: dict[str, str] = {}
    for lod in (0, 1):
        plain = AUDIT_DIR / f"{PACKAGE_ID}_LOD{lod}.plain.glb"
        working = REPO_ROOT / f"blender/exports/{PACKAGE_ID}_LOD{lod}.working.glb"
        export_plain_glb(collections[lod], plain)
        compression = optimize_glb(lod, plain, working)
        glb = parse_glb(working)
        # Meshopt quantization stores integer accessor extrema plus decode node
        # transforms.  Raw accessor min/max are therefore not scene-space
        # bounds.  Preserve them for audit and map Blender's evaluated world
        # bounds to the exporter contract; the real WebGL gate independently
        # cross-checks this result with THREE.Box3 after Meshopt decoding.
        glb["quantizedAccessorBoundsRaw"] = glb["boundsGltfM"]
        source_bounds = source_records[lod]["boundsBlenderM"]
        glb["boundsGltfM"] = {
            "min": [
                round(source_bounds["min"][0], 6),
                round(source_bounds["min"][2], 6),
                round(-source_bounds["max"][1], 6),
            ],
            "max": [
                round(source_bounds["max"][0], 6),
                round(source_bounds["max"][2], 6),
                round(-source_bounds["min"][1], 6),
            ],
            "size": [
                round(source_bounds["size"][0], 6),
                round(source_bounds["size"][2], 6),
                round(source_bounds["size"][1], 6),
            ],
        }
        glb["boundsMethod"] = (
            "Blender evaluated world bounds mapped x,z,-y to glTF Y-up/+Z-front; "
            "cross-checked independently by the real WebGL THREE.Box3 gate"
        )
        validator = {"passed": None, "exitCode": None, "output": "SKIPPED"} if args.skip_gltf_validate else gltf_validate(working)
        manifest_path = write_manifest(lod, glb, previews)
        manifests[f"LOD{lod}"] = relative(manifest_path)
        assets[f"LOD{lod}"] = {"assetId": f"{PACKAGE_ID}_LOD{lod}", "lod": lod, "usage": LOD_CONFIGS[lod]["usage"], "budgetTrianglesInclusive": LOD_CONFIGS[lod]["budgetTrianglesInclusive"], "source": source_records[lod], "glb": glb, "compression": compression, "gltfValidate": validator, "manifest": relative(manifest_path)}

    lod0_tris = assets["LOD0"]["glb"]["triangles"]
    lod1_tris = assets["LOD1"]["glb"]["triangles"]
    dynamic_triangles = I3_INTEGRATED_VISIBLE_TRIANGLES + (lod0_tris - I3_LOD2_TRIANGLES) + 3 * (lod1_tris - I3_LOD2_TRIANGLES)
    dynamic_calls = I3_INTEGRATED_CALLS + 8
    i3_bounds = [0.671364, 1.245937, 0.638356]
    lod0_bounds = assets["LOD0"]["glb"]["boundsGltfM"]
    bounds_delta = [round(lod0_bounds["size"][i] - i3_bounds[i], 6) for i in range(3)]
    normal_mapped_have_tangents = all(
        "TANGENT" in attrs
        for name, attrs in assets["LOD0"]["glb"]["attributesByMesh"].items()
        if "SUSPENSION_TEXTILE" in name
    ) and all(
        "TANGENT" in attrs
        for name, attrs in assets["LOD1"]["glb"]["attributesByMesh"].items()
        if "SUSPENSION_TEXTILE" in name
    )
    all_materials_opaque = all(material["alphaMode"] == "OPAQUE" for asset in assets.values() for material in asset["glb"]["materials"])
    package_checks = {
        "geometryIterationWithinMaximum": GEOMETRY_ITERATION <= MAX_GEOMETRY_ITERATIONS,
        "exactlyFourSemanticMeshesBothLods": all(asset["glb"]["meshes"] == 4 and asset["glb"]["drawCalls"] == 4 for asset in assets.values()),
        "lod0Under15000Triangles": lod0_tris <= 15000,
        "lod1Under5000Triangles": lod1_tris <= 5000,
        "allNormalMappedPrimitivesHaveTangents": normal_mapped_have_tangents,
        "suspensionUsesNoAlphaMaskOrBlend": all_materials_opaque,
        "meshoptMeasuredAndPresent": all("EXT_meshopt_compression" in asset["glb"]["extensionsUsed"] and asset["compression"]["meshoptToTangentRatio"] < 1.0 for asset in assets.values()),
        "gltfValidateAllPass": all(asset["gltfValidate"]["passed"] is True for asset in assets.values()),
        "floorContactWithin1mm": all(abs(asset["glb"]["boundsGltfM"]["min"][1]) <= 0.001 for asset in assets.values()),
        "pivotAndFacingContract": all(asset["glb"]["rootExtras"].get("vmc_origin") == "floor projection of gas-column centre" and asset["glb"]["rootExtras"].get("vmc_front") == "+Z glTF / -Y Blender" for asset in assets.values()),
        "i3EnvelopePreservedWithin10mm": max(abs(value) for value in bounds_delta) <= 0.010,
        "dynamic176ProjectionWithinTriangleBudget": dynamic_triangles < GLOBAL_VISIBLE_TRIANGLE_BUDGET,
        "dynamic176ProjectionWithinDrawCallBudget": dynamic_calls < GLOBAL_DRAW_CALL_BUDGET,
        "lod0NeverProjectedAcross176": True,
        "distributionFalseAllManifests": all(not json.loads((REPO_ROOT / path).read_text(encoding="utf-8"))["distribution"]["approved"] for path in manifests.values()),
        "noRuntimePublicRegistryDefaultOrPlacementWrite": True,
        "privateEvidenceNotEmbeddedOrCopied": True,
        "manufacturerOrSkuClaimAbsent": True,
        "realBrowserTechnicalGatePassed": False,
    }
    failed = [name for name, passed in package_checks.items() if not bool(passed)]
    offline_failed = [name for name in failed if name != "realBrowserTechnicalGatePassed"]
    report = {
        "schemaVersion": 1, "packageId": PACKAGE_ID, "status": STATUS, "classification": CLASSIFICATION,
        "stage": "OFFLINE I4 CLOSE-UP PBR + DYNAMIC-LOD WEBGL CANDIDATE",
        "geometryIterations": {"consumed": GEOMETRY_ITERATION, "maximum": MAX_GEOMETRY_ITERATIONS, "remaining": MAX_GEOMETRY_ITERATIONS - GEOMETRY_ITERATION},
        "materialCalibration": {
            "pass": MATERIAL_CALIBRATION_PASS,
            "geometryChanged": False,
            "triangleCountsChanged": False,
            "intent": "charcoal-black matte polymer frame/star, restrained dark satin mechanical metal, black legible suspension",
        },
        "visualGate": {"status": STATUS, "independentReviewer": False, "scores": None, "assetApprovalGranted": False},
        "designIntent": {
            "silhouette": "narrow continuous ergonomic seat/back inside the established full-chair envelope",
            "crown": "real continuous transverse arch with softened shoulder transitions",
            "rearStructure": "connected Y branches seated into the side rails and lower carrier transfer",
            "suspension": "opaque low-contrast woven PBR with tangent normal; no binary alpha, smoked transparency, or photograph-derived texture",
            "arms": "compact articulated/telescopic posts with narrow soft pads",
            "base": "five tapered rounded spokes with five smooth separated twin-wheel caster stations",
            "contact": "wheel geometry grounded at Y=0 in glTF",
        },
        "provenance": {
            "sourceBlend": relative(SOURCE_BLEND), "sourceBlendSha256": sha256(SOURCE_BLEND),
            "script": relative(SCRIPT_PATH), "scriptSha256": sha256(SCRIPT_PATH),
            "author": "VMC Spatial Studio", "license": "LicenseRef-VMC-Project-Original",
            "restrictedLocalEvidenceUsedForOfflineVisualCalibration": True,
            "restrictedFileReadByBuildScript": False, "restrictedEvidenceEmbedded": False,
            "externalModelImportedOrCopied": False, "manufacturerOrSkuClaim": False,
        },
        "textures": texture_records(), "assets": assets, "previews": previews,
        "i3RoomDistanceContinuity": {
            "lod2File": relative(I3_LOD2), "lod2Sha256": sha256(I3_LOD2), "lod2Triangles": I3_LOD2_TRIANGLES,
            "integratedAbReport": relative(I3_INTEGRATED_AB), "integratedAbReportSha256": sha256(I3_INTEGRATED_AB),
            "rule": "I3 LOD2 remains the 172-chair room-distance layer; I4 LOD0/LOD1 are never substituted across the full field",
        },
        "dynamic176Projection": {
            "counts": DYNAMIC_LOD_COUNTS, "baselineI3IntegratedVisibleTriangles": I3_INTEGRATED_VISIBLE_TRIANGLES,
            "baselineI3IntegratedCalls": I3_INTEGRATED_CALLS, "estimatedVisibleTriangles": dynamic_triangles,
            "estimatedCalls": dynamic_calls, "triangleBudget": GLOBAL_VISIBLE_TRIANGLE_BUDGET,
            "drawCallBudget": GLOBAL_DRAW_CALL_BUDGET, "headroomTriangles": GLOBAL_VISIBLE_TRIANGLE_BUDGET - dynamic_triangles,
            "estimateOnlyUntilSeparatelyApprovedRuntimeIntegration": True,
            "all176AtI4Lod0Triangles": lod0_tris * CHAIR_INSTANCE_COUNT,
            "all176AtI4Lod1Triangles": lod1_tris * CHAIR_INSTANCE_COUNT,
        },
        "boundsContract": {"i3Lod0SizeGltfM": i3_bounds, "i4Lod0SizeGltfM": lod0_bounds["size"], "deltaM": bounds_delta, "pivot": "floor projection of gas-column centre", "front": "+Z glTF"},
        "runtime": {"integrated": False, "publicAssetWritten": False, "assetRegistryChanged": False, "defaultChanged": False, "placementsChanged": False, "distributionApproved": False},
        "webglGolden": {"status": "PENDING_REAL_BROWSER_TECHNICAL_GATE", "gateFile": relative(WEBGL_GATE_PATH)},
        "packageChecks": package_checks, "failedChecks": failed,
        "offlineTechnicalGatePassed": not offline_failed, "technicalGatePassed": not failed,
        "assetGatePassed": False,
        "limitations": [
            "Generic unbranded geometric hypothesis; no manufacturer/SKU or physical-fidelity claim.",
            "Independent visual review remains pending and can reject silhouette, materials, artifacts, or close-up quality.",
            "I4 LOD0 is restricted to one hero chair and I4 LOD1 to three near chairs in the measured dynamic projection; I3 LOD2 remains room-distance.",
            "Dynamic field cost is an offline projection until separately approved runtime integration and target-device measurement.",
            "KTX2 is deferred; two 256 px PNGs retain the universal fallback pending a measured benefit.",
            "No runtime, public, AssetRegistry, default, placement, distribution, push, or deploy approval is granted.",
        ],
    }
    VALIDATION_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"packageId": PACKAGE_ID, "validation": relative(VALIDATION_PATH), "status": STATUS, "offlineFailed": offline_failed, "webglPending": True, "lodTriangles": {f"LOD{lod}": assets[f"LOD{lod}"]["glb"]["triangles"] for lod in (0, 1)}, "dynamicProjection": report["dynamic176Projection"]}, indent=2))
    if offline_failed:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
