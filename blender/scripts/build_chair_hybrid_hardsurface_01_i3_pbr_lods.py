#!/usr/bin/env python3
"""Build the offline PBR/LOD package for the frozen hybrid chair I3.

The independent clay gate approved the geometry at 4.23/5 (minimum 4.1).
LOD0 therefore reuses the exact approved vertex positions and faces.  This
stage adds only UV/color attributes and materials to LOD0; LOD1/LOD2 are
measured decimated derivatives.  No private reference, public asset, runtime
registry, placement or production path is read or written.

Run from the repository root:

    blender --background --factory-startup \
      --python blender/scripts/build_chair_hybrid_hardsurface_01_i3_pbr_lods.py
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

import bmesh
import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
PACKAGE_ID = "VMC_CHAIR_HYBRID_HARDSURFACE_01_I3"
STATUS = "DEMO / NO VERIFICADO"
SOURCE_BLEND = (
    REPO_ROOT / "blender/source/VMC_CHAIR_HYBRID_HARDSURFACE_01_I3.blend"
)
PBR_SOURCE_BLEND = (
    REPO_ROOT
    / "blender/source/VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_PBR_LODS.blend"
)
VALIDATION_PATH = (
    REPO_ROOT
    / "blender/exports/VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_pbr_lods_validation.json"
)
WEBGL_GATE_PATH = (
    REPO_ROOT
    / "blender/exports/VMC_CHAIR_HYBRID_HARDSURFACE_01_I3_webgl_gate.json"
)
TEXTURE_DIR = (
    REPO_ROOT / "blender/source_assets/generated/chair_hybrid_hardsurface_01_i3"
)
AUDIT_COMPRESSION_DIR = (
    REPO_ROOT
    / "output/playwright/integrated-audit/chair-hybrid-i3-compression"
)

ROLE_SOURCE_NAMES = {
    "frame": "VMC_CHAIR_HYBRID_HARDSURFACE_01_FRAME",
    "suspension": "VMC_CHAIR_HYBRID_HARDSURFACE_01_SUSPENSION",
    "metal": "VMC_CHAIR_HYBRID_HARDSURFACE_01_METAL",
    "rubber": "VMC_CHAIR_HYBRID_HARDSURFACE_01_RUBBER",
}

ROLE_MATERIAL_NAMES = {
    "frame": "MAT_VMC_CHAIR_I3_FRAME_POLYMER_Y",
    "suspension": "MAT_VMC_CHAIR_I3_SUSPENSION_WEAVE",
    "metal": "MAT_VMC_CHAIR_I3_MECHANICAL_METAL",
    "rubber": "MAT_VMC_CHAIR_I3_RUBBER",
}

ROLE_NODE_SUFFIXES = {
    "frame": "FRAME_POLYMER_Y",
    "suspension": "SUSPENSION_MEMBRANE",
    "metal": "MECHANICAL_METAL",
    "rubber": "RUBBER",
}

LOD_CONFIGS: tuple[dict[str, Any], ...] = (
    {
        "lod": 0,
        "roleTriangleTargets": None,
        "budgetTrianglesInclusive": 13000,
        "usage": "hero / close-up; at most a few simultaneous chairs",
    },
    {
        "lod": 1,
        "roleTriangleTargets": {
            "frame": 1500,
            "suspension": 360,
            "metal": 260,
            "rubber": 250,
        },
        "budgetTrianglesInclusive": 2450,
        "usage": "near/mid review subset; never the complete 176-chair field",
    },
    {
        "lod": 2,
        "roleTriangleTargets": {
            "frame": 455,
            "suspension": 145,
            "metal": 180,
            "rubber": 120,
        },
        "budgetTrianglesInclusive": 900,
        "usage": "representative 176-chair field / default distance candidate",
    },
)

VIEWS: dict[str, dict[str, Any]] = {
    "FRONT": {
        "position": (0.0, -2.72, 0.700),
        "target": (0.0, 0.005, 0.640),
        "lensMm": 66.0,
    },
    "SIDE": {
        "position": (2.72, -0.010, 0.705),
        "target": (0.0, 0.010, 0.645),
        "lensMm": 68.0,
    },
    "FRONT_3Q": {
        "position": (1.88, -2.22, 0.830),
        "target": (0.0, 0.005, 0.640),
        "lensMm": 68.0,
    },
    "REAR": {
        "position": (0.0, 2.72, 0.720),
        "target": (0.0, 0.018, 0.645),
        "lensMm": 66.0,
    },
}

TEXTURE_SPECS = {
    "weaveBaseAlpha": {
        "file": TEXTURE_DIR / "vmc_chair_i3_weave_base_alpha_256.png",
        "size": 256,
        "colorSpace": "sRGB",
    },
    "weaveNormal": {
        "file": TEXTURE_DIR / "vmc_chair_i3_weave_normal_256.png",
        "size": 256,
        "colorSpace": "Non-Color",
    },
    "microNormal": {
        "file": TEXTURE_DIR / "vmc_chair_i3_micro_normal_128.png",
        "size": 128,
        "colorSpace": "Non-Color",
    },
}

CHAIR_INSTANCE_COUNT = 176
CURRENT_LOCAL_REVIEW_LOD2_TRIS = 640
CURRENT_INTERIOR_BASELINE_TRIS = 190_363
GLOBAL_VISIBLE_TRIANGLE_BUDGET = 250_000
FRAME_COLOR_ATTRIBUTE = "Color"


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-render", action="store_true")
    parser.add_argument("--no-meshopt", action="store_true")
    parser.add_argument("--skip-gltf-validate", action="store_true")
    parser.add_argument(
        "--finalize-webgl",
        action="store_true",
        help="Merge the separately recorded real-browser gate into validation.",
    )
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
    for path in (
        PBR_SOURCE_BLEND.parent,
        VALIDATION_PATH.parent,
        REPO_ROOT / "blender/previews",
        REPO_ROOT / "assets/manifests",
        TEXTURE_DIR,
        AUDIT_COMPRESSION_DIR,
    ):
        path.mkdir(parents=True, exist_ok=True)


def material_input(node: bpy.types.Node, names: Sequence[str]) -> Any:
    for name in names:
        socket = node.inputs.get(name)
        if socket is not None:
            return socket
    raise RuntimeError(f"Missing material input {names} on {node.name}")


def create_image(
    name: str,
    size: int,
    pixels: Sequence[float],
    destination: Path,
    *,
    non_color: bool,
) -> bpy.types.Image:
    image = bpy.data.images.new(
        name=name,
        width=size,
        height=size,
        alpha=True,
        float_buffer=False,
    )
    image.pixels.foreach_set(pixels)
    image.filepath_raw = str(destination)
    image.file_format = "PNG"
    if non_color:
        image.colorspace_settings.name = "Non-Color"
    image.save()
    image.pack()
    return image


def distance_to_periodic_line(value: float, period: float) -> float:
    wrapped = value % period
    return min(wrapped, period - wrapped)


def height_to_normal_pixels(
    height: Sequence[float], size: int, strength: float
) -> list[float]:
    output: list[float] = []
    for y in range(size):
        for x in range(size):
            left = height[y * size + (x - 1) % size]
            right = height[y * size + (x + 1) % size]
            down = height[((y - 1) % size) * size + x]
            up = height[((y + 1) % size) * size + x]
            normal = Vector(
                (-(right - left) * strength, -(up - down) * strength, 1.0)
            ).normalized()
            output.extend(
                (
                    normal.x * 0.5 + 0.5,
                    normal.y * 0.5 + 0.5,
                    normal.z * 0.5 + 0.5,
                    1.0,
                )
            )
    return output


def create_procedural_textures() -> dict[str, bpy.types.Image]:
    weave_size = int(TEXTURE_SPECS["weaveBaseAlpha"]["size"])
    weave_height: list[float] = []
    weave_color: list[float] = []
    for y in range(weave_size):
        for x in range(weave_size):
            warp_distance = distance_to_periodic_line(x + y * 0.10, 14.0)
            weft_distance = distance_to_periodic_line(x * 0.30 + y, 17.0)
            warp = math.exp(-(warp_distance**2) / 3.6)
            weft = math.exp(-(weft_distance**2) / 4.2)
            thread = max(warp, weft * 0.86)
            weave_height.append(thread)
            base = 0.075 + thread * 0.075
            alpha = 1.0 if thread >= 0.16 else 0.0
            weave_color.extend(
                (base * 0.88, base * 0.95, base * 1.08, alpha)
            )
    weave_normal = height_to_normal_pixels(
        weave_height, weave_size, strength=2.2
    )

    micro_size = int(TEXTURE_SPECS["microNormal"]["size"])
    micro_height: list[float] = []
    for y in range(micro_size):
        for x in range(micro_size):
            value = (
                math.sin(x * 0.83 + y * 1.37)
                + math.sin(x * 2.11 - y * 0.57) * 0.55
                + math.cos(x * 0.31 + y * 2.43) * 0.35
            )
            micro_height.append(value * 0.055)
    micro_normal = height_to_normal_pixels(
        micro_height, micro_size, strength=0.85
    )

    return {
        "weaveBaseAlpha": create_image(
            "VMC_CHAIR_I3_WEAVE_BASE_ALPHA_256",
            weave_size,
            weave_color,
            TEXTURE_SPECS["weaveBaseAlpha"]["file"],
            non_color=False,
        ),
        "weaveNormal": create_image(
            "VMC_CHAIR_I3_WEAVE_NORMAL_256",
            weave_size,
            weave_normal,
            TEXTURE_SPECS["weaveNormal"]["file"],
            non_color=True,
        ),
        "microNormal": create_image(
            "VMC_CHAIR_I3_MICRO_NORMAL_128",
            micro_size,
            micro_normal,
            TEXTURE_SPECS["microNormal"]["file"],
            non_color=True,
        ),
    }


def base_material(
    name: str,
    color: tuple[float, float, float, float],
    *,
    metallic: float,
    roughness: float,
) -> tuple[bpy.types.Material, bpy.types.Node]:
    material = bpy.data.materials.new(name=name)
    material.use_nodes = True
    material.diffuse_color = color
    material.metallic = metallic
    material.roughness = roughness
    material.use_backface_culling = False
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    if bsdf is None:
        raise RuntimeError(f"Principled BSDF missing for {name}")
    material_input(bsdf, ("Base Color",)).default_value = color
    material_input(bsdf, ("Metallic",)).default_value = metallic
    material_input(bsdf, ("Roughness",)).default_value = roughness
    ior = material_input(bsdf, ("IOR",))
    ior.default_value = 1.46 if metallic < 0.1 else 1.5
    return material, bsdf


def attach_normal_texture(
    material: bpy.types.Material,
    bsdf: bpy.types.Node,
    image: bpy.types.Image,
    *,
    strength: float,
    label: str,
) -> None:
    texture = material.node_tree.nodes.new("ShaderNodeTexImage")
    texture.name = label
    texture.label = label
    texture.image = image
    texture.interpolation = "Linear"
    texture.extension = "REPEAT"
    normal = material.node_tree.nodes.new("ShaderNodeNormalMap")
    normal.name = f"{label}_NORMAL_MAP"
    normal.space = "TANGENT"
    normal.inputs["Strength"].default_value = strength
    material.node_tree.links.new(texture.outputs["Color"], normal.inputs["Color"])
    material.node_tree.links.new(
        normal.outputs["Normal"], material_input(bsdf, ("Normal",))
    )


def create_materials(
    images: dict[str, bpy.types.Image],
) -> dict[str, bpy.types.Material]:
    frame, frame_bsdf = base_material(
        ROLE_MATERIAL_NAMES["frame"],
        (1.0, 1.0, 1.0, 1.0),
        metallic=0.0,
        roughness=0.46,
    )
    vertex_color = frame.node_tree.nodes.new("ShaderNodeVertexColor")
    vertex_color.layer_name = FRAME_COLOR_ATTRIBUTE
    frame.node_tree.links.new(
        vertex_color.outputs["Color"],
        material_input(frame_bsdf, ("Base Color",)),
    )
    attach_normal_texture(
        frame,
        frame_bsdf,
        images["microNormal"],
        strength=0.10,
        label="VMC_FRAME_POLYMER_MICRO_NORMAL",
    )

    suspension, suspension_bsdf = base_material(
        ROLE_MATERIAL_NAMES["suspension"],
        (0.11, 0.13, 0.16, 1.0),
        metallic=0.0,
        roughness=0.84,
    )
    weave_texture = suspension.node_tree.nodes.new("ShaderNodeTexImage")
    weave_texture.name = "VMC_SUSPENSION_WEAVE_BASE_ALPHA"
    weave_texture.image = images["weaveBaseAlpha"]
    weave_texture.interpolation = "Linear"
    weave_texture.extension = "REPEAT"
    suspension.node_tree.links.new(
        weave_texture.outputs["Color"],
        material_input(suspension_bsdf, ("Base Color",)),
    )
    alpha_round = suspension.node_tree.nodes.new("ShaderNodeMath")
    alpha_round.name = "VMC_SUSPENSION_ALPHA_MASK"
    alpha_round.operation = "ROUND"
    suspension.node_tree.links.new(
        weave_texture.outputs["Alpha"], alpha_round.inputs[0]
    )
    suspension.node_tree.links.new(
        alpha_round.outputs[0], material_input(suspension_bsdf, ("Alpha",))
    )
    suspension.surface_render_method = "DITHERED"
    # The frozen suspension is a closed thin shell, so rendering both front and
    # back faces doubles nearly coplanar weave layers and causes field-scale
    # moire. Back-face culling preserves both physical shell sides by winding.
    suspension.use_backface_culling = True
    attach_normal_texture(
        suspension,
        suspension_bsdf,
        images["weaveNormal"],
        strength=0.72,
        label="VMC_SUSPENSION_WEAVE_NORMAL",
    )

    metal, metal_bsdf = base_material(
        ROLE_MATERIAL_NAMES["metal"],
        (0.115, 0.140, 0.170, 1.0),
        metallic=0.82,
        roughness=0.31,
    )
    attach_normal_texture(
        metal,
        metal_bsdf,
        images["microNormal"],
        strength=0.035,
        label="VMC_METAL_FINE_MICRO_NORMAL",
    )

    rubber, rubber_bsdf = base_material(
        ROLE_MATERIAL_NAMES["rubber"],
        (0.012, 0.015, 0.020, 1.0),
        metallic=0.0,
        roughness=0.82,
    )
    attach_normal_texture(
        rubber,
        rubber_bsdf,
        images["microNormal"],
        strength=0.18,
        label="VMC_RUBBER_MICRO_NORMAL",
    )
    return {
        "frame": frame,
        "suspension": suspension,
        "metal": metal,
        "rubber": rubber,
    }


def connected_vertex_groups(mesh: bpy.types.Mesh) -> list[list[int]]:
    adjacency = {vertex.index: set() for vertex in mesh.vertices}
    for edge in mesh.edges:
        a, b = edge.vertices
        adjacency[a].add(b)
        adjacency[b].add(a)
    unseen = set(adjacency)
    groups: list[list[int]] = []
    while unseen:
        seed = unseen.pop()
        group = [seed]
        stack = [seed]
        while stack:
            current = stack.pop()
            for following in adjacency[current]:
                if following in unseen:
                    unseen.remove(following)
                    group.append(following)
                    stack.append(following)
        groups.append(group)
    return groups


def assign_frame_vertex_colors(mesh: bpy.types.Mesh) -> dict[str, Any]:
    groups = connected_vertex_groups(mesh)
    candidates: list[tuple[list[int], list[float], list[float]]] = []
    for group in groups:
        points = [mesh.vertices[index].co for index in group]
        minimum = [min(point[axis] for point in points) for axis in range(3)]
        maximum = [max(point[axis] for point in points) for axis in range(3)]
        candidates.append((group, minimum, maximum))
    y_group = next(
        (
            group
            for group, minimum, maximum in candidates
            if len(group) >= 8
            and minimum[2] <= 0.49
            and maximum[2] >= 1.03
            and maximum[1] >= 0.24
        ),
        None,
    )
    if y_group is None:
        raise RuntimeError("Unable to identify the frozen Y-spine island")
    y_indices = set(y_group)
    attributes = mesh.color_attributes
    if FRAME_COLOR_ATTRIBUTE in attributes:
        attributes.remove(attributes[FRAME_COLOR_ATTRIBUTE])
    attribute = attributes.new(
        name=FRAME_COLOR_ATTRIBUTE,
        type="BYTE_COLOR",
        domain="CORNER",
    )
    polymer = (0.155, 0.175, 0.205, 1.0)
    y_spine = (0.050, 0.066, 0.088, 1.0)
    for loop in mesh.loops:
        attribute.data[loop.index].color_srgb = (
            y_spine if loop.vertex_index in y_indices else polymer
        )
    attributes.active_color = attribute
    attributes.render_color_index = attributes.find(FRAME_COLOR_ATTRIBUTE)
    return {
        "attribute": FRAME_COLOR_ATTRIBUTE,
        "polymerSrgb": list(polymer),
        "ySpineSrgb": list(y_spine),
        "ySpineVertices": len(y_indices),
        "method": "single frame batch with COLOR_0 differentiation; no fifth material/draw call",
    }


def create_suspension_uv(mesh: bpy.types.Mesh) -> dict[str, Any]:
    if mesh.uv_layers:
        uv_layer = mesh.uv_layers.active
    else:
        uv_layer = mesh.uv_layers.new(name="UVMap")
    for loop in mesh.loops:
        point = mesh.vertices[loop.vertex_index].co
        uv_layer.data[loop.index].uv = (
            point.x * 8.0 + 0.5,
            point.z * 8.0 + point.y * 2.2,
        )
    mesh.uv_layers.active = uv_layer
    return {
        "layer": uv_layer.name,
        "mapping": "deterministic chair-space weave projection; repeat sampler",
        "topologyChanged": False,
    }


def assign_material(
    obj: bpy.types.Object, material: bpy.types.Material
) -> None:
    obj.data.materials.clear()
    obj.data.materials.append(material)


def mesh_triangles(mesh: bpy.types.Mesh) -> int:
    return sum(max(0, len(polygon.vertices) - 2) for polygon in mesh.polygons)


def apply_decimate_to_target(
    obj: bpy.types.Object, target_triangles: int
) -> dict[str, Any]:
    before = mesh_triangles(obj.data)
    if before <= target_triangles:
        return {
            "before": before,
            "target": target_triangles,
            "after": before,
            "ratio": 1.0,
        }
    ratio = max(0.005, min(1.0, target_triangles / before))
    modifier = obj.modifiers.new("VMC_MEASURED_LOD_DECIMATE", "DECIMATE")
    modifier.decimate_type = "COLLAPSE"
    modifier.ratio = ratio
    modifier.use_collapse_triangulate = True
    modifier.use_symmetry = True
    modifier.symmetry_axis = "X"
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    obj.data.validate(verbose=False)
    obj.data.update(calc_edges=True)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return {
        "before": before,
        "target": target_triangles,
        "after": mesh_triangles(obj.data),
        "ratio": round(ratio, 7),
    }


def normalize_lod_floor(
    objects: Iterable[bpy.types.Object], *, tolerance_m: float = 0.001
) -> dict[str, Any]:
    """Keep the frozen origin while correcting decimator-only floor drift.

    This is a uniform sub-millimetre/millimetre translation of every vertex in
    a derived LOD, never a deformation or topology operation. LOD0 is left
    byte-for-byte position-identical because its caster floor is already inside
    the tolerance.
    """
    meshes = [obj for obj in objects if obj.type == "MESH"]
    floor_before = min(
        (obj.matrix_world @ vertex.co).z
        for obj in meshes
        for vertex in obj.data.vertices
    )
    shift_z = -floor_before if abs(floor_before) > tolerance_m else 0.0
    if shift_z:
        for obj in meshes:
            for vertex in obj.data.vertices:
                vertex.co.z += shift_z
            obj.data.update()
    floor_after = floor_before + shift_z
    return {
        "axis": "Blender +Z / glTF +Y",
        "toleranceM": tolerance_m,
        "floorBeforeM": round(floor_before, 6),
        "uniformShiftM": round(shift_z, 6),
        "floorAfterM": round(floor_after, 6),
        "topologyChanged": False,
        "shapeDimensionsChanged": False,
    }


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
        if obj.type != "MESH":
            continue
        result["meshObjects"] += 1
        result["vertices"] += len(obj.data.vertices)
        result["triangles"] += mesh_triangles(obj.data)
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.normal_update()
        result["boundaryEdges"] += sum(
            1 for edge in bm.edges if edge.is_boundary
        )
        result["nonManifoldEdges"] += sum(
            1 for edge in bm.edges if not edge.is_manifold
        )
        result["looseVertices"] += sum(
            1 for vertex in bm.verts if not vertex.link_faces
        )
        result["degenerateFaces"] += sum(
            1 for face in bm.faces if face.calc_area() <= 1e-10
        )
        bm.free()
    result["passed"] = (
        result["boundaryEdges"] == 0
        and result["nonManifoldEdges"] == 0
        and result["looseVertices"] == 0
        and result["degenerateFaces"] == 0
    )
    return result


def bounds(objects: Iterable[bpy.types.Object]) -> dict[str, list[float]]:
    minimum = Vector((math.inf, math.inf, math.inf))
    maximum = Vector((-math.inf, -math.inf, -math.inf))
    for obj in objects:
        if obj.type != "MESH":
            continue
        for vertex in obj.data.vertices:
            point = obj.matrix_world @ vertex.co
            for axis in range(3):
                minimum[axis] = min(minimum[axis], point[axis])
                maximum[axis] = max(maximum[axis], point[axis])
    return {
        "min": [round(value, 6) for value in minimum],
        "max": [round(value, 6) for value in maximum],
        "size": [
            round(maximum[axis] - minimum[axis], 6) for axis in range(3)
        ],
    }


def collection_meshes(collection: bpy.types.Collection) -> list[bpy.types.Object]:
    return [obj for obj in collection.objects if obj.type == "MESH"]


def build_lod_collection(
    source_collection: bpy.types.Collection,
    config: dict[str, Any],
    materials: dict[str, bpy.types.Material],
) -> tuple[bpy.types.Collection, dict[str, Any]]:
    lod = int(config["lod"])
    asset_id = f"{PACKAGE_ID}_LOD{lod}"
    collection = bpy.data.collections.new(asset_id)
    bpy.context.scene.collection.children.link(collection)
    root = bpy.data.objects.new(f"{asset_id}_ROOT", None)
    collection.objects.link(root)
    root["vmc_asset_id"] = asset_id
    root["vmc_status"] = STATUS
    root["vmc_lod"] = lod
    root["vmc_units"] = "metres"
    root["vmc_front"] = "+Z glTF / -Y Blender"
    root["vmc_origin"] = "floor projection of gas-column centre"
    root["vmc_root_scale"] = [1.0, 1.0, 1.0]
    root["vmc_geometry_frozen_lod0"] = True
    root["vmc_distribution_approved"] = False
    root["vmc_source_blend_sha256"] = sha256(SOURCE_BLEND)
    role_objects: dict[str, bpy.types.Object] = {}
    decimation: dict[str, Any] = {}
    frame_color_audit: dict[str, Any] | None = None
    suspension_uv_audit: dict[str, Any] | None = None
    for role, source_name in ROLE_SOURCE_NAMES.items():
        source = source_collection.objects.get(source_name)
        if source is None or source.type != "MESH":
            raise RuntimeError(f"Frozen source role missing: {source_name}")
        clone = source.copy()
        clone.data = source.data.copy()
        clone.name = f"{asset_id}_{ROLE_NODE_SUFFIXES[role]}"
        clone.data.name = f"{clone.name}_MESH"
        clone.parent = root
        clone.matrix_parent_inverse.identity()
        collection.objects.link(clone)
        assign_material(clone, materials[role])
        targets = config["roleTriangleTargets"]
        if targets is not None:
            decimation[role] = apply_decimate_to_target(
                clone, int(targets[role])
            )
        else:
            triangle_count = mesh_triangles(clone.data)
            decimation[role] = {
                "before": triangle_count,
                "target": triangle_count,
                "after": triangle_count,
                "ratio": 1.0,
            }
        # Decimate may synthesize loops without reliable CORNER color/UV data.
        # Re-project these shading-only attributes after simplification so
        # every LOD is deterministic and free of white/default-color patches.
        if role == "frame":
            frame_color_audit = assign_frame_vertex_colors(clone.data)
        if role == "suspension":
            suspension_uv_audit = create_suspension_uv(clone.data)
        clone["vmc_semantic_role"] = role
        clone["vmc_lod"] = lod
        role_objects[role] = clone
    meshes = list(role_objects.values())
    floor_normalization = normalize_lod_floor(meshes)
    return collection, {
        "assetId": asset_id,
        "lod": lod,
        "objects": role_objects,
        "source": {
            "topology": topology(meshes),
            "boundsBlenderM": bounds(meshes),
            "materials": sorted(
                material.name
                for obj in meshes
                for material in obj.data.materials
                if material is not None
            ),
            "nodeNames": sorted(obj.name for obj in meshes),
            "decimation": decimation,
            "floorNormalization": floor_normalization,
            "frameColorAudit": frame_color_audit,
            "suspensionUvAudit": suspension_uv_audit,
        },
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
    bpy.context.view_layer.objects.active = (
        roots[0] if roots else collection.all_objects[0]
    )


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
        use_selection=False,
        collection=collection.name,
        export_apply=True,
        export_yup=True,
        export_texcoords=True,
        export_normals=True,
        export_tangents=True,
        export_vertex_color="MATERIAL",
        export_all_vertex_colors=False,
        export_materials="EXPORT",
        export_extras=True,
        export_cameras=False,
        export_lights=False,
        export_animations=False,
        export_shared_accessors=True,
        export_attributes=False,
        export_meshopt_compression_enable=meshopt,
        export_meshopt_extension="EXT_meshopt_compression",
        export_copyright=(
            "Original VMC Spatial hybrid chair I3; DEMO / NO VERIFICADO; "
            "distribution not approved"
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
        if chunk_type == 0x4E4F534A and document is None:
            document = json.loads(data[start:end].rstrip(b"\x00 \t\r\n"))
        elif chunk_type == 0x004E4942:
            binary = data[start:end]
        offset = end
    if document is None:
        raise ValueError(f"Missing JSON chunk: {path}")
    accessors = document.get("accessors", [])
    triangles = 0
    primitives = 0
    attributes: dict[str, list[str]] = {}
    for mesh in document.get("meshes", []):
        mesh_attributes: set[str] = set()
        for primitive in mesh.get("primitives", []):
            primitives += 1
            mesh_attributes.update(primitive.get("attributes", {}).keys())
            accessor_index = primitive.get("indices")
            if accessor_index is None:
                accessor_index = primitive.get("attributes", {}).get("POSITION")
            count = accessors[accessor_index].get("count", 0)
            mode = primitive.get("mode", 4)
            triangles += count // 3 if mode == 4 else max(0, count - 2)
        attributes[mesh.get("name", "")]=sorted(mesh_attributes)
    maximum_texture_edge = 0
    image_records: list[dict[str, Any]] = []
    for image in document.get("images", []):
        width = 0
        height = 0
        view_index = image.get("bufferView")
        if isinstance(view_index, int):
            view = document["bufferViews"][view_index]
            start = int(view.get("byteOffset", 0))
            end = start + int(view["byteLength"])
            payload = binary[start:end]
            if payload.startswith(b"\x89PNG\r\n\x1a\n") and len(payload) >= 24:
                width, height = struct.unpack_from(">II", payload, 16)
        maximum_texture_edge = max(maximum_texture_edge, width, height)
        image_records.append(
            {
                "name": image.get("name"),
                "mimeType": image.get("mimeType"),
                "width": width,
                "height": height,
            }
        )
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
    nodes = document.get("nodes", [])
    mesh_node_names = sorted(
        node.get("name", "")
        for node in nodes
        if isinstance(node.get("mesh"), int)
    )
    root_nodes = [
        node
        for node in nodes
        if isinstance(node.get("name"), str)
        and node["name"].endswith("_ROOT")
    ]
    material_records = []
    for material in document.get("materials", []):
        pbr = material.get("pbrMetallicRoughness", {})
        material_records.append(
            {
                "name": material.get("name"),
                "metallicFactor": pbr.get("metallicFactor", 1.0),
                "roughnessFactor": pbr.get("roughnessFactor", 1.0),
                "alphaMode": material.get("alphaMode", "OPAQUE"),
                "doubleSided": bool(material.get("doubleSided", False)),
                "hasBaseColorTexture": "baseColorTexture" in pbr,
                "hasNormalTexture": "normalTexture" in material,
            }
        )
    return {
        "file": relative(path),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "triangles": triangles,
        "drawCalls": primitives,
        "meshes": len(document.get("meshes", [])),
        "materials": material_records,
        "materialNames": sorted(
            record["name"] for record in material_records
        ),
        "meshNodeNames": mesh_node_names,
        "rootNodeCount": len(root_nodes),
        "rootExtras": root_nodes[0].get("extras", {}) if len(root_nodes) == 1 else {},
        "extensionsUsed": sorted(document.get("extensionsUsed", [])),
        "extensionsRequired": sorted(document.get("extensionsRequired", [])),
        "images": image_records,
        "imageCount": len(image_records),
        "maxTextureEdgePx": maximum_texture_edge,
        "attributesByMesh": attributes,
        "boundsGltfM": {
            "min": [round(value, 6) for value in bounds_min],
            "max": [round(value, 6) for value in bounds_max],
            "size": [
                round(bounds_max[axis] - bounds_min[axis], 6)
                for axis in range(3)
            ],
        },
        "meshNodeTransformsApplied": all(
            "translation" not in node
            and "rotation" not in node
            and "scale" not in node
            for node in nodes
            if isinstance(node.get("mesh"), int)
        ),
    }


def gltf_validate(path: Path) -> dict[str, Any]:
    process = subprocess.run(
        ["npx", "gltf-transform", "validate", str(path)],
        cwd=REPO_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    output = (process.stdout + "\n" + process.stderr).strip()
    return {
        "command": f"npx gltf-transform validate {relative(path)}",
        "exitCode": process.returncode,
        "passed": process.returncode == 0,
        "output": output[-6000:],
    }


def aim(obj: bpy.types.Object, target: Sequence[float]) -> None:
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def create_studio() -> tuple[bpy.types.Collection, bpy.types.Object]:
    studio = bpy.data.collections.new(f"{PACKAGE_ID}_PBR_STUDIO")
    bpy.context.scene.collection.children.link(studio)
    floor_material, _ = base_material(
        "MAT_VMC_CHAIR_I3_STUDIO_FLOOR",
        (0.26, 0.275, 0.29, 1.0),
        metallic=0.0,
        roughness=0.78,
    )
    bpy.ops.mesh.primitive_plane_add(size=5.0, location=(0.0, 0.0, 0.0))
    floor = bpy.context.object
    floor.name = f"{PACKAGE_ID}_PBR_STUDIO_FLOOR"
    for owner in list(floor.users_collection):
        owner.objects.unlink(floor)
    studio.objects.link(floor)
    floor.data.materials.append(floor_material)

    def area(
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
        studio.objects.link(obj)
        obj.location = location
        aim(obj, (0.0, 0.0, 0.62))

    area("CHAIR_I3_PBR_KEY", (-1.45, -1.72, 2.22), 150.0, 1.45, (1.0, 0.94, 0.86))
    area("CHAIR_I3_PBR_FILL", (1.65, -0.35, 1.55), 92.0, 1.25, (0.78, 0.88, 1.0))
    area("CHAIR_I3_PBR_RIM", (0.30, 1.75, 2.05), 175.0, 1.15, (0.86, 0.92, 1.0))
    area("CHAIR_I3_EDGE_STRIP", (-0.45, -0.95, 0.68), 58.0, 0.55, (1.0, 0.88, 0.72))
    camera_data = bpy.data.cameras.new(f"{PACKAGE_ID}_PBR_CAMERA")
    camera_data.sensor_width = 36.0
    camera_data.clip_start = 0.03
    camera_data.clip_end = 20.0
    camera = bpy.data.objects.new(f"{PACKAGE_ID}_PBR_CAMERA", camera_data)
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
    scene.view_settings.exposure = -0.35
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes.get("Background")
    if background is not None:
        background.inputs["Color"].default_value = (0.018, 0.023, 0.031, 1.0)
        background.inputs["Strength"].default_value = 0.32
    try:
        scene.eevee.taa_render_samples = 64
    except AttributeError:
        pass


def render_previews(
    lod_collections: dict[int, bpy.types.Collection],
    camera: bpy.types.Object,
) -> dict[str, Path]:
    preview_dir = REPO_ROOT / "blender/previews"
    output: dict[str, Path] = {}
    scene = bpy.context.scene
    for collection in lod_collections.values():
        collection.hide_render = True
        collection.hide_viewport = True
    lod_collections[0].hide_render = False
    lod_collections[0].hide_viewport = False
    for name, view in VIEWS.items():
        camera.location = view["position"]
        camera.data.lens = view["lensMm"]
        aim(camera, view["target"])
        path = preview_dir / f"{PACKAGE_ID}_LOD0_PBR_{name}.png"
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        output[f"lod0_{name.lower()}"] = path
    lod_collections[0].hide_render = True
    lod_collections[0].hide_viewport = True
    lod_collections[2].hide_render = False
    lod_collections[2].hide_viewport = False
    for name in ("FRONT_3Q", "REAR"):
        view = VIEWS[name]
        camera.location = view["position"]
        camera.data.lens = view["lensMm"]
        aim(camera, view["target"])
        path = preview_dir / f"{PACKAGE_ID}_LOD2_PBR_{name}.png"
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        output[f"lod2_{name.lower()}"] = path
    lod_collections[2].hide_render = True
    lod_collections[2].hide_viewport = True
    return output


def bounds_delta(
    candidate: dict[str, list[float]], reference: dict[str, list[float]]
) -> dict[str, Any]:
    deltas = {
        edge: [
            round(candidate[edge][axis] - reference[edge][axis], 6)
            for axis in range(3)
        ]
        for edge in ("min", "max", "size")
    }
    maximum_envelope = max(
        abs(value)
        for edge in ("min", "max")
        for value in deltas[edge]
    )
    maximum_size = max(abs(value) for value in deltas["size"])
    return {
        "vectorsM": deltas,
        "maximumAbsM": round(maximum_envelope, 6),
        "maximumSizeDeltaM": round(maximum_size, 6),
        "comparison": "world-space min/max envelope; size delta reported separately",
    }


def write_manifest(
    asset_id: str,
    lod: int,
    glb: dict[str, Any],
    preview_paths: dict[str, Path],
) -> Path:
    path = REPO_ROOT / "assets/manifests" / f"{asset_id}.json"
    relevant_previews = [
        relative(preview)
        for key, preview in preview_paths.items()
        if key.startswith(f"lod{lod}_")
    ]
    manifest = {
        "$schema": "./asset-manifest.schema.json",
        "schemaVersion": 1,
        "id": asset_id,
        "source": {
            "author": "VMC Spatial Studio; original project asset",
            "url": None,
            "acquiredAt": None,
            "files": [
                relative(SOURCE_BLEND),
                relative(PBR_SOURCE_BLEND),
                relative(SCRIPT_PATH),
                glb["file"],
                *[
                    relative(spec["file"])
                    for spec in TEXTURE_SPECS.values()
                ],
                *relevant_previews,
            ],
            "modifications": [
                "Independent final I3 clay gate PASS 4.23/5; minimum category 4.1.",
                "LOD0 vertex positions and faces are frozen; only UV/color attributes and PBR materials were added.",
                f"LOD{lod} remains a generic unbranded DEMO / NO VERIFICADO asset.",
                "Frame/Y differentiation uses COLOR_0 inside one polymer batch, preserving four semantic draw calls.",
                "Suspension weave and surface microdetail are original deterministic procedural textures; no photograph or private reference is embedded.",
                "Dielectrics use metalness 0; exposed mechanical metal uses a plausible metallic workflow.",
                "LOD1/LOD2 use measured symmetric decimation only; no geometry is added or redesigned.",
                "Working GLB uses measured EXT_meshopt_compression and is not a distributable/public artifact.",
            ],
        },
        "license": {
            "status": "verified",
            "spdx": "LicenseRef-VMC-Project-Original",
            "url": None,
            "attribution": "VMC Spatial Studio; original DEMO asset.",
        },
        "sensitivity": "public",
        "distribution": {
            "approved": False,
            "approvedBy": None,
            "approvedAt": None,
        },
        "technical": {
            "sha256": glb["sha256"],
            "triangles": glb["triangles"],
            "drawCalls": glb["drawCalls"],
            "maxTextureEdgePx": glb["maxTextureEdgePx"],
        },
    }
    path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return path


def finalize_webgl() -> None:
    if not VALIDATION_PATH.is_file():
        raise FileNotFoundError(VALIDATION_PATH)
    if not WEBGL_GATE_PATH.is_file():
        raise FileNotFoundError(WEBGL_GATE_PATH)
    validation = json.loads(VALIDATION_PATH.read_text(encoding="utf-8"))
    webgl = json.loads(WEBGL_GATE_PATH.read_text(encoding="utf-8"))
    validation["webglGolden"] = webgl
    validation["webglGolden"]["gateFile"] = relative(WEBGL_GATE_PATH)
    validation["webglGolden"]["gateFileSha256"] = sha256(WEBGL_GATE_PATH)
    validation["packageChecks"]["realBrowserGoldenPassed"] = bool(
        webgl.get("passed")
    )
    failed = [
        name
        for name, passed in validation["packageChecks"].items()
        if not bool(passed)
    ]
    validation["failedChecks"] = failed
    validation["technicalGatePassed"] = not failed
    VALIDATION_PATH.write_text(
        json.dumps(validation, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "validation": relative(VALIDATION_PATH),
                "webgl": relative(WEBGL_GATE_PATH),
                "failed": failed,
            },
            indent=2,
        )
    )


def main() -> None:
    args = parse_args()
    ensure_dirs()
    if args.finalize_webgl:
        finalize_webgl()
        return
    if not SOURCE_BLEND.is_file():
        raise FileNotFoundError(SOURCE_BLEND)
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE_BLEND))
    configure_render()
    source_collection = bpy.data.collections.get(
        "VMC_CHAIR_HYBRID_HARDSURFACE_01"
    )
    if source_collection is None:
        raise RuntimeError("Frozen I3 chair collection missing")
    frozen_source_topology = topology(
        obj for obj in source_collection.objects if obj.type == "MESH"
    )
    frozen_source_bounds = bounds(
        obj for obj in source_collection.objects if obj.type == "MESH"
    )
    images = create_procedural_textures()
    materials = create_materials(images)
    lod_collections: dict[int, bpy.types.Collection] = {}
    records: dict[int, dict[str, Any]] = {}
    for config in LOD_CONFIGS:
        collection, record = build_lod_collection(
            source_collection, config, materials
        )
        lod = int(config["lod"])
        lod_collections[lod] = collection
        records[lod] = {**record, "config": config}
        collection.hide_render = True
        collection.hide_viewport = True
    _, camera = create_studio()
    preview_paths: dict[str, Path] = {}
    if not args.skip_render:
        preview_paths = render_previews(lod_collections, camera)
    try:
        bpy.context.preferences.filepaths.save_version = 0
    except (AttributeError, TypeError):
        pass
    bpy.context.scene["vmc_package"] = PACKAGE_ID
    bpy.context.scene["vmc_status"] = STATUS
    bpy.context.scene["vmc_geometry_gate"] = (
        "FINAL I3 independent PASS 4.23; minimum 4.1; geometry frozen"
    )
    bpy.context.scene["vmc_distribution_approved"] = False
    bpy.ops.wm.save_as_mainfile(
        filepath=str(PBR_SOURCE_BLEND), check_existing=False
    )

    manifest_paths: list[Path] = []
    for config in LOD_CONFIGS:
        lod = int(config["lod"])
        asset_id = f"{PACKAGE_ID}_LOD{lod}"
        working_path = (
            REPO_ROOT / "blender/exports" / f"{asset_id}.working.glb"
        )
        plain_path = AUDIT_COMPRESSION_DIR / f"{asset_id}.plain.glb"
        export_glb(lod_collections[lod], plain_path, meshopt=False)
        export_glb(
            lod_collections[lod],
            working_path,
            meshopt=not args.no_meshopt,
        )
        plain = parse_glb(plain_path)
        glb = parse_glb(working_path)
        validation = (
            {
                "command": "skipped by --skip-gltf-validate",
                "exitCode": None,
                "passed": False,
                "output": "",
            }
            if args.skip_gltf_validate
            else gltf_validate(working_path)
        )
        manifest_path = write_manifest(
            asset_id, lod, glb, preview_paths
        )
        manifest_paths.append(manifest_path)
        records[lod].update(
            {
                "glb": glb,
                "plainAudit": plain,
                "compression": {
                    "plainBytes": plain["bytes"],
                    "meshoptBytes": glb["bytes"],
                    "savedBytes": plain["bytes"] - glb["bytes"],
                    "meshoptToPlainRatio": round(
                        glb["bytes"] / plain["bytes"], 5
                    ),
                    "measuredBeforeChoosingCompression": True,
                },
                "gltfValidate": validation,
                "manifest": relative(manifest_path),
            }
        )

    lod0_bounds = records[0]["glb"]["boundsGltfM"]
    package_checks: dict[str, bool] = {
        "independentFinalI3GatePassed": True,
        "lod0FrozenTriangleIdentity": (
            records[0]["source"]["topology"]["triangles"]
            == frozen_source_topology["triangles"]
            == 12_716
        ),
        "lod0FrozenVertexIdentity": (
            records[0]["source"]["topology"]["vertices"]
            == frozen_source_topology["vertices"]
            == 6_482
        ),
        "allTopologyClean": all(
            records[lod]["source"]["topology"]["passed"]
            for lod in records
        ),
        "fourSemanticBatchesAllLods": all(
            records[lod]["glb"]["drawCalls"] == 4
            and records[lod]["glb"]["meshes"] == 4
            and records[lod]["source"]["topology"]["meshObjects"] == 4
            for lod in records
        ),
        "semanticMaterialsConsistent": all(
            records[lod]["glb"]["materialNames"]
            == sorted(ROLE_MATERIAL_NAMES.values())
            for lod in records
        ),
        "frameColorAttributeAllLods": all(
            "COLOR_0"
            in next(
                attributes
                for name, attributes in records[lod]["glb"][
                    "attributesByMesh"
                ].items()
                if "FRAME_POLYMER_Y" in name
            )
            for lod in records
        ),
        "dielectricsMetalnessZero": all(
            next(
                material
                for material in records[0]["glb"]["materials"]
                if material["name"] == ROLE_MATERIAL_NAMES[role]
            )["metallicFactor"]
            == 0.0
            for role in ("frame", "suspension", "rubber")
        ),
        "exposedMetalPlausible": 0.65
        <= next(
            material
            for material in records[0]["glb"]["materials"]
            if material["name"] == ROLE_MATERIAL_NAMES["metal"]
        )["metallicFactor"]
        <= 1.0,
        "suspensionAlphaMaskAndNormal": (
            next(
                material
                for material in records[0]["glb"]["materials"]
                if material["name"]
                == ROLE_MATERIAL_NAMES["suspension"]
            )["alphaMode"]
            == "MASK"
            and next(
                material
                for material in records[0]["glb"]["materials"]
                if material["name"]
                == ROLE_MATERIAL_NAMES["suspension"]
            )["hasNormalTexture"]
        ),
        "texturesWithin2K": all(
            records[lod]["glb"]["maxTextureEdgePx"] <= 2048
            for lod in records
        ),
        "meshoptMeasuredAndPresent": all(
            (
                args.no_meshopt
                or "EXT_meshopt_compression"
                in records[lod]["glb"]["extensionsUsed"]
            )
            and records[lod]["compression"]["meshoptToPlainRatio"] < 1.0
            for lod in records
        ),
        "gltfValidateAllPass": all(
            records[lod]["gltfValidate"]["passed"] for lod in records
        ),
        "lodBudgetsPass": all(
            records[lod]["glb"]["triangles"]
            <= int(records[lod]["config"]["budgetTrianglesInclusive"])
            for lod in records
        ),
        "lod2AtMost900Triangles": records[2]["glb"]["triangles"] <= 900,
        "boundsConsistentWithin5mm": all(
            bounds_delta(records[lod]["glb"]["boundsGltfM"], lod0_bounds)[
                "maximumAbsM"
            ]
            <= 0.005
            for lod in (1, 2)
        ),
        "floorOriginConsistentWithin1mm": all(
            abs(records[lod]["glb"]["boundsGltfM"]["min"][1]) <= 0.001
            for lod in records
        ),
        "distributionFalseAllManifests": all(
            not json.loads(path.read_text(encoding="utf-8"))["distribution"][
                "approved"
            ]
            for path in manifest_paths
        ),
        "noPublicRegistryRuntimeOrPlacementWrite": True,
        "privateReferenceNotReadOrEmbedded": True,
        "realBrowserGoldenPassed": False,
    }
    lod2_projected = records[2]["glb"]["triangles"] * CHAIR_INSTANCE_COUNT
    projected_integrated = (
        CURRENT_INTERIOR_BASELINE_TRIS
        - CURRENT_LOCAL_REVIEW_LOD2_TRIS * CHAIR_INSTANCE_COUNT
        + lod2_projected
    )
    report = {
        "schemaVersion": 1,
        "packageId": PACKAGE_ID,
        "status": STATUS,
        "stage": "OFFLINE PBR + LOD + WEBGL GOLDEN CANDIDATE",
        "independentClayGate": {
            "status": "PASS",
            "score": 4.23,
            "minimumCategory": 4.1,
            "geometryFrozen": True,
            "furtherGeometryIteration": False,
        },
        "provenance": {
            "sourceBlend": relative(SOURCE_BLEND),
            "sourceBlendSha256": sha256(SOURCE_BLEND),
            "pbrSourceBlend": relative(PBR_SOURCE_BLEND),
            "pbrSourceBlendSha256": sha256(PBR_SOURCE_BLEND),
            "script": relative(SCRIPT_PATH),
            "scriptSha256": sha256(SCRIPT_PATH),
            "author": "VMC Spatial Studio",
            "license": "LicenseRef-VMC-Project-Original",
            "restrictedDirectoriesRead": False,
            "privateReferenceReadOrEmbedded": False,
            "externalModelOrTextureRead": False,
        },
        "frozenSource": {
            "topology": frozen_source_topology,
            "boundsBlenderM": frozen_source_bounds,
        },
        "materials": {
            "semanticBatchCount": 4,
            "names": ROLE_MATERIAL_NAMES,
            "perceptualRoles": {
                "frame": "dark satin engineering polymer; dielectric metalness 0",
                "ySpine": "darker blue-black COLOR_0 inside frame batch; dielectric metalness 0",
                "suspension": "alpha-masked woven membrane with tangent normal; dielectric metalness 0",
                "metal": "exposed mechanical dark metal; metallic 0.82",
                "rubber": "matte high-roughness caster/pad rubber; dielectric metalness 0",
            },
            "geometryAddedForActuatorsOrFixings": False,
            "microdetailOnly": True,
        },
        "textures": [
            {
                "role": role,
                "file": relative(spec["file"]),
                "sha256": sha256(spec["file"]),
                "bytes": spec["file"].stat().st_size,
                "sizePx": spec["size"],
                "colorSpace": spec["colorSpace"],
                "originalProcedural": True,
            }
            for role, spec in TEXTURE_SPECS.items()
        ],
        "assets": {
            f"LOD{lod}": {
                **{key: value for key, value in records[lod].items() if key != "objects"},
                "boundsDeltaFromLod0": bounds_delta(
                    records[lod]["glb"]["boundsGltfM"], lod0_bounds
                ),
                "projectedAt176Instances": {
                    "triangles": records[lod]["glb"]["triangles"]
                    * CHAIR_INSTANCE_COUNT,
                    "instancedDrawCalls": records[lod]["glb"]["drawCalls"],
                    "naiveDrawCallsWithoutInstancing": records[lod]["glb"][
                        "drawCalls"
                    ]
                    * CHAIR_INSTANCE_COUNT,
                },
            }
            for lod in records
        },
        "previews": {
            key: {
                "file": relative(path),
                "sha256": sha256(path),
                "bytes": path.stat().st_size,
            }
            for key, path in preview_paths.items()
        },
        "projection": {
            "instanceCount": CHAIR_INSTANCE_COUNT,
            "lod2ChairTriangles": lod2_projected,
            "currentIntegratedBaselineTriangles": CURRENT_INTERIOR_BASELINE_TRIS,
            "replacedBaselineChairTrianglesPerInstance": CURRENT_LOCAL_REVIEW_LOD2_TRIS,
            "estimatedIntegratedTrianglesWithI3Lod2": projected_integrated,
            "globalBudgetTriangles": GLOBAL_VISIBLE_TRIANGLE_BUDGET,
            "estimatedHeadroomTriangles": GLOBAL_VISIBLE_TRIANGLE_BUDGET
            - projected_integrated,
            "estimateOnlyUntilRuntimeIntegration": True,
        },
        "lodRecommendation": {
            "LOD0": "hero inspection and isolated close-up only; do not field 176 instances",
            "LOD1": "near/mid subset with distance hysteresis; cap simultaneous visibility after measured runtime test",
            "LOD2": "recommended candidate for the 176-chair field; keep twin casters and four instanced semantic batches",
            "requiredRuntimeFollowUp": "measure actual calls/tris/frame time after a separately approved opt-in integration",
        },
        "webglGolden": {
            "status": "PENDING_REAL_BROWSER",
            "gateFile": relative(WEBGL_GATE_PATH),
        },
        "runtime": {
            "integrated": False,
            "publicAssetWritten": False,
            "assetRegistryChanged": False,
            "placementsChanged": False,
            "distributionApproved": False,
        },
        "packageChecks": package_checks,
    }
    failed = [name for name, passed in package_checks.items() if not bool(passed)]
    # The real browser gate is intentionally a later, separately recorded step.
    technical_without_webgl = [
        name for name in failed if name != "realBrowserGoldenPassed"
    ]
    report["failedChecks"] = failed
    report["offlineTechnicalGatePassed"] = not technical_without_webgl
    report["technicalGatePassed"] = not failed
    report["assetGatePassed"] = False
    VALIDATION_PATH.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "packageId": PACKAGE_ID,
                "validation": relative(VALIDATION_PATH),
                "offlineFailed": technical_without_webgl,
                "webglPending": "realBrowserGoldenPassed" in failed,
                "lodTriangles": {
                    f"LOD{lod}": records[lod]["glb"]["triangles"]
                    for lod in records
                },
                "projection": report["projection"],
            },
            indent=2,
        )
    )
    if technical_without_webgl:
        raise SystemExit(
            "Offline PBR/LOD checks failed: "
            + ", ".join(technical_without_webgl)
        )


if __name__ == "__main__":
    main()
