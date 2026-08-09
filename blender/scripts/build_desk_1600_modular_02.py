#!/usr/bin/env python3
"""Build the second, reference-led VMC 1600 mm modular desk candidate.

This is an offline visual-gate asset.  It writes a Blender source, four real
Eevee review renders and a validation report.  It deliberately does not write
a GLB, runtime asset, public file, placement or distribution approval.

Run from the repository root:

    blender --background --factory-startup \
      --python blender/scripts/build_desk_1600_modular_02.py
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
from pathlib import Path
from typing import Any

import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
BASE_SCRIPT = SCRIPT_PATH.with_name("generate_workstation_modular.py")
SPEC = importlib.util.spec_from_file_location("vmc_workstation_base", BASE_SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load shared workstation helpers: {BASE_SCRIPT}")
base = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(base)


PACKAGE_ID = "VMC_DESK_1600_MODULAR_02"
ITERATION = 1
MAX_ITERATIONS = 3
STATUS = "DEMO / NO VERIFICADO"

PATHS = {
    "source": REPO_ROOT / "blender/source",
    "exports": REPO_ROOT / "blender/exports",
    "previews": REPO_ROOT / "blender/previews" / f"{PACKAGE_ID}_REVIEW",
}

VIEWS: dict[str, dict[str, Any]] = {
    "FRONT": {
        "position": (0.0, -3.25, 1.18),
        "target": (0.0, 0.0, 0.56),
        "lensMm": 68.0,
    },
    "FRONT_3Q": {
        "position": (2.55, -3.05, 1.52),
        "target": (0.0, 0.015, 0.58),
        "lensMm": 70.0,
    },
    "SIDE": {
        "position": (3.05, -0.02, 1.08),
        "target": (0.0, 0.01, 0.55),
        "lensMm": 72.0,
    },
    "REAR_3Q": {
        "position": (-2.45, 2.95, 1.45),
        "target": (0.0, 0.035, 0.57),
        "lensMm": 70.0,
    },
}

SPEC_METRES = {
    "nominalWidth": 1.600,
    "nominalDepth": 0.800,
    "surfaceHeight": 0.750,
    "topThickness": 0.030,
    "divider": [1.500, 0.032, 0.300],
    "frameTube": 0.044,
    "pedestalEnvelope": [0.410, 0.570, 0.590],
    "cableTrayEnvelope": [0.760, 0.170, 0.090],
}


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


def material_input(bsdf: bpy.types.Node, name: str) -> Any | None:
    return bsdf.inputs.get(name) if bsdf is not None else None


def add_micro_bump(
    material: bpy.types.Material,
    *,
    scale: float,
    detail: float,
    strength: float,
    distance: float,
) -> None:
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    if bsdf is None:
        return
    texcoord = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    bump = nodes.new("ShaderNodeBump")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = detail
    noise.inputs["Roughness"].default_value = 0.58
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = distance
    links.new(texcoord.outputs["Generated"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def create_materials() -> dict[str, bpy.types.Material]:
    laminate = base.create_material(
        "MAT_DESK02_LAMINATE_WARM_WHITE",
        (0.68, 0.68, 0.64, 1.0),
        metallic=0.0,
        roughness=0.42,
    )
    add_micro_bump(
        laminate, scale=135.0, detail=1.4, strength=0.035, distance=0.00020
    )

    frame = base.create_material(
        "MAT_DESK02_FRAME_POWDER_WHITE",
        (0.57, 0.59, 0.58, 1.0),
        metallic=0.0,
        roughness=0.34,
    )
    add_micro_bump(frame, scale=180.0, detail=1.1, strength=0.025, distance=0.00012)

    fabric = base.create_material(
        "MAT_DESK02_DIVIDER_PALE_OLIVE_FABRIC",
        (0.30, 0.255, 0.105, 1.0),
        metallic=0.0,
        roughness=0.91,
    )
    add_micro_bump(fabric, scale=265.0, detail=2.2, strength=0.20, distance=0.00045)

    pedestal = base.create_material(
        "MAT_DESK02_PEDESTAL_LIGHT_GREY",
        (0.42, 0.44, 0.43, 1.0),
        metallic=0.0,
        roughness=0.46,
    )
    add_micro_bump(
        pedestal, scale=155.0, detail=1.0, strength=0.025, distance=0.00012
    )

    shadow = base.create_material(
        "MAT_DESK02_REVEAL_GRAPHITE",
        (0.025, 0.029, 0.032, 1.0),
        metallic=0.0,
        roughness=0.68,
    )
    metal = base.create_material(
        "MAT_DESK02_HARDWARE_BRUSHED_METAL",
        (0.16, 0.18, 0.20, 1.0),
        metallic=0.78,
        roughness=0.30,
    )
    rubber = base.create_material(
        "MAT_DESK02_GLIDE_RUBBER",
        (0.012, 0.014, 0.016, 1.0),
        metallic=0.0,
        roughness=0.82,
    )
    studio = base.create_material(
        "MAT_DESK02_STUDIO",
        (0.082, 0.094, 0.112, 1.0),
        metallic=0.0,
        roughness=0.72,
    )
    return {
        "laminate": laminate,
        "frame": frame,
        "fabric": fabric,
        "pedestal": pedestal,
        "shadow": shadow,
        "metal": metal,
        "rubber": rubber,
        "studio": studio,
    }


def box(
    collection: bpy.types.Collection,
    name: str,
    dimensions: tuple[float, float, float],
    location: tuple[float, float, float],
    material: bpy.types.Material,
    *,
    bevel: float = 0.003,
    segments: int = 2,
) -> bpy.types.Object:
    return base.rounded_box(
        collection,
        name,
        dimensions,
        location,
        material,
        bevel=bevel,
        bevel_segments=segments,
    )


def make_root(collection: bpy.types.Collection) -> bpy.types.Object:
    root = bpy.data.objects.new(f"{PACKAGE_ID}_ROOT", None)
    collection.objects.link(root)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.12
    root["vmc_status"] = STATUS
    root["vmc_units"] = "metres"
    root["vmc_front"] = "+Z glTF / -Y Blender"
    root["vmc_pivot"] = "floor centre of nominal 1600x800 footprint"
    root["vmc_iteration"] = ITERATION
    return root


def build_asset(
    collection: bpy.types.Collection, materials: dict[str, bpy.types.Material]
) -> bpy.types.Object:
    root = make_root(collection)

    # Thin commercial laminate top with a restrained edge radius.
    box(
        collection,
        f"{PACKAGE_ID}_TOP",
        (1.600, 0.800, 0.030),
        (0.0, 0.0, 0.735),
        materials["laminate"],
        bevel=0.009,
        segments=3,
    )

    # Two powder-coated U legs and under-top rails.  The front remains clear,
    # matching the open-frame desks visible in the supplied office reference.
    frame_x = 0.742
    frame_y = 0.336
    for side, x in (("L", -frame_x), ("R", frame_x)):
        for edge, y in (("FRONT", -frame_y), ("REAR", frame_y)):
            box(
                collection,
                f"{PACKAGE_ID}_{side}_{edge}_LEG",
                (0.044, 0.044, 0.690),
                (x, y, 0.365),
                materials["frame"],
                bevel=0.005,
                segments=2,
            )
        box(
            collection,
            f"{PACKAGE_ID}_{side}_LOWER_RAIL",
            (0.044, 0.716, 0.044),
            (x, 0.0, 0.030),
            materials["frame"],
            bevel=0.005,
            segments=2,
        )
        box(
            collection,
            f"{PACKAGE_ID}_{side}_UPPER_RAIL",
            (0.044, 0.716, 0.052),
            (x, 0.0, 0.696),
            materials["frame"],
            bevel=0.005,
            segments=2,
        )

    for edge, y in (("FRONT", -0.275), ("REAR", 0.275)):
        box(
            collection,
            f"{PACKAGE_ID}_{edge}_LONGITUDINAL_SUPPORT",
            (1.440, 0.040, 0.055),
            (0.0, y, 0.696),
            materials["frame"],
            bevel=0.004,
            segments=2,
        )

    # Restrained acoustic divider: pale, low-saturation textile plus two real
    # clamp paths into the rear rail instead of a floating generic slab.
    box(
        collection,
        f"{PACKAGE_ID}_DIVIDER_FABRIC",
        (1.500, 0.032, 0.300),
        (0.0, 0.366, 0.910),
        materials["fabric"],
        bevel=0.017,
        segments=4,
    )
    for index, x in enumerate((-0.545, 0.545), start=1):
        box(
            collection,
            f"{PACKAGE_ID}_DIVIDER_CLAMP_{index}",
            (0.036, 0.052, 0.085),
            (x, 0.347, 0.784),
            materials["metal"],
            bevel=0.005,
            segments=2,
        )
        base.cylinder(
            collection,
            f"{PACKAGE_ID}_DIVIDER_FASTENER_{index}",
            radius=0.006,
            depth=0.006,
            vertices=16,
            location=(x, 0.318, 0.787),
            axis=(0.0, 1.0, 0.0),
            material=materials["metal"],
        )

    # Mobile three-drawer pedestal.  Flat inset faces, consistent 5 mm
    # reveals, recessed pulls, lock cylinder and a shadowed plinth provide the
    # manufacturing detail missing from the first candidate.
    pedestal_x = -0.485
    pedestal_y = -0.020
    box(
        collection,
        f"{PACKAGE_ID}_PEDESTAL_BODY",
        (0.410, 0.570, 0.570),
        (pedestal_x, pedestal_y, 0.310),
        materials["pedestal"],
        bevel=0.010,
        segments=3,
    )
    box(
        collection,
        f"{PACKAGE_ID}_PEDESTAL_RECESSED_PLINTH",
        (0.350, 0.505, 0.042),
        (pedestal_x, pedestal_y + 0.010, 0.044),
        materials["shadow"],
        bevel=0.007,
        segments=2,
    )

    drawer_front_y = pedestal_y - 0.291
    drawer_specs = (
        ("TOP", 0.490, 0.142),
        ("MIDDLE", 0.330, 0.162),
        ("FILE", 0.145, 0.192),
    )
    for index, (label, z, height) in enumerate(drawer_specs, start=1):
        box(
            collection,
            f"{PACKAGE_ID}_DRAWER_{label}",
            (0.372, 0.014, height),
            (pedestal_x, drawer_front_y, z),
            materials["pedestal"],
            bevel=0.004,
            segments=2,
        )
        box(
            collection,
            f"{PACKAGE_ID}_DRAWER_PULL_{index}",
            (0.104, 0.007, 0.012),
            (pedestal_x, drawer_front_y - 0.0105, z + height * 0.31),
            materials["shadow"],
            bevel=0.004,
            segments=2,
        )

    for z in (0.407, 0.234):
        box(
            collection,
            f"{PACKAGE_ID}_DRAWER_REVEAL_{int(z * 1000)}",
            (0.374, 0.006, 0.005),
            (pedestal_x, drawer_front_y - 0.008, z),
            materials["shadow"],
            bevel=0.001,
            segments=1,
        )

    base.cylinder(
        collection,
        f"{PACKAGE_ID}_LOCK_CYLINDER",
        radius=0.010,
        depth=0.010,
        vertices=24,
        location=(pedestal_x + 0.135, drawer_front_y - 0.010, 0.525),
        axis=(0.0, 1.0, 0.0),
        material=materials["metal"],
    )
    box(
        collection,
        f"{PACKAGE_ID}_LOCK_SLOT",
        (0.0025, 0.004, 0.009),
        (pedestal_x + 0.135, drawer_front_y - 0.016, 0.525),
        materials["shadow"],
        bevel=0.0005,
        segments=1,
    )

    for index, (x_offset, y_offset) in enumerate(
        ((-0.155, -0.215), (-0.155, 0.215), (0.155, -0.215), (0.155, 0.215)),
        start=1,
    ):
        base.cylinder(
            collection,
            f"{PACKAGE_ID}_PEDESTAL_CASTER_{index}",
            radius=0.020,
            depth=0.018,
            vertices=16,
            location=(pedestal_x + x_offset, pedestal_y + y_offset, 0.022),
            axis=(1.0, 0.0, 0.0),
            material=materials["rubber"],
        )

    # Open rear cable tray plus one top grommet: a plausible routing path, not
    # decorative clutter.  It remains clear of knees and the mobile pedestal.
    box(
        collection,
        f"{PACKAGE_ID}_CABLE_TRAY_BASE",
        (0.760, 0.150, 0.016),
        (0.205, 0.245, 0.622),
        materials["frame"],
        bevel=0.004,
        segments=2,
    )
    for label, y in (("FRONT", 0.174), ("REAR", 0.316)):
        box(
            collection,
            f"{PACKAGE_ID}_CABLE_TRAY_{label}_LIP",
            (0.760, 0.014, 0.082),
            (0.205, y, 0.657),
            materials["frame"],
            bevel=0.003,
            segments=2,
        )
    base.cylinder(
        collection,
        f"{PACKAGE_ID}_CABLE_GROMMET",
        radius=0.031,
        depth=0.005,
        vertices=32,
        location=(0.555, 0.270, 0.7525),
        axis=(0.0, 0.0, 1.0),
        material=materials["shadow"],
    )

    # Small load-transfer plates and non-marking floor glides make the frame
    # read as assembled commercial furniture rather than intersecting boxes.
    for side, x in (("L", -frame_x), ("R", frame_x)):
        box(
            collection,
            f"{PACKAGE_ID}_{side}_TOP_PLATE",
            (0.105, 0.590, 0.012),
            (x, 0.0, 0.718),
            materials["metal"],
            bevel=0.004,
            segments=2,
        )
        for edge, y in (("FRONT", -frame_y), ("REAR", frame_y)):
            box(
                collection,
                f"{PACKAGE_ID}_{side}_{edge}_GLIDE",
                (0.054, 0.060, 0.010),
                (x, y, 0.005),
                materials["rubber"],
                bevel=0.004,
                segments=2,
            )

    base.parent_meshes(collection, root)
    base.consolidate_by_material(collection, root, PACKAGE_ID)
    return root


def setup_studio(materials: dict[str, bpy.types.Material]) -> tuple[bpy.types.Collection, bpy.types.Object]:
    studio = base.create_collection(f"{PACKAGE_ID}_STUDIO")
    box(
        studio,
        f"{PACKAGE_ID}_STUDIO_FLOOR",
        (8.0, 8.0, 0.04),
        (0.0, 0.0, -0.020),
        materials["studio"],
        bevel=0.0,
        segments=1,
    )
    box(
        studio,
        f"{PACKAGE_ID}_STUDIO_BACKDROP",
        (8.0, 0.04, 3.2),
        (0.0, 2.20, 1.58),
        materials["studio"],
        bevel=0.0,
        segments=1,
    )

    camera_data = bpy.data.cameras.new(f"{PACKAGE_ID}_CAMERA")
    camera_data.sensor_width = 36.0
    camera = bpy.data.objects.new(f"{PACKAGE_ID}_CAMERA", camera_data)
    studio.objects.link(camera)
    bpy.context.scene.camera = camera

    lights = (
        ("KEY", (2.2, -2.7, 3.4), 820.0, 2.4, (0.0, 0.0, 0.65)),
        ("FILL", (-2.6, -1.3, 2.1), 430.0, 2.8, (0.0, 0.0, 0.55)),
        ("RIM", (1.0, 1.8, 3.0), 690.0, 2.0, (0.0, 0.10, 0.80)),
        ("PEDESTAL", (-1.2, -1.1, 1.0), 190.0, 1.2, (-0.48, -0.12, 0.30)),
    )
    for label, location, energy, size, target in lights:
        data = bpy.data.lights.new(f"{PACKAGE_ID}_{label}", type="AREA")
        data.energy = energy
        data.shape = "DISK"
        data.size = size
        light = bpy.data.objects.new(f"{PACKAGE_ID}_{label}", data)
        studio.objects.link(light)
        light.location = location
        base.look_at(light, target)
    return studio, camera


def configure_scene() -> None:
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = "METERS"
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 1200
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 15
    scene.render.film_transparent = False
    try:
        scene.eevee.taa_render_samples = 96
    except AttributeError:
        pass
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    scene.view_settings.exposure = -0.55
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes.get("Background")
    if background is not None:
        background.inputs["Color"].default_value = (0.014, 0.018, 0.026, 1.0)
        background.inputs["Strength"].default_value = 0.30


def render_previews(camera: bpy.types.Object) -> dict[str, Path]:
    outputs: dict[str, Path] = {}
    backdrop = bpy.data.objects.get(f"{PACKAGE_ID}_STUDIO_BACKDROP")
    for name, view in VIEWS.items():
        if backdrop is not None:
            # The rear camera sits behind the front-facing studio wall. Hide
            # that review backdrop so it cannot occlude the asset.
            backdrop.hide_render = name == "REAR_3Q"
        camera.location = view["position"]
        camera.data.lens = view["lensMm"]
        base.look_at(camera, view["target"])
        path = PATHS["previews"] / f"{PACKAGE_ID}_PBR_{name}.png"
        bpy.context.scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        outputs[name] = path
    if backdrop is not None:
        backdrop.hide_render = False
    return outputs


def collection_metrics(collection: bpy.types.Collection) -> dict[str, Any]:
    depsgraph = bpy.context.evaluated_depsgraph_get()
    triangles = 0
    vertices = 0
    minimum = Vector((math.inf, math.inf, math.inf))
    maximum = Vector((-math.inf, -math.inf, -math.inf))
    materials: set[str] = set()
    transforms_applied = True
    mesh_names: list[str] = []
    for obj in collection.all_objects:
        if obj.type != "MESH":
            continue
        mesh_names.append(obj.name)
        transforms_applied &= all(abs(value - 1.0) < 1e-6 for value in obj.scale)
        transforms_applied &= all(abs(value) < 1e-6 for value in obj.rotation_euler)
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        mesh.calc_loop_triangles()
        triangles += len(mesh.loop_triangles)
        vertices += len(mesh.vertices)
        for vertex in mesh.vertices:
            point = evaluated.matrix_world @ vertex.co
            for axis in range(3):
                minimum[axis] = min(minimum[axis], point[axis])
                maximum[axis] = max(maximum[axis], point[axis])
        evaluated.to_mesh_clear()
        materials.update(material.name for material in obj.data.materials if material)
    return {
        "triangles": triangles,
        "vertices": vertices,
        "meshObjects": len(mesh_names),
        "meshNames": sorted(mesh_names),
        "materials": sorted(materials),
        "transformsApplied": transforms_applied,
        "boundsBlender": {
            "min": [round(value, 6) for value in minimum],
            "max": [round(value, 6) for value in maximum],
            "dimensions": [round(maximum[i] - minimum[i], 6) for i in range(3)],
        },
    }


def main() -> None:
    ensure_dirs()
    base.reset_scene()
    configure_scene()
    materials = create_materials()
    asset_collection = base.create_collection(PACKAGE_ID)
    build_asset(asset_collection, materials)
    studio, camera = setup_studio(materials)
    metrics = collection_metrics(asset_collection)

    previews = render_previews(camera)
    source_path = PATHS["source"] / f"{PACKAGE_ID}_I{ITERATION}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(source_path), check_existing=False)

    expected_roles = {
        "LAMINATE_WARM_WHITE",
        "FRAME_POWDER_WHITE",
        "DIVIDER_PALE_OLIVE_FABRIC",
        "PEDESTAL_LIGHT_GREY",
        "REVEAL_GRAPHITE",
        "HARDWARE_BRUSHED_METAL",
        "GLIDE_RUBBER",
    }
    semantic_roles = {
        name.removeprefix("MAT_DESK02_")
        for name in metrics["materials"]
        if name.startswith("MAT_DESK02_")
    }
    bounds = metrics["boundsBlender"]
    checks = {
        "triangleBudgetBelow10000": metrics["triangles"] < 10_000,
        "drawCallsAtMostSeven": metrics["meshObjects"] <= 7,
        "exactSemanticMaterialRoles": semantic_roles == expected_roles,
        "meshTransformsApplied": metrics["transformsApplied"],
        "nominalWidthPreserved": abs(bounds["dimensions"][0] - 1.600) <= 0.001,
        "nominalDepthPreserved": abs(bounds["dimensions"][1] - 0.800) <= 0.001,
        "floorPivotPreserved": abs(bounds["min"][2]) <= 0.0001,
        "allFourRealRendersWritten": len(previews) == 4 and all(path.is_file() for path in previews.values()),
        "offlineOnlyNoGlbOrManifest": not (PATHS["exports"] / f"{PACKAGE_ID}.glb").exists()
        and not (REPO_ROOT / "assets/manifests" / f"{PACKAGE_ID}.json").exists(),
    }

    report = {
        "schemaVersion": 1,
        "packageId": PACKAGE_ID,
        "iteration": ITERATION,
        "maxIterations": MAX_ITERATIONS,
        "status": STATUS,
        "workflowState": "OFFLINE_VISUAL_GATE_PENDING_INDEPENDENT_REVIEW",
        "assetGate": False,
        "visualGate": {
            "status": "PENDING_INDEPENDENT_REVIEW",
            "minimumCriticalScore": 4.0,
            "minimumAverageScore": 4.2,
            "builderScore": None,
        },
        "generator": {
            "script": relative(SCRIPT_PATH),
            "blender": bpy.app.version_string,
        },
        "source": {"blend": relative(source_path), "sha256": sha256(source_path)},
        "referenceIntent": [
            "1600x800 white open U-frame office desk visible in supplied photographs",
            "low-saturation pale olive textile divider fixed to the rear rail",
            "flat three-drawer mobile pedestal with reveals, lock and recessed pulls",
            "physical under-desk cable tray and top grommet",
        ],
        "dimensionsMetres": SPEC_METRES,
        "technical": metrics,
        "previews": {
            name: {"file": relative(path), "sha256": sha256(path)}
            for name, path in previews.items()
        },
        "packageChecks": checks,
        "distribution": {"approved": False, "approvedBy": None, "approvedAt": None},
        "outputsDeliberatelyAbsent": [
            "GLB",
            "LOD chain",
            "asset manifest",
            "public asset",
            "runtime registration",
            "placement changes",
        ],
        "limitations": [
            "Dimensions are reference-led and remain DEMO / NO VERIFICADO pending survey data.",
            "Procedural micro-surface nodes are review-only until a passed gate authorizes runtime texture work.",
            "Monitor and chair are intentionally excluded so this gate evaluates the desk itself.",
        ],
    }
    validation_path = PATHS["exports"] / f"{PACKAGE_ID}_I{ITERATION}_validation.json"
    validation_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    failed = [name for name, passed in checks.items() if not bool(passed)]
    print(
        json.dumps(
            {
                "source": relative(source_path),
                "validation": relative(validation_path),
                "previews": {name: relative(path) for name, path in previews.items()},
                "metrics": metrics,
                "failed": failed,
            },
            indent=2,
        )
    )
    if failed:
        raise SystemExit(f"Desk candidate validation failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
