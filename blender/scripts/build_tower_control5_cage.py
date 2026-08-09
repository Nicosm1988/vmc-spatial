"""Build the isolated Control5 single-envelope cage study.

Run from the repository root::

    blender --background --python blender/scripts/build_tower_control5_cage.py

This script creates only the camera-matched outer cage and its connected crown
patches.  It deliberately does *not* build the winter-garden cavity, decks,
base, pergola, facade modulation, PBR materials, GLB or runtime integration.
The four garden landmarks are non-rendering empties for a later reviewed pass.

The public GCBA extract supplies centroid, union envelope and official heights.
The compact D/urban silhouette is an original ``DEMO / NO VERIFICADO`` cage.
No private image, blocked geometry, logo or image texture is read or embedded.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

import bmesh
import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
ASSET_ID = "VMC_TOWER_CONTROL5_CAGE_01"
CLASSIFICATION = "CONTROL 5 CAGE 01 / GCBA DATUM + DEMO / NO VERIFICADO"
SOURCE_BLEND = REPO_ROOT / f"blender/source/{ASSET_ID}.blend"
PREVIEW_DIR = REPO_ROOT / "blender/previews"
VALIDATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_validation.json"
DATUM_PATH = (
    REPO_ROOT
    / "references/public/gcba/tejido-urbano-torre-extract-epsg32721.geojson"
)
PUBLIC_REFERENCE_NOTICE = (
    REPO_ROOT / "references/public/torre-ypf/control4/ATTRIBUTION.md"
)

CITY_ID = 1_841_515
RIVER_ID = 1_841_514
CITY_HEIGHT_M = 159.5
RIVER_HEIGHT_M = 142.6
CITY_SEAM_HEIGHT_M = 145.2
RIVER_SEAM_HEIGHT_M = 134.8
COMMON_CAGE_TOP_M = 132.0
LOBBY_DATUM_M = 8.1
RIVER_CHORD_M = 37.6
RIVER_SAGITTA_M = 2.0
GARDEN_BOTTOM_M = 115.9
GARDEN_TOP_M = 139.6666666667
GARDEN_WIDTH_RATIO = 0.54
SOURCE_URL = "https://data.buenosaires.gob.ar/es/dataset/tejido-urbano"
SOURCE_LICENSE = "CC-BY-2.5-AR"
SOURCE_ATTRIBUTION = (
    "Geometría base de posición, envelope y alturas derivada de Tejido Urbano, "
    "GCBA, CC BY 2.5 AR. Control5 es una adaptación DEMO no verificada."
)

QA_CAMERA_SPECS = {
    "C4_CITY": ((-543.2, -31.3, 36.0), (31.0, 19.8, 20.0), 28.0),
    "C4_RIVER": ((541.4, -31.3, 4.1), (31.0, 19.8, 20.0), 28.0),
    "C4_OBLIQUE": ((-311.9, -50.4, -322.9), (31.0, 16.6, 20.0), 32.0),
    "C4_ELEVATED": ((-367.8, 139.4, 339.0), (31.0, 24.5, 20.0), 30.0),
}

FACE_SET_MATERIALS = {
    "BOTTOM_CAP": 0,
    "CITY_FACADE": 0,
    "RIVER_FACADE": 1,
    "CITY_ROOF": 2,
    "RIVER_ROOF": 3,
    "CROWN_RISER": 4,
}


@dataclass(frozen=True)
class Datum:
    feature_id: int
    smp: str
    height_m: float
    points: tuple[tuple[float, float], ...]
    centroid: tuple[float, float]
    bbox: tuple[float, float, float, float]


@dataclass(frozen=True)
class CageSection:
    z: float
    scale_x: float
    scale_y: float
    shift_x: float
    shift_y: float


CAGE_SECTIONS = (
    CageSection(0.35, 0.994, 0.996, -0.04, 0.00),
    CageSection(LOBBY_DATUM_M, 1.000, 1.000, 0.00, 0.00),
    CageSection(32.0, 1.003, 1.002, 0.05, -0.02),
    CageSection(64.0, 1.007, 1.003, 0.12, -0.04),
    CageSection(96.0, 1.011, 1.005, 0.22, -0.05),
    CageSection(GARDEN_BOTTOM_M, 1.014, 1.007, 0.30, -0.06),
    CageSection(COMMON_CAGE_TOP_M, 1.017, 1.009, 0.38, -0.07),
)


class MeshBuilder:
    def __init__(self) -> None:
        self.vertices: list[tuple[float, float, float]] = []
        self.faces: list[tuple[int, ...]] = []
        self.material_indices: list[int] = []
        self.face_sets: list[str] = []

    def add_vertex(self, point: tuple[float, float, float]) -> int:
        index = len(self.vertices)
        self.vertices.append(point)
        return index

    def add_face(self, indices: Sequence[int], face_set: str) -> None:
        if len(indices) < 3:
            raise ValueError(f"Face {face_set} requires at least three vertices")
        self.faces.append(tuple(indices))
        self.material_indices.append(FACE_SET_MATERIALS[face_set])
        self.face_sets.append(face_set)

    def add_tessellated_patch(self, indices: Sequence[int], face_set: str) -> None:
        """Ear-clip a convex/coplanar patch while retaining collinear landmarks.

        Unlike a center fan, this introduces no roof apex.  Collinear chord
        vertices stay on the boundary and are consumed only after the outer
        non-collinear ears, so every authored perimeter edge remains manifold.
        """
        remaining = list(indices)
        coordinates_2d = {
            index: self.vertices[index][:2]
            for index in indices
        }
        area = polygon_area([coordinates_2d[index] for index in remaining])
        orientation = 1.0 if area > 0.0 else -1.0
        while len(remaining) > 3:
            clipped = False
            for position, current in enumerate(remaining):
                previous = remaining[position - 1]
                following = remaining[(position + 1) % len(remaining)]
                px, py = coordinates_2d[previous]
                cx, cy = coordinates_2d[current]
                fx, fy = coordinates_2d[following]
                cross = (cx - px) * (fy - cy) - (cy - py) * (fx - cx)
                if orientation * cross <= 1e-9:
                    continue
                self.add_face((previous, current, following), face_set)
                del remaining[position]
                clipped = True
                break
            if not clipped:
                raise ValueError(f"Patch ear clipping stalled for {face_set}")
        px, py = coordinates_2d[remaining[0]]
        cx, cy = coordinates_2d[remaining[1]]
        fx, fy = coordinates_2d[remaining[2]]
        final_cross = (cx - px) * (fy - cy) - (cy - py) * (fx - cx)
        if abs(final_cross) <= 1e-9:
            raise ValueError(f"Patch final triangle degenerate for {face_set}")
        self.add_face(tuple(remaining), face_set)


def polygon_area(points: Sequence[tuple[float, float]]) -> float:
    return 0.5 * sum(
        x0 * y1 - x1 * y0
        for (x0, y0), (x1, y1) in zip(
            points, (*points[1:], points[0]), strict=True
        )
    )


def polygon_centroid(points: Sequence[tuple[float, float]]) -> tuple[float, float]:
    area_twice = 2.0 * polygon_area(points)
    if abs(area_twice) < 1e-8:
        return (
            sum(point[0] for point in points) / len(points),
            sum(point[1] for point in points) / len(points),
        )
    x_sum = 0.0
    y_sum = 0.0
    for (x0, y0), (x1, y1) in zip(
        points, (*points[1:], points[0]), strict=True
    ):
        cross = x0 * y1 - x1 * y0
        x_sum += (x0 + x1) * cross
        y_sum += (y0 + y1) * cross
    return x_sum / (3.0 * area_twice), y_sum / (3.0 * area_twice)


def load_datums() -> tuple[dict[int, Datum], dict[str, object], str]:
    raw = DATUM_PATH.read_bytes()
    payload = json.loads(raw.decode("utf-8"))
    if payload.get("crs", {}).get("properties", {}).get("name") != "EPSG:32721":
        raise ValueError("Control5 requires the reviewed EPSG:32721 GCBA extract")
    origin = payload["vmc_local_origin"]
    origin_x = float(origin["easting_m"])
    origin_y = float(origin["northing_m"])
    datums: dict[int, Datum] = {}
    for feature in payload["features"]:
        feature_id = int(feature["id"])
        raw_points = feature["geometry"]["coordinates"][0]
        if raw_points[0] == raw_points[-1]:
            raw_points = raw_points[:-1]
        points = tuple(
            (float(x) - origin_x, float(y) - origin_y) for x, y in raw_points
        )
        datums[feature_id] = Datum(
            feature_id=feature_id,
            smp=str(feature["properties"]["smp"]),
            height_m=float(feature["properties"]["height_m"]),
            points=points,
            centroid=polygon_centroid(points),
            bbox=(
                min(point[0] for point in points),
                min(point[1] for point in points),
                max(point[0] for point in points),
                max(point[1] for point in points),
            ),
        )
    if set(datums) != {CITY_ID, RIVER_ID}:
        raise ValueError("Control5 datum feature set changed")
    if not math.isclose(datums[CITY_ID].height_m, CITY_HEIGHT_M, abs_tol=1e-6):
        raise ValueError("CITY official height datum changed")
    if not math.isclose(datums[RIVER_ID].height_m, RIVER_HEIGHT_M, abs_tol=1e-6):
        raise ValueError("RIVER official height datum changed")
    return datums, payload, hashlib.sha256(raw).hexdigest()


def union_camera_seed(datums: dict[int, Datum]) -> tuple[tuple[float, float], ...]:
    """Return one compact 32-vertex urban-to-river exterior loop.

    The loop retains the combined GCBA X/Y envelope and the reviewed public
    RIVER chord/sagitta.  Intermediate shoulder points are camera-matched cage
    landmarks, not survey claims.
    """
    city = datums[CITY_ID]
    river = datums[RIVER_ID]
    urban_x = city.bbox[0]
    urban_bottom = city.bbox[1]
    urban_top = city.bbox[3]
    bow_maximum_x = river.bbox[2]
    bow_chord_x = bow_maximum_x - RIVER_SAGITTA_M
    bow_center_y = river.centroid[1]
    half_chord = RIVER_CHORD_M / 2.0
    union_bottom = min(city.bbox[1], river.bbox[1])
    union_top = max(city.bbox[3], river.bbox[3])

    points: list[tuple[float, float]] = [
        (urban_x, urban_bottom),
        (-22.0, union_bottom * 0.945),
        (-12.0, union_bottom * 0.988),
        (0.0, union_bottom),
        (12.0, union_bottom * 0.978),
        (21.0, bow_center_y - half_chord - 3.9),
    ]
    for sample in range(13):
        progress = sample / 12.0
        y = bow_center_y - half_chord + RIVER_CHORD_M * progress
        normalized_y = (y - bow_center_y) / half_chord
        x = bow_chord_x + RIVER_SAGITTA_M * (1.0 - normalized_y * normalized_y)
        points.append((x, y))
    points.extend(
        (
            (21.0, bow_center_y + half_chord + 2.0),
            (12.0, union_top * 0.985),
            (0.0, union_top),
            (-12.0, union_top * 0.985),
            (-22.0, union_top * 0.945),
            (urban_x, urban_top),
        )
    )
    urban_center_y = (urban_bottom + urban_top) / 2.0
    urban_width = urban_top - urban_bottom
    aperture_half = urban_width * GARDEN_WIDTH_RATIO / 2.0
    points.extend(
        (
            (urban_x, urban_center_y + urban_width * 0.375),
            (urban_x, urban_center_y + aperture_half),
            (urban_x, urban_center_y + aperture_half / 2.0),
            (urban_x, urban_center_y),
            (urban_x, urban_center_y - aperture_half / 2.0),
            (urban_x, urban_center_y - aperture_half),
            (urban_x, urban_center_y - urban_width * 0.375),
        )
    )
    if len(points) != 32:
        raise ValueError(f"Control5 seed must contain 32 vertices, got {len(points)}")
    if polygon_area(points) < 0.0:
        raise ValueError("Control5 semantic vertex ordering unexpectedly reversed")
    return tuple(points)


def transform_seed(
    seed: Sequence[tuple[float, float]], section: CageSection
) -> tuple[tuple[float, float], ...]:
    center = polygon_centroid(seed)
    return tuple(
        (
            center[0] + section.shift_x + (x - center[0]) * section.scale_x,
            center[1] + section.shift_y + (y - center[1]) * section.scale_y,
        )
        for x, y in seed
    )


def city_roof_height(x: float, minimum_x: float, seam_x: float) -> float:
    progress = (seam_x - x) / max(seam_x - minimum_x, 1e-8)
    return CITY_SEAM_HEIGHT_M + (CITY_HEIGHT_M - CITY_SEAM_HEIGHT_M) * progress


def river_roof_height(x: float, seam_x: float, maximum_x: float) -> float:
    progress = (x - seam_x) / max(maximum_x - seam_x, 1e-8)
    return RIVER_SEAM_HEIGHT_M + (RIVER_HEIGHT_M - RIVER_SEAM_HEIGHT_M) * progress


def build_envelope(
    datums: dict[int, Datum], parent: bpy.types.Object
) -> tuple[bpy.types.Object, MeshBuilder, dict[str, object]]:
    seed = union_camera_seed(datums)
    profiles = tuple(transform_seed(seed, section) for section in CAGE_SECTIONS)
    builder = MeshBuilder()
    rings: list[list[int]] = []
    for section, profile in zip(CAGE_SECTIONS, profiles, strict=True):
        rings.append(
            [
                builder.add_vertex((x, y, section.z))
                for x, y in profile
            ]
        )

    builder.add_tessellated_patch(tuple(reversed(rings[0])), "BOTTOM_CAP")
    for lower_ring, upper_ring in zip(rings, rings[1:]):
        for index in range(len(seed)):
            following = (index + 1) % len(seed)
            face_set = "RIVER_FACADE" if 3 <= index <= 20 else "CITY_FACADE"
            builder.add_face(
                (
                    lower_ring[index],
                    lower_ring[following],
                    upper_ring[following],
                    upper_ring[index],
                ),
                face_set,
            )

    common_ring = rings[-1]
    top_plan = profiles[-1]
    lower_seam_index = 3
    upper_seam_index = 21
    seam_x = (top_plan[lower_seam_index][0] + top_plan[upper_seam_index][0]) / 2.0
    minimum_x = min(point[0] for point in top_plan)
    maximum_x = max(point[0] for point in top_plan)
    city_path = [*range(upper_seam_index, len(seed)), *range(0, lower_seam_index + 1)]
    river_path = list(range(lower_seam_index, upper_seam_index + 1))

    city_top: dict[int, int] = {}
    for index in city_path:
        x, y = top_plan[index]
        city_top[index] = builder.add_vertex(
            (x, y, city_roof_height(x, minimum_x, seam_x))
        )
    river_top: dict[int, int] = {}
    for index in river_path:
        x, y = top_plan[index]
        river_top[index] = builder.add_vertex(
            (x, y, river_roof_height(x, seam_x, maximum_x))
        )

    for index in range(len(seed)):
        following = (index + 1) % len(seed)
        if 3 <= index <= 20:
            builder.add_face(
                (
                    common_ring[index],
                    common_ring[following],
                    river_top[following],
                    river_top[index],
                ),
                "RIVER_FACADE",
            )
        elif index == 2:
            builder.add_face(
                (
                    common_ring[index],
                    common_ring[following],
                    river_top[following],
                    city_top[following],
                    city_top[index],
                ),
                "CITY_FACADE",
            )
        elif index == 21:
            builder.add_face(
                (
                    common_ring[index],
                    common_ring[following],
                    city_top[following],
                    city_top[index],
                    river_top[index],
                ),
                "CITY_FACADE",
            )
        else:
            builder.add_face(
                (
                    common_ring[index],
                    common_ring[following],
                    city_top[following],
                    city_top[index],
                ),
                "CITY_FACADE",
            )

    builder.add_tessellated_patch(
        tuple(city_top[index] for index in city_path), "CITY_ROOF"
    )
    builder.add_tessellated_patch(
        tuple(river_top[index] for index in river_path), "RIVER_ROOF"
    )
    builder.add_face(
        (
            river_top[lower_seam_index],
            river_top[upper_seam_index],
            city_top[upper_seam_index],
            city_top[lower_seam_index],
        ),
        "CROWN_RISER",
    )

    mesh = bpy.data.meshes.new(f"{ASSET_ID}_ENVELOPE_MESH")
    mesh.from_pydata(builder.vertices, [], builder.faces)
    if mesh.validate(verbose=False):
        raise ValueError("Blender repaired invalid Control5 cage topology")
    mesh.update(calc_edges=True)
    normal_mesh = bmesh.new()
    normal_mesh.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(normal_mesh, faces=normal_mesh.faces)
    normal_mesh.to_mesh(mesh)
    normal_mesh.free()
    mesh.update(calc_edges=True)
    assign_planar_uv(mesh)

    envelope = bpy.data.objects.new(f"{ASSET_ID}_ENVELOPE", mesh)
    bpy.context.scene.collection.objects.link(envelope)
    envelope.parent = parent
    materials = build_clay_materials()
    for material in materials:
        mesh.materials.append(material)
    for polygon, material_index in zip(
        mesh.polygons, builder.material_indices, strict=True
    ):
        polygon.material_index = material_index
        polygon.use_smooth = material_index in (1, 3) and abs(polygon.normal.z) < 0.88

    envelope["classification"] = CLASSIFICATION
    envelope["vmc_role"] = "single-camera-matched-manifold-envelope-with-connected-crowns"
    envelope["gcba_source_features"] = json.dumps([CITY_ID, RIVER_ID])
    envelope["single_exterior_skin"] = True
    envelope["overlapping_complete_solids"] = False
    envelope["winter_garden_built"] = False
    envelope["pbr_started"] = False
    envelope["runtime_candidate"] = False
    envelope["face_sets"] = json.dumps(dict(Counter(builder.face_sets)), sort_keys=True)

    return envelope, builder, {
        "seed": seed,
        "profiles": profiles,
        "city_top_indices": list(city_top.values()),
        "river_top_indices": list(river_top.values()),
        "lower_seam_index": lower_seam_index,
        "upper_seam_index": upper_seam_index,
        "seam_x_m": seam_x,
        "city_path": city_path,
        "river_path": river_path,
    }


def make_clay_material(
    name: str, color: tuple[float, float, float, float], roughness: float
) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    diffuse = nodes.new("ShaderNodeBsdfDiffuse")
    diffuse.inputs["Color"].default_value = color
    diffuse.inputs["Roughness"].default_value = roughness
    material.node_tree.links.new(diffuse.outputs["BSDF"], output.inputs["Surface"])
    material.diffuse_color = color
    material["classification"] = CLASSIFICATION
    material["clay_only"] = True
    material["contains_texture"] = False
    return material


def build_clay_materials() -> tuple[bpy.types.Material, ...]:
    return (
        make_clay_material("MAT_C5_CITY_CLAY", (0.66, 0.67, 0.67, 1.0), 0.60),
        make_clay_material("MAT_C5_RIVER_CLAY", (0.35, 0.43, 0.49, 1.0), 0.52),
        make_clay_material("MAT_C5_CITY_ROOF_CLAY", (0.75, 0.76, 0.75, 1.0), 0.66),
        make_clay_material("MAT_C5_RIVER_ROOF_CLAY", (0.46, 0.53, 0.57, 1.0), 0.60),
        make_clay_material("MAT_C5_CROWN_RISER_CLAY", (0.12, 0.15, 0.17, 1.0), 0.72),
    )


def assign_planar_uv(mesh: bpy.types.Mesh) -> None:
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for polygon in mesh.polygons:
        for loop_index in polygon.loop_indices:
            coordinate = mesh.vertices[mesh.loops[loop_index].vertex_index].co
            if abs(polygon.normal.z) > 0.7:
                uv_layer.data[loop_index].uv = (coordinate.x * 0.025, coordinate.y * 0.025)
            else:
                uv_layer.data[loop_index].uv = (
                    (coordinate.x + coordinate.y) * 0.018,
                    coordinate.z * 0.025,
                )


def create_root(datum_sha256: str) -> bpy.types.Object:
    root = bpy.data.objects.new(ASSET_ID, None)
    bpy.context.scene.collection.objects.link(root)
    root["asset_id"] = ASSET_ID
    root["classification"] = CLASSIFICATION
    root["source"] = SOURCE_URL
    root["source_license"] = SOURCE_LICENSE
    root["source_attribution"] = SOURCE_ATTRIBUTION
    root["source_extract_sha256"] = datum_sha256
    root["geometry_method"] = (
        "one manifold GCBA-union-derived camera-matched envelope; upper identity "
        "expressed by two roof patches plus a shared vertical crown riser"
    )
    root["single_exterior_skin"] = True
    root["visual_gate"] = "FAIL_PENDING_INDEPENDENT_REVIEW"
    root["runtime_integrated"] = False
    root["glb_exported"] = False
    root["distribution_approved"] = False
    root["blocked_geometry_copied"] = False
    root["private_reference_used"] = False
    root["image_texture_embedded"] = False
    return root


def create_garden_guides(
    root: bpy.types.Object, datums: dict[int, Datum]
) -> list[bpy.types.Object]:
    seed = union_camera_seed(datums)
    urban_x = min(point[0] for point in seed)
    urban_y = [point[1] for point in seed if abs(point[0] - urban_x) < 1e-7]
    center_y = (min(urban_y) + max(urban_y)) / 2.0
    half_width = (max(urban_y) - min(urban_y)) * GARDEN_WIDTH_RATIO / 2.0
    guides = []
    for vertical_name, z in (("BOTTOM", GARDEN_BOTTOM_M), ("TOP", GARDEN_TOP_M)):
        for side_name, y in (("LOWER_Y", center_y - half_width), ("UPPER_Y", center_y + half_width)):
            guide = bpy.data.objects.new(
                f"C5_GUIDE_GARDEN_{vertical_name}_{side_name}", None
            )
            guide.location = (urban_x, y, z)
            guide.empty_display_type = "CUBE"
            guide.empty_display_size = 0.7
            guide.hide_render = True
            guide.parent = root
            guide["guide_only_not_geometry"] = True
            guide["future_physical_cavity"] = True
            bpy.context.scene.collection.objects.link(guide)
            guides.append(guide)
    return guides


def clear_scene() -> None:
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
            if datablock.users == 0:
                datablocks.remove(datablock)
    for image in list(bpy.data.images):
        bpy.data.images.remove(image, do_unlink=True)


def mesh_metrics(mesh: bpy.types.Mesh) -> dict[str, int]:
    probe = bmesh.new()
    probe.from_mesh(mesh)
    non_manifold = sum(1 for edge in probe.edges if not edge.is_manifold)
    components = 0
    remaining = set(probe.verts)
    while remaining:
        components += 1
        stack = [remaining.pop()]
        while stack:
            vertex = stack.pop()
            for edge in vertex.link_edges:
                other = edge.other_vert(vertex)
                if other in remaining:
                    remaining.remove(other)
                    stack.append(other)
    probe.free()
    return {
        "vertices": len(mesh.vertices),
        "polygons": len(mesh.polygons),
        "triangles": sum(max(0, len(polygon.vertices) - 2) for polygon in mesh.polygons),
        "non_manifold_edges": non_manifold,
        "degenerate_faces": sum(1 for polygon in mesh.polygons if polygon.area < 1e-8),
        "connected_components": components,
        "uv_layers": len(mesh.uv_layers),
    }


def face_set_adjacency(
    mesh: bpy.types.Mesh, builder: MeshBuilder
) -> dict[str, int]:
    edge_faces: dict[tuple[int, int], list[str]] = defaultdict(list)
    for polygon, face_set in zip(mesh.polygons, builder.face_sets, strict=True):
        vertices = list(polygon.vertices)
        for start, end in zip(vertices, (*vertices[1:], vertices[0]), strict=True):
            edge_faces[tuple(sorted((start, end)))].append(face_set)
    adjacency: Counter[str] = Counter()
    for face_sets in edge_faces.values():
        if len(face_sets) == 2 and face_sets[0] != face_sets[1]:
            adjacency[" <-> ".join(sorted(face_sets))] += 1
    return dict(sorted(adjacency.items()))


def projected_widths(
    profile: Sequence[tuple[float, float]]
) -> dict[str, object]:
    results: dict[str, object] = {}
    for name, (world_position, world_target, _) in QA_CAMERA_SPECS.items():
        camera = Vector(qa_world_to_blender(world_position))
        target = Vector(qa_world_to_blender(world_target))
        forward = Vector((target.x - camera.x, target.y - camera.y))
        forward.normalize()
        image_right = Vector((forward.y, -forward.x))
        values = [Vector(point).dot(image_right) for point in profile]
        results[name] = {"envelope_width_m": round(max(values) - min(values), 3)}
    return {
        "method": "z=96 m cage profile projected on fixed camera horizontal image-right axis",
        "cameras": results,
    }


def validate(
    envelope: bpy.types.Object,
    builder: MeshBuilder,
    build_data: dict[str, object],
    datums: dict[int, Datum],
    datum_sha256: str,
) -> dict[str, object]:
    mesh = envelope.data
    metrics = mesh_metrics(mesh)
    if metrics["non_manifold_edges"] != 0:
        raise ValueError(f"Control5 envelope has {metrics['non_manifold_edges']} non-manifold edges")
    if metrics["degenerate_faces"] != 0:
        raise ValueError(f"Control5 envelope has {metrics['degenerate_faces']} degenerate faces")
    if metrics["connected_components"] != 1:
        raise ValueError("Control5 envelope is not one connected component")
    if metrics["uv_layers"] != 1:
        raise ValueError("Control5 cage requires one audit UV layer")
    if envelope.modifiers:
        raise ValueError("Control5 cage cannot retain unapplied modifiers")
    if tuple(round(value, 8) for value in envelope.scale) != (1.0, 1.0, 1.0):
        raise ValueError("Control5 envelope transform must be applied")

    vertices = [envelope.matrix_world @ vertex.co for vertex in mesh.vertices]
    city_height = max(vertices[index].z for index in build_data["city_top_indices"])
    river_height = max(vertices[index].z for index in build_data["river_top_indices"])
    if not math.isclose(city_height, CITY_HEIGHT_M, abs_tol=0.001):
        raise ValueError(f"Control5 CITY maximum {city_height}")
    if not math.isclose(river_height, RIVER_HEIGHT_M, abs_tol=0.001):
        raise ValueError(f"Control5 RIVER maximum {river_height}")

    seed = build_data["seed"]
    urban_x = min(point[0] for point in seed)
    urban_points = [point for point in seed if abs(point[0] - urban_x) < 1e-7]
    urban_width = max(point[1] for point in urban_points) - min(
        point[1] for point in urban_points
    )
    bow_maximum_x = max(point[0] for point in seed)
    bow_endpoints = [
        point for point in seed if abs(point[0] - (bow_maximum_x - RIVER_SAGITTA_M)) < 1e-5
    ]
    bow_chord = max(point[1] for point in bow_endpoints) - min(
        point[1] for point in bow_endpoints
    )
    if not 39.0 <= urban_width <= 43.0:
        raise ValueError("Control5 urban chord outside the reviewed width range")
    if not math.isclose(bow_chord, RIVER_CHORD_M, abs_tol=0.001):
        raise ValueError("Control5 river chord changed")

    adjacency = face_set_adjacency(mesh, builder)
    required_adjacency = (
        "CITY_ROOF <-> CROWN_RISER",
        "CROWN_RISER <-> RIVER_ROOF",
        "CITY_FACADE <-> RIVER_FACADE",
    )
    missing = [pair for pair in required_adjacency if adjacency.get(pair, 0) < 1]
    if missing:
        raise ValueError(f"Control5 shared continuity missing: {missing}; got {adjacency}")

    return {
        "asset_id": ASSET_ID,
        "classification": CLASSIFICATION,
        "generated_utc": "2026-08-09",
        "source": {
            "datum_file": str(DATUM_PATH.relative_to(REPO_ROOT)),
            "datum_sha256": datum_sha256,
            "dataset_url": SOURCE_URL,
            "license": SOURCE_LICENSE,
            "attribution": SOURCE_ATTRIBUTION,
            "public_multiview_notice": str(PUBLIC_REFERENCE_NOTICE.relative_to(REPO_ROOT)),
            "private_reference_used": False,
            "blocked_geometry_used": False,
        },
        "geometry": {
            "method": (
                "single camera-matched GCBA-union-derived manifold skin; dual reading only "
                "through facade face sets and connected CITY roof / riser / RIVER roof"
            ),
            "units": "1 Blender unit = 1 meter",
            "up_axis": "Z",
            "mesh_object_count_runtime_candidate": 1,
            "face_sets": dict(sorted(Counter(builder.face_sets).items())),
            "face_set_shared_edge_adjacency": adjacency,
            "continuity": {
                "single_exterior_skin": True,
                "overlapping_complete_solids": False,
                "connected_components": metrics["connected_components"],
                "non_manifold_edges": metrics["non_manifold_edges"],
                "city_roof_riser_shared_edges": adjacency.get("CITY_ROOF <-> CROWN_RISER", 0),
                "river_roof_riser_shared_edges": adjacency.get("CROWN_RISER <-> RIVER_ROOF", 0),
                "city_river_facade_shared_edges": adjacency.get("CITY_FACADE <-> RIVER_FACADE", 0),
            },
            "heights_m": {
                "city_maximum": round(city_height, 3),
                "city_at_riser": CITY_SEAM_HEIGHT_M,
                "river_at_riser": RIVER_SEAM_HEIGHT_M,
                "river_maximum": round(river_height, 3),
                "official_maximum_difference": round(city_height - river_height, 3),
            },
            "widths_m": {
                "urban_chord": round(urban_width, 3),
                "river_chord": round(bow_chord, 3),
                "river_sagitta": RIVER_SAGITTA_M,
                "river_sagitta_to_chord_ratio": round(RIVER_SAGITTA_M / bow_chord, 6),
                "combined_x_envelope": round(max(point[0] for point in seed) - min(point[0] for point in seed), 3),
                "combined_y_envelope": round(max(point[1] for point in seed) - min(point[1] for point in seed), 3),
            },
            "projected_widths": projected_widths(build_data["profiles"][4]),
            "cage_sections": [
                {
                    "z_m": section.z,
                    "scale_x": section.scale_x,
                    "scale_y": section.scale_y,
                    "shift_x": section.shift_x,
                    "shift_y": section.shift_y,
                }
                for section in CAGE_SECTIONS
            ],
            "garden_landmark_only": {
                "rendered": False,
                "physical_cavity_built": False,
                "landmark_count": 4,
                "bottom_m_demo": GARDEN_BOTTOM_M,
                "top_m_demo": round(GARDEN_TOP_M, 3),
                "target_width_ratio": GARDEN_WIDTH_RATIO,
            },
            **metrics,
        },
        "gates": {
            "geometry_integrity": "PASS",
            "single_envelope_continuity": "PASS",
            "height_datum": "PASS",
            "width_landmarks": "PASS_DEMO_UNVERIFIED",
            "visual_gate": "FAIL_PENDING_INDEPENDENT_REVIEW",
            "detail_gate": "BLOCKED_CAGE_ONLY",
            "pbr_gate": "BLOCKED_CAGE_ONLY",
            "runtime_promotion": "BLOCKED",
            "distribution": "BLOCKED_NOT_APPROVED",
        },
        "known_risks": [
            "The unified cage silhouette and crown embrace still require independent four-camera review.",
            "The compact envelope, shoulders and crown riser are camera-matched DEMO hypotheses, not surveyed geometry.",
            "Winter garden, base, pergola and facade modulation are intentionally absent from this cage gate.",
            "No PBR, GLB, runtime integration, brand mark or deployment is authorized.",
        ],
    }


def point_at(object_: bpy.types.Object, target: tuple[float, float, float]) -> None:
    direction = Vector(target) - object_.location
    object_.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def qa_world_to_blender(point: tuple[float, float, float]) -> tuple[float, float, float]:
    origin = (31.0, -60.0, 20.0)
    delta = (point[0] - origin[0], point[1] - origin[1], point[2] - origin[2])
    return delta[0], delta[2], delta[1]


def add_camera(
    name: str,
    world_position: tuple[float, float, float],
    world_target: tuple[float, float, float],
    vertical_fov_deg: float,
) -> bpy.types.Object:
    bpy.ops.object.camera_add(location=qa_world_to_blender(world_position))
    camera = bpy.context.active_object
    camera.name = name
    camera.data.name = f"{name}_DATA"
    camera.data.clip_start = 0.1
    camera.data.clip_end = 2_000.0
    camera.data.sensor_fit = "VERTICAL"
    camera.data.sensor_height = 36.0
    camera.data.lens = camera.data.sensor_height / (
        2.0 * math.tan(math.radians(vertical_fov_deg) / 2.0)
    )
    camera.data.dof.use_dof = False
    camera["qa_vertical_fov_deg"] = vertical_fov_deg
    camera["qa_world_position_y_up"] = json.dumps(world_position)
    camera["qa_world_target_y_up"] = json.dumps(world_target)
    camera["qa_frame_conversion"] = "subtract O=(31,-60,20); runtime XYZ -> Blender XZY"
    point_at(camera, qa_world_to_blender(world_target))
    return camera


def configure_preview_scene() -> dict[str, bpy.types.Object]:
    scene = bpy.context.scene
    try:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1600
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = False
    scene.render.use_border = False
    scene.render.use_crop_to_border = False
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    scene.view_settings.exposure = 0.9

    ground_material = make_clay_material(
        "MAT_C5_GROUND_PREVIEW_ONLY", (0.14, 0.15, 0.15, 1.0), 0.9
    )
    bpy.ops.mesh.primitive_plane_add(size=900.0, location=(0.0, 0.0, -0.28))
    ground = bpy.context.active_object
    ground.name = "C5_PREVIEW_GROUND_ONLY_NO_CONTEXT"
    ground.data.materials.append(ground_material)
    ground["preview_only"] = True

    cameras = {
        name: add_camera(name, position, target, fov)
        for name, (position, target, fov) in QA_CAMERA_SPECS.items()
    }
    scene.camera = cameras["C4_CITY"]

    for name, location, energy, size, target in (
        ("C5_PREVIEW_KEY", (-130.0, -170.0, 220.0), 4_200.0, 110.0, (0.0, 0.0, 82.0)),
        ("C5_PREVIEW_FILL", (170.0, 80.0, 155.0), 2_800.0, 100.0, (0.0, 0.0, 80.0)),
        ("C5_PREVIEW_RIM", (-30.0, 140.0, 185.0), 3_100.0, 85.0, (0.0, 0.0, 95.0)),
        ("C5_PREVIEW_BOW_RAKE", (220.0, -185.0, 135.0), 2_700.0, 46.0, (8.0, 1.5, 84.0)),
    ):
        bpy.ops.object.light_add(type="AREA", location=location)
        light = bpy.context.active_object
        light.name = name
        light.data.energy = energy
        light.data.shape = "DISK"
        light.data.size = size
        point_at(light, target)

    bpy.ops.object.light_add(type="SUN", location=(-80.0, -120.0, 220.0))
    sun = bpy.context.active_object
    sun.name = "C5_PREVIEW_SUN"
    sun.data.energy = 2.1
    sun.data.angle = math.radians(9.0)
    sun.rotation_euler = (
        math.radians(24.0),
        math.radians(-18.0),
        math.radians(-36.0),
    )

    world = scene.world or bpy.data.worlds.new("C5_CLAY_WORLD")
    scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    if background:
        background.inputs["Color"].default_value = (0.11, 0.125, 0.14, 1.0)
        background.inputs["Strength"].default_value = 0.88
    return cameras


def render_previews(cameras: dict[str, bpy.types.Object]) -> list[str]:
    scene = bpy.context.scene
    outputs = []
    for name in ("C4_CITY", "C4_RIVER", "C4_OBLIQUE", "C4_ELEVATED"):
        scene.camera = cameras[name]
        scene.render.filepath = str(PREVIEW_DIR / f"{ASSET_ID}_{name}_CLEAN.png")
        bpy.ops.render.render(write_still=True)
        outputs.append(str(Path(scene.render.filepath).relative_to(REPO_ROOT)))
    return outputs


def configure_scene_metadata(datum_sha256: str) -> None:
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.length_unit = "METERS"
    scene.unit_settings.scale_length = 1.0
    scene["asset_id"] = ASSET_ID
    scene["classification"] = CLASSIFICATION
    scene["source_blend"] = str(SOURCE_BLEND.relative_to(REPO_ROOT))
    scene["datum_sha256"] = datum_sha256
    scene["projected_crs"] = "EPSG:32721"
    scene["asset_up_axis"] = "Z"
    scene["runtime_up_axis"] = "Y"
    scene["visual_gate"] = "FAIL_PENDING_INDEPENDENT_REVIEW"
    scene["runtime_integrated"] = False
    scene["pbr_started"] = False
    scene["private_images_used"] = False


def write_readme_text() -> None:
    text = bpy.data.texts.new(f"{ASSET_ID}_README")
    text.write(
        "\n".join(
            (
                ASSET_ID,
                CLASSIFICATION,
                "One connected exterior cage; GCBA union envelope and heights are datum only.",
                "CITY/RIVER identity exists as connected face sets and roof/riser patches, not overlapping solids.",
                "Four garden landmarks are hidden guides; no cavity or detail is built in this pass.",
                "No private imagery, blocked geometry, PBR, GLB, runtime integration or deployment.",
                "Visual gate remains FAIL pending independent four-camera review.",
            )
        )
    )


def ensure_directories() -> None:
    SOURCE_BLEND.parent.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    VALIDATION_PATH.parent.mkdir(parents=True, exist_ok=True)


def main() -> None:
    ensure_directories()
    clear_scene()
    datums, _, datum_sha256 = load_datums()
    configure_scene_metadata(datum_sha256)
    root = create_root(datum_sha256)
    envelope, builder, build_data = build_envelope(datums, root)
    guides = create_garden_guides(root, datums)
    if len(guides) != 4 or any(not guide.hide_render for guide in guides):
        raise ValueError("Control5 garden guides must be four non-rendering landmarks")
    validation = validate(envelope, builder, build_data, datums, datum_sha256)
    cameras = configure_preview_scene()
    write_readme_text()
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE_BLEND), check_existing=False)
    validation["artifacts"] = {
        "source_blend": str(SOURCE_BLEND.relative_to(REPO_ROOT)),
        "previews": render_previews(cameras),
        "glb_exported": False,
        "runtime_touched": False,
    }
    VALIDATION_PATH.write_text(
        json.dumps(validation, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(validation["geometry"], indent=2, sort_keys=True))
    print(f"Saved {SOURCE_BLEND}")
    print(f"Saved {VALIDATION_PATH}")
    print("Control5 CAGE remains DEMO / NO VERIFICADO and runtime-blocked.")


if __name__ == "__main__":
    main()
