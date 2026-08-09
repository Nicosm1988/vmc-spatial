#!/usr/bin/env python3
"""Build the offline LOD0 clay/PBR candidate for a horizontal 55-inch display.

The asset is original VMC geometry.  Blender front is -Y, exported glTF front
is +Z, and the origin is the wall-contact centre.  Runtime promotion and the
98 existing placements remain blocked until the visual gate passes.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from array import array
from math import cos, pi, sin
from pathlib import Path

import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
ASSET_ID = "VMC_VIDEOWALL_HORIZONTAL_55_01"
BLEND_PATH = REPO_ROOT / "blender/source" / f"{ASSET_ID}.blend"
WORKING_GLB = REPO_ROOT / "blender/exports" / f"{ASSET_ID}_LOD0.working.glb"
VALIDATION_PATH = REPO_ROOT / "blender/exports" / f"{ASSET_ID}_validation.json"
DASHBOARD_TEXTURE_DIR = REPO_ROOT / "blender/source_assets/generated/videowall_i3"
DASHBOARD_VARIANT_PATHS = tuple(
    DASHBOARD_TEXTURE_DIR / f"vmc_videowall_dashboard_i3_v{index + 1:02d}.png"
    for index in range(8)
)
DASHBOARD_TEXTURE_PATH = DASHBOARD_VARIANT_PATHS[0]
DASHBOARD_ATLAS_PATH = DASHBOARD_TEXTURE_DIR / "vmc_videowall_dashboard_i3_atlas_2048x1024.png"
DASHBOARD_ATLAS_COLUMNS = 4
DASHBOARD_ATLAS_ROWS = 2
DASHBOARD_ATLAS_WIDTH = 2048
DASHBOARD_ATLAS_HEIGHT = 1024
DASHBOARD_ATLAS_CELL_WIDTH = 512
DASHBOARD_ATLAS_CELL_HEIGHT = 512
DASHBOARD_ATLAS_CONTENT_HEIGHT = 288
DASHBOARD_ATLAS_VERTICAL_PADDING = 112

WIDTH_M = 1.215
HEIGHT_M = 0.692
DEPTH_M = 0.064
ACTIVE_WIDTH_M = 1.196
ACTIVE_HEIGHT_M = ACTIVE_WIDTH_M * 9.0 / 16.0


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


def make_material(
    name: str,
    color: tuple[float, float, float, float],
    *,
    metallic: float,
    roughness: float,
    clearcoat: float = 0.0,
    emission: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    material.diffuse_color = color
    material.metallic = metallic
    material.roughness = roughness
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if bsdf.inputs.get("Coat Weight"):
            bsdf.inputs["Coat Weight"].default_value = clearcoat
        if bsdf.inputs.get("Coat Roughness"):
            bsdf.inputs["Coat Roughness"].default_value = 0.16
        if emission and bsdf.inputs.get("Emission Color"):
            bsdf.inputs["Emission Color"].default_value = emission
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    return material


def make_dashboard_texture(variant: int, *, pack: bool) -> bpy.types.Image:
    """Author one of eight dense, coordinated, non-textual operations views."""

    width = 1024
    height = 576
    background = (0.0035, 0.009, 0.028, 1.0)
    pixels = array("f", background * (width * height))

    def put_pixel(x: int, y: int, color: tuple[float, float, float, float]) -> None:
        if 0 <= x < width and 0 <= y < height:
            offset = (y * width + x) * 4
            pixels[offset : offset + 4] = array("f", color)

    def rectangle(
        x0: int,
        y0: int,
        x1: int,
        y1: int,
        color: tuple[float, float, float, float],
    ) -> None:
        for y in range(max(0, y0), min(height, y1)):
            row_start = (y * width + max(0, x0)) * 4
            row_end = (y * width + min(width, x1)) * 4
            pixels[row_start:row_end] = array("f", color * max(0, min(width, x1) - max(0, x0)))

    def outline(
        x0: int,
        y0: int,
        x1: int,
        y1: int,
        color: tuple[float, float, float, float],
        thickness: int = 2,
    ) -> None:
        rectangle(x0, y0, x1, y0 + thickness, color)
        rectangle(x0, y1 - thickness, x1, y1, color)
        rectangle(x0, y0, x0 + thickness, y1, color)
        rectangle(x1 - thickness, y0, x1, y1, color)

    def line(
        x0: int,
        y0: int,
        x1: int,
        y1: int,
        color: tuple[float, float, float, float],
        thickness: int = 2,
    ) -> None:
        dx = abs(x1 - x0)
        sx = 1 if x0 < x1 else -1
        dy = -abs(y1 - y0)
        sy = 1 if y0 < y1 else -1
        error = dx + dy
        while True:
            radius = max(0, thickness // 2)
            rectangle(x0 - radius, y0 - radius, x0 + radius + 1, y0 + radius + 1, color)
            if x0 == x1 and y0 == y1:
                break
            doubled = 2 * error
            if doubled >= dy:
                error += dy
                x0 += sx
            if doubled <= dx:
                error += dx
                y0 += sy

    navy = (0.005, 0.021, 0.064, 1.0)
    panel = (0.006, 0.038, 0.105, 1.0)
    panel_alt = (0.009, 0.061, 0.145, 1.0)
    grid = (0.012, 0.105, 0.225, 1.0)
    pale = (0.13, 0.58, 0.82, 1.0)
    accent_pairs = (
        ((0.0, 0.63, 0.94, 1.0), (0.0, 0.86, 0.67, 1.0)),
        ((0.06, 0.47, 0.96, 1.0), (0.21, 0.78, 0.96, 1.0)),
        ((0.0, 0.73, 0.82, 1.0), (0.31, 0.84, 0.55, 1.0)),
        ((0.18, 0.42, 0.94, 1.0), (0.44, 0.32, 0.92, 1.0)),
    )
    accent, secondary = accent_pairs[variant % len(accent_pairs)]
    warning = (0.93, 0.39, 0.09, 1.0)
    critical = (0.82, 0.09, 0.18, 1.0)

    def panel_box(x0: int, y0: int, x1: int, y1: int, *, alternate: bool = False) -> None:
        rectangle(x0, y0, x1, y1, panel_alt if alternate else panel)
        outline(x0, y0, x1, y1, grid, 2)
        rectangle(x0 + 9, y1 - 16, min(x1 - 9, x0 + 74), y1 - 11, pale)
        rectangle(x0 + 9, y1 - 25, min(x1 - 9, x0 + 41), y1 - 21, grid)

    def micro_table(x0: int, y0: int, x1: int, rows: int, seed: int) -> None:
        row_height = 18
        for row in range(rows):
            y = y0 + row * row_height
            rectangle(x0, y, x1, y + 1, grid)
            status = (row + seed) % 7
            color = critical if status == 0 else warning if status == 1 else secondary
            rectangle(x0 + 3, y + 5, x0 + 9, y + 11, color)
            first = 26 + ((row * 19 + seed * 11) % 58)
            second = 18 + ((row * 13 + seed * 7) % 44)
            rectangle(x0 + 17, y + 6, min(x1 - 8, x0 + 17 + first), y + 9, pale)
            rectangle(x0 + 17, y + 11, min(x1 - 8, x0 + 17 + second), y + 13, grid)

    def bars(x0: int, y0: int, x1: int, y1: int, count: int, seed: int) -> None:
        gap = 7
        usable = x1 - x0 - gap * (count - 1)
        bar_width = max(5, usable // count)
        for index in range(count):
            wave = 0.28 + 0.62 * abs(sin((index + seed * 0.61) * 1.17))
            bar_height = int((y1 - y0) * wave)
            x = x0 + index * (bar_width + gap)
            rectangle(x, y0, x + bar_width, y1, grid)
            rectangle(x, y0, x + bar_width, y0 + bar_height, accent if index % 2 else secondary)
            rectangle(x, y0 + bar_height - 3, x + bar_width, y0 + bar_height, pale)

    def plot_grid(x0: int, y0: int, x1: int, y1: int, seed: int, traces: int = 2) -> None:
        for x in range(x0 + 24, x1, 42):
            rectangle(x, y0 + 8, x + 1, y1 - 8, grid)
        for y in range(y0 + 18, y1, 24):
            rectangle(x0 + 8, y, x1 - 8, y + 1, grid)
        palette = (accent, secondary, warning)
        point_count = 14
        for trace_index in range(traces):
            points: list[tuple[int, int]] = []
            for index in range(point_count):
                fraction = index / (point_count - 1)
                wave = sin((index + seed * 0.7 + trace_index * 1.9) * 0.86)
                drift = sin((index + seed) * 0.23) * 0.18
                base = 0.30 + trace_index * 0.19
                value = max(0.09, min(0.90, base + wave * 0.13 + drift + fraction * 0.21))
                points.append(
                    (
                        int(x0 + 10 + fraction * (x1 - x0 - 20)),
                        int(y0 + 10 + value * (y1 - y0 - 20)),
                    )
                )
            for start, end in zip(points, points[1:]):
                line(start[0], start[1], end[0], end[1], palette[trace_index], 3)
            for x, y in points:
                rectangle(x - 2, y - 2, x + 3, y + 3, pale)

    def heatmap(x0: int, y0: int, columns: int, rows: int, seed: int) -> None:
        cell_w = 24
        cell_h = 18
        palette = (grid, panel_alt, accent, secondary, warning)
        for row in range(rows):
            for column in range(columns):
                level = (column * 5 + row * 3 + seed * 7 + (column * row) % 4) % len(palette)
                x = x0 + column * (cell_w + 3)
                y = y0 + row * (cell_h + 3)
                rectangle(x, y, x + cell_w, y + cell_h, palette[level])

    def ring(cx: int, cy: int, radius: int, fraction: float, color) -> None:
        for angle_index in range(240):
            angle = -0.75 * pi + angle_index / 239.0 * 1.5 * pi
            active = angle_index / 239.0 <= fraction
            ring_color = color if active else grid
            x = int(cx + cos(angle) * radius)
            y = int(cy + sin(angle) * radius)
            rectangle(x - 2, y - 2, x + 3, y + 3, ring_color)
        rectangle(cx - 14, cy - 4, cx + 14, cy + 2, pale)
        rectangle(cx - 9, cy + 7, cx + 9, cy + 10, grid)

    def topology(x0: int, y0: int, x1: int, y1: int, seed: int) -> None:
        nodes: list[tuple[int, int]] = []
        for index in range(16):
            column = index % 4
            row = index // 4
            x = int(x0 + 42 + column * (x1 - x0 - 84) / 3)
            y = int(y0 + 35 + row * (y1 - y0 - 70) / 3)
            x += ((seed + index * 7) % 17) - 8
            y += ((seed * 3 + index * 11) % 15) - 7
            nodes.append((x, y))
        for index, node in enumerate(nodes):
            for destination in ((index + 1) % 16, (index + 4) % 16):
                if destination > index and destination < len(nodes):
                    line(node[0], node[1], nodes[destination][0], nodes[destination][1], grid, 2)
        for index, (x, y) in enumerate(nodes):
            color = warning if (index + seed) % 9 == 0 else secondary if index % 3 else accent
            rectangle(x - 7, y - 7, x + 8, y + 8, color)
            rectangle(x - 3, y - 3, x + 4, y + 4, pale)

    # Shared command/status rail keeps the eight views visually coordinated.
    rectangle(0, 536, width, height, navy)
    rectangle(0, 536, width, 540, accent)
    rectangle(14, 548, 52, 561, accent)
    for index in range(12):
        x = 72 + index * 76
        rectangle(x, 551, x + 43 + ((index + variant) % 3) * 8, 558, panel_alt)
        rectangle(x, 551, x + 12 + ((index + variant) % 4) * 3, 558, pale)
    for index in range(34):
        x = 16 + index * 29
        color = accent if (index + variant) % 5 else warning
        rectangle(x, 527, x + 14, 530, color)

    layout = variant % 4
    seed = variant + 3
    if layout == 0:
        panel_box(14, 202, 226, 518)
        panel_box(238, 274, 746, 518, alternate=True)
        panel_box(758, 350, 1010, 518)
        panel_box(758, 202, 1010, 338, alternate=True)
        panel_box(238, 202, 746, 262)
        panel_box(14, 16, 1010, 190, alternate=True)
        micro_table(27, 218, 214, 15, seed)
        plot_grid(252, 290, 732, 492, seed, 3)
        ring(834, 429, 52, 0.64 + variant * 0.025, accent)
        ring(940, 429, 43, 0.52 + variant * 0.03, secondary)
        bars(775, 218, 991, 312, 8, seed)
        plot_grid(28, 30, 996, 162, seed + 4, 2)
        bars(258, 215, 726, 248, 16, seed + 2)
    elif layout == 1:
        for index in range(4):
            x0 = 14 + index * 251
            panel_box(x0, 414, x0 + 239, 518, alternate=index % 2 == 1)
            bars(x0 + 16, 430, x0 + 223, 488, 7, seed + index)
        panel_box(14, 166, 426, 402)
        panel_box(438, 166, 1010, 402, alternate=True)
        panel_box(14, 16, 680, 154, alternate=True)
        panel_box(692, 16, 1010, 154)
        heatmap(34, 188, 13, 9, seed)
        plot_grid(454, 184, 994, 374, seed + 2, 3)
        micro_table(30, 34, 658, 6, seed + 5)
        ring(774, 78, 48, 0.58 + variant * 0.02, accent)
        ring(922, 78, 48, 0.71 - variant * 0.015, secondary)
    elif layout == 2:
        panel_box(14, 16, 226, 518)
        panel_box(238, 140, 762, 518, alternate=True)
        panel_box(774, 312, 1010, 518)
        panel_box(774, 140, 1010, 300, alternate=True)
        panel_box(238, 16, 1010, 128)
        micro_table(28, 34, 212, 23, seed)
        topology(252, 158, 748, 492, seed)
        bars(792, 330, 992, 484, 9, seed + 3)
        plot_grid(790, 158, 994, 274, seed + 7, 2)
        heatmap(260, 36, 27, 3, seed + 2)
    else:
        columns = ((14, 335), (346, 677), (688, 1010))
        for index, (x0, x1) in enumerate(columns):
            panel_box(x0, 310, x1, 518, alternate=(index + variant) % 2 == 0)
            panel_box(x0, 142, x1, 298, alternate=(index + variant) % 2 == 1)
            panel_box(x0, 16, x1, 130)
            plot_grid(x0 + 14, 328, x1 - 14, 486, seed + index * 2, 2)
            bars(x0 + 18, 158, x1 - 18, 270, 9, seed + index * 3)
            micro_table(x0 + 18, 32, x1 - 18, 5, seed + index)

    # Dense micro-ticks avoid the flat vector-mockup read without introducing text.
    for index in range(82):
        x = 12 + (index * 73 + seed * 19) % 992
        y = 12 + (index * 47 + seed * 31) % 508
        width_tick = 3 + (index + seed) % 11
        color = pale if index % 9 == 0 else grid
        rectangle(x, y, min(1012, x + width_tick), y + 2, color)

    image_name = f"VMC_VIDEOWALL_DASHBOARD_I3_V{variant + 1:02d}"
    image = bpy.data.images.get(image_name)
    if image:
        bpy.data.images.remove(image)
    image = bpy.data.images.new(image_name, width=width, height=height, alpha=True)
    image.colorspace_settings.name = "sRGB"
    image.pixels.foreach_set(pixels)
    image.update()
    DASHBOARD_TEXTURE_DIR.mkdir(parents=True, exist_ok=True)
    image.filepath_raw = str(DASHBOARD_VARIANT_PATHS[variant])
    image.file_format = "PNG"
    image.save()
    if pack:
        image.pack()
    return image


def make_dashboard_textures() -> bpy.types.Image:
    for variant in range(len(DASHBOARD_VARIANT_PATHS)):
        image = make_dashboard_texture(variant, pack=False)
        bpy.data.images.remove(image)

    command = [
        "montage",
        *[str(path) for path in DASHBOARD_VARIANT_PATHS],
        "-tile",
        f"{DASHBOARD_ATLAS_COLUMNS}x{DASHBOARD_ATLAS_ROWS}",
        "-thumbnail",
        "512x288!",
        "-geometry",
        "512x512+0+0",
        "-background",
        "#000714",
        "-depth",
        "8",
        str(DASHBOARD_ATLAS_PATH),
    ]
    subprocess.run(command, check=True)
    atlas = bpy.data.images.load(str(DASHBOARD_ATLAS_PATH), check_existing=False)
    atlas.name = "VMC_VIDEOWALL_DASHBOARD_I3_ATLAS_2048X1024"
    if (atlas.size[0], atlas.size[1]) != (DASHBOARD_ATLAS_WIDTH, DASHBOARD_ATLAS_HEIGHT):
        raise RuntimeError(f"Unexpected dashboard atlas dimensions: {tuple(atlas.size)}")
    atlas.pack()
    return atlas


def make_screen_material(image: bpy.types.Image) -> bpy.types.Material:
    """Create a readable dielectric display surface with a restrained reflection lobe."""

    material = bpy.data.materials.new("MAT_VIDEOWALL_SCREEN_GLASS")
    material.use_nodes = True
    material.diffuse_color = (0.004, 0.018, 0.055, 1.0)
    material.metallic = 0.0
    material.roughness = 0.29
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    if not bsdf:
        raise RuntimeError("Principled BSDF node unavailable")
    texture = nodes.new("ShaderNodeTexImage")
    texture.name = "VMC_ORIGINAL_DASHBOARD_TEXTURE"
    texture.label = "Original VMC abstract operations dashboard"
    texture.image = image
    texture.interpolation = "Linear"
    texture.extension = "CLIP"
    links.new(texture.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(texture.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.29
    bsdf.inputs["IOR"].default_value = 1.45
    bsdf.inputs["Specular IOR Level"].default_value = 0.34
    bsdf.inputs["Coat Weight"].default_value = 0.06
    bsdf.inputs["Coat Roughness"].default_value = 0.34
    bsdf.inputs["Emission Strength"].default_value = 0.82
    material["vmc_material_class"] = "dielectric emissive display glass"
    material["vmc_iteration"] = 3
    material["vmc_reflection_control"] = "roughness 0.29; coat 0.06; no metallic response"
    return material


def atlas_uv(variant: int, u: float, v: float) -> tuple[float, float]:
    """Map normalized screen UVs into one padded 512x288 atlas tile."""

    column = variant % DASHBOARD_ATLAS_COLUMNS
    row_from_top = variant // DASHBOARD_ATLAS_COLUMNS
    u_min = column * DASHBOARD_ATLAS_CELL_WIDTH / DASHBOARD_ATLAS_WIDTH
    u_max = (column + 1) * DASHBOARD_ATLAS_CELL_WIDTH / DASHBOARD_ATLAS_WIDTH
    content_top_px = row_from_top * DASHBOARD_ATLAS_CELL_HEIGHT + DASHBOARD_ATLAS_VERTICAL_PADDING
    content_bottom_px = content_top_px + DASHBOARD_ATLAS_CONTENT_HEIGHT
    v_min = (DASHBOARD_ATLAS_HEIGHT - content_bottom_px) / DASHBOARD_ATLAS_HEIGHT
    v_max = (DASHBOARD_ATLAS_HEIGHT - content_top_px) / DASHBOARD_ATLAS_HEIGHT
    return (u_min + u * (u_max - u_min), v_min + v * (v_max - v_min))


def project_screen_uv(obj: bpy.types.Object, variant: int = 0) -> None:
    """Project X/Z into a selected atlas tile without altering geometry."""

    uv_layer = obj.data.uv_layers.active or obj.data.uv_layers.new(name="VMC_SCREEN_PLANAR_UV")
    for polygon in obj.data.polygons:
        for loop_index in polygon.loop_indices:
            vertex = obj.data.vertices[obj.data.loops[loop_index].vertex_index].co
            uv_layer.data[loop_index].uv = atlas_uv(
                variant,
                max(0.0, min(1.0, vertex.x / ACTIVE_WIDTH_M + 0.5)),
                max(0.0, min(1.0, vertex.z / ACTIVE_HEIGHT_M + 0.5)),
            )


def rounded_box(
    collection: bpy.types.Collection,
    name: str,
    dimensions: tuple[float, float, float],
    location: tuple[float, float, float],
    material: bpy.types.Material,
    *,
    bevel: float,
    segments: int,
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
    modifier = obj.modifiers.new("MANUFACTURED_EDGE", "BEVEL")
    modifier.width = bevel
    modifier.segments = segments
    modifier.limit_method = "ANGLE"
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    obj.select_set(False)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def mounting_fastener(
    collection: bpy.types.Collection,
    name: str,
    location: tuple[float, float, float],
    material: bpy.types.Material,
) -> bpy.types.Object:
    """Create a shallow wall-anchor head facing the rear inspection view."""

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=24,
        radius=0.013,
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
    modifier = obj.modifiers.new("FASTENER_EDGE", "BEVEL")
    modifier.width = 0.0012
    modifier.segments = 2
    modifier.limit_method = "ANGLE"
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    obj.select_set(False)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def join_by_material(objects: list[bpy.types.Object], name: str) -> bpy.types.Object:
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    objects[0].name = name
    return objects[0]


def object_bounds(objects: list[bpy.types.Object]) -> tuple[Vector, Vector]:
    corners = [obj.matrix_world @ Vector(corner) for obj in objects for corner in obj.bound_box]
    return (
        Vector(tuple(min(corner[axis] for corner in corners) for axis in range(3))),
        Vector(tuple(max(corner[axis] for corner in corners) for axis in range(3))),
    )


def triangle_count(obj: bpy.types.Object) -> int:
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    BLEND_PATH.parent.mkdir(parents=True, exist_ok=True)
    WORKING_GLB.parent.mkdir(parents=True, exist_ok=True)
    reset_scene()

    collection = bpy.data.collections.new(ASSET_ID)
    bpy.context.scene.collection.children.link(collection)
    dashboard_texture = make_dashboard_textures()
    materials = {
        "shell": make_material(
            "MAT_VIDEOWALL_SHELL_BLACK_POLYMER",
            (0.006, 0.008, 0.011, 1.0),
            metallic=0.0,
            roughness=0.34,
            clearcoat=0.2,
        ),
        "screen": make_screen_material(dashboard_texture),
        "rear": make_material(
            "MAT_VIDEOWALL_REAR_MATTE",
            (0.012, 0.015, 0.019, 1.0),
            metallic=0.0,
            roughness=0.62,
        ),
        "metal": make_material(
            "MAT_VIDEOWALL_BRACKET_METAL",
            (0.065, 0.075, 0.085, 1.0),
            metallic=0.72,
            roughness=0.3,
        ),
        "indicator": make_material(
            "MAT_VIDEOWALL_INDICATOR",
            (0.0, 0.16, 0.22, 1.0),
            metallic=0.0,
            roughness=0.28,
            emission=(0.0, 0.55, 0.82, 1.0),
            emission_strength=2.4,
        ),
    }

    casing = rounded_box(
        collection,
        "VIDEOWALL_OUTER_CASING",
        (WIDTH_M, DEPTH_M, HEIGHT_M),
        (0.0, -DEPTH_M / 2, 0.0),
        materials["shell"],
        bevel=0.006,
        segments=4,
    )
    screen = rounded_box(
        collection,
        "VIDEOWALL_ACTIVE_GLASS",
        (ACTIVE_WIDTH_M, 0.0045, ACTIVE_HEIGHT_M),
        (0.0, -DEPTH_M - 0.0015, 0.004),
        materials["screen"],
        bevel=0.003,
        segments=3,
    )
    project_screen_uv(screen)
    rear_panel = rounded_box(
        collection,
        "VIDEOWALL_REAR_SERVICE_PANEL",
        (0.62, 0.012, 0.34),
        (0.0, 0.004, -0.005),
        materials["rear"],
        bevel=0.012,
        segments=3,
    )

    rear_details: list[bpy.types.Object] = []
    for row in (-0.095, -0.065, 0.065, 0.095):
        for column in range(-4, 5):
            rear_details.append(
                rounded_box(
                    collection,
                    f"REAR_VENT_{row:+.3f}_{column:+d}",
                    (0.045, 0.004, 0.006),
                    (column * 0.055, 0.011, row),
                    materials["rear"],
                    bevel=0.0015,
                    segments=2,
                )
            )
    rear_details.extend(
        [
            rounded_box(
                collection,
                "REAR_IO_RECESS",
                (0.18, 0.006, 0.07),
                (0.18, 0.012, -0.115),
                materials["rear"],
                bevel=0.006,
                segments=2,
            ),
            rounded_box(
                collection,
                "REAR_CABLE_GUIDE",
                (0.065, 0.01, 0.11),
                (0.0, 0.013, -0.115),
                materials["rear"],
                bevel=0.005,
                segments=2,
            ),
        ]
    )
    rear = join_by_material([rear_panel, *rear_details], "VIDEOWALL_REAR_AND_VENTS")

    # I3 mount: rear enclosure -> two vertical rails -> top hooks/bottom locks
    # -> wall plate -> four wall fixations.  The screen casing remains untouched.
    bracket_parts = [
        rounded_box(
            collection,
            "WALL_BRACKET_PLATE",
            (0.5, 0.012, 0.24),
            (0.0, 0.04, 0.0),
            materials["metal"],
            bevel=0.005,
            segments=2,
        ),
    ]
    for rail_index, x in enumerate((-0.18, 0.18), start=1):
        bracket_parts.extend(
            [
                rounded_box(
                    collection,
                    f"VESA_RAIL_{rail_index}",
                    (0.045, 0.014, 0.45),
                    (x, 0.018, 0.0),
                    materials["metal"],
                    bevel=0.004,
                    segments=2,
                ),
                rounded_box(
                    collection,
                    f"VESA_TOP_HOOK_BRIDGE_{rail_index}",
                    (0.057, 0.03, 0.028),
                    (x, 0.034, 0.202),
                    materials["metal"],
                    bevel=0.003,
                    segments=2,
                ),
                rounded_box(
                    collection,
                    f"VESA_TOP_HOOK_LIP_{rail_index}",
                    (0.057, 0.012, 0.052),
                    (x, 0.044, 0.184),
                    materials["metal"],
                    bevel=0.003,
                    segments=2,
                ),
                rounded_box(
                    collection,
                    f"VESA_BOTTOM_LOCK_BRIDGE_{rail_index}",
                    (0.057, 0.03, 0.026),
                    (x, 0.034, -0.202),
                    materials["metal"],
                    bevel=0.003,
                    segments=2,
                ),
                rounded_box(
                    collection,
                    f"VESA_INTERFACE_PAD_TOP_{rail_index}",
                    (0.075, 0.008, 0.055),
                    (x, 0.012, 0.135),
                    materials["metal"],
                    bevel=0.003,
                    segments=2,
                ),
                rounded_box(
                    collection,
                    f"VESA_INTERFACE_PAD_BOTTOM_{rail_index}",
                    (0.075, 0.008, 0.055),
                    (x, 0.012, -0.135),
                    materials["metal"],
                    bevel=0.003,
                    segments=2,
                ),
            ]
        )
    for fixation_index, (x, z) in enumerate(
        ((-0.2, -0.078), (-0.2, 0.078), (0.2, -0.078), (0.2, 0.078)),
        start=1,
    ):
        bracket_parts.append(
            mounting_fastener(
                collection,
                f"WALL_FIXATION_{fixation_index}",
                (x, 0.048, z),
                materials["metal"],
            )
        )
    bracket = join_by_material(bracket_parts, "VIDEOWALL_WALL_BRACKET")
    bracket["vmc_mount_type"] = "four-fixation wall plate with dual VESA rails and hooks"
    bracket["vmc_load_path"] = "rear interface pads -> rails -> hooks/locks -> wall plate -> fixations"
    indicator = rounded_box(
        collection,
        "VIDEOWALL_STATUS_INDICATOR",
        (0.025, 0.008, 0.006),
        (WIDTH_M * 0.39, -DEPTH_M - 0.003, -HEIGHT_M * 0.472),
        materials["indicator"],
        bevel=0.002,
        segments=2,
    )

    meshes = [casing, screen, rear, bracket, indicator]
    root = bpy.data.objects.new(ASSET_ID, None)
    collection.objects.link(root)
    root["vmc_units"] = "metres"
    root["vmc_front"] = "+Z glTF / -Y Blender"
    root["vmc_pivot"] = "wall-contact centre"
    root["vmc_status"] = "OFFLINE_VISUAL_GATE"
    root["vmc_license"] = "Original VMC Spatial Studio geometry"
    root["vmc_geometry_revision"] = "I3 casing-preserved / VESA-load-path-revised"
    root["vmc_screen_material_revision"] = "dielectric-dashboard-iteration-3"
    root["vmc_dashboard_variants"] = len(DASHBOARD_VARIANT_PATHS)
    for obj in meshes:
        obj.parent = root
        obj.matrix_parent_inverse = root.matrix_world.inverted()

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
        export_materials="EXPORT",
        export_extras=True,
        export_cameras=False,
        export_lights=False,
        export_animations=False,
        export_shared_accessors=True,
        export_copyright="Original VMC Spatial Studio videowall display asset.",
    )

    minimum, maximum = object_bounds(meshes)
    report = {
        "schemaVersion": 2,
        "assetId": ASSET_ID,
        "status": "OFFLINE_VISUAL_GATE",
        "orientation": {
            "blenderFront": "-Y",
            "gltfFront": "+Z",
            "pivot": "wall-contact centre",
        },
        "dimensionsMetres": {
            "outer": [WIDTH_M, HEIGHT_M, DEPTH_M],
            "active": [ACTIVE_WIDTH_M, ACTIVE_HEIGHT_M],
            "activeAspect": round(ACTIVE_WIDTH_M / ACTIVE_HEIGHT_M, 6),
        },
        "geometry": {
            "triangles": sum(triangle_count(obj) for obj in meshes),
            "meshObjects": len(meshes),
            "estimatedDrawCalls": len(meshes),
            "casingScreenAndFormatPreservedFromI2": True,
            "previousI2Triangles": 5104,
            "i3BracketRevision": "four-fixation plate; two rails; top hooks; bottom locks; interface pads",
            "boundsBlender": {
                "min": [round(value, 6) for value in minimum],
                "max": [round(value, 6) for value in maximum],
                "dimensions": [round(value, 6) for value in (maximum - minimum)],
            },
        },
        "files": {
            "blend": str(BLEND_PATH.relative_to(REPO_ROOT)),
            "blendSha256": sha256(BLEND_PATH),
            "workingGlb": str(WORKING_GLB.relative_to(REPO_ROOT)),
            "workingGlbSha256": sha256(WORKING_GLB),
            "dashboardTexture": str(DASHBOARD_ATLAS_PATH.relative_to(REPO_ROOT)),
            "dashboardTextureSha256": sha256(DASHBOARD_ATLAS_PATH),
            "dashboardPrimaryVariantSource": str(DASHBOARD_TEXTURE_PATH.relative_to(REPO_ROOT)),
            "dashboardPrimaryVariantSourceSha256": sha256(DASHBOARD_TEXTURE_PATH),
            "dashboardVariants": [
                {
                    "path": str(path.relative_to(REPO_ROOT)),
                    "sha256": sha256(path),
                }
                for path in DASHBOARD_VARIANT_PATHS
            ],
        },
        "material": {
            "iteration": 3,
            "classification": "dielectric emissive display glass",
            "shaderPreservedFromI2": True,
            "metallic": 0.0,
            "roughness": 0.29,
            "ior": 1.45,
            "specularIorLevel": 0.34,
            "coatWeight": 0.06,
            "coatRoughness": 0.34,
            "emissionStrength": 0.82,
            "dashboard": {
                "provenance": "Original VMC procedural bitmap; no private or third-party input",
                "dimensionsPx": [1024, 576],
                "aspect": "16:9",
                "coordinatedVariantCount": len(DASHBOARD_VARIANT_PATHS),
                "containsTextOrLogo": False,
                "atlas": {
                    "dimensionsPx": [DASHBOARD_ATLAS_WIDTH, DASHBOARD_ATLAS_HEIGHT],
                    "tileGrid": [DASHBOARD_ATLAS_COLUMNS, DASHBOARD_ATLAS_ROWS],
                    "tileCellPx": [DASHBOARD_ATLAS_CELL_WIDTH, DASHBOARD_ATLAS_CELL_HEIGHT],
                    "dashboardContentPx": [DASHBOARD_ATLAS_CELL_WIDTH, DASHBOARD_ATLAS_CONTENT_HEIGHT],
                    "sharedTexture": True,
                },
            },
        },
        "mount": {
            "wallFixations": 4,
            "verticalRails": 2,
            "topHooks": 2,
            "bottomLocks": 2,
            "loadPathVisible": True,
        },
        "gate": "I3 FINAL: freeze on any score below 4.0 or average below 4.2; no public/runtime/LOD/integration.",
    }
    VALIDATION_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
