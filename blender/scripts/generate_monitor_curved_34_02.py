#!/usr/bin/env python3
"""Build the second offline golden-monitor hypothesis for VMC Spatial.

The package is authored from scratch and never reads restricted photographs or
quarantined assets.  It intentionally does not touch runtime, public assets,
layout arrays or the 130 existing monitor placements.

Run from the repository root:

    blender --background --factory-startup \
      --python blender/scripts/generate_monitor_curved_34_02.py
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import subprocess
from pathlib import Path
from typing import Any, Iterable, Sequence

import bmesh
import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
HARNESS_PATH = SCRIPT_PATH.with_name("generate_workstation_modular.py")
SPEC = importlib.util.spec_from_file_location("vmc_workstation_harness", HARNESS_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load workstation harness: {HARNESS_PATH}")
base = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(base)


PACKAGE_ID = "VMC_MONITOR_CURVED_34_02"
GENERATOR_VERSION = "2.0.0"
STATUS = "DEMO / NO VERIFICADO"
MONITOR_COUNT_CONTRACT = 130

# Observable target envelope.  The root remains the desk-contact centre of the
# stand base; the larger screen is achieved solely in asset-local geometry.
OUTER_WIDTH_M = 0.810
OUTER_HEIGHT_M = 0.405
ACTIVE_WIDTH_M = 0.792
ACTIVE_HEIGHT_M = 0.380
CURVE_RADIUS_M = 1.350
SCREEN_CENTER_Z_M = 0.335
SHELL_EDGE_DEPTH_M = 0.018
SHELL_CENTER_DEPTH_M = 0.050

VIEWS = {
    "FRONT": {
        "camera": (0.0, -1.72, 0.390),
        "target": (0.0, -0.005, 0.285),
        "lens": 68.0,
    },
    "FRONT_3Q": {
        "camera": (1.14, -1.48, 0.620),
        "target": (0.0, 0.000, 0.285),
        "lens": 66.0,
    },
    "REAR_3Q": {
        "camera": (-1.12, 1.46, 0.610),
        "target": (0.0, 0.030, 0.285),
        "lens": 66.0,
    },
    "SIDE": {
        "camera": (1.48, 0.030, 0.425),
        "target": (0.0, 0.000, 0.275),
        "lens": 72.0,
    },
}

ASSETS = (
    {
        "id": f"{PACKAGE_ID}_LOD0",
        "lod": 0,
        "curveSegments": 32,
        "heightSegments": 8,
        "standSides": 10,
        "bossSegments": 24,
        "bossRings": 12,
        "bevel": 0.005,
        "bevelSegments": 3,
        "ventCount": 7,
        "budgetTrianglesInclusive": 8000,
    },
    {
        "id": f"{PACKAGE_ID}_LOD1",
        "lod": 1,
        "curveSegments": 14,
        "heightSegments": 4,
        "standSides": 6,
        "bossSegments": 12,
        "bossRings": 8,
        "bevel": 0.003,
        "bevelSegments": 1,
        "ventCount": 3,
        "budgetTrianglesInclusive": 1800,
    },
    {
        "id": f"{PACKAGE_ID}_LOD2",
        "lod": 2,
        "curveSegments": 6,
        "heightSegments": 1,
        "standSides": 4,
        "bossSegments": 8,
        "bossRings": 4,
        "bevel": 0.0,
        "bevelSegments": 0,
        "ventCount": 1,
        "budgetTrianglesInclusive": 300,
    },
)


def paths() -> dict[str, Path]:
    result = {
        "source": REPO_ROOT / "blender" / "source",
        "exports": REPO_ROOT / "blender" / "exports",
        "previews": REPO_ROOT / "blender" / "previews",
        "manifests": REPO_ROOT / "assets" / "manifests",
    }
    for directory in result.values():
        directory.mkdir(parents=True, exist_ok=True)
    return result


def create_materials() -> dict[str, bpy.types.Material]:
    frame = base.create_material(
        "MAT_MONITOR_FRAME_BLACK_POLYMER",
        (0.010, 0.0125, 0.0165, 1.0),
        metallic=0.0,
        roughness=0.34,
    )
    screen = base.create_material(
        "MAT_MONITOR_SCREEN_DARK_BLUE",
        (0.0015, 0.0045, 0.011, 1.0),
        metallic=0.0,
        roughness=0.075,
        emission=(0.0015, 0.010, 0.026, 1.0),
        emission_strength=0.22,
    )
    stand = base.create_material(
        "MAT_MONITOR_STAND_DARK_METAL",
        (0.082, 0.095, 0.110, 1.0),
        metallic=0.82,
        roughness=0.235,
    )
    detail = base.create_material(
        "MAT_MONITOR_DETAIL_RUBBER",
        (0.0045, 0.0055, 0.0070, 1.0),
        metallic=0.0,
        roughness=0.82,
    )
    studio = base.create_material(
        "MAT_MONITOR_STUDIO_NEUTRAL",
        (0.19, 0.205, 0.225, 1.0),
        metallic=0.0,
        roughness=0.70,
    )
    clay = base.create_material(
        "MAT_MONITOR_CLAY_REVIEW",
        (0.31, 0.33, 0.36, 1.0),
        metallic=0.0,
        roughness=0.68,
    )
    for material, coat_weight, coat_roughness in (
        (frame, 0.12, 0.28),
        (screen, 0.42, 0.08),
        (stand, 0.18, 0.20),
    ):
        bsdf = material.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            coat = base.material_input(bsdf, ("Coat Weight", "Clearcoat"))
            coat_rough = base.material_input(
                bsdf, ("Coat Roughness", "Clearcoat Roughness")
            )
            if coat:
                coat.default_value = coat_weight
            if coat_rough:
                coat_rough.default_value = coat_roughness
    return {
        "frame": frame,
        "screen": screen,
        "stand": stand,
        "detail": detail,
        "studio": studio,
        "clay": clay,
    }


def mesh_object(
    collection: bpy.types.Collection,
    name: str,
    vertices: Sequence[Sequence[float]],
    faces: Sequence[Sequence[int]],
    material: bpy.types.Material,
    *,
    uvs_by_vertex: Sequence[Sequence[float]] | None = None,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(f"{name}_MESH")
    mesh.from_pydata(vertices, [], faces)
    mesh.update(calc_edges=True)
    if uvs_by_vertex is not None:
        uv_layer = mesh.uv_layers.new(name="UVMap")
        for polygon in mesh.polygons:
            for loop_index in polygon.loop_indices:
                vertex_index = mesh.loops[loop_index].vertex_index
                uv_layer.data[loop_index].uv = uvs_by_vertex[vertex_index]
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    base.assign_material(obj, material)
    return obj


def curve_y(x: float) -> float:
    return math.sqrt(CURVE_RADIUS_M * CURVE_RADIUS_M - x * x) - CURVE_RADIUS_M


def closed_curved_panel(
    collection: bpy.types.Collection,
    name: str,
    *,
    width: float,
    height: float,
    center_z: float,
    x_segments: int,
    z_segments: int,
    front_offset_y: float,
    edge_depth: float,
    centre_depth: float,
    organic_back: bool,
    material: bpy.types.Material,
) -> bpy.types.Object:
    columns = x_segments + 1
    rows = z_segments + 1
    front: list[tuple[float, float, float]] = []
    rear: list[tuple[float, float, float]] = []
    uvs: list[tuple[float, float]] = []
    for row in range(rows):
        v = row / z_segments
        z = center_z - height * 0.5 + v * height
        zn = v * 2.0 - 1.0
        for column in range(columns):
            u = column / x_segments
            x = -width * 0.5 + u * width
            xn = u * 2.0 - 1.0
            front_y = curve_y(x) + front_offset_y
            if organic_back:
                horizontal = max(0.0, 1.0 - xn * xn) ** 1.55
                vertical = 0.58 + 0.42 * max(0.0, 1.0 - zn * zn) ** 1.45
                depth = edge_depth + (centre_depth - edge_depth) * horizontal * vertical
            else:
                depth = edge_depth
            front.append((x, front_y, z))
            rear.append((x, front_y + depth, z))
            uvs.append((u, v))
    vertices = front + rear
    uvs = uvs + uvs
    layer_size = len(front)
    faces: list[tuple[int, ...]] = []
    for row in range(z_segments):
        for column in range(x_segments):
            a = row * columns + column
            b = a + 1
            d = a + columns
            c = d + 1
            faces.append((a, b, c, d))
            faces.append(
                (
                    layer_size + a,
                    layer_size + d,
                    layer_size + c,
                    layer_size + b,
                )
            )
    for column in range(x_segments):
        bottom_a = column
        bottom_b = column + 1
        faces.append(
            (
                bottom_a,
                layer_size + bottom_a,
                layer_size + bottom_b,
                bottom_b,
            )
        )
        top_a = z_segments * columns + column
        top_b = top_a + 1
        faces.append(
            (
                top_a,
                top_b,
                layer_size + top_b,
                layer_size + top_a,
            )
        )
    for row in range(z_segments):
        left_a = row * columns
        left_b = (row + 1) * columns
        faces.append(
            (
                left_a,
                left_b,
                layer_size + left_b,
                layer_size + left_a,
            )
        )
        right_a = row * columns + x_segments
        right_b = (row + 1) * columns + x_segments
        faces.append(
            (
                right_a,
                layer_size + right_a,
                layer_size + right_b,
                right_b,
            )
        )
    obj = mesh_object(collection, name, vertices, faces, material, uvs_by_vertex=uvs)
    base.shade_by_angle(obj, 52.0)
    return obj


def ellipse_sweep(
    collection: bpy.types.Collection,
    name: str,
    points: Sequence[Sequence[float]],
    widths: Sequence[float],
    depths: Sequence[float],
    sides: int,
    material: bpy.types.Material,
) -> bpy.types.Object:
    vertices: list[tuple[float, float, float]] = []
    for index, coordinates in enumerate(points):
        point = Vector(coordinates)
        previous = Vector(points[max(0, index - 1)])
        following = Vector(points[min(len(points) - 1, index + 1)])
        tangent = (following - previous).normalized()
        axis_x = Vector((1.0, 0.0, 0.0))
        axis_profile = tangent.cross(axis_x).normalized()
        for side in range(sides):
            angle = side / sides * math.tau
            vertex = (
                point
                + axis_x * math.cos(angle) * widths[index]
                + axis_profile * math.sin(angle) * depths[index]
            )
            vertices.append(tuple(vertex))
    faces: list[tuple[int, ...]] = []
    for station in range(len(points) - 1):
        for side in range(sides):
            current = station * sides + side
            next_side = station * sides + (side + 1) % sides
            following = current + sides
            following_side = next_side + sides
            faces.append((current, next_side, following_side, following))
    faces.append(tuple(reversed(tuple(range(sides)))))
    final = (len(points) - 1) * sides
    faces.append(tuple(final + side for side in range(sides)))
    obj = mesh_object(collection, name, vertices, faces, material)
    base.shade_by_angle(obj, 45.0)
    return obj


def tapered_foot(
    collection: bpy.types.Collection,
    name: str,
    centres_xy: Sequence[Sequence[float]],
    widths: Sequence[float],
    centre_heights: Sequence[float],
    half_heights: Sequence[float],
    material: bpy.types.Material,
) -> bpy.types.Object:
    vertices: list[tuple[float, float, float]] = []
    for index, centre_xy in enumerate(centres_xy):
        current = Vector((centre_xy[0], centre_xy[1]))
        previous = Vector(centres_xy[max(0, index - 1)])
        following = Vector(centres_xy[min(len(centres_xy) - 1, index + 1)])
        tangent = (following - previous).normalized()
        normal = Vector((-tangent.y, tangent.x))
        left = current - normal * widths[index]
        right = current + normal * widths[index]
        bottom = centre_heights[index] - half_heights[index]
        top = centre_heights[index] + half_heights[index]
        vertices.extend(
            (
                (left.x, left.y, bottom),
                (right.x, right.y, bottom),
                (left.x, left.y, top),
                (right.x, right.y, top),
            )
        )
    faces: list[tuple[int, ...]] = []
    for station in range(len(centres_xy) - 1):
        a = station * 4
        b = a + 4
        faces.extend(
            (
                (a, b, b + 1, a + 1),
                (a + 2, a + 3, b + 3, b + 2),
                (a, a + 2, b + 2, b),
                (a + 1, b + 1, b + 3, a + 3),
            )
        )
    faces.append((0, 1, 3, 2))
    final = (len(centres_xy) - 1) * 4
    faces.append((final, final + 2, final + 3, final + 1))
    obj = mesh_object(collection, name, vertices, faces, material)
    base.shade_by_angle(obj, 38.0)
    return obj


def add_mount_boss(
    asset: dict[str, Any],
    collection: bpy.types.Collection,
    material: bpy.types.Material,
) -> None:
    # Low-profile ellipsoid, embedded into the organic rear shell.  It replaces
    # the oversized cylindrical hub of the first hypothesis.
    base.sphere(
        collection,
        f"{asset['id']}_LOW_PROFILE_MOUNT_BOSS",
        radius=1.0,
        segments=int(asset["bossSegments"]),
        rings=int(asset["bossRings"]),
        location=(0.0, 0.052, 0.303),
        material=material,
    )
    boss = collection.objects[f"{asset['id']}_LOW_PROFILE_MOUNT_BOSS"]
    boss.scale = (0.074, 0.015, 0.040)
    base.apply_transforms(boss)


def add_stand(
    asset: dict[str, Any],
    collection: bpy.types.Collection,
    materials: dict[str, bpy.types.Material],
) -> None:
    lod = int(asset["lod"])
    sides = int(asset["standSides"])
    ellipse_sweep(
        collection,
        f"{asset['id']}_TAPERED_STAND_STEM",
        (
            (0.0, 0.054, 0.029),
            (0.0, 0.070, 0.112),
            (0.0, 0.066, 0.205),
            (0.0, 0.054, 0.294),
        ) if lod < 2 else (
            (0.0, 0.054, 0.029),
            (0.0, 0.068, 0.158),
            (0.0, 0.054, 0.294),
        ),
        (0.025, 0.024, 0.021, 0.018) if lod < 2 else (0.025, 0.022, 0.018),
        (0.014, 0.013, 0.011, 0.009) if lod < 2 else (0.014, 0.012, 0.009),
        sides,
        materials["stand"],
    )
    if lod < 2:
        foot_stations = 3
        widths = (0.020, 0.016, 0.012)
        centre_heights = (0.020, 0.014, 0.009)
        half_heights = (0.012, 0.009, 0.006)
    else:
        foot_stations = 2
        widths = (0.020, 0.012)
        centre_heights = (0.020, 0.009)
        half_heights = (0.012, 0.006)

    destinations = ((-0.145, -0.077), (0.145, -0.077), (0.0, 0.128))
    for index, destination in enumerate(destinations):
        centres: list[tuple[float, float]] = []
        for station in range(foot_stations):
            t = station / (foot_stations - 1)
            if foot_stations == 3 and station == 1:
                t = 0.56
            centres.append(
                (
                    destination[0] * t,
                    0.052 + (destination[1] - 0.052) * t,
                )
            )
        tapered_foot(
            collection,
            f"{asset['id']}_SCULPTED_FOOT_{index + 1}",
            centres,
            widths,
            centre_heights,
            half_heights,
            materials["stand"],
        )

    # Three discreet contact pads share one material/draw call with the vents.
    for index, (x, y) in enumerate(destinations):
        base.rounded_box(
            collection,
            f"{asset['id']}_RUBBER_FOOT_{index + 1}",
            (0.034 if index < 2 else 0.032, 0.025, 0.003),
            (x, y, 0.0015),
            materials["detail"],
            bevel=0.0,
            bevel_segments=1,
        )


def add_rear_vents(
    asset: dict[str, Any],
    collection: bpy.types.Collection,
    material: bpy.types.Material,
) -> None:
    count = int(asset["ventCount"])
    total_width = 0.225
    slot_width = 0.026 if count > 1 else 0.160
    for index in range(count):
        x = 0.0 if count == 1 else -total_width * 0.5 + index * total_width / (count - 1)
        xn = x / (OUTER_WIDTH_M * 0.5)
        back_depth = SHELL_EDGE_DEPTH_M + (
            SHELL_CENTER_DEPTH_M - SHELL_EDGE_DEPTH_M
        ) * max(0.0, 1.0 - xn * xn) ** 1.55 * 0.74
        y = curve_y(x) + back_depth + 0.0015
        vent = base.rounded_box(
            collection,
            f"{asset['id']}_REAR_VENT_{index + 1}",
            (slot_width, 0.003, 0.006),
            (x, y, 0.452),
            material,
            bevel=0.0,
            bevel_segments=1,
            rotation_z=math.atan2(-x, math.sqrt(CURVE_RADIUS_M**2 - x**2)),
        )
        base.shade_by_angle(vent, 35.0)


def root_empty(
    collection: bpy.types.Collection, asset: dict[str, Any]
) -> bpy.types.Object:
    root = bpy.data.objects.new(f"{asset['id']}_ROOT", None)
    collection.objects.link(root)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.10
    root["vmc_status"] = STATUS
    root["vmc_units"] = "metres"
    root["vmc_lod"] = int(asset["lod"])
    root["vmc_front"] = "+Z glTF / -Y Blender"
    root["vmc_pivot"] = "desk-contact centre of stand base"
    root["vmc_monitor_count_contract"] = MONITOR_COUNT_CONTRACT
    root["vmc_runtime_state"] = "OFFLINE_ONLY_NOT_PROMOTED"
    root["vmc_revision"] = "golden monitor comparison iteration 02"
    return root


def build_monitor(
    asset: dict[str, Any],
    collection: bpy.types.Collection,
    materials: dict[str, bpy.types.Material],
) -> None:
    root = root_empty(collection, asset)
    shell = closed_curved_panel(
        collection,
        f"{asset['id']}_ORGANIC_REAR_SHELL",
        width=OUTER_WIDTH_M,
        height=OUTER_HEIGHT_M,
        center_z=SCREEN_CENTER_Z_M,
        x_segments=int(asset["curveSegments"]),
        z_segments=int(asset["heightSegments"]),
        front_offset_y=0.0,
        edge_depth=SHELL_EDGE_DEPTH_M,
        centre_depth=SHELL_CENTER_DEPTH_M,
        organic_back=True,
        material=materials["frame"],
    )
    if float(asset["bevel"]) > 0.0:
        base.add_bevel(shell, float(asset["bevel"]), int(asset["bevelSegments"]))

    closed_curved_panel(
        collection,
        f"{asset['id']}_ACTIVE_GLASS",
        width=ACTIVE_WIDTH_M,
        height=ACTIVE_HEIGHT_M,
        center_z=SCREEN_CENTER_Z_M + 0.002,
        x_segments=int(asset["curveSegments"]),
        z_segments=1,
        front_offset_y=-0.0028,
        edge_depth=0.0014,
        centre_depth=0.0014,
        organic_back=False,
        material=materials["screen"],
    )
    add_mount_boss(asset, collection, materials["frame"])
    add_stand(asset, collection, materials)
    add_rear_vents(asset, collection, materials["detail"])
    base.parent_meshes(collection, root)
    base.consolidate_by_material(collection, root, asset["id"])


def collection_meshes(collection: bpy.types.Collection) -> list[bpy.types.Object]:
    return [obj for obj in collection.all_objects if obj.type == "MESH"]


def component_metrics(collection: bpy.types.Collection) -> dict[str, Any]:
    minimum = Vector((math.inf, math.inf, math.inf))
    maximum = Vector((-math.inf, -math.inf, -math.inf))
    triangles = 0
    vertices = 0
    transforms_applied = True
    materials: set[str] = set()
    screen_front_normal = Vector((0.0, 0.0, 0.0))
    screen_front_area = 0.0
    depsgraph = bpy.context.evaluated_depsgraph_get()
    for obj in collection_meshes(collection):
        transforms_applied &= all(abs(value - 1.0) < 1e-6 for value in obj.scale)
        transforms_applied &= all(abs(value) < 1e-6 for value in obj.rotation_euler)
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        mesh.calc_loop_triangles()
        triangles += len(mesh.loop_triangles)
        vertices += len(mesh.vertices)
        for vertex in mesh.vertices:
            point = evaluated.matrix_world @ vertex.co
            minimum.x = min(minimum.x, point.x)
            minimum.y = min(minimum.y, point.y)
            minimum.z = min(minimum.z, point.z)
            maximum.x = max(maximum.x, point.x)
            maximum.y = max(maximum.y, point.y)
            maximum.z = max(maximum.z, point.z)
        if any(
            material and material.name == "MAT_MONITOR_SCREEN_DARK_BLUE"
            for material in obj.data.materials
        ):
            for polygon in mesh.polygons:
                if polygon.normal.y < -0.70:
                    screen_front_normal += polygon.normal * polygon.area
                    screen_front_area += polygon.area
        evaluated.to_mesh_clear()
        materials.update(
            material.name for material in obj.data.materials if material is not None
        )
    if screen_front_normal.length:
        screen_front_normal.normalize()
    dimensions = maximum - minimum
    return {
        "triangles": triangles,
        "vertices": vertices,
        "meshObjects": len(collection_meshes(collection)),
        "materials": sorted(materials),
        "transformsApplied": transforms_applied,
        "boundsBlender": {
            "min": [round(value, 6) for value in minimum],
            "max": [round(value, 6) for value in maximum],
            "dimensions": [round(value, 6) for value in dimensions],
        },
        "screenFrontArea": round(screen_front_area, 6),
        "screenFrontAverageNormalBlender": [
            round(value, 6) for value in screen_front_normal
        ],
        "screenFacesUserBlender": screen_front_normal.y < -0.95,
    }


def topology_metrics(collection: bpy.types.Collection) -> dict[str, Any]:
    by_mesh: dict[str, dict[str, int | bool]] = {}
    for obj in collection_meshes(collection):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.normal_update()
        boundary = sum(1 for edge in bm.edges if edge.is_boundary)
        non_manifold = sum(1 for edge in bm.edges if not edge.is_manifold)
        loose = sum(1 for vertex in bm.verts if not vertex.link_faces)
        degenerate = sum(1 for face in bm.faces if face.calc_area() <= 1e-10)
        by_mesh[obj.name] = {
            "boundaryEdges": boundary,
            "nonManifoldEdges": non_manifold,
            "looseVertices": loose,
            "degenerateFaces": degenerate,
            "passed": boundary == 0 and non_manifold == 0 and loose == 0 and degenerate == 0,
        }
        bm.free()
    return {
        "method": "Blender bmesh closed-manifold and degeneracy inspection",
        "meshes": by_mesh,
        "passed": len(by_mesh) == 4 and all(bool(row["passed"]) for row in by_mesh.values()),
    }


def duplicate_collection(
    source: bpy.types.Collection, target: bpy.types.Collection
) -> None:
    base.duplicate_hierarchy(source, target, root_offset=(0.0, 0.0, 0.0))


def setup_studio(
    source_collections: dict[str, bpy.types.Collection],
    materials: dict[str, bpy.types.Material],
) -> tuple[dict[int, bpy.types.Collection], bpy.types.Object]:
    reviews: dict[int, bpy.types.Collection] = {}
    for asset in ASSETS:
        source_collections[asset["id"]].hide_render = True
        source_collections[asset["id"]].hide_viewport = True
    for lod in (0, 2):
        collection = base.create_collection(f"{PACKAGE_ID}_LOD{lod}_REVIEW")
        duplicate_collection(source_collections[f"{PACKAGE_ID}_LOD{lod}"], collection)
        collection.hide_render = True
        collection.hide_viewport = True
        reviews[lod] = collection

    studio = base.create_collection(f"{PACKAGE_ID}_STUDIO")
    base.rounded_box(
        studio,
        f"{PACKAGE_ID}_FLOOR",
        (5.0, 5.0, 0.020),
        (0.0, 0.0, -0.010),
        materials["studio"],
        bevel=0.0,
        bevel_segments=1,
    )
    base.rounded_box(
        studio,
        f"{PACKAGE_ID}_BACKDROP",
        (6.0, 0.025, 3.0),
        (0.0, 2.0, 1.48),
        materials["studio"],
        bevel=0.0,
        bevel_segments=1,
    )
    camera_data = bpy.data.cameras.new(f"{PACKAGE_ID}_CAMERA")
    camera = bpy.data.objects.new(f"{PACKAGE_ID}_CAMERA", camera_data)
    studio.objects.link(camera)
    camera_data.sensor_width = 36.0
    bpy.context.scene.camera = camera

    lights = (
        ("KEY", (1.55, -1.60, 2.45), 620.0, 2.1, (0.0, 0.0, 0.30)),
        ("FILL", (-1.65, -0.70, 1.35), 360.0, 2.4, (0.0, 0.0, 0.30)),
        ("RIM", (-0.85, 1.25, 1.85), 720.0, 1.6, (0.0, 0.02, 0.34)),
        ("TOP", (0.35, 0.15, 2.55), 260.0, 1.2, (0.0, 0.0, 0.22)),
    )
    for name, location, energy, size, target in lights:
        light_data = bpy.data.lights.new(f"{PACKAGE_ID}_{name}", type="AREA")
        light_data.energy = energy
        light_data.shape = "DISK"
        light_data.size = size
        light = bpy.data.objects.new(f"{PACKAGE_ID}_{name}", light_data)
        studio.objects.link(light)
        light.location = location
        base.look_at(light, target)
    return reviews, camera


def swap_collection_materials(
    collection: bpy.types.Collection, replacement: bpy.types.Material
) -> dict[bpy.types.Mesh, list[bpy.types.Material]]:
    originals: dict[bpy.types.Mesh, list[bpy.types.Material]] = {}
    for obj in collection_meshes(collection):
        mesh = obj.data
        if mesh in originals:
            continue
        originals[mesh] = list(mesh.materials)
        mesh.materials.clear()
        mesh.materials.append(replacement)
    return originals


def restore_materials(
    originals: dict[bpy.types.Mesh, list[bpy.types.Material]]
) -> None:
    for mesh, assigned in originals.items():
        mesh.materials.clear()
        for material in assigned:
            mesh.materials.append(material)


def render_previews(
    reviews: dict[int, bpy.types.Collection],
    camera: bpy.types.Object,
    clay: bpy.types.Material,
    preview_dir: Path,
) -> dict[str, Path]:
    scene = bpy.context.scene
    result: dict[str, Path] = {}
    for lod in (0, 2):
        for collection in reviews.values():
            collection.hide_render = True
            collection.hide_viewport = True
        review = reviews[lod]
        review.hide_render = False
        review.hide_viewport = False
        for view_name, view in VIEWS.items():
            camera.location = view["camera"]
            camera.data.lens = float(view["lens"])
            base.look_at(camera, view["target"])
            for mode in ("PBR", "CLAY"):
                originals: dict[bpy.types.Mesh, list[bpy.types.Material]] | None = None
                if mode == "CLAY":
                    originals = swap_collection_materials(review, clay)
                output = preview_dir / f"{PACKAGE_ID}_LOD{lod}_{view_name}_{mode}.png"
                scene.render.filepath = str(output)
                bpy.ops.render.render(write_still=True)
                result[f"LOD{lod}_{view_name}_{mode}"] = output
                if originals is not None:
                    restore_materials(originals)
        review.hide_render = True
        review.hide_viewport = True
    return result


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_manifest(
    manifest_dir: Path,
    source_path: Path,
    glb_path: Path,
    preview_paths: dict[str, Path],
    asset: dict[str, Any],
    glb_metrics: dict[str, Any],
) -> Path:
    lod = int(asset["lod"])
    manifest_path = manifest_dir / f"{asset['id']}.json"
    source_files = [
        source_path.relative_to(REPO_ROOT).as_posix(),
        SCRIPT_PATH.relative_to(REPO_ROOT).as_posix(),
        glb_path.relative_to(REPO_ROOT).as_posix(),
    ]
    if lod in (0, 2):
        source_files.extend(
            path.relative_to(REPO_ROOT).as_posix()
            for key, path in sorted(preview_paths.items())
            if key.startswith(f"LOD{lod}_")
        )
    manifest = {
        "$schema": "./asset-manifest.schema.json",
        "schemaVersion": 1,
        "id": asset["id"],
        "source": {
            "author": "VMC Spatial Studio; original procedural asset",
            "url": None,
            "acquiredAt": None,
            "files": source_files,
            "modifications": [
                "Authored from scratch by a deterministic Blender script at 1 unit = 1 metre.",
                "Generic unbranded 34-inch-class curved monitor; no manufacturer mesh, logo or texture embedded.",
                "Restricted user photographs and quarantined assets are not read, imported or referenced by the generator.",
                "Approximate observable proportions only; measurements and SKU remain DEMO / NO VERIFICADO.",
                "Iteration 02 uses an 810 x 405 mm envelope, 1350 mm curve radius, 9-12.5 mm visible bezel and an organic tapered rear shell.",
                "The oversized rear cylinder was replaced by a low-profile embedded mount boss and a compact tapered metallic stand.",
                f"LOD {lod} is consolidated into four semantic PBR materials for future instancing review.",
                "The root contract stays desk-contact centre with +Z glTF front; no layout, runtime or placement transform is modified.",
                "Working GLB only; not copied to public, registered in runtime or approved for production.",
            ],
        },
        "license": {
            "status": "verified",
            "spdx": "LicenseRef-VMC-Project-Original",
            "url": None,
            "attribution": "VMC Spatial Studio; original procedural asset.",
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
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return manifest_path


def validate_manifest(manifest_path: Path, glb_path: Path) -> dict[str, Any]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    required = (
        "$schema",
        "schemaVersion",
        "id",
        "source",
        "license",
        "sensitivity",
        "distribution",
        "technical",
    )
    checks = {
        "requiredFields": all(key in manifest for key in required),
        "distributionNotApproved": manifest.get("distribution")
        == {"approved": False, "approvedBy": None, "approvedAt": None},
        "hashMatches": manifest.get("technical", {}).get("sha256") == sha256(glb_path),
        "workingOnly": all("public/" not in path for path in manifest["source"]["files"]),
        "noPrivateInputs": all(
            "references/private" not in path and "source_assets/private" not in path
            for path in manifest["source"]["files"]
        ),
    }
    return {**checks, "passed": all(checks.values())}


def run_gltf_validator(glb_path: Path) -> dict[str, Any]:
    command = ["npx", "gltf-transform", "validate", str(glb_path)]
    completed = subprocess.run(
        command,
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    output = (completed.stdout + "\n" + completed.stderr).strip()
    no_errors = "No errors found" in output
    no_warnings = "No warnings found" in output
    return {
        "command": " ".join(command),
        "exitCode": completed.returncode,
        "noErrors": no_errors,
        "noWarnings": no_warnings,
        "passed": completed.returncode == 0 and no_errors,
        "outputTail": output[-2200:],
    }


def save_source(source_path: Path) -> None:
    scene = bpy.context.scene
    scene["vmc_package"] = PACKAGE_ID
    scene["vmc_status"] = STATUS
    scene["vmc_generator"] = SCRIPT_PATH.name
    scene["vmc_generator_version"] = GENERATOR_VERSION
    scene["vmc_units"] = "1 Blender unit = 1 metre"
    scene["vmc_runtime_state"] = "OFFLINE_ONLY_NOT_PROMOTED"
    bpy.ops.wm.save_as_mainfile(filepath=str(source_path), check_existing=False)


def main() -> None:
    output_paths = paths()
    base.reset_scene()
    scene = bpy.context.scene
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 768
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.eevee.taa_render_samples = 32
    scene.view_settings.exposure = -0.25
    background = scene.world.node_tree.nodes.get("Background")
    if background:
        background.inputs["Color"].default_value = (0.055, 0.066, 0.084, 1.0)
        background.inputs["Strength"].default_value = 0.34

    materials = create_materials()
    collections: dict[str, bpy.types.Collection] = {}
    source_metrics: dict[str, dict[str, Any]] = {}
    topology: dict[str, dict[str, Any]] = {}
    for asset in ASSETS:
        collection = base.create_collection(asset["id"])
        collections[asset["id"]] = collection
        build_monitor(asset, collection, materials)
        source_metrics[asset["id"]] = component_metrics(collection)
        topology[asset["id"]] = topology_metrics(collection)

    reviews, camera = setup_studio(collections, materials)
    preview_paths = render_previews(
        reviews, camera, materials["clay"], output_paths["previews"]
    )
    source_path = output_paths["source"] / f"{PACKAGE_ID}.blend"
    save_source(source_path)

    assets_report: dict[str, Any] = {}
    manifest_files: list[str] = []
    expected_materials = sorted(
        (
            "MAT_MONITOR_DETAIL_RUBBER",
            "MAT_MONITOR_FRAME_BLACK_POLYMER",
            "MAT_MONITOR_SCREEN_DARK_BLUE",
            "MAT_MONITOR_STAND_DARK_METAL",
        )
    )
    for asset in ASSETS:
        collection = collections[asset["id"]]
        glb_path = output_paths["exports"] / f"{asset['id']}.working.glb"
        base.export_glb(collection, glb_path, meshopt=True)
        glb_metrics = base.parse_glb(glb_path)
        manifest_path = write_manifest(
            output_paths["manifests"],
            source_path,
            glb_path,
            preview_paths,
            asset,
            glb_metrics,
        )
        manifest_files.append(manifest_path.relative_to(REPO_ROOT).as_posix())
        manifest_validation = validate_manifest(manifest_path, glb_path)
        validator = run_gltf_validator(glb_path)
        source = source_metrics[asset["id"]]
        checks = {
            "triangleBudget": glb_metrics["triangles"]
            <= int(asset["budgetTrianglesInclusive"]),
            "sourceAndExportTrianglesMatch": source["triangles"]
            == glb_metrics["triangles"],
            "exactlyFourMeshesAndDrawCalls": source["meshObjects"]
            == glb_metrics["meshes"]
            == glb_metrics["drawCalls"]
            == 4,
            "exactlyFourSemanticMaterials": glb_metrics["materials"]
            == expected_materials,
            "noEmbeddedImages": glb_metrics["images"] == 0,
            "meshNodeTransformsApplied": glb_metrics["meshNodeTransformsApplied"],
            "meshoptPresent": "EXT_meshopt_compression"
            in glb_metrics["extensionsUsed"],
            "singleSemanticRoot": glb_metrics["rootNodeCount"] == 1,
            "frontMetadata": glb_metrics["rootExtras"].get("vmc_front")
            == "+Z glTF / -Y Blender",
            "pivotMetadata": glb_metrics["rootExtras"].get("vmc_pivot")
            == "desk-contact centre of stand base",
            "monitorCountContract": glb_metrics["rootExtras"].get(
                "vmc_monitor_count_contract"
            )
            == MONITOR_COUNT_CONTRACT,
            "screenFacesUser": source["screenFacesUserBlender"],
            "closedManifoldTopology": topology[asset["id"]]["passed"],
            "manifestValidation": manifest_validation["passed"],
            "gltfValidator": validator["passed"],
            "distributionNotApproved": manifest_validation["distributionNotApproved"],
            "workingOnly": manifest_validation["workingOnly"],
        }
        assets_report[asset["id"]] = {
            "lod": int(asset["lod"]),
            "budgetTrianglesInclusive": int(asset["budgetTrianglesInclusive"]),
            "source": source,
            "glb": glb_metrics,
            "topology": topology[asset["id"]],
            "manifestValidation": manifest_validation,
            "gltfValidator": validator,
            "files": {
                "glb": glb_path.relative_to(REPO_ROOT).as_posix(),
                "manifest": manifest_path.relative_to(REPO_ROOT).as_posix(),
            },
            "checks": checks,
        }

    lod2_tris = assets_report[f"{PACKAGE_ID}_LOD2"]["glb"]["triangles"]
    repeated_lod2_tris = lod2_tris * MONITOR_COUNT_CONTRACT
    preview_report = {
        key: {
            "file": path.relative_to(REPO_ROOT).as_posix(),
            "sha256": sha256(path),
        }
        for key, path in sorted(preview_paths.items())
    }
    report = {
        "schemaVersion": 1,
        "packageId": PACKAGE_ID,
        "status": STATUS,
        "generator": {
            "script": SCRIPT_PATH.relative_to(REPO_ROOT).as_posix(),
            "version": GENERATOR_VERSION,
            "blender": bpy.app.version_string,
        },
        "source": {
            "blend": source_path.relative_to(REPO_ROOT).as_posix(),
            "sha256": sha256(source_path),
        },
        "geometryIntent": {
            "outerWidthMetres": OUTER_WIDTH_M,
            "outerHeightMetres": OUTER_HEIGHT_M,
            "activeWidthMetres": ACTIVE_WIDTH_M,
            "activeHeightMetres": ACTIVE_HEIGHT_M,
            "curveRadiusMetres": CURVE_RADIUS_M,
            "screenCentreAboveDeskMetres": SCREEN_CENTER_Z_M,
            "visibleSideBezelMetres": (OUTER_WIDTH_M - ACTIVE_WIDTH_M) * 0.5,
            "visibleAverageVerticalBezelMetres": (
                OUTER_HEIGHT_M - ACTIVE_HEIGHT_M
            )
            * 0.5,
            "rearShellDepthRangeMetres": [
                SHELL_EDGE_DEPTH_M,
                SHELL_CENTER_DEPTH_M,
            ],
        },
        "contract": {
            "units": "metres",
            "pivot": "desk-contact centre of stand base",
            "blenderFront": "-Y visible screen side",
            "gltfFront": "+Z visible screen side",
            "monitorPlacementsUntouched": MONITOR_COUNT_CONTRACT,
            "runtimeOrPublicFilesChanged": False,
        },
        "previews": preview_report,
        "assets": assets_report,
        "fullFloorGeometryProjection": {
            "monitorInstances": MONITOR_COUNT_CONTRACT,
            "lod2TrianglesPerMonitor": lod2_tris,
            "lod2TrianglesForAllMonitors": repeated_lod2_tris,
            "lod2DrawCallsPerSemanticBatch": 4,
            "note": "Projection only; no runtime integration or layout edit was performed.",
        },
        "packageChecks": {
            "allChecksPass": all(
                all(record["checks"].values()) for record in assets_report.values()
            ),
            "allTopologyPass": all(
                record["topology"]["passed"] for record in assets_report.values()
            ),
            "allGltfValidatorPass": all(
                record["gltfValidator"]["passed"] for record in assets_report.values()
            ),
            "allMeshoptPresent": all(
                record["checks"]["meshoptPresent"] for record in assets_report.values()
            ),
            "lod2AtOrBelow300Triangles": lod2_tris <= 300,
            "previewCount": len(preview_paths),
            "expectedPreviewCount": 16,
            "allPreviewHashesPresent": all(
                bool(entry["sha256"]) for entry in preview_report.values()
            ),
            "distributionNotApproved": True,
        },
        "manifestFiles": manifest_files,
        "limitations": [
            "Approximate procedural comparison only; no approved physical survey or confirmed SKU was available.",
            "Visual acceptance must come from an independent comparison of the real renders; technical PASS is not visual approval.",
            "The package is offline only and must not be copied to public or wired into runtime without a later explicit gate.",
        ],
    }
    report_path = output_paths["exports"] / f"{PACKAGE_ID}_validation.json"
    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    failed = [
        asset_id
        for asset_id, record in assets_report.items()
        if not all(record["checks"].values())
    ]
    print(
        json.dumps(
            {
                "report": report_path.relative_to(REPO_ROOT).as_posix(),
                "failed": failed,
                "triangles": {
                    asset_id: row["glb"]["triangles"]
                    for asset_id, row in assets_report.items()
                },
                "drawCalls": {
                    asset_id: row["glb"]["drawCalls"]
                    for asset_id, row in assets_report.items()
                },
            },
            indent=2,
        )
    )
    if failed or not report["packageChecks"]["allChecksPass"]:
        raise SystemExit(f"Monitor package validation failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
