#!/usr/bin/env python3
"""Build the second offline VMC high-back suspension chair DEMO package.

This revision is an independent comparison package. It reuses the proven
export/validation harness from DEMO_01, but authors new procedural geometry,
materials and metadata under VMC_CHAIR_HIGH_BACK_DEMO_02. The generator never
opens, imports or embeds restricted photographs or quarantined assets.

Run from the repository root:

    blender --background --factory-startup \
      --python blender/scripts/generate_chair_high_back_demo_02.py
"""

from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path
from typing import Any, Sequence

import bmesh
import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
BASE_SCRIPT = SCRIPT_PATH.with_name("generate_chair_high_back_demo.py")
SPEC = importlib.util.spec_from_file_location("vmc_chair_demo_01_harness", BASE_SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load chair generator harness: {BASE_SCRIPT}")
base = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(base)


PACKAGE_ID = "VMC_CHAIR_HIGH_BACK_DEMO_02"
GENERATOR_VERSION = "2.0.0"
WOVEN_TEXTURE_SIZE = 96

# Front is -Y in Blender. The seat and back are one continuous ergonomic
# profile, with a waterfall front, a shallow seat dish, a reclined lumbar
# transition, a narrowed waist and a softly tapered crown.
SUSPENSION_ROWS = (
    (-0.350, 0.452, 0.470),
    (-0.326, 0.487, 0.515),
    (-0.270, 0.516, 0.545),
    (-0.170, 0.536, 0.565),
    (-0.050, 0.542, 0.570),
    (0.075, 0.535, 0.550),
    (0.150, 0.505, 0.505),
    (0.205, 0.600, 0.462),
    (0.225, 0.720, 0.438),
    (0.250, 0.855, 0.452),
    (0.274, 0.995, 0.468),
    (0.288, 1.120, 0.460),
    (0.292, 1.198, 0.425),
    (0.282, 1.225, 0.385),
)

ASSETS = (
    {
        "id": f"{PACKAGE_ID}_LOD0",
        "lod": 0,
        "budgetTrianglesInclusive": 6000,
        "surfaceRows": tuple(range(len(SUSPENSION_ROWS))),
        "surfaceColumns": 12,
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
        "surfaceRows": (0, 1, 2, 4, 5, 6, 7, 9, 11, 13),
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
        "surfaceRows": (0, 2, 4, 6, 8, 10, 13),
        "surfaceColumns": 3,
        "tubeSides": 4,
        "cylinderSides": 5,
        "bevelSegments": 0,
        "dualCasters": False,
        "casterForks": False,
    },
)


# Keep the battle-tested export, consolidation and validation contract while
# redirecting every generated artifact to the comparison package.
base.SCRIPT_PATH = SCRIPT_PATH
base.GENERATOR_VERSION = GENERATOR_VERSION
base.PACKAGE_ID = PACKAGE_ID
base.NOMINAL_HEIGHT_M = 1.258
base.WOVEN_TEXTURE_SIZE = WOVEN_TEXTURE_SIZE
base.ASSETS = ASSETS
base.SUSPENSION_ROWS = SUSPENSION_ROWS


_reset_scene_01 = base.reset_scene
_root_empty_01 = base.root_empty
_write_manifest_01 = base.write_manifest


def reset_scene_02() -> None:
    _reset_scene_01()
    scene = bpy.context.scene
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640
    scene.render.image_settings.compression = 20
    scene["vmc_iteration_resolution"] = "640x640"


def create_woven_image_02() -> bpy.types.Image:
    """Create a coarse, opaque tonal weave without alpha-blend ghosting."""
    image = bpy.data.images.new(
        "VMC_CHAIR_WOVEN_TONAL_OPAQUE_96",
        width=WOVEN_TEXTURE_SIZE,
        height=WOVEN_TEXTURE_SIZE,
        alpha=False,
        float_buffer=False,
    )
    pixels: list[float] = []
    for y in range(WOVEN_TEXTURE_SIZE):
        for x in range(WOVEN_TEXTURE_SIZE):
            warp = x % 12 in (0, 1, 2)
            weft = y % 16 in (0, 1, 2)
            over_under = ((x // 12) + (y // 16)) % 2 == 0
            if warp and weft:
                shade = 0.030 if over_under else 0.022
            elif warp:
                shade = 0.025 if over_under else 0.020
            elif weft:
                shade = 0.022 if over_under else 0.026
            else:
                shade = 0.0145
            pixels.extend((shade, shade * 1.035, shade * 1.08, 1.0))
    image.pixels.foreach_set(pixels)
    image.alpha_mode = "STRAIGHT"
    image.pack()
    return image


def create_mesh_material_02(image: bpy.types.Image) -> bpy.types.Material:
    material = base.create_material(
        "MAT_CHAIR_SUSPENSION_MESH",
        (0.020, 0.022, 0.025, 1.0),
        metallic=0.0,
        roughness=0.84,
    )
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    texture = nodes.new("ShaderNodeTexImage")
    texture.name = "VMC_STABLE_TONAL_WEAVE"
    texture.image = image
    texture.interpolation = "Linear"
    links.new(texture.outputs["Color"], base.material_input(bsdf, ("Base Color",)))
    material.use_backface_culling = False
    return material


def create_materials_02() -> dict[str, bpy.types.Material]:
    woven_image = create_woven_image_02()
    return {
        "frame": base.create_material(
            "MAT_CHAIR_FRAME_BLACK_POLYMER",
            (0.0055, 0.0065, 0.0085, 1.0),
            metallic=0.0,
            roughness=0.52,
        ),
        "mesh": create_mesh_material_02(woven_image),
        "metal": base.create_material(
            "MAT_CHAIR_DARK_METAL",
            (0.012, 0.014, 0.018, 1.0),
            metallic=0.18,
            roughness=0.56,
        ),
        "rubber": base.create_material(
            "MAT_CHAIR_CASTER_RUBBER",
            (0.005, 0.006, 0.008, 1.0),
            metallic=0.0,
            roughness=0.88,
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


def _values(value: float | Sequence[float], count: int) -> list[float]:
    if isinstance(value, (float, int)):
        return [float(value)] * count
    values = [float(item) for item in value]
    if len(values) != count:
        raise ValueError(f"Expected {count} radii, received {len(values)}")
    return values


def ellipse_path(
    collection: bpy.types.Collection,
    name: str,
    points: Sequence[Sequence[float]],
    *,
    radii_a: float | Sequence[float],
    radii_b: float | Sequence[float],
    sides: int,
    material: bpy.types.Material,
) -> bpy.types.Object:
    """Sweep a rounded blade section along a path without tubular bulk."""
    path = [Vector(point) for point in points]
    values_a = _values(radii_a, len(path))
    values_b = _values(radii_b, len(path))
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
        if abs(tangent.dot(reference)) > 0.82:
            reference = Vector((0.0, 0.0, 1.0))
        axis_a = (reference - tangent * tangent.dot(reference)).normalized()
        axis_b = tangent.cross(axis_a).normalized()
        for side in range(sides):
            angle = side / sides * math.tau
            offset = (
                axis_a * math.cos(angle) * values_a[index]
                + axis_b * math.sin(angle) * values_b[index]
            )
            vertices.append(tuple(point + offset))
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

    obj = base.mesh_object(
        collection,
        name,
        vertices,
        faces,
        material,
        uvs_by_vertex=uvs,
    )
    base.shade_by_angle(obj, 58.0)
    return obj


def _suspension_point(row_index: int, normalized_x: float) -> Vector:
    y, z, width = SUSPENSION_ROWS[row_index]
    profile = 1.0 - normalized_x * normalized_x
    point = Vector((normalized_x * width * 0.5, y, z))
    if row_index <= 6:
        dish = 0.007 + (0.006 if row_index in (2, 3, 4) else 0.0)
        point.z -= profile * dish
    else:
        lumbar = 0.010 + max(0.0, 1.0 - abs(row_index - 9) / 4.0) * 0.010
        point.y -= profile * lumbar
    if row_index == len(SUSPENSION_ROWS) - 1:
        point.z += profile * 0.018
    return point


def make_suspension_02(
    asset: dict[str, Any],
    collection: bpy.types.Collection,
    material: bpy.types.Material,
) -> bpy.types.Object:
    row_indices = tuple(int(value) for value in asset["surfaceRows"])
    columns = int(asset["surfaceColumns"])
    thickness = 0.006 if asset["lod"] == 0 else 0.008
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
        for column in range(columns + 1):
            u = column / columns
            normalized_x = u * 2.0 - 1.0
            point = _suspension_point(row_index, normalized_x)
            outer.append(tuple(point + normal * (thickness * 0.5)))
            inner.append(tuple(point - normal * (thickness * 0.5)))
            uv_rows.append(
                (u * 1.55, selected_index / max(1, len(row_indices) - 1) * 2.25)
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
    base.shade_by_angle(obj, 62.0)
    return obj


def build_perimeter_and_spine_02(
    asset: dict[str, Any],
    collection: bpy.types.Collection,
    material: bpy.types.Material,
) -> None:
    row_indices = tuple(int(value) for value in asset["surfaceRows"])
    sides = int(asset["tubeSides"])
    left_path = []
    right_path = []
    for row_index in row_indices:
        y, z, width = SUSPENSION_ROWS[row_index]
        left_path.append((-width * 0.5, y, z))
        right_path.append((width * 0.5, y, z))

    edge_a = 0.017 if asset["lod"] < 2 else 0.018
    edge_b = 0.008 if asset["lod"] < 2 else 0.009
    ellipse_path(
        collection,
        f"{asset['id']}_FRAME_LEFT_BLADE",
        left_path,
        radii_a=edge_a,
        radii_b=edge_b,
        sides=sides,
        material=material,
    )
    ellipse_path(
        collection,
        f"{asset['id']}_FRAME_RIGHT_BLADE",
        right_path,
        radii_a=edge_a,
        radii_b=edge_b,
        sides=sides,
        material=material,
    )

    front_y, front_z, front_width = SUSPENSION_ROWS[0]
    front_points = tuple(
        (
            u * front_width * 0.5,
            front_y - (1.0 - u * u) * 0.006,
            front_z - (1.0 - u * u) * 0.014,
        )
        for u in (-1.0, -0.5, 0.0, 0.5, 1.0)
    )
    ellipse_path(
        collection,
        f"{asset['id']}_FRAME_WATERFALL_RAIL",
        front_points,
        radii_a=0.014,
        radii_b=0.008,
        sides=sides,
        material=material,
    )

    top_y, top_z, top_width = SUSPENSION_ROWS[-1]
    top_points = tuple(
        (
            u * top_width * 0.5,
            top_y - (1.0 - u * u) * 0.004,
            top_z + (1.0 - u * u) * 0.018,
        )
        for u in (-1.0, -0.6, -0.25, 0.0, 0.25, 0.6, 1.0)
    )
    ellipse_path(
        collection,
        f"{asset['id']}_FRAME_SOFT_CROWN",
        top_points,
        radii_a=0.016,
        radii_b=0.008,
        sides=sides,
        material=material,
    )

    ellipse_path(
        collection,
        f"{asset['id']}_Y_SPINE_CENTRE_BLADE",
        (
            (0.0, 0.184, 0.458),
            (0.0, 0.235, 0.585),
            (0.0, 0.278, 0.735),
            (0.0, 0.292, 0.825),
        ),
        radii_a=(0.032, 0.029, 0.023, 0.019),
        radii_b=(0.012, 0.011, 0.009, 0.008),
        sides=sides,
        material=material,
    )
    for side in (-1.0, 1.0):
        ellipse_path(
            collection,
            f"{asset['id']}_Y_SPINE_SWEEP_{'L' if side < 0 else 'R'}",
            (
                (0.0, 0.292, 0.825),
                (side * 0.060, 0.296, 0.880),
                (side * 0.135, 0.292, 0.950),
                (side * 0.218, 0.278, 1.035),
            ),
            radii_a=(0.020, 0.018, 0.015, 0.0125),
            radii_b=(0.0085, 0.008, 0.007, 0.006),
            sides=sides,
            material=material,
        )


def build_arms_and_mechanism_02(
    asset: dict[str, Any],
    collection: bpy.types.Collection,
    frame_material: bpy.types.Material,
) -> None:
    sides = int(asset["tubeSides"])
    bevel_segments = int(asset["bevelSegments"])
    for side in (-1.0, 1.0):
        ellipse_path(
            collection,
            f"{asset['id']}_ARM_L_SUPPORT_{'L' if side < 0 else 'R'}",
            (
                (side * 0.248, 0.070, 0.472),
                (side * 0.274, 0.030, 0.565),
                (side * 0.288, -0.010, 0.665),
                (side * 0.288, -0.054, 0.724),
            ),
            radii_a=(0.020, 0.018, 0.016, 0.014),
            radii_b=(0.011, 0.010, 0.009, 0.008),
            sides=sides,
            material=frame_material,
        )
        if asset["lod"] < 2:
            base.rounded_box(
                collection,
                f"{asset['id']}_ARM_ADJUSTMENT_COLLAR_{'L' if side < 0 else 'R'}",
                (0.048, 0.052, 0.058),
                (side * 0.288, -0.042, 0.688),
                frame_material,
                bevel=0.009 if bevel_segments else 0.0,
                bevel_segments=bevel_segments,
            )
        base.rounded_box(
            collection,
            f"{asset['id']}_ARM_PAD_{'L' if side < 0 else 'R'}",
            (0.072, 0.228, 0.032),
            (side * 0.288, -0.108, 0.752),
            frame_material,
            bevel=0.012 if bevel_segments else 0.0,
            bevel_segments=bevel_segments,
        )

    base.rounded_box(
        collection,
        f"{asset['id']}_TILT_MECHANISM_SHELL",
        (0.245, 0.214, 0.070),
        (0.0, 0.018, 0.432),
        frame_material,
        bevel=0.022 if bevel_segments else 0.0,
        bevel_segments=bevel_segments,
    )


def spoke_prism_02(
    collection: bpy.types.Collection,
    name: str,
    *,
    angle: float,
    material: bpy.types.Material,
) -> bpy.types.Object:
    radial = Vector((math.sin(angle), math.cos(angle), 0.0))
    tangent = Vector((math.cos(angle), -math.sin(angle), 0.0))
    inner = radial * 0.045
    outer = radial * 0.322
    inner_half_width = 0.032
    outer_half_width = 0.012
    inner_bottom, inner_top = 0.066, 0.094
    outer_bottom, outer_top = 0.036, 0.054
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
    return base.mesh_object(collection, name, vertices, faces, material)


def build_base_and_casters_02(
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
        radius=0.025,
        depth=0.292,
        vertices=cylinder_sides,
        location=(0.0, 0.0, 0.286),
        axis=(0.0, 0.0, 1.0),
        material=metal_material,
    )
    base.cylinder(
        collection,
        f"{asset['id']}_BASE_HUB",
        radius=0.048,
        depth=0.070,
        vertices=cylinder_sides,
        location=(0.0, 0.0, 0.103),
        axis=(0.0, 0.0, 1.0),
        material=metal_material,
    )

    for spoke_index in range(5):
        angle = spoke_index / 5.0 * math.tau
        radial = Vector((math.sin(angle), math.cos(angle), 0.0))
        tangent = Vector((math.cos(angle), -math.sin(angle), 0.0))
        spoke_prism_02(
            collection,
            f"{asset['id']}_SPOKE_{spoke_index + 1}",
            angle=angle,
            material=metal_material,
        )
        if asset["casterForks"]:
            ellipse_path(
                collection,
                f"{asset['id']}_CASTER_FORK_{spoke_index + 1}",
                (
                    tuple(radial * 0.306 + Vector((0, 0, 0.051))),
                    tuple(radial * 0.337 + Vector((0, 0, 0.032))),
                ),
                radii_a=0.007,
                radii_b=0.005,
                sides=tube_sides,
                material=metal_material,
            )

        # A five-sided far-LOD wheel has no vertex at -radius; compensate its
        # sampled contact height so the authored floor plane remains exact.
        wheel_contact_z = 0.021 if cylinder_sides == 5 else 0.026
        wheel_center = radial * 0.337 + Vector((0.0, 0.0, wheel_contact_z))
        offsets = (-0.012, 0.012) if asset["dualCasters"] else (0.0,)
        for wheel_index, offset in enumerate(offsets):
            location = wheel_center + tangent * offset
            base.cylinder(
                collection,
                f"{asset['id']}_CASTER_{spoke_index + 1}_{wheel_index + 1}",
                radius=0.026,
                depth=0.014 if asset["dualCasters"] else 0.026,
                vertices=cylinder_sides,
                location=tuple(location),
                axis=tuple(tangent),
                material=rubber_material,
            )


def root_empty_02(
    collection: bpy.types.Collection,
    asset: dict[str, Any],
) -> bpy.types.Object:
    root = _root_empty_01(collection, asset)
    root["vmc_revision"] = "golden asset comparison iteration 02"
    root["vmc_visual_gate"] = "FAIL_PENDING_INDEPENDENT_REVIEW"
    root["vmc_mesh_strategy"] = "opaque tonal weave; no alpha blending"
    return root


def write_manifest_02(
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
        "Iteration 02: continuous waterfall seat-to-back suspension profile with a reclined lumbar transition, tapered waist and softly curved crown.",
        "Iteration 02: flattened organic perimeter blades and an integrated tapered rear Y-spine replace the rigid tubular reading of iteration 01.",
        "Iteration 02: plausible adjustable L-arm supports, dark five-spoke base and reduced caster mass.",
        "Original 96 px opaque tonal weave generated in Blender and embedded in the GLB; alpha blending is intentionally avoided for stable WebGL sampling.",
        f"LOD {asset['lod']} consolidated into four semantic PBR materials for future instancing review.",
        "Runtime adaptation contract: reuse chairSeats position and rotation, set complete-chair root scale to [1,1,1], and ignore legacy seat-box scale [0.5,0.09,0.48].",
        "Comparison asset remains offline and is not copied to public or integrated into runtime/layout data.",
    ]
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


base.reset_scene = reset_scene_02
base.create_woven_image = create_woven_image_02
base.create_mesh_material = create_mesh_material_02
base.create_materials = create_materials_02
base.make_suspension = make_suspension_02
base.build_perimeter_and_spine = build_perimeter_and_spine_02
base.build_arms_and_mechanism = build_arms_and_mechanism_02
base.spoke_prism = spoke_prism_02
base.build_base_and_casters = build_base_and_casters_02
base.root_empty = root_empty_02
base.write_manifest = write_manifest_02


def append_visual_gate() -> None:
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
    report["packageChecks"]["completeReviewPreviewsForEveryLod"] = preview_audit_passed
    report["packageChecks"]["topologyClosedManifold"] = topology_audit_passed
    report["packageChecks"]["allPackageChecksPass"] = all(
        value
        for key, value in report["packageChecks"].items()
        if key != "allPackageChecksPass"
    )
    report["visual_gate"] = {
        "status": "FAIL_PENDING_INDEPENDENT_REVIEW",
        "scope": "golden asset comparison iteration 02",
        "technicalValidationPassed": report["packageChecks"]["allPackageChecksPass"],
        "requiredReview": [
            "independent silhouette comparison against the approved observation brief",
            "WebGL shimmer/moire check at representative chair distances",
            "runtime integration decision after review; no automatic promotion",
        ],
    }
    report["comparison"] = {
        "baselinePackage": "VMC_CHAIR_HIGH_BACK_DEMO_01",
        "runtimeLayoutOrTransformsModified": False,
        "publicCopyCreated": False,
        "chairInstanceTransformCountTouched": 0,
    }
    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report["visual_gate"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    base.main()
    append_visual_gate()
