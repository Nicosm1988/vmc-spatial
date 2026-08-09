"""Build offline working assets from the accepted Control 3 topology.

Run from the repository root:

    blender --background --python blender/scripts/build_tower_gcba_pbr_control3_asset.py
    node tools/optimize-tower-gcba-pbr-control3.mjs

This script freezes the geometry shown in the third offline control. It writes
only a review ``.blend`` and raw GLBs below a temporary directory. It never
writes to ``public/`` or runtime source, and it intentionally contains no logo,
lettering or sign geometry.

Only the two GCBA footprints and their 142.6 m / 159.5 m heights are verified.
The connecting construction, compact crowns, facade modulation and garden are
project-authored DEMO / NO VERIFICADO hypotheses. The parent review accepted
only topology for local A/B; material, crown and overall visual realism remain
failed and block promotion.
"""

from __future__ import annotations

import math
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
sys.path.insert(0, str(SCRIPT_PATH.parent))

import build_tower_gcba_pbr as base  # noqa: E402
import build_tower_gcba_pbr_control3 as control  # noqa: E402


ASSET_STEM = "VMC_TOWER_GCBA_PBR_CONTROL3_01"
CLASSIFICATION = "GCBA SOURCE + CONTROL 3 TOPOLOGY / DEMO / NO VERIFICADO"
SOURCE_BLEND = REPO_ROOT / f"blender/source/{ASSET_STEM}.blend"
RAW_EXPORT_DIR = Path(
    os.environ.get("VMC_GCBA_CONTROL3_RAW_DIR", "/tmp/vmc-tower-gcba-control3-raw")
)


@dataclass(frozen=True)
class LodSpec:
    level: int
    band_stride: int
    city_mullion_stride: int
    river_mullion_stride: int
    garden_plants: int
    canopy_segments: int
    canopy_rings: int


LOD_SPECS = (
    LodSpec(0, 1, 1, 1, 6, 8, 4),
    LodSpec(1, 2, 2, 2, 3, 6, 3),
    LodSpec(2, 4, 4, 4, 1, 5, 2),
)


def ensure_output_directories() -> None:
    SOURCE_BLEND.parent.mkdir(parents=True, exist_ok=True)
    RAW_EXPORT_DIR.mkdir(parents=True, exist_ok=True)


def descendants(root: bpy.types.Object) -> list[bpy.types.Object]:
    output = [root]
    for child in root.children:
        output.extend(descendants(child))
    return output


def select_objects(objects: Iterable[bpy.types.Object]) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    selected = list(objects)
    for object_ in selected:
        object_.select_set(True)
    if selected:
        bpy.context.view_layer.objects.active = selected[0]


def create_group(name: str, parent: bpy.types.Object | None) -> bpy.types.Object:
    group = base.create_group(name, parent)
    group["classification"] = CLASSIFICATION
    return group


def mesh_object(
    name: str,
    vertices: Sequence[tuple[float, float, float]],
    faces: Sequence[Sequence[int]],
    material: bpy.types.Material,
    parent: bpy.types.Object,
    *,
    surface: str,
    feature: base.Footprint | None = None,
) -> bpy.types.Object:
    object_ = base.mesh_object(
        name,
        vertices,
        faces,
        material,
        parent,
        surface=surface,
        feature=feature,
    )
    object_["classification"] = CLASSIFICATION
    return object_


def accumulator_object(
    name: str,
    accumulator: base.MeshAccumulator,
    material: bpy.types.Material,
    parent: bpy.types.Object,
    *,
    surface: str,
) -> bpy.types.Object:
    if not accumulator.faces:
        raise ValueError(f"Accumulator {name} is empty")
    return mesh_object(
        name,
        accumulator.vertices,
        accumulator.faces,
        material,
        parent,
        surface=surface,
    )


def configure_root_metadata(
    root: bpy.types.Object,
    spec: LodSpec,
    origin: tuple[float, float],
) -> None:
    root["asset_id"] = f"{ASSET_STEM}_LOD{spec.level}"
    root["asset_family"] = ASSET_STEM
    root["lod"] = spec.level
    root["classification"] = CLASSIFICATION
    root["source_dataset"] = "GCBA Tejido Urbano"
    root["source_extract"] = str(base.SOURCE_DATA.relative_to(REPO_ROOT))
    root["source_extract_sha256"] = base.SOURCE_DATA_SHA256
    root["source_crs"] = "EPSG:4326"
    root["projected_crs"] = "EPSG:32721"
    root["local_origin_easting_m"] = origin[0]
    root["local_origin_northing_m"] = origin[1]
    root["license"] = "CC-BY-2.5-AR"
    root["license_url"] = "https://creativecommons.org/licenses/by/2.5/ar/"
    root["gcba_feature_1841514_height_m"] = 142.6
    root["gcba_feature_1841515_height_m"] = 159.5
    root["facade_band_design_count"] = control.BAND_COUNT
    root["facade_band_stride"] = spec.band_stride
    root["topology_gate"] = "PASS LIMITED / LOCAL A-B ONLY"
    root["visual_gate"] = "FAIL"
    root["next_stage"] = "WebGL shader, texture and environment study; no mass change"
    root["surrounding_buildings_included"] = False
    root["photographs_embedded"] = False
    root["private_reference_embedded"] = False
    root["official_logo_embedded"] = False
    root["lettering_embedded"] = False
    root["runtime_approved"] = False
    root["distribution_approved"] = False
    root["no_gcba_or_ypf_endorsement"] = True


def configure_scene_metadata(
    origin: tuple[float, float],
    spec: LodSpec,
) -> None:
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene["asset_id"] = f"{ASSET_STEM}_LOD{spec.level}"
    scene["asset_family"] = ASSET_STEM
    scene["classification"] = CLASSIFICATION
    scene["source_script"] = str(SCRIPT_PATH.relative_to(REPO_ROOT))
    scene["source_control_script"] = str(control.SCRIPT_PATH.relative_to(REPO_ROOT))
    scene["source_extract"] = str(base.SOURCE_DATA.relative_to(REPO_ROOT))
    scene["source_extract_sha256"] = base.SOURCE_DATA_SHA256
    scene["source_dataset"] = "GCBA Tejido Urbano"
    scene["source_license"] = "CC-BY-2.5-AR"
    scene["source_license_url"] = "https://creativecommons.org/licenses/by/2.5/ar/"
    scene["projected_crs"] = "EPSG:32721"
    scene["local_origin_easting_m"] = origin[0]
    scene["local_origin_northing_m"] = origin[1]
    scene["topology_gate"] = "PASS LIMITED / LOCAL A-B ONLY"
    scene["visual_gate"] = "FAIL"
    scene["official_logo_embedded"] = False
    scene["lettering_embedded"] = False
    scene["runtime_approved"] = False


def build_facade(
    feature: base.Footprint,
    other: base.Footprint,
    opening_edges: set[int],
    material: bpy.types.Material,
    parent: bpy.types.Object,
    spec: LodSpec,
) -> bpy.types.Object:
    is_city = feature.feature_id == control.CITY_ID
    accumulator = base.MeshAccumulator()
    edges = control.facade_edges_with_indices(feature, other)
    thickness = 0.2 if is_city else 0.115
    depth = 0.25 if is_city else 0.17
    for band_index in range(spec.band_stride, control.BAND_COUNT + 1, spec.band_stride):
        elevation = band_index * control.BAND_HEIGHT_M
        for edge_index, start_tuple, end_tuple in edges:
            minimum_top = min(
                control.control_crown_height(feature, start_tuple),
                control.control_crown_height(feature, end_tuple),
            )
            if elevation + thickness / 2.0 >= minimum_top - 0.05:
                continue
            if (
                edge_index in opening_edges
                and control.GARDEN_BOTTOM_M <= elevation <= control.GARDEN_TOP_M
            ):
                continue
            control.add_band(
                accumulator,
                Vector(start_tuple),
                Vector(end_tuple),
                elevation,
                thickness,
                depth,
            )

    target_spacing = 3.7 if is_city else 5.8
    mullion_width = 0.17 if is_city else 0.09
    mullion_stride = (
        spec.city_mullion_stride if is_city else spec.river_mullion_stride
    )
    for edge_index, start_tuple, end_tuple in edges:
        start = Vector(start_tuple)
        end = Vector(end_tuple)
        segment = end - start
        tangent = segment.normalized()
        divisions = max(1, math.ceil(segment.length / target_spacing))
        for sample_index in range(divisions + 1):
            if (
                sample_index not in (0, divisions)
                and sample_index % mullion_stride != 0
            ):
                continue
            point = start.lerp(end, sample_index / divisions)
            top = control.control_crown_height(feature, (point.x, point.y)) - 0.08
            if edge_index in opening_edges:
                control.add_mullion(
                    accumulator,
                    point,
                    tangent,
                    0.08,
                    control.GARDEN_BOTTOM_M - 0.1,
                    width=mullion_width,
                    depth=depth,
                )
                control.add_mullion(
                    accumulator,
                    point,
                    tangent,
                    control.GARDEN_TOP_M + 0.1,
                    top,
                    width=mullion_width,
                    depth=depth,
                )
            else:
                control.add_mullion(
                    accumulator,
                    point,
                    tangent,
                    0.08,
                    top,
                    width=mullion_width,
                    depth=depth,
                )
    return accumulator_object(
        f"{ASSET_STEM}_{'CITY_GRID' if is_city else 'RIVER_BANDS'}_LOD{spec.level}",
        accumulator,
        material,
        parent,
        surface="control3-curtain-wall-depth",
    )


def build_central_bridge(
    city: base.Footprint,
    river: base.Footprint,
    material: bpy.types.Material,
    parent: bpy.types.Object,
    spec: LodSpec,
) -> bpy.types.Object:
    accumulator = base.MeshAccumulator()
    for start_tuple, end_tuple in base.shared_edges(city, river):
        start = Vector(start_tuple)
        end = Vector(end_tuple)
        tangent, outward, vertical, length = control.edge_vectors(
            start_tuple, end_tuple
        )
        midpoint = (start + end) * 0.5
        height = 138.0
        accumulator.add_box(
            Vector((midpoint.x, midpoint.y, height / 2.0)),
            (tangent, outward, vertical),
            (length + 0.12, 1.15, height),
        )
    object_ = accumulator_object(
        f"{ASSET_STEM}_CENTRAL_CONTINUITY_BRIDGE_LOD{spec.level}",
        accumulator,
        material,
        parent,
        surface="control3-central-continuity-inside-union",
    )
    object_["inside_gcba_union"] = True
    return object_


def build_upper_city_return(
    city: base.Footprint,
    river: base.Footprint,
    material: bpy.types.Material,
    parent: bpy.types.Object,
    spec: LodSpec,
) -> bpy.types.Object:
    accumulator = base.MeshAccumulator()
    return_bottom = river.height_m + 0.06
    for start_tuple, end_tuple in base.shared_edges(city, river):
        start = Vector(start_tuple)
        end = Vector(end_tuple)
        segment = end - start
        tangent = segment.normalized()
        minimum_top = min(
            control.control_crown_height(city, start_tuple),
            control.control_crown_height(city, end_tuple),
        )
        if minimum_top <= return_bottom + 0.2:
            continue
        divisions = max(1, math.ceil(segment.length / 3.7))
        for sample_index in range(divisions + 1):
            if (
                sample_index not in (0, divisions)
                and sample_index % spec.city_mullion_stride != 0
            ):
                continue
            point = start.lerp(end, sample_index / divisions)
            top = control.control_crown_height(city, (point.x, point.y)) - 0.08
            control.add_mullion(
                accumulator,
                point,
                tangent,
                return_bottom,
                top,
                width=0.17,
                depth=0.24,
            )
        elevation = return_bottom + 1.8
        band_index = 0
        while elevation < minimum_top - 0.15:
            if band_index % spec.band_stride == 0:
                control.add_band(
                    accumulator,
                    start,
                    end,
                    elevation,
                    0.18,
                    0.24,
                )
            band_index += 1
            elevation += 3.75
    return accumulator_object(
        f"{ASSET_STEM}_CITY_UPPER_CONTINUITY_RETURN_LOD{spec.level}",
        accumulator,
        material,
        parent,
        surface="control3-upper-city-return-above-river-crown",
    )


def build_garden(
    city: base.Footprint,
    opening_edges: Sequence[int],
    mats: dict[str, bpy.types.Material],
    parent: bpy.types.Object,
    spec: LodSpec,
) -> bpy.types.Object:
    group = create_group(
        f"{ASSET_STEM}_GARDEN_REAL_FACE_DEMO_LOD{spec.level}", parent
    )
    group["semantic_role"] = "contained-real-face-garden-void"
    group["boolean_used"] = False
    group["opening_uses_exact_source_edges"] = True
    group["placement"] = "DEMO / NO VERIFICADO"

    back = base.MeshAccumulator()
    reveals = base.MeshAccumulator()
    frames = base.MeshAccumulator()
    vertical = Vector((0.0, 0.0, 1.0))
    selected = []
    for edge_index in opening_edges:
        next_index = (edge_index + 1) % len(city.points)
        start = Vector(city.points[edge_index])
        end = Vector(city.points[next_index])
        tangent, outward, _, length = control.edge_vectors(
            city.points[edge_index], city.points[next_index]
        )
        inward = -outward
        midpoint = (start + end) * 0.5
        back_midpoint = midpoint + Vector((inward.x, inward.y)) * control.GARDEN_DEPTH_M
        back.add_box(
            Vector(
                (
                    back_midpoint.x,
                    back_midpoint.y,
                    (control.GARDEN_BOTTOM_M + control.GARDEN_TOP_M) / 2.0,
                )
            ),
            (tangent, outward, vertical),
            (
                length + 0.05,
                0.22,
                control.GARDEN_TOP_M - control.GARDEN_BOTTOM_M,
            ),
        )
        reveal_midpoint = midpoint + Vector((inward.x, inward.y)) * control.GARDEN_DEPTH_M / 2.0
        for elevation in (control.GARDEN_BOTTOM_M, control.GARDEN_TOP_M):
            reveals.add_box(
                Vector((reveal_midpoint.x, reveal_midpoint.y, elevation)),
                (tangent, outward, vertical),
                (length + 0.06, control.GARDEN_DEPTH_M, 0.14),
            )
        frame_midpoint = midpoint + Vector((outward.x, outward.y)) * 0.035
        for elevation in (control.GARDEN_BOTTOM_M, control.GARDEN_TOP_M):
            frames.add_box(
                Vector((frame_midpoint.x, frame_midpoint.y, elevation)),
                (tangent, outward, vertical),
                (length + 0.06, 0.18, 0.18),
            )
        selected.append((start, end, tangent, outward))

    for point, tangent, outward in (
        (selected[0][0], selected[0][2], selected[0][3]),
        (selected[-1][1], selected[-1][2], selected[-1][3]),
    ):
        inward = -outward
        center_plan = point + Vector((inward.x, inward.y)) * control.GARDEN_DEPTH_M / 2.0
        reveals.add_box(
            Vector(
                (
                    center_plan.x,
                    center_plan.y,
                    (control.GARDEN_BOTTOM_M + control.GARDEN_TOP_M) / 2.0,
                )
            ),
            (outward, tangent, vertical),
            (
                control.GARDEN_DEPTH_M,
                0.18,
                control.GARDEN_TOP_M - control.GARDEN_BOTTOM_M,
            ),
        )

    accumulator_object(
        f"{ASSET_STEM}_GARDEN_DARK_BACK_LOD{spec.level}",
        back,
        mats["recess"],
        group,
        surface="control3-garden-dark-back",
    )
    accumulator_object(
        f"{ASSET_STEM}_GARDEN_RETURNS_LOD{spec.level}",
        reveals,
        mats["garden_floor"],
        group,
        surface="control3-garden-contained-returns",
    )
    accumulator_object(
        f"{ASSET_STEM}_GARDEN_PERIMETER_FRAME_LOD{spec.level}",
        frames,
        mats["stainless"],
        group,
        surface="control3-garden-perimeter-frame",
    )

    trunks = base.MeshAccumulator()
    canopies = base.MeshAccumulator()
    for plant_index in range(spec.garden_plants):
        start, end, _, outward = selected[plant_index % len(selected)]
        progress = min(0.28 + 0.22 * (plant_index // len(selected)), 0.76)
        outer_point = start.lerp(end, progress)
        inward = -outward
        plan = outer_point + Vector((inward.x, inward.y)) * (
            3.3 + 0.35 * (plant_index % 2)
        )
        trunk_height = 7.0 + (plant_index % 3) * 1.25
        trunks.add_vertical_cylinder(
            Vector(
                (
                    plan.x,
                    plan.y,
                    control.GARDEN_BOTTOM_M + 0.15 + trunk_height / 2.0,
                )
            ),
            0.13,
            trunk_height,
            max(5, spec.canopy_segments - 1),
        )
        canopies.add_ellipsoid(
            Vector(
                (
                    plan.x,
                    plan.y,
                    control.GARDEN_BOTTOM_M + trunk_height + 1.0,
                )
            ),
            (1.0, 0.82, 1.35),
            spec.canopy_segments,
            spec.canopy_rings,
        )
    accumulator_object(
        f"{ASSET_STEM}_GARDEN_TRUNKS_LOD{spec.level}",
        trunks,
        mats["trunk"],
        group,
        surface="control3-contained-tall-vegetation",
    )
    accumulator_object(
        f"{ASSET_STEM}_GARDEN_CANOPIES_LOD{spec.level}",
        canopies,
        mats["foliage"],
        group,
        surface="control3-contained-tall-vegetation",
    )
    return group


def build_asset(
    footprints: Sequence[base.Footprint],
    origin: tuple[float, float],
    mats: dict[str, bpy.types.Material],
    spec: LodSpec,
) -> bpy.types.Object:
    root = create_group(f"{ASSET_STEM}_LOD{spec.level}", None)
    root.empty_display_size = 2.0
    configure_root_metadata(root, spec, origin)
    envelope_group = create_group(
        f"{ASSET_STEM}_CONTINUOUS_ENVELOPES_LOD{spec.level}", root
    )
    envelope_group["semantic_role"] = "control3-closed-continuous-topology"
    facade_group = create_group(
        f"{ASSET_STEM}_CURTAIN_WALL_SYSTEMS_LOD{spec.level}", root
    )
    facade_group["semantic_role"] = "unapproved-control3-curtain-wall"

    by_id = {feature.feature_id: feature for feature in footprints}
    city = by_id[control.CITY_ID]
    river = by_id[control.RIVER_ID]
    opening_indices = control.garden_edge_indices(city)

    for feature in footprints:
        is_city = feature.feature_id == control.CITY_ID
        opening = set(opening_indices) if is_city else set()
        body_vertices, body_faces = control.body_geometry(
            feature, opening_edges=opening
        )
        body = mesh_object(
            f"{ASSET_STEM}_{feature.feature_id}_CLOSED_BODY_LOD{spec.level}",
            body_vertices,
            body_faces,
            mats["city" if is_city else "river"],
            envelope_group,
            surface="control3-exact-gcba-envelope-with-local-real-face-opening",
            feature=feature,
        )
        body["boolean_used"] = False
        body["opening_edges"] = len(opening)
        crown_vertices, crown_faces, top_start = control.crown_geometry(feature)
        crown = mesh_object(
            f"{ASSET_STEM}_{feature.feature_id}_COMPACT_CROWN_DEMO_LOD{spec.level}",
            crown_vertices,
            crown_faces[:top_start],
            mats["city" if is_city else "river"],
            envelope_group,
            surface="control3-compact-opposed-crown-demo",
            feature=feature,
        )
        crown["maximum_height_preserved"] = True
        crown["visual_gate"] = "FAIL"
        mesh_object(
            f"{ASSET_STEM}_{feature.feature_id}_COMPACT_ROOF_DEMO_LOD{spec.level}",
            crown_vertices,
            crown_faces[top_start:],
            mats["roof"],
            envelope_group,
            surface="control3-compact-roof-demo",
            feature=feature,
        )

    build_central_bridge(city, river, mats["bridge"], envelope_group, spec)
    build_facade(
        city,
        river,
        set(opening_indices),
        mats["stainless"],
        facade_group,
        spec,
    )
    build_facade(
        river,
        city,
        set(),
        mats["aluminum"],
        facade_group,
        spec,
    )
    build_upper_city_return(city, river, mats["stainless"], facade_group, spec)
    build_garden(city, opening_indices, mats, root, spec)

    for object_ in descendants(root):
        object_["classification"] = CLASSIFICATION
    return root


def validate_asset(
    root: bpy.types.Object,
    footprints: Sequence[base.Footprint],
    spec: LodSpec,
) -> None:
    bpy.context.view_layer.update()
    objects = descendants(root)
    by_name = {object_.name: object_ for object_ in objects}
    for feature in footprints:
        crown_name = (
            f"{ASSET_STEM}_{feature.feature_id}_COMPACT_CROWN_DEMO_LOD{spec.level}"
        )
        crown = by_name.get(crown_name)
        if crown is None or crown.type != "MESH":
            raise ValueError(f"Missing compact crown for {feature.feature_id}")
        maximum = max(vertex.co.z for vertex in crown.data.vertices)
        if not math.isclose(maximum, feature.height_m, abs_tol=1e-5):
            raise ValueError(
                f"Feature {feature.feature_id} max {maximum} != {feature.height_m}"
            )
        crown_xy = [(vertex.co.x, vertex.co.y) for vertex in crown.data.vertices]
        for x, y in feature.points:
            if not any(
                math.isclose(x, vx, abs_tol=1e-5)
                and math.isclose(y, vy, abs_tol=1e-5)
                for vx, vy in crown_xy
            ):
                raise ValueError(f"Feature {feature.feature_id} lost source vertex")

    required_names = (
        f"{ASSET_STEM}_CENTRAL_CONTINUITY_BRIDGE_LOD{spec.level}",
        f"{ASSET_STEM}_GARDEN_REAL_FACE_DEMO_LOD{spec.level}",
        f"{ASSET_STEM}_CITY_UPPER_CONTINUITY_RETURN_LOD{spec.level}",
    )
    for required_name in required_names:
        if required_name not in by_name:
            raise ValueError(f"Missing semantic topology node: {required_name}")

    banned_tokens = ("SIGN", "YPF", "LETTER", "LOGO", "SURROUND", "NEIGHBOR")
    for object_ in objects:
        if any(token in object_.name.upper() for token in banned_tokens):
            raise ValueError(f"Forbidden semantic node: {object_.name}")
        if object_.modifiers:
            raise ValueError(f"Unapplied modifier on {object_.name}")
        if object_.type == "MESH":
            if object_.scale != Vector((1.0, 1.0, 1.0)):
                raise ValueError(f"Unapplied scale on {object_.name}")

    embedded_images = [
        image.name
        for image in bpy.data.images
        if image.source == "FILE" or image.packed_file is not None
    ]
    image_texture_nodes = [
        f"{material.name}:{node.name}"
        for material in bpy.data.materials
        if material.use_nodes and material.node_tree is not None
        for node in material.node_tree.nodes
        if node.type == "TEX_IMAGE"
    ]
    if embedded_images or image_texture_nodes:
        raise ValueError(
            "Control 3 working assets must not embed image textures: "
            f"images={embedded_images}, nodes={image_texture_nodes}"
        )
    if root.get("runtime_approved") is not False:
        raise ValueError("Runtime approval must remain false")
    if root.get("visual_gate") != "FAIL":
        raise ValueError("Visual gate must remain FAIL")


def export_raw_glb(root: bpy.types.Object, spec: LodSpec) -> Path:
    output = RAW_EXPORT_DIR / f"{ASSET_STEM}_LOD{spec.level}.raw.glb"
    select_objects(descendants(root))
    bpy.ops.export_scene.gltf(
        filepath=str(output),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_normals=True,
        export_materials="EXPORT",
        export_extras=True,
        export_cameras=False,
        export_lights=False,
    )
    return output


def main() -> None:
    ensure_output_directories()
    footprints, origin = base.load_footprints()
    raw_outputs: list[Path] = []
    try:
        bpy.context.preferences.filepaths.save_version = 0
    except AttributeError:
        pass

    for spec in LOD_SPECS:
        base.clear_scene()
        configure_scene_metadata(origin, spec)
        mats = control.materials()
        root = build_asset(footprints, origin, mats, spec)
        validate_asset(root, footprints, spec)
        raw_outputs.append(export_raw_glb(root, spec))
        if spec.level == 0:
            bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE_BLEND), compress=True)

    print(f"Control 3 working source: {SOURCE_BLEND}")
    for output in raw_outputs:
        print(f"Control 3 raw GLB: {output}")
    print(
        "Topology-only working assets complete. Visual promotion remains blocked; "
        "no public or runtime path was written."
    )


if __name__ == "__main__":
    main()
