"""Build a GCBA-grounded clay silhouette of the tower.

Run from the repository root:

    blender --background --python blender/scripts/build_tower_gcba_silhouette.py

Verified source facts used by this build:
  - GCBA Tejido Urbano feature 1841514 / SMP 98-005L-001 / 142.6 m.
  - GCBA Tejido Urbano feature 1841515 / SMP 98-005L-002 / 159.5 m.
  - Exact projected footprint vertices from the reviewed EPSG:32721 extract.

The opposed crown slopes, uniform 36-level interpretation and six-level garden
void remain DEMO / NO VERIFICADO. This build intentionally contains clay
materials only and no logo, final facade, photo, CAD/BIM or private reference.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

import bmesh
import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
ASSET_ID = "VMC_TOWER_GCBA_SILHOUETTE_01"
CLASSIFICATION = "GCBA SOURCE + DEMO / NO VERIFICADO ADAPTATION"
SOURCE_DATA = (
    REPO_ROOT
    / "references/public/gcba/tejido-urbano-torre-extract-epsg32721.geojson"
)
SOURCE_DATA_SHA256 = "4cde999474319fd7bd1efddaf76c1a8abe3adb52b2bd20b822ac98657b9ae80a"
SOURCE_BLEND = REPO_ROOT / f"blender/source/{ASSET_ID}.blend"
WORKING_GLB = REPO_ROOT / f"blender/exports/{ASSET_ID}.working.glb"
PREVIEW_DIR = REPO_ROOT / "blender/previews"

FEATURE_FACTS = {
    1_841_514: {"smp": "98-005L-001", "height_m": 142.6, "role": "east-lower"},
    1_841_515: {"smp": "98-005L-002", "height_m": 159.5, "role": "west-taller"},
}
FLOOR_COUNT_INTERPRETATION = 36
GARDEN_FEATURE_ID = 1_841_515
GARDEN_START_FLOOR = 26
GARDEN_END_FLOOR = 31
GARDEN_WIDTH_M = 18.0
GARDEN_DEPTH_M = 7.5


@dataclass(frozen=True)
class Footprint:
    feature_id: int
    smp: str
    height_m: float
    role: str
    points: tuple[tuple[float, float], ...]


def ensure_output_directories() -> None:
    for directory in (SOURCE_BLEND.parent, WORKING_GLB.parent, PREVIEW_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(1_048_576):
            digest.update(chunk)
    return digest.hexdigest()


def clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for data_collection in (
        bpy.data.meshes,
        bpy.data.curves,
        bpy.data.materials,
        bpy.data.cameras,
        bpy.data.lights,
    ):
        for item in list(data_collection):
            if item.users == 0:
                data_collection.remove(item)


def signed_area(points: Sequence[tuple[float, float]]) -> float:
    return 0.5 * sum(
        start[0] * end[1] - end[0] * start[1]
        for start, end in zip(points, (*points[1:], points[0]), strict=True)
    )


def polygon_centroid(points: Sequence[tuple[float, float]]) -> tuple[float, float]:
    area_factor = sum(
        start[0] * end[1] - end[0] * start[1]
        for start, end in zip(points, (*points[1:], points[0]), strict=True)
    )
    if abs(area_factor) < 1e-9:
        return (
            sum(point[0] for point in points) / len(points),
            sum(point[1] for point in points) / len(points),
        )
    centroid_x = 0.0
    centroid_y = 0.0
    for start, end in zip(points, (*points[1:], points[0]), strict=True):
        cross = start[0] * end[1] - end[0] * start[1]
        centroid_x += (start[0] + end[0]) * cross
        centroid_y += (start[1] + end[1]) * cross
    return centroid_x / (3 * area_factor), centroid_y / (3 * area_factor)


def load_footprints() -> tuple[list[Footprint], tuple[float, float]]:
    actual_hash = sha256(SOURCE_DATA)
    if actual_hash != SOURCE_DATA_SHA256:
        raise ValueError(
            f"GCBA extract hash mismatch: expected {SOURCE_DATA_SHA256}, received {actual_hash}"
        )
    payload = json.loads(SOURCE_DATA.read_text(encoding="utf-8"))
    if payload.get("crs", {}).get("properties", {}).get("name") != "EPSG:32721":
        raise ValueError("The GCBA extract must remain in EPSG:32721")
    origin_data = payload.get("vmc_local_origin", {})
    origin = (
        float(origin_data["easting_m"]),
        float(origin_data["northing_m"]),
    )

    footprints: list[Footprint] = []
    for feature in payload.get("features", []):
        feature_id = int(feature["id"])
        if feature_id not in FEATURE_FACTS:
            continue
        facts = FEATURE_FACTS[feature_id]
        properties = feature["properties"]
        if properties["smp"] != facts["smp"]:
            raise ValueError(f"SMP mismatch for GCBA feature {feature_id}")
        if not math.isclose(float(properties["height_m"]), facts["height_m"], abs_tol=1e-6):
            raise ValueError(f"Height mismatch for GCBA feature {feature_id}")
        geometry = feature["geometry"]
        if geometry["type"] != "Polygon" or len(geometry["coordinates"]) != 1:
            raise ValueError(f"GCBA feature {feature_id} must remain one polygon ring")
        source_ring = geometry["coordinates"][0]
        if source_ring[0] != source_ring[-1]:
            raise ValueError(f"GCBA feature {feature_id} ring is not closed")
        points = [
            (float(point[0]) - origin[0], float(point[1]) - origin[1])
            for point in source_ring[:-1]
        ]
        if signed_area(points) < 0:
            points.reverse()
        footprints.append(
            Footprint(
                feature_id=feature_id,
                smp=facts["smp"],
                height_m=facts["height_m"],
                role=facts["role"],
                points=tuple(points),
            )
        )

    if {footprint.feature_id for footprint in footprints} != set(FEATURE_FACTS):
        raise ValueError("The GCBA extract must contain exactly the two reviewed features")
    return sorted(footprints, key=lambda item: item.feature_id), origin


def make_clay_material(
    name: str,
    color: tuple[float, float, float, float],
    roughness: float,
) -> bpy.types.Material:
    material = bpy.data.materials.new(name=name)
    material.use_nodes = True
    material.diffuse_color = color
    material.metallic = 0.0
    material.roughness = roughness
    principled = material.node_tree.nodes.get("Principled BSDF")
    if principled:
        principled.inputs["Base Color"].default_value = color
        principled.inputs["Metallic"].default_value = 0.0
        principled.inputs["Roughness"].default_value = roughness
    return material


def build_materials() -> dict[str, bpy.types.Material]:
    return {
        "east": make_clay_material("MAT_GCBA_CLAY_EAST", (0.55, 0.58, 0.58, 1), 0.68),
        "west": make_clay_material("MAT_GCBA_CLAY_WEST", (0.43, 0.47, 0.48, 1), 0.7),
        "garden": make_clay_material(
            "MAT_GCBA_CLAY_GARDEN", (0.16, 0.19, 0.18, 1), 0.82
        ),
        "ground": make_clay_material(
            "MAT_GCBA_CLAY_GROUND", (0.09, 0.105, 0.105, 1), 0.9
        ),
    }


def mesh_object(
    name: str,
    vertices: Sequence[tuple[float, float, float]],
    faces: Sequence[Sequence[int]],
    material: bpy.types.Material,
    parent: bpy.types.Object,
    *,
    surface: str,
    feature: Footprint | None = None,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(f"{name}_MESH")
    mesh.from_pydata(vertices, [], faces)
    mesh.validate(verbose=False)
    mesh.update(calc_edges=True)
    object_ = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(object_)
    object_.data.materials.append(material)
    object_.parent = parent
    object_["vmc_surface"] = surface
    object_["classification"] = CLASSIFICATION
    if feature:
        object_["gcba_feature_id"] = feature.feature_id
        object_["gcba_smp"] = feature.smp
        object_["gcba_official_height_m"] = feature.height_m
        object_["vmc_role"] = feature.role
    for polygon in mesh.polygons:
        polygon.use_smooth = False
    return object_


def prism_geometry(
    footprint: Sequence[tuple[float, float]], bottom: float, top: float
) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]]]:
    count = len(footprint)
    vertices = [(x, y, bottom) for x, y in footprint]
    vertices.extend((x, y, top) for x, y in footprint)
    faces: list[tuple[int, ...]] = [tuple(reversed(range(count))), tuple(range(count, count * 2))]
    for index in range(count):
        next_index = (index + 1) % count
        faces.append((index, next_index, count + next_index, count + index))
    return vertices, faces


def crown_geometry(
    footprint: Sequence[tuple[float, float]],
    bottom: float,
    low_top: float,
    high_top: float,
    *,
    high_at_positive_easting: bool,
) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]]]:
    minimum_x = min(point[0] for point in footprint)
    span_x = max(max(point[0] for point in footprint) - minimum_x, 0.001)
    top_heights: list[float] = []
    for x, _ in footprint:
        progress = (x - minimum_x) / span_x
        if not high_at_positive_easting:
            progress = 1.0 - progress
        top_heights.append(low_top + (high_top - low_top) * progress)

    count = len(footprint)
    vertices = [(x, y, bottom) for x, y in footprint]
    vertices.extend(
        (x, y, height)
        for (x, y), height in zip(footprint, top_heights, strict=True)
    )
    faces: list[tuple[int, ...]] = [tuple(reversed(range(count))), tuple(range(count, count * 2))]
    for index in range(count):
        next_index = (index + 1) % count
        faces.append((index, next_index, count + next_index, count + index))
    return vertices, faces


def apply_all_transforms(object_: bpy.types.Object) -> None:
    bpy.context.view_layer.objects.active = object_
    object_.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    object_.select_set(False)


def add_box(
    name: str,
    center: tuple[float, float, float],
    dimensions: tuple[float, float, float],
    yaw: float,
    material: bpy.types.Material,
    parent: bpy.types.Object,
    surface: str,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    object_ = bpy.context.active_object
    object_.name = name
    object_.dimensions = dimensions
    bpy.context.view_layer.objects.active = object_
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    object_.rotation_euler.z = yaw
    apply_all_transforms(object_)
    object_.data.materials.append(material)
    object_.parent = parent
    object_["vmc_surface"] = surface
    object_["classification"] = CLASSIFICATION
    return object_


def garden_frame(footprint: Footprint) -> dict[str, object]:
    centroid = polygon_centroid(footprint.points)
    facade_anchor = min(footprint.points, key=lambda point: point[0])
    outward = Vector((facade_anchor[0] - centroid[0], facade_anchor[1] - centroid[1]))
    outward.normalize()
    tangent = Vector((outward.y, -outward.x))
    yaw = math.atan2(tangent.y, tangent.x)
    floor_height = footprint.height_m / FLOOR_COUNT_INTERPRETATION
    bottom = floor_height * (GARDEN_START_FLOOR - 1)
    top = floor_height * GARDEN_END_FLOOR
    center_plan = Vector(facade_anchor) + outward * (1.0 - GARDEN_DEPTH_M / 2)
    return {
        "anchor": facade_anchor,
        "outward": outward,
        "yaw": yaw,
        "bottom": bottom,
        "top": top,
        "center": (center_plan.x, center_plan.y, (bottom + top) / 2),
    }


def cut_garden_void(
    mass: bpy.types.Object,
    footprint: Footprint,
    root: bpy.types.Object,
    material: bpy.types.Material,
) -> list[bpy.types.Object]:
    frame = garden_frame(footprint)
    cutter = add_box(
        "VMC_BUILD_ONLY_GARDEN_CUTTER",
        frame["center"],
        (GARDEN_WIDTH_M, GARDEN_DEPTH_M, float(frame["top"]) - float(frame["bottom"]) + 0.2),
        float(frame["yaw"]),
        material,
        root,
        "build-only",
    )
    bpy.context.view_layer.objects.active = mass
    modifier = mass.modifiers.new(name="VMC_GCBA_SIX_LEVEL_GARDEN_VOID", type="BOOLEAN")
    modifier.operation = "DIFFERENCE"
    modifier.solver = "EXACT"
    modifier.object = cutter
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    bpy.data.objects.remove(cutter, do_unlink=True)
    normal_mesh = bmesh.new()
    normal_mesh.from_mesh(mass.data)
    bmesh.ops.recalc_face_normals(normal_mesh, faces=normal_mesh.faces)
    normal_mesh.to_mesh(mass.data)
    normal_mesh.free()
    mass.data.materials.append(material)
    garden_bottom = float(frame["bottom"])
    garden_top = float(frame["top"])
    for polygon in mass.data.polygons:
        polygon.use_smooth = False
        elevations = [mass.data.vertices[index].co.z for index in polygon.vertices]
        if min(elevations) >= garden_bottom - 0.3 and max(elevations) <= garden_top + 0.3:
            polygon.material_index = 1
    while mass.data.uv_layers:
        mass.data.uv_layers.remove(mass.data.uv_layers[0])
    mass.data.update(calc_edges=True)
    mass["garden_void_real_boolean"] = True
    mass["garden_floor_start_demo"] = GARDEN_START_FLOOR
    mass["garden_floor_end_demo"] = GARDEN_END_FLOOR
    mass["garden_level_count_demo"] = 6
    mass["garden_bottom_m_demo"] = float(frame["bottom"])
    mass["garden_top_m_demo"] = float(frame["top"])

    anchor = bpy.data.objects.new("ANCHOR_GCBA_GARDEN_VOID_26_31_DEMO", None)
    anchor.empty_display_type = "CUBE"
    anchor.empty_display_size = 1.5
    anchor.location = frame["center"]
    anchor.rotation_euler.z = float(frame["yaw"])
    anchor.parent = root
    anchor["classification"] = CLASSIFICATION
    anchor["level_count_demo"] = 6
    anchor["width_m_demo"] = GARDEN_WIDTH_M
    anchor["depth_m_demo"] = GARDEN_DEPTH_M
    bpy.context.scene.collection.objects.link(anchor)
    return [anchor]


def build_asset(
    footprints: Sequence[Footprint],
    origin: tuple[float, float],
    materials: dict[str, bpy.types.Material],
) -> tuple[bpy.types.Object, list[bpy.types.Object]]:
    root = bpy.data.objects.new(ASSET_ID, None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 2.0
    bpy.context.scene.collection.objects.link(root)
    root["asset_id"] = ASSET_ID
    root["classification"] = CLASSIFICATION
    root["source_dataset"] = "GCBA Tejido Urbano"
    root["source_crs"] = "EPSG:4326"
    root["projected_crs"] = "EPSG:32721"
    root["local_origin_easting_m"] = origin[0]
    root["local_origin_northing_m"] = origin[1]
    root["source_extract_sha256"] = SOURCE_DATA_SHA256
    root["license"] = "CC-BY-2.5-AR"
    root["license_url"] = "https://creativecommons.org/licenses/by/2.5/ar/"
    root["no_gcba_endorsement"] = True
    root["no_logo_embedded"] = True

    objects: list[bpy.types.Object] = [root]
    for footprint in footprints:
        crown_depth = 10.0 if footprint.feature_id == 1_841_514 else 12.0
        crown_base = footprint.height_m - crown_depth
        material = materials["east" if footprint.feature_id == 1_841_514 else "west"]
        vertices, faces = prism_geometry(footprint.points, 0.0, crown_base)
        mass = mesh_object(
            f"VMC_TOWER_GCBA_PART_{footprint.feature_id}_MASS",
            vertices,
            faces,
            material,
            root,
            surface="gcba-footprint-extrusion",
            feature=footprint,
        )
        objects.append(mass)

        if footprint.feature_id == GARDEN_FEATURE_ID:
            objects.extend(cut_garden_void(mass, footprint, root, materials["garden"]))

        vertices, faces = crown_geometry(
            footprint.points,
            crown_base,
            crown_base + 0.8,
            footprint.height_m,
            high_at_positive_easting=footprint.feature_id == 1_841_514,
        )
        crown = mesh_object(
            f"VMC_TOWER_GCBA_PART_{footprint.feature_id}_OPPOSED_CROWN_DEMO",
            vertices,
            faces,
            material,
            root,
            surface="opposed-crown-demo",
            feature=footprint,
        )
        objects.append(crown)

    origin_anchor = bpy.data.objects.new("ANCHOR_GCBA_LOCAL_ORIGIN", None)
    origin_anchor.empty_display_type = "ARROWS"
    origin_anchor.empty_display_size = 3.0
    origin_anchor.parent = root
    origin_anchor["classification"] = CLASSIFICATION
    bpy.context.scene.collection.objects.link(origin_anchor)
    objects.append(origin_anchor)
    return root, objects


def select_asset_objects(objects: Iterable[bpy.types.Object]) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    selected = list(objects)
    for object_ in selected:
        object_.select_set(True)
    if selected:
        bpy.context.view_layer.objects.active = selected[0]


def export_working_glb(objects: Sequence[bpy.types.Object]) -> None:
    select_asset_objects(objects)
    bpy.ops.export_scene.gltf(
        filepath=str(WORKING_GLB),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_normals=True,
        export_materials="EXPORT",
        export_extras=True,
        export_cameras=False,
        export_lights=False,
    )


def point_at(object_: bpy.types.Object, target: tuple[float, float, float]) -> None:
    direction = Vector(target) - object_.location
    object_.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def configure_preview_scene(materials: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    scene = bpy.context.scene
    try:
        scene.render.engine = "BLENDER_EEVEE"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 1400
    scene.render.resolution_y = 1000
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = False
    scene.render.use_border = False
    scene.render.use_crop_to_border = False
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.15

    bpy.ops.mesh.primitive_plane_add(size=560, location=(0, 0, -0.3))
    ground = bpy.context.active_object
    ground.name = "PREVIEW_GROUND_NOT_EXPORTED"
    ground.data.materials.append(materials["ground"])

    bpy.ops.object.camera_add(location=(-220, -205, 112))
    camera = bpy.context.active_object
    camera.name = "PREVIEW_CAMERA_FIXED_NOT_EXPORTED"
    camera.data.clip_start = 0.1
    camera.data.clip_end = 1_200
    camera.data.lens = 52
    camera.data.sensor_width = 36
    camera.data.dof.use_dof = False
    point_at(camera, (0, 0, 75))
    scene.camera = camera

    bpy.ops.object.light_add(type="SUN", location=(-120, -160, 240))
    sun = bpy.context.active_object
    sun.name = "PREVIEW_SUN_FIXED_NOT_EXPORTED"
    sun.data.energy = 2.4
    sun.data.angle = math.radians(5)
    sun.rotation_euler = (math.radians(24), math.radians(-18), math.radians(-32))

    bpy.ops.object.light_add(type="AREA", location=(130, -120, 170))
    fill = bpy.context.active_object
    fill.name = "PREVIEW_FILL_FIXED_NOT_EXPORTED"
    fill.data.energy = 1_200
    fill.data.shape = "DISK"
    fill.data.size = 95
    point_at(fill, (0, 0, 72))

    bpy.ops.object.light_add(type="AREA", location=(-150, 120, 135))
    rim = bpy.context.active_object
    rim.name = "PREVIEW_RIM_FIXED_NOT_EXPORTED"
    rim.data.energy = 1_000
    rim.data.size = 80
    point_at(rim, (0, 0, 90))

    world = scene.world or bpy.data.worlds.new("VMC_GCBA_CLAY_WORLD")
    scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    if background:
        background.inputs["Color"].default_value = (0.32, 0.37, 0.39, 1)
        background.inputs["Strength"].default_value = 0.45
    return {"camera": camera, "ground": ground, "sun": sun, "fill": fill, "rim": rim}


def render_previews(
    rig: dict[str, bpy.types.Object], footprints: Sequence[Footprint]
) -> None:
    scene = bpy.context.scene
    camera = rig["camera"]
    garden_footprint = next(
        footprint
        for footprint in footprints
        if footprint.feature_id == GARDEN_FEATURE_ID
    )
    frame = garden_frame(garden_footprint)
    outward = frame["outward"]
    centroid = polygon_centroid(garden_footprint.points)
    city_camera = (
        centroid[0] + outward.x * 300,
        centroid[1] + outward.y * 300,
        80.0,
    )
    elevation_target = (centroid[0], centroid[1], 80.0)
    views = (
        (
            "CLAY_ORTHO_CITY",
            "ORTHO",
            city_camera,
            elevation_target,
            290.0,
            52.0,
        ),
        (
            "CLAY_ORTHO_RIVER",
            "ORTHO",
            (230.0, 190.0, 112.0),
            (0.0, 0.0, 76.0),
            290.0,
            52.0,
        ),
        (
            "CLAY_PERSPECTIVE",
            "PERSP",
            (270.0, -300.0, 138.0),
            (0.0, 0.0, 75.0),
            205.0,
            50.0,
        ),
    )
    for label, camera_type, location, target, ortho_scale, lens in views:
        diagnostic_shadow = label != "CLAY_ORTHO_CITY"
        for light_name in ("sun", "fill", "rim"):
            rig[light_name].data.use_shadow = diagnostic_shadow
        camera.data.type = camera_type
        camera.data.ortho_scale = ortho_scale
        camera.data.lens = lens
        camera.location = location
        point_at(camera, target)
        scene.render.filepath = str(PREVIEW_DIR / f"{ASSET_ID}_{label}.png")
        bpy.ops.render.render(write_still=True)


def validate_geometry(footprints: Sequence[Footprint], objects: Sequence[bpy.types.Object]) -> None:
    bpy.context.view_layer.update()
    for footprint in footprints:
        relevant = [
            object_
            for object_ in objects
            if object_.get("gcba_feature_id") == footprint.feature_id
        ]
        maximum_z = max(
            (object_.matrix_world @ Vector(corner)).z
            for object_ in relevant
            for corner in object_.bound_box
        )
        if not math.isclose(maximum_z, footprint.height_m, abs_tol=1e-5):
            raise ValueError(
                f"Feature {footprint.feature_id} max Z {maximum_z} != {footprint.height_m} m"
            )

    garden_mass = bpy.data.objects.get(
        f"VMC_TOWER_GCBA_PART_{GARDEN_FEATURE_ID}_MASS"
    )
    if not garden_mass or "VMC_GCBA_SIX_LEVEL_GARDEN_VOID" in garden_mass.modifiers:
        raise ValueError("The garden void boolean was not applied to the taller mass")
    if garden_mass.get("garden_level_count_demo") != 6:
        raise ValueError("The real garden void must retain its six-level interpretation")
    if not bpy.data.objects.get("ANCHOR_GCBA_GARDEN_VOID_26_31_DEMO"):
        raise ValueError("The garden void semantic anchor is missing")


def configure_scene_metadata(origin: tuple[float, float]) -> None:
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene["asset_id"] = ASSET_ID
    scene["classification"] = CLASSIFICATION
    scene["source_script"] = str(SCRIPT_PATH.relative_to(REPO_ROOT))
    scene["source_extract"] = str(SOURCE_DATA.relative_to(REPO_ROOT))
    scene["source_extract_sha256"] = SOURCE_DATA_SHA256
    scene["source_dataset"] = "GCBA Tejido Urbano"
    scene["source_license"] = "CC-BY-2.5-AR"
    scene["source_license_url"] = "https://creativecommons.org/licenses/by/2.5/ar/"
    scene["projected_crs"] = "EPSG:32721"
    scene["local_origin_easting_m"] = origin[0]
    scene["local_origin_northing_m"] = origin[1]
    scene["no_logo_embedded"] = True
    scene["no_gcba_endorsement"] = True


def main() -> None:
    ensure_output_directories()
    clear_scene()
    footprints, origin = load_footprints()
    configure_scene_metadata(origin)
    materials = build_materials()
    _, objects = build_asset(footprints, origin, materials)
    validate_geometry(footprints, objects)
    export_working_glb(objects)
    rig = configure_preview_scene(materials)
    render_previews(rig, footprints)
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE_BLEND), compress=True)
    print(f"VMC GCBA source: {SOURCE_BLEND}")
    print(f"VMC GCBA working GLB: {WORKING_GLB}")
    print("VMC GCBA silhouette complete; WebGL integration requires visual review.")


if __name__ == "__main__":
    main()
