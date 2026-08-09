#!/usr/bin/env python3
"""Build physical LOD1/LOD2 assets and an offline atlas-backed 4x2 golden.

LOD0 remains the independently approved I3 source geometry.  This script
creates authored lower-detail meshes rather than applying a blind decimator,
so casing, bezel, dimensions, orientation and the mount silhouette stay
predictable.  Nothing is written to public/ or runtime registries.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
from math import pi
from pathlib import Path

import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
ASSET_ID = "VMC_VIDEOWALL_HORIZONTAL_55_01"
BASE_SCRIPT = REPO_ROOT / "blender/scripts/build_videowall_horizontal_55_01.py"
BASE_VALIDATION = REPO_ROOT / "blender/exports" / f"{ASSET_ID}_validation.json"
LOD_VALIDATION = REPO_ROOT / "blender/exports" / f"{ASSET_ID}_lods_validation.json"
ATLAS_PATH = (
    REPO_ROOT
    / "blender/source_assets/generated/videowall_i3"
    / "vmc_videowall_dashboard_i3_atlas_2048x1024.png"
)

WIDTH_M = 1.215
HEIGHT_M = 0.692
DEPTH_M = 0.064
ACTIVE_WIDTH_M = 1.196
ACTIVE_HEIGHT_M = ACTIVE_WIDTH_M * 9.0 / 16.0
ARRAY_COLUMNS = 4
ARRAY_ROWS = 2
ARRAY_SEAM_M = 0.004


def load_base_module():
    spec = importlib.util.spec_from_file_location("vmc_videowall_i3_base", BASE_SCRIPT)
    if not spec or not spec.loader:
        raise RuntimeError(f"Unable to import {BASE_SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


base = load_base_module()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def simple_box(
    collection: bpy.types.Collection,
    name: str,
    dimensions: tuple[float, float, float],
    location: tuple[float, float, float],
    material: bpy.types.Material,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for owner in list(obj.users_collection):
        owner.objects.unlink(obj)
    collection.objects.link(obj)
    obj.data.materials.append(material)
    return obj


def simple_fastener(
    collection: bpy.types.Collection,
    name: str,
    location: tuple[float, float, float],
    material: bpy.types.Material,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=12,
        radius=0.012,
        depth=0.004,
        end_fill_type="NGON",
        location=location,
        rotation=(pi / 2.0, 0.0, 0.0),
    )
    obj = bpy.context.object
    obj.name = name
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    for owner in list(obj.users_collection):
        owner.objects.unlink(obj)
    collection.objects.link(obj)
    obj.data.materials.append(material)
    return obj


def load_atlas() -> bpy.types.Image:
    if not ATLAS_PATH.is_file():
        raise FileNotFoundError(ATLAS_PATH)
    existing = bpy.data.images.get("VMC_VIDEOWALL_DASHBOARD_I3_ATLAS_2048X1024")
    if existing:
        return existing
    image = bpy.data.images.load(str(ATLAS_PATH), check_existing=True)
    image.name = "VMC_VIDEOWALL_DASHBOARD_I3_ATLAS_2048X1024"
    image.pack()
    return image


def make_materials() -> dict[str, bpy.types.Material]:
    atlas = load_atlas()
    return {
        "shell": base.make_material(
            "MAT_VIDEOWALL_SHELL_BLACK_POLYMER",
            (0.006, 0.008, 0.011, 1.0),
            metallic=0.0,
            roughness=0.34,
            clearcoat=0.2,
        ),
        "screen": base.make_screen_material(atlas),
        "rear": base.make_material(
            "MAT_VIDEOWALL_REAR_MATTE",
            (0.012, 0.015, 0.019, 1.0),
            metallic=0.0,
            roughness=0.62,
        ),
        "metal": base.make_material(
            "MAT_VIDEOWALL_BRACKET_METAL",
            (0.065, 0.075, 0.085, 1.0),
            metallic=0.72,
            roughness=0.3,
        ),
        "indicator": base.make_material(
            "MAT_VIDEOWALL_INDICATOR",
            (0.0, 0.16, 0.22, 1.0),
            metallic=0.0,
            roughness=0.28,
            emission=(0.0, 0.55, 0.82, 1.0),
            emission_strength=2.4,
        ),
    }


def offset_location(
    location: tuple[float, float, float],
    offset: Vector,
) -> tuple[float, float, float]:
    return tuple(Vector(location) + offset)


def build_module(
    collection: bpy.types.Collection,
    materials: dict[str, bpy.types.Material],
    lod: int,
    *,
    offset: Vector = Vector((0.0, 0.0, 0.0)),
    variant: int = 0,
    prefix: str = "",
) -> dict[str, bpy.types.Object]:
    if lod not in (1, 2):
        raise ValueError(f"Unsupported authored LOD: {lod}")

    box = base.rounded_box if lod == 1 else simple_box
    if lod == 1:
        casing = box(
            collection,
            f"{prefix}VIDEOWALL_OUTER_CASING",
            (WIDTH_M, DEPTH_M, HEIGHT_M),
            offset_location((0.0, -DEPTH_M / 2.0, 0.0), offset),
            materials["shell"],
            bevel=0.005,
            segments=2,
        )
        screen = box(
            collection,
            f"{prefix}VIDEOWALL_ACTIVE_GLASS",
            (ACTIVE_WIDTH_M, 0.0045, ACTIVE_HEIGHT_M),
            offset_location((0.0, -DEPTH_M - 0.0015, 0.004), offset),
            materials["screen"],
            bevel=0.0025,
            segments=2,
        )
        rear_parts = [
            box(
                collection,
                f"{prefix}REAR_SERVICE_PANEL",
                (0.62, 0.012, 0.34),
                offset_location((0.0, 0.004, -0.005), offset),
                materials["rear"],
                bevel=0.009,
                segments=1,
            ),
            box(
                collection,
                f"{prefix}REAR_UPPER_VENT_BANK",
                (0.46, 0.005, 0.035),
                offset_location((0.0, 0.011, 0.085), offset),
                materials["rear"],
                bevel=0.002,
                segments=1,
            ),
            box(
                collection,
                f"{prefix}REAR_LOWER_VENT_BANK",
                (0.46, 0.005, 0.035),
                offset_location((0.0, 0.011, -0.075), offset),
                materials["rear"],
                bevel=0.002,
                segments=1,
            ),
            box(
                collection,
                f"{prefix}REAR_IO_RECESS",
                (0.18, 0.006, 0.07),
                offset_location((0.18, 0.012, -0.115), offset),
                materials["rear"],
                bevel=0.004,
                segments=1,
            ),
        ]
        rear = base.join_by_material(rear_parts, f"{prefix}VIDEOWALL_REAR_SIMPLIFIED")

        bracket_parts = [
            box(
                collection,
                f"{prefix}WALL_BRACKET_PLATE",
                (0.5, 0.012, 0.24),
                offset_location((0.0, 0.04, 0.0), offset),
                materials["metal"],
                bevel=0.004,
                segments=1,
            )
        ]
        for rail_index, x in enumerate((-0.18, 0.18), start=1):
            bracket_parts.extend(
                [
                    box(
                        collection,
                        f"{prefix}VESA_RAIL_{rail_index}",
                        (0.045, 0.014, 0.45),
                        offset_location((x, 0.018, 0.0), offset),
                        materials["metal"],
                        bevel=0.003,
                        segments=1,
                    ),
                    box(
                        collection,
                        f"{prefix}VESA_TOP_HOOK_{rail_index}",
                        (0.057, 0.03, 0.034),
                        offset_location((x, 0.034, 0.198), offset),
                        materials["metal"],
                        bevel=0.002,
                        segments=1,
                    ),
                    box(
                        collection,
                        f"{prefix}VESA_BOTTOM_LOCK_{rail_index}",
                        (0.057, 0.03, 0.03),
                        offset_location((x, 0.034, -0.198), offset),
                        materials["metal"],
                        bevel=0.002,
                        segments=1,
                    ),
                ]
            )
        for fixation_index, (x, z) in enumerate(
            ((-0.2, -0.078), (-0.2, 0.078), (0.2, -0.078), (0.2, 0.078)),
            start=1,
        ):
            bracket_parts.append(
                simple_fastener(
                    collection,
                    f"{prefix}WALL_FIXATION_{fixation_index}",
                    offset_location((x, 0.048, z), offset),
                    materials["metal"],
                )
            )
        bracket = base.join_by_material(bracket_parts, f"{prefix}VIDEOWALL_WALL_BRACKET_LOD1")
        indicator = box(
            collection,
            f"{prefix}VIDEOWALL_STATUS_INDICATOR",
            (0.025, 0.008, 0.006),
            offset_location((WIDTH_M * 0.39, -DEPTH_M - 0.003, -HEIGHT_M * 0.472), offset),
            materials["indicator"],
            bevel=0.0015,
            segments=1,
        )
    else:
        casing = box(
            collection,
            f"{prefix}VIDEOWALL_OUTER_CASING",
            (WIDTH_M, DEPTH_M, HEIGHT_M),
            offset_location((0.0, -DEPTH_M / 2.0, 0.0), offset),
            materials["shell"],
        )
        screen = box(
            collection,
            f"{prefix}VIDEOWALL_ACTIVE_GLASS",
            (ACTIVE_WIDTH_M, 0.0045, ACTIVE_HEIGHT_M),
            offset_location((0.0, -DEPTH_M - 0.0015, 0.004), offset),
            materials["screen"],
        )
        rear = box(
            collection,
            f"{prefix}VIDEOWALL_REAR_SILHOUETTE",
            (0.62, 0.012, 0.34),
            offset_location((0.0, 0.004, -0.005), offset),
            materials["rear"],
        )
        bracket_parts = [
            box(
                collection,
                f"{prefix}WALL_BRACKET_PLATE",
                (0.5, 0.012, 0.24),
                offset_location((0.0, 0.044, 0.0), offset),
                materials["metal"],
            )
        ]
        for rail_index, x in enumerate((-0.18, 0.18), start=1):
            bracket_parts.append(
                box(
                    collection,
                    f"{prefix}VESA_RAIL_{rail_index}",
                    (0.045, 0.026, 0.45),
                    offset_location((x, 0.025, 0.0), offset),
                    materials["metal"],
                )
            )
        bracket = base.join_by_material(bracket_parts, f"{prefix}VIDEOWALL_WALL_BRACKET_LOD2")
        indicator = box(
            collection,
            f"{prefix}VIDEOWALL_STATUS_INDICATOR",
            (0.025, 0.008, 0.006),
            offset_location((WIDTH_M * 0.39, -DEPTH_M - 0.003, -HEIGHT_M * 0.472), offset),
            materials["indicator"],
        )

    base.project_screen_uv(screen, variant)
    return {
        "shell": casing,
        "screen": screen,
        "rear": rear,
        "bracket": bracket,
        "indicator": indicator,
    }


def export_selected(
    root: bpy.types.Object,
    meshes: list[bpy.types.Object],
    output: Path,
) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    root.select_set(True)
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = root
    bpy.ops.export_scene.gltf(
        filepath=str(output),
        check_existing=False,
        export_format="GLB",
        use_selection=True,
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
        export_copyright="Original VMC Spatial Studio videowall LOD asset.",
    )


def geometry_report(meshes: list[bpy.types.Object]) -> dict:
    minimum, maximum = base.object_bounds(meshes)
    return {
        "triangles": sum(base.triangle_count(obj) for obj in meshes),
        "meshObjects": len(meshes),
        "estimatedDrawCalls": len(meshes),
        "boundsBlender": {
            "min": [round(value, 6) for value in minimum],
            "max": [round(value, 6) for value in maximum],
            "dimensions": [round(value, 6) for value in (maximum - minimum)],
        },
    }


def build_single_lod(lod: int) -> dict:
    base.reset_scene()
    collection = bpy.data.collections.new(f"{ASSET_ID}_LOD{lod}")
    bpy.context.scene.collection.children.link(collection)
    materials = make_materials()
    by_category = build_module(collection, materials, lod)
    meshes = list(by_category.values())
    root = bpy.data.objects.new(f"{ASSET_ID}_LOD{lod}", None)
    collection.objects.link(root)
    root["vmc_units"] = "metres"
    root["vmc_front"] = "+Z glTF / -Y Blender"
    root["vmc_pivot"] = "wall-contact centre"
    root["vmc_lod"] = lod
    root["vmc_atlas"] = "8 coordinated variants in one 2048x1024 texture"
    for obj in meshes:
        obj.parent = root
        obj.matrix_parent_inverse = root.matrix_world.inverted()

    blend_path = REPO_ROOT / "blender/source" / f"{ASSET_ID}_LOD{lod}.blend"
    glb_path = REPO_ROOT / "blender/exports" / f"{ASSET_ID}_LOD{lod}.working.glb"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), check_existing=False)
    export_selected(root, meshes, glb_path)
    report = geometry_report(meshes)
    report["blend"] = str(blend_path.relative_to(REPO_ROOT))
    report["blendSha256"] = sha256(blend_path)
    report["workingGlb"] = str(glb_path.relative_to(REPO_ROOT))
    report["workingGlbSha256"] = sha256(glb_path)
    report["detailPolicy"] = (
        {
            "retained": [
                "rounded casing and inset bezel",
                "rear service silhouette with two vent banks and IO recess",
                "four-fixation wall plate with two rails, hooks and locks",
                "status indicator",
            ],
            "removed": [
                "individual rear vent slots",
                "rail interface pads",
                "secondary hook lips and manufactured micro-bevel segments",
            ],
        }
        if lod == 1
        else {
            "retained": [
                "physical casing and inset screen/bezel",
                "rear service volume",
                "wall plate and two-rail mount silhouette",
                "status indicator",
            ],
            "removed": [
                "all manufactured edge bevels",
                "rear vents and IO detail",
                "wall fastener heads, hooks and locks",
            ],
        }
    )
    return report


def build_golden_array() -> dict:
    base.reset_scene()
    collection = bpy.data.collections.new(f"{ASSET_ID}_GOLDEN_4X2")
    bpy.context.scene.collection.children.link(collection)
    materials = make_materials()
    category_objects: dict[str, list[bpy.types.Object]] = {
        "shell": [],
        "screen": [],
        "rear": [],
        "bracket": [],
        "indicator": [],
    }
    for row in range(ARRAY_ROWS):
        for column in range(ARRAY_COLUMNS):
            variant = row * ARRAY_COLUMNS + column
            offset = Vector(
                (
                    (column - (ARRAY_COLUMNS - 1) / 2.0) * (WIDTH_M + ARRAY_SEAM_M),
                    0.0,
                    (row - (ARRAY_ROWS - 1) / 2.0) * (HEIGHT_M + ARRAY_SEAM_M),
                )
            )
            module = build_module(
                collection,
                materials,
                1,
                offset=offset,
                variant=variant,
                prefix=f"R{row + 1}C{column + 1}_",
            )
            for category, obj in module.items():
                category_objects[category].append(obj)

    joined = {
        category: base.join_by_material(objects, f"GOLDEN_ARRAY_{category.upper()}")
        for category, objects in category_objects.items()
    }
    meshes = list(joined.values())
    root = bpy.data.objects.new(f"{ASSET_ID}_GOLDEN_4X2", None)
    collection.objects.link(root)
    root["vmc_units"] = "metres"
    root["vmc_front"] = "+Z glTF / -Y Blender"
    root["vmc_pivot"] = "wall-contact centre of 4x2 array"
    root["vmc_array"] = "4 columns x 2 rows; 4 mm casing seam"
    root["vmc_dashboard_variants"] = 8
    root["vmc_atlas_selection"] = "group-specific UV tile; one shared atlas/material"
    for obj in meshes:
        obj.parent = root
        obj.matrix_parent_inverse = root.matrix_world.inverted()

    blend_path = REPO_ROOT / "blender/source" / f"{ASSET_ID}_GOLDEN_4X2.blend"
    glb_path = REPO_ROOT / "blender/exports" / f"{ASSET_ID}_GOLDEN_4X2.working.glb"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), check_existing=False)
    export_selected(root, meshes, glb_path)
    report = geometry_report(meshes)
    report.update(
        {
            "blend": str(blend_path.relative_to(REPO_ROOT)),
            "blendSha256": sha256(blend_path),
            "workingGlb": str(glb_path.relative_to(REPO_ROOT)),
            "workingGlbSha256": sha256(glb_path),
            "columns": ARRAY_COLUMNS,
            "rows": ARRAY_ROWS,
            "displayCount": ARRAY_COLUMNS * ARRAY_ROWS,
            "seamMetres": ARRAY_SEAM_M,
            "dashboardVariants": 8,
            "sharedAtlas": str(ATLAS_PATH.relative_to(REPO_ROOT)),
            "sharedAtlasSha256": sha256(ATLAS_PATH),
            "screenSelection": "eight UV groups joined into one screen mesh and one material batch",
        }
    )
    return report


def main() -> None:
    if not BASE_VALIDATION.is_file():
        raise FileNotFoundError(BASE_VALIDATION)
    base_report = json.loads(BASE_VALIDATION.read_text(encoding="utf-8"))
    lod0 = {
        **base_report["geometry"],
        "workingGlb": base_report["files"]["workingGlb"],
        "workingGlbSha256": base_report["files"]["workingGlbSha256"],
        "detailPolicy": {
            "retained": ["full independently approved I3 geometry and materials"],
            "removed": [],
        },
    }
    lod1 = build_single_lod(1)
    lod2 = build_single_lod(2)
    golden = build_golden_array()

    if lod1["triangles"] > 2000:
        raise RuntimeError(f"LOD1 exceeds 2000-triangle target: {lod1['triangles']}")
    if lod2["triangles"] > 400:
        raise RuntimeError(f"LOD2 exceeds 400-triangle target: {lod2['triangles']}")
    expected_bounds = [1.215, 0.121, 0.692]
    for label, report in (("LOD0", lod0), ("LOD1", lod1), ("LOD2", lod2)):
        dimensions = report["boundsBlender"]["dimensions"]
        if dimensions != expected_bounds:
            raise RuntimeError(f"{label} bounds changed: {dimensions} != {expected_bounds}")

    report = {
        "schemaVersion": 1,
        "assetId": ASSET_ID,
        "status": "VISUAL_PASS_GOLDEN_PENDING",
        "orientation": {
            "blenderFront": "-Y",
            "gltfFront": "+Z",
            "pivot": "wall-contact centre",
        },
        "atlas": {
            "path": str(ATLAS_PATH.relative_to(REPO_ROOT)),
            "sha256": sha256(ATLAS_PATH),
            "dimensionsPx": [2048, 1024],
            "tileGrid": [4, 2],
            "tileCellPx": [512, 512],
            "dashboardContentPx": [512, 288],
            "variants": 8,
            "shared": True,
        },
        "lods": {"LOD0": lod0, "LOD1": lod1, "LOD2": lod2},
        "golden": golden,
        "recommendationFor98Displays": {
            "closeHero": "LOD0 for isolated inspection only",
            "nearVisibleGroups": "LOD1 only for nearby subsets controlled by spatial partitioning, frustum culling and distance switching",
            "global98Default": "LOD2 when all 98 displays may be visible together in the current room",
            "distance": "LOD2 for distant walls, floor/building overview and the global 98-display fallback",
            "batching": "Use one shared atlas and grouped/instanced meshes; avoid 98 material or texture clones.",
        },
        "gate": "No public/runtime/AssetRegistry/room integration. Golden WebGL A/B still required.",
    }
    LOD_VALIDATION.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
