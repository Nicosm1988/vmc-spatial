#!/usr/bin/env python3
"""Build the iteration-01 clay gate for VMC_MONITOR_SUPER_ULTRAWIDE_49_01.

This stage intentionally creates only a Blender source, four neutral clay
renders and a geometric validation report.  It never reads reference imagery,
exports GLB, writes manifests, copies anything to public or changes runtime.

Run from the repository root:

    blender --background --factory-startup \
      --python blender/scripts/build_monitor_super_ultrawide_49_clay.py
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
from pathlib import Path
from typing import Any, Sequence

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


ASSET_ID = "VMC_MONITOR_SUPER_ULTRAWIDE_49_01"
ITERATION_ID = f"{ASSET_ID}_CLAY_01"
STATUS = "DEMO / NO VERIFICADO"
MONITOR_COUNT_CONTRACT = 130

OUTER_WIDTH_M = 1.200
OUTER_HEIGHT_M = 0.378
ACTIVE_WIDTH_M = 1.176
ACTIVE_HEIGHT_M = 0.336
CURVE_RADIUS_M = 1.000
SCREEN_CENTER_Z_M = 0.320
ACTIVE_CENTER_Z_M = 0.324
SHELL_CENTER_DEPTH_M = 0.030
SHELL_SIDE_DEPTH_M = 0.046

VIEWS = {
    "FRONT": {
        "camera": (0.0, -2.95, 0.410),
        "target": (0.0, -0.035, 0.285),
        "lens": 70.0,
    },
    "SIDE": {
        "camera": (1.72, -0.010, 0.420),
        "target": (0.0, -0.050, 0.280),
        "lens": 72.0,
    },
    # Strongly oblique to match the observable reference perspective: the
    # near lateral edge dominates while the full 32:9 surface remains legible.
    "FRONT_3Q": {
        "camera": (1.30, -0.680, 0.200),
        "target": (0.0, -0.040, 0.320),
        "lens": 30.0,
    },
    "REAR_3Q": {
        "camera": (-1.75, 2.15, 0.610),
        "target": (0.0, 0.010, 0.300),
        "lens": 70.0,
    },
}


def ensure_paths() -> dict[str, Path]:
    result = {
        "source": REPO_ROOT / "blender" / "source",
        "exports": REPO_ROOT / "blender" / "exports",
        "previews": REPO_ROOT / "blender" / "previews",
    }
    for directory in result.values():
        directory.mkdir(parents=True, exist_ok=True)
    return result


def create_materials() -> dict[str, bpy.types.Material]:
    return {
        "shell": base.create_material(
            "MAT_CLAY_SUPER_ULTRAWIDE_SHELL",
            (0.030, 0.034, 0.041, 1.0),
            metallic=0.0,
            roughness=0.62,
        ),
        "screen": base.create_material(
            "MAT_CLAY_SUPER_ULTRAWIDE_SCREEN",
            (0.075, 0.083, 0.098, 1.0),
            metallic=0.0,
            roughness=0.44,
        ),
        "stand": base.create_material(
            "MAT_CLAY_SUPER_ULTRAWIDE_STAND",
            (0.045, 0.050, 0.058, 1.0),
            metallic=0.0,
            roughness=0.58,
        ),
        "studio": base.create_material(
            "MAT_CLAY_GATE_STUDIO",
            (0.34, 0.36, 0.39, 1.0),
            metallic=0.0,
            roughness=0.76,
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
    mesh.update(calc_edges=True)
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
    center_depth: float,
    side_depth: float,
    tapered_side_shell: bool,
    material: bpy.types.Material,
) -> bpy.types.Object:
    columns = x_segments + 1
    rows = z_segments + 1
    front: list[tuple[float, float, float]] = []
    rear: list[tuple[float, float, float]] = []
    for row in range(rows):
        v = row / z_segments
        z = center_z - height * 0.5 + v * height
        zn = v * 2.0 - 1.0
        for column in range(columns):
            u = column / x_segments
            x = -width * 0.5 + u * width
            xn = u * 2.0 - 1.0
            front_y = curve_y(x) + front_offset_y
            if tapered_side_shell:
                side_weight = abs(xn) ** 1.75
                center_bulge = 0.008 * max(0.0, 1.0 - xn * xn) * max(
                    0.0, 1.0 - zn * zn
                )
                depth = (
                    center_depth
                    + (side_depth - center_depth) * side_weight
                    + center_bulge
                )
            else:
                depth = center_depth
            front.append((x, front_y, z))
            rear.append((x, front_y + depth, z))
    vertices = front + rear
    layer = len(front)
    faces: list[tuple[int, ...]] = []
    for row in range(z_segments):
        for column in range(x_segments):
            a = row * columns + column
            b = a + 1
            d = a + columns
            c = d + 1
            faces.append((a, b, c, d))
            faces.append((layer + a, layer + d, layer + c, layer + b))
    for column in range(x_segments):
        a = column
        b = a + 1
        faces.append((a, layer + a, layer + b, b))
        a = z_segments * columns + column
        b = a + 1
        faces.append((a, b, layer + b, layer + a))
    for row in range(z_segments):
        a = row * columns
        b = (row + 1) * columns
        faces.append((a, b, layer + b, layer + a))
        a = row * columns + x_segments
        b = (row + 1) * columns + x_segments
        faces.append((a, layer + a, layer + b, b))
    obj = mesh_object(collection, name, vertices, faces, material)
    base.shade_by_angle(obj, 58.0)
    return obj


def root_empty(collection: bpy.types.Collection) -> bpy.types.Object:
    root = bpy.data.objects.new(f"{ASSET_ID}_ROOT", None)
    collection.objects.link(root)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.12
    root["vmc_status"] = STATUS
    root["vmc_iteration"] = "CLAY_01"
    root["vmc_units"] = "metres"
    root["vmc_front"] = "+Z glTF / -Y Blender"
    root["vmc_pivot"] = "desk-contact centre of minimal rectangular base"
    root["vmc_monitor_count_contract"] = MONITOR_COUNT_CONTRACT
    root["vmc_gate"] = "SILHOUETTE_RATIO_CURVATURE_PENDING_INDEPENDENT_REVIEW"
    root["vmc_runtime_state"] = "OFFLINE_CLAY_ONLY"
    return root


def build_monitor(
    collection: bpy.types.Collection, materials: dict[str, bpy.types.Material]
) -> bpy.types.Object:
    root = root_empty(collection)
    shell = closed_curved_panel(
        collection,
        f"{ASSET_ID}_TAPERED_SIDE_SHELL",
        width=OUTER_WIDTH_M,
        height=OUTER_HEIGHT_M,
        center_z=SCREEN_CENTER_Z_M,
        x_segments=48,
        z_segments=6,
        front_offset_y=0.0,
        center_depth=SHELL_CENTER_DEPTH_M,
        side_depth=SHELL_SIDE_DEPTH_M,
        tapered_side_shell=True,
        material=materials["shell"],
    )
    base.add_bevel(shell, 0.005, 2)
    closed_curved_panel(
        collection,
        f"{ASSET_ID}_ACTIVE_SCREEN",
        width=ACTIVE_WIDTH_M,
        height=ACTIVE_HEIGHT_M,
        center_z=ACTIVE_CENTER_Z_M,
        x_segments=48,
        z_segments=1,
        front_offset_y=-0.0025,
        center_depth=0.0012,
        side_depth=0.0012,
        tapered_side_shell=False,
        material=materials["screen"],
    )

    # Discreet rectangular interface: no circular hub and no Y feet.
    base.rounded_box(
        collection,
        f"{ASSET_ID}_RECTANGULAR_MOUNT_INTERFACE",
        (0.142, 0.020, 0.078),
        (0.0, 0.046, 0.292),
        materials["stand"],
        bevel=0.004,
        bevel_segments=2,
    )
    base.rounded_box(
        collection,
        f"{ASSET_ID}_DISCREET_POST",
        (0.044, 0.034, 0.252),
        (0.0, 0.065, 0.143),
        materials["stand"],
        bevel=0.010,
        bevel_segments=2,
    )
    base.rounded_box(
        collection,
        f"{ASSET_ID}_MINIMAL_RECTANGULAR_BASE",
        (0.230, 0.145, 0.014),
        (0.0, 0.040, 0.007),
        materials["stand"],
        bevel=0.004,
        bevel_segments=2,
    )
    base.parent_meshes(collection, root)
    return root


def topology_metrics(collection: bpy.types.Collection) -> dict[str, Any]:
    rows: dict[str, dict[str, int | bool]] = {}
    for obj in [obj for obj in collection.all_objects if obj.type == "MESH"]:
        base.apply_all_modifiers(obj)
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.normal_update()
        boundary = sum(1 for edge in bm.edges if edge.is_boundary)
        non_manifold = sum(1 for edge in bm.edges if not edge.is_manifold)
        loose = sum(1 for vertex in bm.verts if not vertex.link_faces)
        degenerate = sum(1 for face in bm.faces if face.calc_area() <= 1e-10)
        rows[obj.name] = {
            "boundaryEdges": boundary,
            "nonManifoldEdges": non_manifold,
            "looseVertices": loose,
            "degenerateFaces": degenerate,
            "passed": boundary == 0 and non_manifold == 0 and loose == 0 and degenerate == 0,
        }
        bm.free()
    return {
        "method": "Blender bmesh closed-manifold and degeneracy inspection",
        "meshes": rows,
        "passed": bool(rows) and all(bool(row["passed"]) for row in rows.values()),
    }


def collection_bounds(collection: bpy.types.Collection) -> dict[str, list[float]]:
    minimum = Vector((math.inf, math.inf, math.inf))
    maximum = Vector((-math.inf, -math.inf, -math.inf))
    for obj in collection.all_objects:
        if obj.type != "MESH":
            continue
        for corner in obj.bound_box:
            point = obj.matrix_world @ Vector(corner)
            minimum.x = min(minimum.x, point.x)
            minimum.y = min(minimum.y, point.y)
            minimum.z = min(minimum.z, point.z)
            maximum.x = max(maximum.x, point.x)
            maximum.y = max(maximum.y, point.y)
            maximum.z = max(maximum.z, point.z)
    dimensions = maximum - minimum
    return {
        "min": [round(value, 6) for value in minimum],
        "max": [round(value, 6) for value in maximum],
        "dimensions": [round(value, 6) for value in dimensions],
    }


def setup_studio(
    source_collection: bpy.types.Collection,
    materials: dict[str, bpy.types.Material],
) -> tuple[bpy.types.Collection, bpy.types.Object]:
    source_collection.hide_render = True
    source_collection.hide_viewport = True
    review = base.create_collection(f"{ITERATION_ID}_REVIEW")
    base.duplicate_hierarchy(source_collection, review, root_offset=(0.0, 0.0, 0.0))
    studio = base.create_collection(f"{ITERATION_ID}_STUDIO")
    base.rounded_box(
        studio,
        f"{ITERATION_ID}_FLOOR",
        (7.0, 7.0, 0.024),
        (0.0, 0.0, -0.012),
        materials["studio"],
        bevel=0.0,
        bevel_segments=1,
    )
    base.rounded_box(
        studio,
        f"{ITERATION_ID}_BACKDROP",
        (8.0, 0.030, 3.2),
        (0.0, 2.8, 1.55),
        materials["studio"],
        bevel=0.0,
        bevel_segments=1,
    )
    camera_data = bpy.data.cameras.new(f"{ITERATION_ID}_CAMERA")
    camera_data.sensor_width = 36.0
    camera = bpy.data.objects.new(f"{ITERATION_ID}_CAMERA", camera_data)
    studio.objects.link(camera)
    bpy.context.scene.camera = camera
    lights = (
        ("KEY", (1.8, -2.2, 2.5), 720.0, 2.4, (0.0, -0.04, 0.30)),
        ("FILL", (-2.0, -0.8, 1.45), 410.0, 2.8, (0.0, -0.04, 0.30)),
        ("RIM", (-1.0, 1.8, 2.0), 780.0, 1.8, (0.0, 0.0, 0.34)),
    )
    for suffix, location, energy, size, target in lights:
        light_data = bpy.data.lights.new(f"{ITERATION_ID}_{suffix}", type="AREA")
        light_data.energy = energy
        light_data.shape = "DISK"
        light_data.size = size
        light = bpy.data.objects.new(f"{ITERATION_ID}_{suffix}", light_data)
        studio.objects.link(light)
        light.location = location
        base.look_at(light, target)
    return review, camera


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def render_views(
    review: bpy.types.Collection, camera: bpy.types.Object, preview_dir: Path
) -> dict[str, Path]:
    review.hide_render = False
    review.hide_viewport = False
    scene = bpy.context.scene
    result: dict[str, Path] = {}
    for name, view in VIEWS.items():
        camera.location = view["camera"]
        camera.data.lens = float(view["lens"])
        base.look_at(camera, view["target"])
        path = preview_dir / f"{ITERATION_ID}_{name}.png"
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        result[name] = path
    review.hide_render = True
    review.hide_viewport = True
    return result


def main() -> None:
    output = ensure_paths()
    base.reset_scene()
    scene = bpy.context.scene
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 800
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.eevee.taa_render_samples = 48
    scene.view_settings.exposure = -0.20
    background = scene.world.node_tree.nodes.get("Background")
    if background:
        background.inputs["Color"].default_value = (0.055, 0.064, 0.080, 1.0)
        background.inputs["Strength"].default_value = 0.30

    materials = create_materials()
    source_collection = base.create_collection(ASSET_ID)
    build_monitor(source_collection, materials)
    topology = topology_metrics(source_collection)
    bounds = collection_bounds(source_collection)
    review, camera = setup_studio(source_collection, materials)
    previews = render_views(review, camera, output["previews"])

    source_path = output["source"] / f"{ITERATION_ID}.blend"
    scene["vmc_package"] = ASSET_ID
    scene["vmc_iteration"] = "CLAY_01"
    scene["vmc_status"] = STATUS
    scene["vmc_gate"] = "SILHOUETTE_RATIO_CURVATURE_PENDING_INDEPENDENT_REVIEW"
    scene["vmc_no_private_reference_loaded"] = True
    scene["vmc_no_glb_exported"] = True
    bpy.ops.wm.save_as_mainfile(filepath=str(source_path), check_existing=False)

    sagitta = CURVE_RADIUS_M - math.sqrt(
        CURVE_RADIUS_M * CURVE_RADIUS_M - (OUTER_WIDTH_M * 0.5) ** 2
    )
    active_aspect = ACTIVE_WIDTH_M / ACTIVE_HEIGHT_M
    report = {
        "schemaVersion": 1,
        "assetId": ASSET_ID,
        "iteration": "CLAY_01",
        "status": STATUS,
        "gate": "SILHOUETTE_RATIO_CURVATURE_PENDING_INDEPENDENT_REVIEW",
        "generator": {
            "script": SCRIPT_PATH.relative_to(REPO_ROOT).as_posix(),
            "blender": bpy.app.version_string,
        },
        "source": {
            "blend": source_path.relative_to(REPO_ROOT).as_posix(),
            "sha256": sha256(source_path),
        },
        "geometryIntent": {
            "outerMetres": [OUTER_WIDTH_M, OUTER_HEIGHT_M],
            "activeMetres": [ACTIVE_WIDTH_M, ACTIVE_HEIGHT_M],
            "activeAspect": round(active_aspect, 6),
            "curveRadiusMetres": CURVE_RADIUS_M,
            "outerChordSagittaMetres": round(sagitta, 6),
            "sideBezelMetres": round((OUTER_WIDTH_M - ACTIVE_WIDTH_M) * 0.5, 6),
            "averageVerticalBezelMetres": round(
                (OUTER_HEIGHT_M - ACTIVE_HEIGHT_M) * 0.5, 6
            ),
            "shellDepthCenterToSideMetres": [
                SHELL_CENTER_DEPTH_M,
                SHELL_SIDE_DEPTH_M,
            ],
            "support": "discreet central post and minimal rectangular base; no circular hub or Y feet",
        },
        "boundsBlender": bounds,
        "topology": topology,
        "contract": {
            "units": "metres",
            "blenderFront": "-Y visible screen side",
            "futureGltfFront": "+Z visible screen side",
            "pivot": "desk-contact centre of minimal rectangular base",
            "monitorPlacementsUntouched": MONITOR_COUNT_CONTRACT,
            "runtimeOrPublicFilesChanged": False,
        },
        "previews": {
            name: {
                "file": path.relative_to(REPO_ROOT).as_posix(),
                "sha256": sha256(path),
                "camera": VIEWS[name],
            }
            for name, path in previews.items()
        },
        "packageChecks": {
            "clayViewsExactlyFour": len(previews) == 4,
            "activeAspectWithinRequestedRange": 3.45 <= active_aspect <= 3.55,
            "outerWidthWithinRequestedRange": 1.18 <= OUTER_WIDTH_M <= 1.22,
            "outerHeightWithinRequestedRange": 0.36 <= OUTER_HEIGHT_M <= 0.39,
            "curveRadiusWithinRequestedRange": 0.95 <= CURVE_RADIUS_M <= 1.05,
            "sagittaVisible": sagitta >= 0.18,
            "topologyPass": topology["passed"],
            "noGlbOrManifestProduced": True,
            "noRuntimeOrPublicChange": True,
            "privateReferenceNotLoadedByGenerator": True,
        },
        "nextGate": {
            "requiredScore": 4.0,
            "categories": ["silhouette", "active ratio", "curvature"],
            "ifPass": "authorize PBR plus LOD0/1/2 working package",
            "ifFail": "revise clay silhouette only; do not export GLB",
        },
        "limitations": [
            "Generic unbranded procedural hypothesis; no verified SKU or survey.",
            "Clay stage only. PBR, LOD, GLB, manifest and runtime work are intentionally absent.",
            "Reference-photo crop and overlay are separate ignored QA artefacts and are not embedded in the source.",
        ],
    }
    report_path = output["exports"] / f"{ITERATION_ID}_validation.json"
    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    failed = [
        name for name, passed in report["packageChecks"].items() if not bool(passed)
    ]
    print(
        json.dumps(
            {
                "report": report_path.relative_to(REPO_ROOT).as_posix(),
                "failed": failed,
                "activeAspect": active_aspect,
                "sagittaMetres": sagitta,
                "bounds": bounds,
            },
            indent=2,
        )
    )
    if failed:
        raise SystemExit(f"Clay gate technical checks failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
