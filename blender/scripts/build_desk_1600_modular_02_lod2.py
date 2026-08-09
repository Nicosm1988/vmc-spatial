#!/usr/bin/env python3
"""Build the room-distance LOD2 for the reviewed modular desk.

LOD2 is intentionally re-authored from the approved dimensional contract
instead of blindly decimating disconnected fasteners and bevels.  It preserves
the top, open U-frame, divider, cable tray and three-drawer pedestal silhouette
in four semantic batches.  The reviewed LOD0 remains the source of truth for
close views.  Nothing is written to public/ or runtime source.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import bpy


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
SOURCE_PATH = REPO_ROOT / "blender/source/VMC_DESK_1600_MODULAR_02_I1.blend"
REVIEWED_SOURCE_SHA256 = "aa3f52d2919dcacb7601ad6d496dcbc423f707ef476fcb02b45391128c74b307"
ASSET_ID = "VMC_DESK_1600_MODULAR_02_LOD2"
BLEND_PATH = REPO_ROOT / f"blender/source/{ASSET_ID}.blend"
GLB_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}.working.glb"
REPORT_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_validation.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


if sha256(SOURCE_PATH) != REVIEWED_SOURCE_SHA256:
    raise RuntimeError("Reviewed desk source changed; repeat the independent visual gate")

base_path = REPO_ROOT / "blender/scripts/generate_workstation_modular.py"
spec = importlib.util.spec_from_file_location("vmc_workstation_base", base_path)
if spec is None or spec.loader is None:
    raise RuntimeError(f"Unable to load shared asset harness: {base_path}")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)


def material(name: str, color: tuple[float, float, float, float], roughness: float):
    return base.create_material(name, color, metallic=0.0, roughness=roughness)


def box(collection, name, dimensions, location, assigned):
    return base.rounded_box(
        collection,
        name,
        dimensions,
        location,
        assigned,
        bevel=0.0,
        bevel_segments=1,
    )


base.reset_scene()
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0

materials = {
    "laminate": material(
        "MAT_DESK02_LAMINATE_WARM_WHITE", (0.68, 0.68, 0.64, 1.0), 0.42
    ),
    "frame": material(
        "MAT_DESK02_FRAME_POWDER_WHITE", (0.57, 0.59, 0.58, 1.0), 0.34
    ),
    "fabric": material(
        "MAT_DESK02_DIVIDER_PALE_OLIVE_FABRIC", (0.30, 0.255, 0.105, 1.0), 0.91
    ),
    "pedestal": material(
        "MAT_DESK02_PEDESTAL_LIGHT_GREY", (0.42, 0.44, 0.43, 1.0), 0.46
    ),
}

collection = base.create_collection(ASSET_ID)
root = bpy.data.objects.new(f"{ASSET_ID}_ROOT", None)
collection.objects.link(root)
root.empty_display_type = "PLAIN_AXES"
root.empty_display_size = 0.12
root["vmc_status"] = "DEMO / NO VERIFICADO"
root["vmc_units"] = "metres"
root["vmc_lod"] = 2
root["vmc_front"] = "+Z glTF / -Y Blender"
root["vmc_pivot"] = "floor centre of nominal 1600x800 footprint"
root["vmc_source_gate"] = "independent desk I1 visual PASS 4.34/5"
root["vmc_runtime_state"] = "OFFLINE_ONLY_NOT_PROMOTED"

box(collection, f"{ASSET_ID}_TOP", (1.600, 0.800, 0.030), (0.0, 0.0, 0.735), materials["laminate"])

frame_x = 0.742
frame_y = 0.336
for side, x in (("L", -frame_x), ("R", frame_x)):
    for edge, y in (("FRONT", -frame_y), ("REAR", frame_y)):
        box(
            collection,
            f"{ASSET_ID}_{side}_{edge}_LEG",
            (0.044, 0.044, 0.690),
            (x, y, 0.365),
            materials["frame"],
        )
    box(
        collection,
        f"{ASSET_ID}_{side}_LOWER_RAIL",
        (0.044, 0.716, 0.044),
        (x, 0.0, 0.022),
        materials["frame"],
    )
for edge, y in (("FRONT", -0.275), ("REAR", 0.275)):
    box(
        collection,
        f"{ASSET_ID}_{edge}_LONGITUDINAL_SUPPORT",
        (1.440, 0.040, 0.055),
        (0.0, y, 0.696),
        materials["frame"],
    )

for label, y in (("BASE", 0.245), ("FRONT_LIP", 0.174), ("REAR_LIP", 0.316)):
    dimensions = (0.760, 0.150, 0.016) if label == "BASE" else (0.760, 0.014, 0.082)
    z = 0.622 if label == "BASE" else 0.657
    box(
        collection,
        f"{ASSET_ID}_CABLE_TRAY_{label}",
        dimensions,
        (0.205, y, z),
        materials["frame"],
    )

box(
    collection,
    f"{ASSET_ID}_DIVIDER",
    (1.500, 0.032, 0.300),
    (0.0, 0.366, 0.910),
    materials["fabric"],
)

pedestal_x = -0.485
pedestal_y = -0.020
box(
    collection,
    f"{ASSET_ID}_PEDESTAL_BODY",
    (0.410, 0.570, 0.570),
    (pedestal_x, pedestal_y, 0.310),
    materials["pedestal"],
)
for label, z, height in (
    ("TOP", 0.490, 0.142),
    ("MIDDLE", 0.330, 0.162),
    ("FILE", 0.145, 0.192),
):
    box(
        collection,
        f"{ASSET_ID}_DRAWER_{label}",
        (0.372, 0.014, height),
        (pedestal_x, pedestal_y - 0.291, z),
        materials["pedestal"],
    )

base.parent_meshes(collection, root)
base.consolidate_by_material(collection, root, ASSET_ID)

bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH), check_existing=False)
bpy.ops.export_scene.gltf(
    filepath=str(GLB_PATH),
    check_existing=False,
    export_format="GLB",
    collection=ASSET_ID,
    use_selection=False,
    export_apply=True,
    export_yup=True,
    export_texcoords=True,
    export_normals=True,
    export_materials="EXPORT",
    export_extras=True,
    export_cameras=False,
    export_lights=False,
    export_animations=False,
    export_shared_accessors=True,
    export_meshopt_compression_enable=True,
    export_meshopt_extension="EXT_meshopt_compression",
    export_copyright="Original VMC Spatial Studio asset; DEMO / NO VERIFICADO",
)

metrics = base.parse_glb(GLB_PATH)
expected_materials = sorted(material.name for material in materials.values())
checks = {
    "reviewedSourceHashGuard": True,
    "trianglesAtMost240": metrics["triangles"] <= 240,
    "exactlyFourSemanticBatches": metrics["drawCalls"] == metrics["meshes"] == 4,
    "exactMaterials": metrics["materials"] == expected_materials,
    "meshoptPresent": "EXT_meshopt_compression" in metrics["extensionsUsed"],
    "singleRoot": metrics["rootNodeCount"] == 1,
    "floorPivot": abs(metrics["boundsGltf"]["min"][1]) <= 0.001,
    "nominalWidth": abs(metrics["boundsGltf"]["dimensions"][0] - 1.6) <= 0.002,
    "nominalDepth": abs(metrics["boundsGltf"]["dimensions"][2] - 0.8) <= 0.002,
    "noPublicOrRuntimeWritten": True,
}
report = {
    "schemaVersion": 1,
    "assetId": ASSET_ID,
    "status": "OFFLINE_ROOM_DISTANCE_LOD_PENDING_WEBGL_GATE",
    "source": {
        "reviewedBlend": SOURCE_PATH.relative_to(REPO_ROOT).as_posix(),
        "reviewedBlendSha256": REVIEWED_SOURCE_SHA256,
        "lodBlend": BLEND_PATH.relative_to(REPO_ROOT).as_posix(),
        "lodBlendSha256": sha256(BLEND_PATH),
    },
    "output": {
        "file": GLB_PATH.relative_to(REPO_ROOT).as_posix(),
        "sha256": sha256(GLB_PATH),
        "bytes": GLB_PATH.stat().st_size,
        "triangles": metrics["triangles"],
        "drawCalls": metrics["drawCalls"],
        "materials": metrics["materials"],
        "boundsGltf": metrics["boundsGltf"],
    },
    "intent": "Room-distance silhouette; use reviewed 4,408-triangle LOD0 for close views.",
    "fullFloorProjection": {
        "workstations": 130,
        "triangles": metrics["triangles"] * 130,
        "batchingContract": "four semantic InstancedMesh batches, never four calls per workstation",
    },
    "checks": checks,
    "distribution": {"approved": False, "approvedBy": None, "approvedAt": None},
}
REPORT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
failed = [name for name, passed in checks.items() if not passed]
print(json.dumps({"report": REPORT_PATH.relative_to(REPO_ROOT).as_posix(), **report["output"], "failed": failed}, indent=2))
if failed:
    raise SystemExit(f"Desk LOD2 validation failed: {', '.join(failed)}")
