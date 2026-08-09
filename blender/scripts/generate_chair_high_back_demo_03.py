#!/usr/bin/env python3
"""Build the third and final procedural VMC high-back chair comparison.

VMC_CHAIR_HIGH_BACK_DEMO_03 is an offline review package. It preserves the
technical contract proven by iterations 01/02 while replacing the geometry
and woven material required by the independent iteration-02 critique. The
generator never opens, imports or embeds restricted photographs, quarantine
assets or branded manufacturer content.

Run from the repository root:

    blender --background --factory-startup \
      --python blender/scripts/generate_chair_high_back_demo_03.py
"""

from __future__ import annotations

import importlib.util
import json
import math
import struct
from pathlib import Path
from typing import Any, Sequence

import bmesh
import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
V2_SCRIPT = SCRIPT_PATH.with_name("generate_chair_high_back_demo_02.py")
SPEC = importlib.util.spec_from_file_location("vmc_chair_demo_02_harness", V2_SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load chair iteration-02 harness: {V2_SCRIPT}")
v2 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(v2)
base = v2.base


PACKAGE_ID = "VMC_CHAIR_HIGH_BACK_DEMO_03"
GENERATOR_VERSION = "3.0.0"
WOVEN_TEXTURE_SIZE = 128

# Front is -Y in Blender. Compared with iteration 02, the seat is 85 mm
# shallower, the waterfall is reduced, and the back follows a visible S curve:
# forward at the lumbar waist, progressively reclined through the shoulders.
SUSPENSION_ROWS = (
    (-0.315, 0.484, 0.465),
    (-0.294, 0.507, 0.512),
    (-0.235, 0.526, 0.542),
    (-0.145, 0.535, 0.558),
    (-0.045, 0.533, 0.555),
    (0.055, 0.524, 0.535),
    (0.125, 0.505, 0.495),
    (0.170, 0.570, 0.455),
    (0.175, 0.675, 0.430),
    (0.195, 0.800, 0.442),
    (0.230, 0.925, 0.462),
    (0.265, 1.055, 0.472),
    (0.285, 1.155, 0.455),
    (0.290, 1.220, 0.420),
    (0.280, 1.243, 0.392),
)

ASSETS = (
    {
        "id": f"{PACKAGE_ID}_LOD0",
        "lod": 0,
        "budgetTrianglesInclusive": 6000,
        "surfaceRows": tuple(range(len(SUSPENSION_ROWS))),
        "surfaceColumns": 14,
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
        "surfaceRows": (0, 1, 2, 3, 5, 6, 7, 8, 10, 12, 14),
        "surfaceColumns": 7,
        "tubeSides": 6,
        "cylinderSides": 8,
        "bevelSegments": 1,
        "dualCasters": True,
        "casterForks": True,
    },
    {
        "id": f"{PACKAGE_ID}_LOD2",
        "lod": 2,
        "budgetTrianglesInclusive": 700,
        "surfaceRows": (0, 2, 4, 6, 8, 11, 14),
        "surfaceColumns": 3,
        "tubeSides": 4,
        "cylinderSides": 5,
        "bevelSegments": 0,
        "dualCasters": False,
        "casterForks": False,
    },
)


base.SCRIPT_PATH = SCRIPT_PATH
base.GENERATOR_VERSION = GENERATOR_VERSION
base.PACKAGE_ID = PACKAGE_ID
base.NOMINAL_HEIGHT_M = 1.272
base.WOVEN_TEXTURE_SIZE = WOVEN_TEXTURE_SIZE
base.ASSETS = ASSETS
base.SUSPENSION_ROWS = SUSPENSION_ROWS

_export_glb_harness = base.export_glb
_root_empty_01 = v2._root_empty_01
_write_manifest_01 = v2._write_manifest_01


def create_woven_image_03() -> bpy.types.Image:
    """Generate a power-of-two cutout weave with moderate screen frequency."""
    image = bpy.data.images.new(
        "VMC_CHAIR_WOVEN_MASK_128",
        width=WOVEN_TEXTURE_SIZE,
        height=WOVEN_TEXTURE_SIZE,
        alpha=True,
        float_buffer=False,
    )
    pixels: list[float] = []
    for y in range(WOVEN_TEXTURE_SIZE):
        for x in range(WOVEN_TEXTURE_SIZE):
            warp = x % 16 in (0, 1, 2)
            weft = y % 16 in (0, 1)
            diagonal = (x + y) % 32 in (0, 1)
            thread = warp or weft or diagonal
            over_under = ((x // 16) + (y // 16)) % 2 == 0
            if thread:
                shade = 0.020 if over_under else 0.0155
                alpha = 1.0
            else:
                shade = 0.006
                alpha = 0.0
            pixels.extend((shade, shade * 1.035, shade * 1.075, alpha))
    image.pixels.foreach_set(pixels)
    image.alpha_mode = "STRAIGHT"
    image.pack()
    return image


def create_mesh_material_03(image: bpy.types.Image) -> bpy.types.Material:
    material = base.create_material(
        "MAT_CHAIR_SUSPENSION_MESH",
        (0.014, 0.016, 0.019, 1.0),
        metallic=0.0,
        roughness=0.88,
    )
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    texture = nodes.new("ShaderNodeTexImage")
    texture.name = "VMC_WEBGL_STABLE_WOVEN_MASK"
    texture.image = image
    texture.interpolation = "Linear"
    links.new(texture.outputs["Color"], base.material_input(bsdf, ("Base Color",)))
    links.new(texture.outputs["Alpha"], base.material_input(bsdf, ("Alpha",)))
    material.use_backface_culling = False
    material.alpha_threshold = 0.45
    try:
        material.blend_method = "CLIP"
    except (AttributeError, TypeError):
        material.surface_render_method = "DITHERED"
    return material


def create_materials_03() -> dict[str, bpy.types.Material]:
    woven_image = create_woven_image_03()
    return {
        "frame": base.create_material(
            "MAT_CHAIR_FRAME_BLACK_POLYMER",
            (0.0045, 0.0055, 0.0070, 1.0),
            metallic=0.0,
            roughness=0.60,
        ),
        "mesh": create_mesh_material_03(woven_image),
        "metal": base.create_material(
            "MAT_CHAIR_DARK_METAL",
            (0.009, 0.011, 0.014, 1.0),
            metallic=0.12,
            roughness=0.64,
        ),
        "rubber": base.create_material(
            "MAT_CHAIR_CASTER_RUBBER",
            (0.004, 0.005, 0.0065, 1.0),
            metallic=0.0,
            roughness=0.90,
        ),
        "studio": base.create_material(
            "MAT_CHAIR_STUDIO_FLOOR",
            (0.12, 0.135, 0.16, 1.0),
            metallic=0.0,
            roughness=0.68,
        ),
        "clay": base.create_material(
            "MAT_CHAIR_CLAY_REVIEW",
            (0.22, 0.235, 0.255, 1.0),
            metallic=0.0,
            roughness=0.74,
        ),
    }


def _suspension_point(row_index: int, normalized_x: float) -> Vector:
    y, z, width = SUSPENSION_ROWS[row_index]
    profile = 1.0 - normalized_x * normalized_x
    point = Vector((normalized_x * width * 0.5, y, z))
    if row_index <= 6:
        dish = 0.006 + (0.005 if row_index in (2, 3, 4) else 0.0)
        point.z -= profile * dish
        if row_index == 0:
            point.y += profile * 0.004
    else:
        lumbar_weight = max(0.0, 1.0 - abs(row_index - 9) / 4.0)
        point.y -= profile * (0.013 + lumbar_weight * 0.015)
    if row_index == len(SUSPENSION_ROWS) - 1:
        point.z += profile * 0.012
    return point


def make_suspension_03(
    asset: dict[str, Any],
    collection: bpy.types.Collection,
    material: bpy.types.Material,
) -> bpy.types.Object:
    row_indices = tuple(int(value) for value in asset["surfaceRows"])
    columns = int(asset["surfaceColumns"])
    outer: list[tuple[float, float, float]] = []
    inner: list[tuple[float, float, float]] = []
    uv_rows: list[tuple[float, float]] = []

    for selected_index, row_index in enumerate(row_indices):
        previous_index = row_indices[max(0, selected_index - 1)]
        following_index = row_indices[min(len(row_indices) - 1, selected_index + 1)]
        previous = SUSPENSION_ROWS[previous_index]
        following = SUSPENSION_ROWS[following_index]
        tangent = Vector((0.0, following[0] - previous[0], following[1] - previous[1]))
        tangent.normalize()
        normal = Vector((0.0, -tangent.z, tangent.y)).normalized()
        if row_index <= 2:
            thickness = 0.015 if asset["lod"] == 0 else 0.013
        elif row_index <= 6:
            thickness = 0.010 if asset["lod"] == 0 else 0.011
        else:
            thickness = 0.0065 if asset["lod"] == 0 else 0.008
        for column in range(columns + 1):
            u = column / columns
            normalized_x = u * 2.0 - 1.0
            point = _suspension_point(row_index, normalized_x)
            outer.append(tuple(point + normal * (thickness * 0.5)))
            inner.append(tuple(point - normal * (thickness * 0.5)))
            uv_rows.append(
                (u * 1.75, selected_index / max(1, len(row_indices) - 1) * 2.65)
            )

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

    obj = base.mesh_object(
        collection,
        f"{asset['id']}_CONTINUOUS_SUSPENSION",
        vertices,
        faces,
        material,
        uvs_by_vertex=uvs,
    )
    base.shade_by_angle(obj, 64.0)
    return obj


def build_perimeter_and_spine_03(
    asset: dict[str, Any],
    collection: bpy.types.Collection,
    material: bpy.types.Material,
) -> None:
    row_indices = tuple(int(value) for value in asset["surfaceRows"])
    sides = int(asset["tubeSides"])
    left = []
    right = []
    for row_index in row_indices:
        y, z, width = SUSPENSION_ROWS[row_index]
        left.append((-width * 0.5, y, z))
        right.append((width * 0.5, y, z))

    top_y, top_z, top_width = SUSPENSION_ROWS[-1]
    crown_interior = [
        (
            u * top_width * 0.5,
            top_y - (1.0 - u * u) * 0.003,
            top_z + (1.0 - u * u) * 0.012,
        )
        for u in (-0.72, -0.42, 0.0, 0.42, 0.72)
    ]
    # One continuous sweep replaces four intersecting rails. This removes the
    # clipped ears at the crown while keeping the sides and top visually fused.
    perimeter = tuple(left + crown_interior + list(reversed(right)))
    v2.ellipse_path(
        collection,
        f"{asset['id']}_CONTINUOUS_PERIMETER_BLADE",
        perimeter,
        radii_a=0.014 if asset["lod"] < 2 else 0.015,
        radii_b=0.0068 if asset["lod"] < 2 else 0.0075,
        sides=sides,
        material=material,
    )

    front_y, front_z, front_width = SUSPENSION_ROWS[0]
    front_points = tuple(
        (
            u * front_width * 0.5,
            front_y - (1.0 - u * u) * 0.002,
            front_z - (1.0 - u * u) * 0.005,
        )
        for u in (-1.0, -0.5, 0.0, 0.5, 1.0)
    )
    v2.ellipse_path(
        collection,
        f"{asset['id']}_MODERATE_WATERFALL_RAIL",
        front_points,
        radii_a=0.012,
        radii_b=0.0065,
        sides=sides,
        material=material,
    )

    # The spine is roughly 30% finer than iteration 02 and its Y sweep follows
    # the same forward-lumbar / reclined-shoulder progression as the suspension.
    v2.ellipse_path(
        collection,
        f"{asset['id']}_Y_SPINE_CENTRE_BLADE",
        (
            (0.0, 0.143, 0.468),
            (0.0, 0.168, 0.575),
            (0.0, 0.190, 0.700),
            (0.0, 0.218, 0.815),
        ),
        radii_a=(0.0225, 0.0200, 0.0160, 0.0135),
        radii_b=(0.0085, 0.0075, 0.0062, 0.0055),
        sides=sides,
        material=material,
    )
    for side in (-1.0, 1.0):
        v2.ellipse_path(
            collection,
            f"{asset['id']}_Y_SPINE_CURVE_{'L' if side < 0 else 'R'}",
            (
                (0.0, 0.218, 0.815),
                (side * 0.060, 0.229, 0.875),
                (side * 0.140, 0.248, 0.955),
                (side * 0.215, 0.272, 1.045),
            ),
            radii_a=(0.0140, 0.0125, 0.0105, 0.0090),
            radii_b=(0.0060, 0.0055, 0.0048, 0.0040),
            sides=sides,
            material=material,
        )


def build_arms_and_mechanism_03(
    asset: dict[str, Any],
    collection: bpy.types.Collection,
    frame_material: bpy.types.Material,
) -> None:
    sides = int(asset["tubeSides"])
    bevel_segments = int(asset["bevelSegments"])
    for side in (-1.0, 1.0):
        v2.ellipse_path(
            collection,
            f"{asset['id']}_INTEGRATED_ARM_SUPPORT_{'L' if side < 0 else 'R'}",
            (
                (side * 0.238, 0.070, 0.475),
                (side * 0.257, 0.040, 0.545),
                (side * 0.274, 0.005, 0.625),
                (side * 0.282, -0.050, 0.695),
                (side * 0.282, -0.125, 0.735),
            ),
            radii_a=(0.022, 0.020, 0.018, 0.016, 0.014),
            radii_b=(0.012, 0.011, 0.010, 0.009, 0.008),
            sides=sides,
            material=frame_material,
        )
        base.rounded_box(
            collection,
            f"{asset['id']}_ARM_PAD_{'L' if side < 0 else 'R'}",
            (0.068, 0.210, 0.030),
            (side * 0.282, -0.142, 0.754),
            frame_material,
            bevel=0.012 if bevel_segments else 0.0,
            bevel_segments=bevel_segments,
        )

    base.rounded_box(
        collection,
        f"{asset['id']}_COMPACT_TILT_SHELL",
        (0.220, 0.190, 0.060),
        (0.0, 0.032, 0.438),
        frame_material,
        bevel=0.020 if bevel_segments else 0.0,
        bevel_segments=bevel_segments,
    )


def spoke_prism_03(
    collection: bpy.types.Collection,
    name: str,
    *,
    angle: float,
    material: bpy.types.Material,
    detailed: bool,
) -> bpy.types.Object:
    radial = Vector((math.sin(angle), math.cos(angle), 0.0))
    tangent = Vector((math.cos(angle), -math.sin(angle), 0.0))
    if detailed:
        stations = (
            (0.042, 0.000, 0.030, 0.069, 0.095),
            (0.135, 0.006, 0.026, 0.058, 0.082),
            (0.225, 0.004, 0.018, 0.044, 0.064),
            (0.292, 0.000, 0.011, 0.035, 0.051),
        )
    else:
        stations = (
            (0.042, 0.000, 0.030, 0.069, 0.095),
            (0.292, 0.000, 0.011, 0.035, 0.051),
        )
    vertices: list[tuple[float, float, float]] = []
    for radius, sweep, half_width, bottom, top in stations:
        center = radial * radius + tangent * sweep
        vertices.extend(
            (
                tuple(center - tangent * half_width + Vector((0, 0, bottom))),
                tuple(center + tangent * half_width + Vector((0, 0, bottom))),
                tuple(center - tangent * half_width + Vector((0, 0, top))),
                tuple(center + tangent * half_width + Vector((0, 0, top))),
            )
        )
    faces: list[tuple[int, ...]] = []
    for station in range(len(stations) - 1):
        current = station * 4
        following = (station + 1) * 4
        faces.extend(
            (
                (current, current + 1, following + 1, following),
                (current + 2, following + 2, following + 3, current + 3),
                (current, following, following + 2, current + 2),
                (current + 1, current + 3, following + 3, following + 1),
            )
        )
    faces.append((0, 2, 3, 1))
    last = (len(stations) - 1) * 4
    faces.append((last, last + 1, last + 3, last + 2))
    obj = base.mesh_object(collection, name, vertices, faces, material)
    base.shade_by_angle(obj, 48.0)
    return obj


def build_base_and_casters_03(
    asset: dict[str, Any],
    collection: bpy.types.Collection,
    metal_material: bpy.types.Material,
    rubber_material: bpy.types.Material,
) -> None:
    cylinder_sides = int(asset["cylinderSides"])
    tube_sides = int(asset["tubeSides"])
    base.cylinder(
        collection,
        f"{asset['id']}_GAS_LIFT",
        radius=0.024,
        depth=0.286,
        vertices=cylinder_sides,
        location=(0.0, 0.0, 0.277),
        axis=(0.0, 0.0, 1.0),
        material=metal_material,
    )
    base.cylinder(
        collection,
        f"{asset['id']}_BASE_HUB",
        radius=0.044,
        depth=0.065,
        vertices=cylinder_sides,
        location=(0.0, 0.0, 0.101),
        axis=(0.0, 0.0, 1.0),
        material=metal_material,
    )

    for spoke_index in range(5):
        angle = spoke_index / 5.0 * math.tau
        radial = Vector((math.sin(angle), math.cos(angle), 0.0))
        tangent = Vector((math.cos(angle), -math.sin(angle), 0.0))
        spoke_prism_03(
            collection,
            f"{asset['id']}_ORGANIC_SPOKE_{spoke_index + 1}",
            angle=angle,
            material=metal_material,
            detailed=asset["lod"] < 2,
        )
        if asset["casterForks"]:
            v2.ellipse_path(
                collection,
                f"{asset['id']}_CASTER_FORK_{spoke_index + 1}",
                (
                    tuple(radial * 0.280 + Vector((0, 0, 0.049))),
                    tuple(radial * 0.308 + Vector((0, 0, 0.028))),
                ),
                radii_a=0.006,
                radii_b=0.0045,
                sides=tube_sides,
                material=metal_material,
            )

        wheel_contact_z = 0.0178 if cylinder_sides == 5 else 0.022
        wheel_center = radial * 0.308 + Vector((0.0, 0.0, wheel_contact_z))
        offsets = (-0.009, 0.009) if asset["dualCasters"] else (0.0,)
        for wheel_index, offset in enumerate(offsets):
            location = wheel_center + tangent * offset
            base.cylinder(
                collection,
                f"{asset['id']}_CASTER_{spoke_index + 1}_{wheel_index + 1}",
                radius=0.022,
                depth=0.010 if asset["dualCasters"] else 0.022,
                vertices=cylinder_sides,
                location=tuple(location),
                axis=tuple(tangent),
                material=rubber_material,
            )


def root_empty_03(
    collection: bpy.types.Collection,
    asset: dict[str, Any],
) -> bpy.types.Object:
    root = _root_empty_01(collection, asset)
    root["vmc_revision"] = "golden asset comparison iteration 03; final procedural hypothesis"
    root["vmc_visual_gate"] = "FAIL_INDEPENDENT_REVIEW_FREEZE_METHOD"
    root["vmc_mesh_strategy"] = "alpha MASK woven cutout; no alpha blending"
    root["vmc_iteration_policy"] = (
        "FREEZE_METHOD at 2.4/5; route to authorized asset or manual measured Blender model"
    )
    return root


def _rewrite_suspension_alpha_mask(glb_path: Path) -> None:
    raw = glb_path.read_bytes()
    magic, version, _total_length = struct.unpack_from("<4sII", raw, 0)
    if magic != b"glTF" or version != 2:
        raise RuntimeError(f"Unexpected GLB header: {glb_path}")
    chunks: list[tuple[int, bytes]] = []
    offset = 12
    material_found = False
    while offset < len(raw):
        chunk_length, chunk_type = struct.unpack_from("<II", raw, offset)
        data = raw[offset + 8 : offset + 8 + chunk_length]
        offset += 8 + chunk_length
        if chunk_type == 0x4E4F534A:
            document = json.loads(data.rstrip(b" \t\r\n\x00").decode("utf-8"))
            for material in document.get("materials", []):
                if material.get("name") == "MAT_CHAIR_SUSPENSION_MESH":
                    material["alphaMode"] = "MASK"
                    material["alphaCutoff"] = 0.45
                    material_found = True
            data = json.dumps(
                document,
                separators=(",", ":"),
                ensure_ascii=False,
            ).encode("utf-8")
            data += b" " * ((4 - len(data) % 4) % 4)
        chunks.append((chunk_type, data))
    if not material_found:
        raise RuntimeError(f"Suspension material absent from {glb_path}")
    body = b"".join(
        struct.pack("<II", len(data), chunk_type) + data
        for chunk_type, data in chunks
    )
    glb_path.write_bytes(struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body)


def export_glb_03(
    collection: bpy.types.Collection,
    glb_path: Path,
    *,
    meshopt: bool,
) -> None:
    _export_glb_harness(collection, glb_path, meshopt=meshopt)
    _rewrite_suspension_alpha_mask(glb_path)


def write_manifest_03(
    repo_root: Path,
    manifest_dir: Path,
    source_path: Path,
    glb_path: Path,
    preview_paths: dict[str, Path],
    asset: dict[str, Any],
    glb_metrics: dict[str, Any],
) -> Path:
    path = _write_manifest_01(
        repo_root,
        manifest_dir,
        source_path,
        glb_path,
        preview_paths,
        asset,
        glb_metrics,
    )
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["source"]["modifications"] = [
        "Authored from scratch by a deterministic Blender script at 1 unit = 1 metre.",
        "Generic unbranded high-back chair; no logos, manufacturer mesh or manufacturer texture embedded.",
        "Restricted user photos and quarantined assets are not read, imported or referenced by the generator.",
        "Approximate visual proportions only; measurements and SKU remain DEMO / NO VERIFICADO.",
        "Iteration 03: shorter, fuller ergonomic seat with a moderate waterfall and a continuous visible lumbar S curve.",
        "Iteration 03: single-piece matte perimeter sweep removes crown ears; tapered waist transitions smoothly into the shoulders.",
        "Iteration 03: integrated curved arm supports replace floating rods/collars; the rear Y-spine is approximately 30 percent finer and follows the back curve.",
        "Iteration 03: reduced-radius organic five-spoke base with small dual casters on LOD0/LOD1.",
        "Original 128 px power-of-two woven cutout generated in Blender; glTF uses alpha MASK with cutoff 0.45 and never alpha BLEND.",
        f"LOD {asset['lod']} consolidated into four semantic PBR materials for future instancing review.",
        "Runtime adaptation contract: reuse chairSeats position and rotation, set complete-chair root scale to [1,1,1], and ignore legacy seat-box scale [0.5,0.09,0.48].",
        "Independent visual review scored iteration 03 at 2.4/5 and returned FREEZE_METHOD; the asset is rejected as golden and remains offline.",
        "Further work must use an authorized commercial asset or manual measured Blender modelling; iteration 04 is prohibited.",
    ]
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


base.create_woven_image = create_woven_image_03
base.create_mesh_material = create_mesh_material_03
base.create_materials = create_materials_03
base.make_suspension = make_suspension_03
base.build_perimeter_and_spine = build_perimeter_and_spine_03
base.build_arms_and_mechanism = build_arms_and_mechanism_03
base.spoke_prism = spoke_prism_03
base.build_base_and_casters = build_base_and_casters_03
base.root_empty = root_empty_03
base.export_glb = export_glb_03
base.write_manifest = write_manifest_03


def _read_glb_document(glb_path: Path) -> dict[str, Any]:
    raw = glb_path.read_bytes()
    json_length, json_type = struct.unpack_from("<II", raw, 12)
    if json_type != 0x4E4F534A:
        raise RuntimeError(f"GLB JSON chunk missing: {glb_path}")
    return json.loads(raw[20 : 20 + json_length].rstrip(b" \t\r\n\x00"))


def append_review_gates() -> None:
    args = base.parse_args()
    repo_root = args.repo_root.resolve()
    report_path = repo_root / "blender" / "exports" / f"{PACKAGE_ID}_validation.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))

    preview_entries = report.get("previews") or {}
    expected_preview_count = len(ASSETS) * 8
    preview_files_exist = all(
        (repo_root / entry["file"]).is_file() for entry in preview_entries.values()
    )
    preview_hashes_match = all(
        base.sha256(repo_root / entry["file"]) == entry["sha256"]
        for entry in preview_entries.values()
    )
    preview_audit_passed = (
        len(preview_entries) == expected_preview_count
        and preview_files_exist
        and preview_hashes_match
    )
    report["previewAudit"] = {
        "expectedFiles": expected_preview_count,
        "reportedFiles": len(preview_entries),
        "allFilesExist": preview_files_exist,
        "allHashesMatch": preview_hashes_match,
        "passed": preview_audit_passed,
    }

    topology_by_lod: dict[str, dict[str, int | bool]] = {}
    for asset in ASSETS:
        meshes = [
            obj
            for obj in bpy.data.objects
            if obj.type == "MESH" and obj.name.startswith(f"{asset['id']}_CHAIR_")
        ]
        totals = {
            "meshObjects": len(meshes),
            "boundaryEdges": 0,
            "nonManifoldEdges": 0,
            "looseVertices": 0,
            "degenerateFaces": 0,
        }
        for obj in meshes:
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            bm.normal_update()
            totals["boundaryEdges"] += sum(1 for edge in bm.edges if edge.is_boundary)
            totals["nonManifoldEdges"] += sum(
                1 for edge in bm.edges if not edge.is_manifold
            )
            totals["looseVertices"] += sum(
                1 for vertex in bm.verts if not vertex.link_faces
            )
            totals["degenerateFaces"] += sum(
                1 for face in bm.faces if face.calc_area() <= 1e-10
            )
            bm.free()
        topology_by_lod[asset["id"]] = {
            **totals,
            "passed": (
                totals["meshObjects"] == 4
                and totals["boundaryEdges"] == 0
                and totals["nonManifoldEdges"] == 0
                and totals["looseVertices"] == 0
                and totals["degenerateFaces"] == 0
            ),
        }
    topology_audit_passed = all(
        bool(record["passed"]) for record in topology_by_lod.values()
    )
    report["topologyAudit"] = {
        "method": "Blender bmesh closed-manifold and degeneracy inspection",
        "assets": topology_by_lod,
        "passed": topology_audit_passed,
    }

    material_by_lod: dict[str, dict[str, Any]] = {}
    for asset in ASSETS:
        glb_path = repo_root / "blender" / "exports" / f"{asset['id']}.working.glb"
        document = _read_glb_document(glb_path)
        suspension = next(
            material
            for material in document.get("materials", [])
            if material.get("name") == "MAT_CHAIR_SUSPENSION_MESH"
        )
        alpha_modes = [
            material.get("alphaMode", "OPAQUE")
            for material in document.get("materials", [])
        ]
        passed = (
            suspension.get("alphaMode") == "MASK"
            and abs(float(suspension.get("alphaCutoff", 0.0)) - 0.45) <= 1e-6
            and "BLEND" not in alpha_modes
        )
        material_by_lod[asset["id"]] = {
            "suspensionAlphaMode": suspension.get("alphaMode", "OPAQUE"),
            "suspensionAlphaCutoff": suspension.get("alphaCutoff"),
            "alphaBlendMaterialCount": alpha_modes.count("BLEND"),
            "passed": passed,
        }
    material_audit_passed = all(
        bool(record["passed"]) for record in material_by_lod.values()
    )
    report["meshMaterialAudit"] = {
        "strategy": "power-of-two woven alpha cutout; glTF MASK; no BLEND",
        "assets": material_by_lod,
        "passed": material_audit_passed,
    }

    report["packageChecks"]["completeReviewPreviewsForEveryLod"] = preview_audit_passed
    report["packageChecks"]["topologyClosedManifold"] = topology_audit_passed
    report["packageChecks"]["stableMeshMaskWithoutBlend"] = material_audit_passed
    report["packageChecks"]["allPackageChecksPass"] = all(
        value
        for key, value in report["packageChecks"].items()
        if key != "allPackageChecksPass"
    )
    report["visual_gate"] = {
        "status": "FAIL_INDEPENDENT_REVIEW_FREEZE_METHOD",
        "scope": "golden asset comparison iteration 03; final procedural hypothesis",
        "technicalValidationPassed": report["packageChecks"]["allPackageChecksPass"],
        "independentScoreOutOf5": 2.4,
        "decision": "REJECT_AS_GOLDEN_AND_FREEZE_PROCEDURAL_METHOD",
        "requiredNextRoute": [
            "manual high-fidelity Blender modelling from authorized views and measurements",
            "or a professional visually compatible asset with recorded license and provenance",
            "approve clay silhouette at 4/5 or higher before material work",
        ],
    }
    report["independentReview"] = {
        "verdict": "FREEZE_METHOD",
        "iteration02ScoreOutOf5": 2.5,
        "iteration03ScoreOutOf5": 2.4,
        "unresolvedP0": [
            "seat remains too long/thin with a fallen tip and rolled front reading",
            "seat-to-back transition retains a rigid lumbar break rather than a continuous ergonomic shell",
            "arm supports remain long diagonal rods with undersized pads despite removal of square collars",
            "alpha-MASK weave reads as an oversized lattice rather than fine technical mesh",
        ],
        "proceduralIteration04Allowed": False,
    }
    report["comparison"] = {
        "baselinePackage": "VMC_CHAIR_HIGH_BACK_DEMO_02",
        "runtimeLayoutOrTransformsModified": False,
        "publicCopyCreated": False,
        "chairInstanceTransformCountTouched": 0,
        "proceduralIterationPolicy": "final; no VMC_CHAIR_HIGH_BACK_DEMO_04",
    }
    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report["visual_gate"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    base.main()
    append_review_gates()
