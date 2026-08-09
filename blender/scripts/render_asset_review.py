#!/usr/bin/env python3
"""Render repeatable four-view PBR evidence for a GLTF/GLB asset.

Run from the repository root:

    blender --background --factory-startup \
      --python blender/scripts/render_asset_review.py -- \
      --input /absolute/path/to/asset.glb \
      --output-dir blender/previews/ASSET_REVIEW \
      --asset-id ASSET_ID

This script is intentionally generic: it does not alter or re-export the
asset.  It only creates deterministic visual-review evidence.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--asset-id", required=True)
    parser.add_argument("--resolution", type=int, default=900)
    return parser.parse_args(argv)


def reset_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (
        bpy.data.meshes,
        bpy.data.curves,
        bpy.data.materials,
        bpy.data.cameras,
        bpy.data.lights,
    ):
        for datablock in list(datablocks):
            datablocks.remove(datablock)


def world_bounds(objects: list[bpy.types.Object]) -> tuple[Vector, Vector]:
    corners = [obj.matrix_world @ Vector(corner) for obj in objects for corner in obj.bound_box]
    return (
        Vector(tuple(min(corner[axis] for corner in corners) for axis in range(3))),
        Vector(tuple(max(corner[axis] for corner in corners) for axis in range(3))),
    )


def make_material(name: str, color: tuple[float, float, float, float], roughness: float):
    material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = color
    material.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = roughness
    return material


def add_area_light(name: str, location: tuple[float, float, float], energy: float, size: float):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size
    light = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(light)
    light.location = location
    return light


def point_at(obj: bpy.types.Object, target: Vector) -> None:
    obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()


def setup_stage(center: Vector, dimensions: Vector, resolution: int) -> bpy.types.Object:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = resolution
    scene.render.resolution_y = resolution
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = False
    scene.render.use_file_extension = True
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    scene.view_settings.exposure = -0.65

    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes.get("Background")
    if background:
        background.inputs["Color"].default_value = (0.025, 0.032, 0.043, 1.0)
        background.inputs["Strength"].default_value = 0.32

    floor_size = max(dimensions.x, dimensions.y, dimensions.z) * 5.0
    bpy.ops.mesh.primitive_plane_add(size=floor_size, location=(center.x, center.y, 0.0))
    floor = bpy.context.object
    floor.name = "REVIEW_STAGE_FLOOR"
    floor.data.materials.append(make_material("MAT_REVIEW_FLOOR", (0.095, 0.11, 0.13, 1), 0.72))

    span = max(dimensions.x, dimensions.y, dimensions.z)
    key = add_area_light(
        "REVIEW_KEY",
        (center.x - span * 1.5, center.y - span * 1.65, dimensions.z * 2.15),
        185.0,
        span * 1.35,
    )
    fill = add_area_light(
        "REVIEW_FILL",
        (center.x + span * 1.7, center.y - span * 0.5, dimensions.z * 1.15),
        95.0,
        span * 1.8,
    )
    rim = add_area_light(
        "REVIEW_RIM",
        (center.x + span * 0.7, center.y + span * 1.5, dimensions.z * 1.8),
        140.0,
        span * 1.0,
    )
    for light in (key, fill, rim):
        point_at(light, center + Vector((0, 0, dimensions.z * 0.42)))

    camera_data = bpy.data.cameras.new("REVIEW_CAMERA")
    camera_data.lens = 58
    camera_data.sensor_width = 36
    camera = bpy.data.objects.new("REVIEW_CAMERA", camera_data)
    bpy.context.scene.collection.objects.link(camera)
    scene.camera = camera
    return camera


def render_views(
    camera: bpy.types.Object,
    center: Vector,
    dimensions: Vector,
    output_dir: Path,
    asset_id: str,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    span = max(dimensions.x, dimensions.y, dimensions.z)
    distance = span * 2.85
    # ``center`` is already the midpoint of the bounds.  Aim just below it so
    # floor-contact assets remain fully framed instead of drifting below crop.
    target = center + Vector((0, 0, -dimensions.z * 0.05))
    views = {
        "FRONT": Vector((0.0, -distance, dimensions.z * 0.64)),
        "THREE_QUARTER": Vector((distance * 0.72, -distance * 0.72, dimensions.z * 0.64)),
        "SIDE": Vector((distance, 0.0, dimensions.z * 0.64)),
        "REAR": Vector((0.0, distance, dimensions.z * 0.64)),
    }
    for label, offset in views.items():
        camera.location = center + offset
        point_at(camera, target)
        bpy.context.scene.render.filepath = str(output_dir / f"{asset_id}_PBR_{label}.png")
        bpy.ops.render.render(write_still=True)


def main() -> None:
    args = parse_args()
    source = args.input.expanduser().resolve()
    output_dir = args.output_dir.expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(source)

    reset_scene()
    bpy.ops.import_scene.gltf(filepath=str(source), import_pack_images=True)
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"No mesh objects imported from {source}")

    minimum, maximum = world_bounds(meshes)
    translation = Vector((-(minimum.x + maximum.x) / 2, -(minimum.y + maximum.y) / 2, -minimum.z))
    roots = [obj for obj in bpy.context.scene.objects if obj.parent is None and obj.type != "CAMERA"]
    for root in roots:
        root.location += translation

    minimum, maximum = world_bounds(meshes)
    center = (minimum + maximum) / 2
    dimensions = maximum - minimum
    camera = setup_stage(center, dimensions, args.resolution)
    render_views(camera, center, dimensions, output_dir, args.asset_id)


if __name__ == "__main__":
    main()
