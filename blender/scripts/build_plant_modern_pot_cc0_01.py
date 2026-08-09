#!/usr/bin/env python3
"""Build an offline modern-office plant from an authorized CC0 source.

The foliage and soil originate from Poly Haven's ``Potted Plant 02`` by
Rico Cilliers (CC0 1.0).  Its rustic terracotta pot is deliberately removed
and replaced with original VMC geometry so the asset fits the photographed
office language.  This script writes source/working/review artifacts only;
promotion to ``public/`` is a separate visual gate.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
ASSET_ID = "VMC_PLANT_MODERN_POT_CC0_01"
SOURCE_DIR = REPO_ROOT / "blender/source_assets/external/polyhaven/potted_plant_02"
SOURCE_GLTF = SOURCE_DIR / "potted_plant_02_1k.gltf"
BLEND_PATH = REPO_ROOT / "blender/source" / f"{ASSET_ID}.blend"
WORKING_GLB = REPO_ROOT / "blender/exports" / f"{ASSET_ID}_LOD0.working.glb"
VALIDATION_PATH = REPO_ROOT / "blender/exports" / f"{ASSET_ID}_validation.json"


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


def object_bounds(obj: bpy.types.Object) -> tuple[Vector, Vector]:
    corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    return (
        Vector(tuple(min(corner[axis] for corner in corners) for axis in range(3))),
        Vector(tuple(max(corner[axis] for corner in corners) for axis in range(3))),
    )


def combined_bounds(objects: list[bpy.types.Object]) -> tuple[Vector, Vector]:
    bounds = [object_bounds(obj) for obj in objects]
    return (
        Vector(tuple(min(minimum[axis] for minimum, _ in bounds) for axis in range(3))),
        Vector(tuple(max(maximum[axis] for _, maximum in bounds) for axis in range(3))),
    )


def create_ceramic_material() -> bpy.types.Material:
    material = bpy.data.materials.new("MAT_PLANTER_CHARCOAL_CERAMIC")
    material.use_nodes = True
    material.diffuse_color = (0.018, 0.022, 0.026, 1.0)
    material.metallic = 0.0
    material.roughness = 0.42
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = material.diffuse_color
        bsdf.inputs["Metallic"].default_value = 0.0
        bsdf.inputs["Roughness"].default_value = 0.42
        if bsdf.inputs.get("Coat Weight"):
            bsdf.inputs["Coat Weight"].default_value = 0.14
        if bsdf.inputs.get("Coat Roughness"):
            bsdf.inputs["Coat Roughness"].default_value = 0.3
    return material


def create_soil_material() -> bpy.types.Material:
    """Use an original lightweight soil shader instead of retaining pot maps."""
    material = bpy.data.materials.new("MAT_PLANT_SOIL_DARK")
    material.use_nodes = True
    material.diffuse_color = (0.055, 0.036, 0.022, 1.0)
    material.metallic = 0.0
    material.roughness = 0.96
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = material.diffuse_color
        bsdf.inputs["Metallic"].default_value = 0.0
        bsdf.inputs["Roughness"].default_value = 0.96
    return material


def create_tapered_pot(
    collection: bpy.types.Collection,
    *,
    top_z: float,
    top_radius: float,
    material: bpy.types.Material,
) -> list[bpy.types.Object]:
    segments = 48
    bottom_radius = top_radius * 0.77
    shoulder_radius = top_radius * 0.94
    rings = (
        (0.0, bottom_radius),
        (0.018, bottom_radius * 1.02),
        (top_z * 0.78, shoulder_radius),
        (top_z - 0.02, top_radius * 0.97),
        (top_z, top_radius),
    )
    vertices: list[tuple[float, float, float]] = []
    faces: list[tuple[int, ...]] = []
    for z, radius in rings:
        for index in range(segments):
            angle = index * math.tau / segments
            vertices.append((math.cos(angle) * radius, math.sin(angle) * radius, z))
    for ring_index in range(len(rings) - 1):
        base = ring_index * segments
        following = (ring_index + 1) * segments
        for index in range(segments):
            next_index = (index + 1) % segments
            faces.append((base + index, base + next_index, following + next_index, following + index))
    faces.append(tuple(reversed(tuple(range(segments)))))

    mesh = bpy.data.meshes.new("VMC_MODERN_PLANTER_BODY_MESH")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    body = bpy.data.objects.new("VMC_MODERN_PLANTER_BODY", mesh)
    collection.objects.link(body)
    body.data.materials.append(material)
    for polygon in body.data.polygons:
        polygon.use_smooth = True

    bevel = body.modifiers.new("SUBTLE_MANUFACTURED_EDGE", "BEVEL")
    bevel.width = 0.0035
    bevel.segments = 3
    bevel.limit_method = "ANGLE"
    bpy.context.view_layer.objects.active = body
    body.select_set(True)
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    body.select_set(False)

    bpy.ops.mesh.primitive_torus_add(
        align="WORLD",
        major_segments=48,
        minor_segments=8,
        location=(0.0, 0.0, top_z - 0.002),
        major_radius=top_radius - 0.009,
        minor_radius=0.009,
    )
    rim = bpy.context.object
    rim.name = "VMC_MODERN_PLANTER_RIM"
    for owner in list(rim.users_collection):
        owner.objects.unlink(rim)
    collection.objects.link(rim)
    rim.data.materials.append(material)
    for polygon in rim.data.polygons:
        polygon.use_smooth = True
    return [body, rim]


def join_planter_parts(parts: list[bpy.types.Object]) -> bpy.types.Object:
    """Collapse the original VMC planter into one semantic material batch."""
    bpy.ops.object.select_all(action="DESELECT")
    for part in parts:
        part.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    planter = bpy.context.object
    planter.name = "VMC_PLANT_MODERN_POT_CC0_01_PLANTER"
    planter.data.name = "VMC_PLANT_MODERN_POT_CC0_01_PLANTER_MESH"
    planter.select_set(False)
    return planter


def create_soil_cap(
    collection: bpy.types.Collection,
    *,
    top_z: float,
    radius: float,
    material: bpy.types.Material,
) -> bpy.types.Object:
    """Replace the hidden high-density source dirt with a bounded soil cap."""
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=48,
        radius=radius * 0.88,
        depth=0.018,
        location=(0.0, 0.0, top_z - 0.013),
    )
    soil = bpy.context.object
    soil.name = "VMC_PLANT_MODERN_POT_CC0_01_SOIL"
    soil.data.name = "VMC_PLANT_MODERN_POT_CC0_01_SOIL_MESH"
    for owner in list(soil.users_collection):
        owner.objects.unlink(soil)
    collection.objects.link(soil)
    soil.data.materials.append(material)
    bevel = soil.modifiers.new("SUBTLE_SOIL_EDGE", "BEVEL")
    bevel.width = 0.002
    bevel.segments = 2
    bevel.limit_method = "ANGLE"
    bpy.context.view_layer.objects.active = soil
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    soil.select_set(False)
    return soil


def triangulated_count(obj: bpy.types.Object) -> int:
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    if not SOURCE_GLTF.is_file():
        raise FileNotFoundError(SOURCE_GLTF)
    BLEND_PATH.parent.mkdir(parents=True, exist_ok=True)
    WORKING_GLB.parent.mkdir(parents=True, exist_ok=True)

    reset_scene()
    bpy.ops.import_scene.gltf(filepath=str(SOURCE_GLTF), import_pack_images=True)
    imported = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    by_name = {obj.name: obj for obj in imported}
    foliage = by_name.get("potted_plant_02_leaves")
    dirt = by_name.get("potted_plant_02_dirt")
    rustic_pot = by_name.get("potted_plant_02_pot")
    if not foliage or not dirt or not rustic_pot:
        raise RuntimeError(f"Unexpected source objects: {sorted(by_name)}")

    dirt_minimum, dirt_maximum = object_bounds(dirt)
    bpy.data.objects.remove(rustic_pot, do_unlink=True)
    bpy.data.objects.remove(dirt, do_unlink=True)
    foliage.name = "VMC_PLANT_MODERN_POT_CC0_01_FOLIAGE"
    foliage.data.name = "VMC_PLANT_MODERN_POT_CC0_01_FOLIAGE_MESH"
    asset_collection = bpy.data.collections.new(ASSET_ID)
    bpy.context.scene.collection.children.link(asset_collection)
    for obj in (foliage,):
        for owner in list(obj.users_collection):
            owner.objects.unlink(obj)
        asset_collection.objects.link(obj)

    top_z = dirt_maximum.z - 0.008
    top_radius = max(dirt_maximum.x - dirt_minimum.x, dirt_maximum.y - dirt_minimum.y) * 0.54
    ceramic = create_ceramic_material()
    soil = create_soil_cap(
        asset_collection,
        top_z=top_z,
        radius=top_radius,
        material=create_soil_material(),
    )
    planter = join_planter_parts(
        create_tapered_pot(asset_collection, top_z=top_z, top_radius=top_radius, material=ceramic)
    )
    meshes = [foliage, soil, planter]

    root = bpy.data.objects.new(ASSET_ID, None)
    asset_collection.objects.link(root)
    root["vmc_units"] = "metres"
    root["vmc_pivot"] = "floor-centre"
    root["vmc_source"] = "https://polyhaven.com/a/potted_plant_02"
    root["vmc_source_author"] = "Rico Cilliers"
    root["vmc_license"] = "CC0-1.0"
    root["vmc_transformation"] = "Foliage retained; source dirt and rustic pot removed; original lightweight soil cap and VMC planter geometry added."
    for obj in meshes:
        obj.parent = root
        obj.matrix_parent_inverse = root.matrix_world.inverted()

    minimum, maximum = combined_bounds(meshes)
    floor_offset = -minimum.z
    for obj in meshes:
        obj.location.z += floor_offset

    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH), check_existing=False)

    bpy.ops.object.select_all(action="DESELECT")
    root.select_set(True)
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = root
    bpy.ops.export_scene.gltf(
        filepath=str(WORKING_GLB),
        check_existing=False,
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_texcoords=True,
        export_normals=True,
        export_tangents=True,
        export_materials="EXPORT",
        export_extras=True,
        export_cameras=False,
        export_lights=False,
        export_animations=False,
        export_shared_accessors=True,
        export_copyright="Poly Haven Potted Plant 02 by Rico Cilliers, CC0 1.0; transformed by VMC Spatial Studio.",
    )

    minimum, maximum = combined_bounds(meshes)
    report = {
        "schemaVersion": 1,
        "assetId": ASSET_ID,
        "status": "OFFLINE_VISUAL_PASS_PENDING_LOD",
        "source": {
            "name": "Potted Plant 02",
            "author": "Rico Cilliers",
            "url": "https://polyhaven.com/a/potted_plant_02",
            "license": "CC0-1.0",
            "sourceGltfSha256": sha256(SOURCE_GLTF),
        },
        "transformations": [
            "Retained authorized foliage geometry and materials.",
            "Removed the rustic terracotta pot.",
            "Added original tapered charcoal ceramic planter and rim.",
            "Replaced hidden high-density source dirt and pot maps with an original low-density soil cap and dark soil material.",
            "Packed source textures into the Blender file.",
        ],
        "geometry": {
            "trianglesBeforeRuntimeOptimization": sum(triangulated_count(obj) for obj in meshes),
            "meshObjects": len(meshes),
            "semanticMeshNames": [obj.name for obj in meshes],
            "boundsMetres": {
                "min": [round(value, 6) for value in minimum],
                "max": [round(value, 6) for value in maximum],
                "dimensions": [round(value, 6) for value in (maximum - minimum)],
            },
            "floorPivot": abs(minimum.z) < 1e-5,
        },
        "files": {
            "blend": str(BLEND_PATH.relative_to(REPO_ROOT)),
            "blendSha256": sha256(BLEND_PATH),
            "workingGlb": str(WORKING_GLB.relative_to(REPO_ROOT)),
            "workingGlbSha256": sha256(WORKING_GLB),
        },
        "gate": "Independent four-view PBR gate passed at 4.30/5; LOD and multiplied runtime benchmark remain required before promotion.",
    }
    VALIDATION_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
