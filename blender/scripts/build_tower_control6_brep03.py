"""Build the final bounded Control6 BREP iteration 03.

BREP_03 freezes the complete BREP_02 CITY solid, both exact GCBA base loops,
the nine-point vertical interface, official heights, the 3.0 / 37.6 m RIVER
bow, bilateral CITY fins and the supported BREP_02 high crown.  Its only
geometric degree of freedom is the pair of explicit RIVER shoulder chains
above the exact base.  The low roof remains the cap of that same closed solid;
no canopy, wing, underside, cusp, disconnected slab or floating mass is made.

The RIVER_LOW_ROOF semantic masks are validation-only renders of the existing
top-cap face set.  A transient zero-thickness copy is removed before saving the
source .blend, so it cannot become runtime geometry or an arbitrary volume.
"""

from __future__ import annotations

import importlib.util
import json
import math
import struct
import sys
from pathlib import Path
from typing import Sequence

import bpy


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
I2_SCRIPT = SCRIPT_PATH.with_name("build_tower_control6_brep02.py")
SPEC = importlib.util.spec_from_file_location("vmc_control6_brep02_base", I2_SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load audited BREP_02 builder from {I2_SCRIPT}")
i2 = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = i2
SPEC.loader.exec_module(i2)

i1 = i2.i1

ASSET_ID = "VMC_TOWER_CONTROL6_BREP_03"
CLASSIFICATION = (
    "CONTROL 6 BREP 03 / FROZEN BREP02 CITY + CALIBRATED RIVER SHOULDERS / "
    "DEMO / NO VERIFICADO"
)
SOURCE_BLEND = REPO_ROOT / f"blender/source/{ASSET_ID}.blend"
PREVIEW_DIR = REPO_ROOT / "blender/previews"
VALIDATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_validation.json"
REGISTRATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_registration.json"

# Explicit per-vertex plan offsets for the only authorized RIVER controls.
# Index 0/32 are exact interface endpoints; 7/25 are frozen tangent guides;
# 8..24 are the frozen 17-sample circular bow.  Offsets therefore touch only
# discrete shoulder vertices 1..6 and 26..31.  The exact z=0.35 footprint uses
# morph=0 and remains byte-for-byte defined by the GCBA datum.
RIVER_SHOULDER_OFFSETS_M = {
    1: (0.0, -2.5),
    2: (0.0, -5.5),
    3: (0.0, -8.0),
    4: (0.0, -9.0),
    5: (0.0, -8.0),
    6: (0.0, -5.0),
    26: (0.0, 5.0),
    27: (0.0, 8.0),
    28: (0.0, 9.0),
    29: (0.0, 8.0),
    30: (0.0, 5.5),
    31: (0.0, 2.5),
}

_semantic_object: bpy.types.Object | None = None


def override_identity() -> None:
    i2.ASSET_ID = ASSET_ID
    i2.CLASSIFICATION = CLASSIFICATION
    i2.SOURCE_BLEND = SOURCE_BLEND
    i2.PREVIEW_DIR = PREVIEW_DIR
    i2.VALIDATION_PATH = VALIDATION_PATH
    i2.REGISTRATION_PATH = REGISTRATION_PATH
    i2.override_identity()
    i1.ASSET_ID = ASSET_ID
    i1.CLASSIFICATION = CLASSIFICATION
    i1.SOURCE_BLEND = SOURCE_BLEND
    i1.PREVIEW_DIR = PREVIEW_DIR
    i1.VALIDATION_PATH = VALIDATION_PATH
    i1.REGISTRATION_PATH = REGISTRATION_PATH
    i1.override_helper_identity()


def calibrated_river_outer_path(
    datums: dict[int, object], seam: Sequence[tuple[float, float]]
) -> tuple[tuple[float, float], ...]:
    frozen = i1.ideal_river_outer_path(datums, seam)
    result = list(frozen)
    for index, (offset_x, offset_y) in RIVER_SHOULDER_OFFSETS_M.items():
        x, y = result[index]
        result[index] = (x + offset_x, y + offset_y)
    return tuple(result)


def frozen_i2_data(datums: dict[int, object]) -> dict[str, object]:
    seam_report = i1.canonical_shared_boundary_report(datums)
    seam = seam_report["points"]
    raw_paths = i1.raw_feature_outer_paths(datums, seam)
    city_ideal_outer = i1.ideal_city_outer_path(datums, seam)
    river_ideal_outer = i1.ideal_river_outer_path(datums, seam)
    city_body_loops = [
        (
            z,
            i1.compose_city_loop(
                i1.blend_paths(raw_paths["city"], city_ideal_outer, morph), seam
            ),
        )
        for z, morph in i1.BODY_SECTIONS
    ]
    river_loops = [
        (
            z,
            i1.compose_river_loop(
                seam, i1.blend_paths(raw_paths["river"], river_ideal_outer, morph)
            ),
        )
        for z, morph in i1.BODY_SECTIONS
    ]
    crown_loop = i2.resample_closed_polygon(
        i2.CROWN_CONTROL_POLYGON, len(city_body_loops[-1][1])
    )
    return {
        "seam": seam,
        "river_ideal_outer": river_ideal_outer,
        "city_loops": [
            *city_body_loops,
            (i2.CROWN_VERTICAL_START_M, crown_loop),
            (i1.base.CITY_HEIGHT_M, crown_loop),
        ],
        "river_loops": river_loops,
        "city_crown_loop": crown_loop,
    }


def make_semantic_low_roof_object(
    river_object: bpy.types.Object, parent: bpy.types.Object
) -> bpy.types.Object:
    """Duplicate only the existing RIVER_LOW_ROOF face-set as a transient pass."""

    face_sets = json.loads(river_object["face_sets"])
    expected_face_count = face_sets.get("RIVER_LOW_ROOF", 0)
    if expected_face_count != 40:
        raise ValueError(
            f"RIVER_LOW_ROOF face-set changed: {expected_face_count} != 40"
        )
    source = river_object.data
    top_z = max(vertex.co.z for vertex in source.vertices)
    top_polygons = [
        polygon
        for polygon in source.polygons
        if all(
            math.isclose(source.vertices[index].co.z, top_z, abs_tol=1e-6)
            for index in polygon.vertices
        )
    ]
    if len(top_polygons) != expected_face_count:
        raise ValueError(
            f"RIVER low-roof source polygons changed: {len(top_polygons)}"
        )
    source_indices = sorted(
        {index for polygon in top_polygons for index in polygon.vertices}
    )
    remap = {source_index: index for index, source_index in enumerate(source_indices)}
    vertices = [tuple(source.vertices[index].co) for index in source_indices]
    faces = [
        tuple(remap[index] for index in polygon.vertices)
        for polygon in top_polygons
    ]
    mesh = bpy.data.meshes.new(f"{ASSET_ID}_RIVER_LOW_ROOF_SEMANTIC_TRANSIENT_MESH")
    mesh.from_pydata(vertices, [], faces)
    if mesh.validate(verbose=False):
        raise ValueError("Blender repaired the derived RIVER_LOW_ROOF semantic mesh")
    mesh.update(calc_edges=True)
    object_ = bpy.data.objects.new(
        f"{ASSET_ID}_RIVER_LOW_ROOF_SEMANTIC_TRANSIENT", mesh
    )
    bpy.context.scene.collection.objects.link(object_)
    object_.parent = parent
    object_.hide_render = True
    object_["validation_only"] = True
    object_["semantic_source_object"] = river_object.name
    object_["semantic_source_face_set"] = "RIVER_LOW_ROOF"
    object_["runtime_candidate"] = False
    return object_


def build_breps(datums: dict[int, object], root: bpy.types.Object):
    global _semantic_object

    baseline = frozen_i2_data(datums)
    seam_report = i1.canonical_shared_boundary_report(datums)
    seam = seam_report["points"]
    raw_paths = i1.raw_feature_outer_paths(datums, seam)
    city_ideal_outer = i1.ideal_city_outer_path(datums, seam)
    river_ideal_outer = calibrated_river_outer_path(datums, seam)

    city_body_loops = [
        (
            z,
            i1.compose_city_loop(
                i1.blend_paths(raw_paths["city"], city_ideal_outer, morph), seam
            ),
        )
        for z, morph in i1.BODY_SECTIONS
    ]
    river_loops = [
        (
            z,
            i1.compose_river_loop(
                seam, i1.blend_paths(raw_paths["river"], river_ideal_outer, morph)
            ),
        )
        for z, morph in i1.BODY_SECTIONS
    ]
    crown_loop = i2.resample_closed_polygon(
        i2.CROWN_CONTROL_POLYGON, len(city_body_loops[-1][1])
    )
    if any(
        not i1.point_in_polygon(point, city_body_loops[-1][1])
        for point in crown_loop
    ):
        raise ValueError("Frozen BREP_02 crown left its frozen CITY support")
    city_loops = [
        *city_body_loops,
        (i2.CROWN_VERTICAL_START_M, crown_loop),
        (i1.base.CITY_HEIGHT_M, crown_loop),
    ]

    clay = i1.base.make_clay_material(
        "MAT_CONTROL6_BREP_SINGLE_CLAY", (0.56, 0.60, 0.62, 1.0), 0.58
    )
    city_object, city_builder, city_indices = i1.create_loft_solid(
        f"{ASSET_ID}_CITY_SOLID",
        city_loops,
        i1.city_side_face_set,
        "CITY_HIGH_ROOF",
        clay,
        root,
    )
    river_object, river_builder, river_indices = i1.create_loft_solid(
        f"{ASSET_ID}_RIVER_SOLID",
        river_loops,
        i1.river_side_face_set,
        "RIVER_LOW_ROOF",
        clay,
        root,
    )
    city_object["gcba_feature_id"] = i1.base.CITY_ID
    river_object["gcba_feature_id"] = i1.base.RIVER_ID
    city_object["official_height_m"] = i1.base.CITY_HEIGHT_M
    river_object["official_height_m"] = i1.base.RIVER_HEIGHT_M
    city_object["crown_supported_inside_spring_loop"] = True
    river_object["circular_bow_sagitta_m_demo"] = i1.RIVER_SAGITTA_M
    river_object["authorized_shoulder_indices"] = json.dumps(
        sorted(RIVER_SHOULDER_OFFSETS_M)
    )

    _semantic_object = make_semantic_low_roof_object(river_object, root)
    return {"city": city_object, "river": river_object}, {
        "seam_report": seam_report,
        "seam": seam,
        "raw_paths": raw_paths,
        "city_ideal_outer": city_ideal_outer,
        "river_ideal_outer": river_ideal_outer,
        "city_loops": city_loops,
        "river_loops": river_loops,
        "city_crown_loop": crown_loop,
        "city_builder": city_builder,
        "river_builder": river_builder,
        "city_indices": city_indices,
        "river_indices": river_indices,
        "frozen_i2": baseline,
    }


def max_loop_delta(
    first: Sequence[tuple[float, Sequence[tuple[float, float]]]],
    second: Sequence[tuple[float, Sequence[tuple[float, float]]]],
) -> float:
    values = []
    for (first_z, first_points), (second_z, second_points) in zip(
        first, second, strict=True
    ):
        values.append(abs(first_z - second_z))
        values.extend(
            math.dist(first_point, second_point)
            for first_point, second_point in zip(
                first_points, second_points, strict=True
            )
        )
    return max(values, default=0.0)


def polygon_self_intersections(
    points: Sequence[tuple[float, float]], tolerance: float = 1e-9
) -> int:
    """Count strict crossings between non-adjacent polygon edges."""

    def orientation(
        first: tuple[float, float],
        second: tuple[float, float],
        third: tuple[float, float],
    ) -> float:
        return (second[0] - first[0]) * (third[1] - first[1]) - (
            second[1] - first[1]
        ) * (third[0] - first[0])

    count = 0
    edge_count = len(points)
    for first_index in range(edge_count):
        first = points[first_index]
        second = points[(first_index + 1) % edge_count]
        for second_index in range(first_index + 1, edge_count):
            if second_index in {
                first_index,
                (first_index + 1) % edge_count,
                (first_index - 1) % edge_count,
            }:
                continue
            third = points[second_index]
            fourth = points[(second_index + 1) % edge_count]
            first_side = orientation(first, second, third)
            second_side = orientation(first, second, fourth)
            third_side = orientation(third, fourth, first)
            fourth_side = orientation(third, fourth, second)
            if (
                first_side * second_side < -tolerance
                and third_side * fourth_side < -tolerance
            ):
                count += 1
    return count


def blender_float(value: float) -> float:
    """Round a Python float exactly as Blender stores mesh coordinates."""

    return struct.unpack("f", struct.pack("f", value))[0]


original_validate = i2.validate
original_create_root = i2.create_root
original_write_readme_text = i2.write_readme_text
original_render_masks = i1.cage03.render_silhouette_masks


def validate(objects, build_data, datum_sha256):
    result = original_validate(objects, build_data, datum_sha256)
    baseline = build_data["frozen_i2"]
    city_delta = max_loop_delta(build_data["city_loops"], baseline["city_loops"])
    if city_delta > 1e-12:
        raise ValueError(f"BREP_03 changed frozen BREP_02 CITY loops: {city_delta}")
    city_first_280 = [
        tuple(blender_float(value) for value in (*point, z))
        for z, loop in baseline["city_loops"][:7]
        for point in loop
    ]
    actual_city_first_280 = [
        tuple(vertex.co) for vertex in objects["city"].data.vertices[:280]
    ]
    first_280_delta = max(
        math.dist(expected, actual)
        for expected, actual in zip(
            city_first_280, actual_city_first_280, strict=True
        )
    )
    if first_280_delta > 1e-12:
        raise ValueError(f"BREP_03 changed frozen CITY first 280 vertices: {first_280_delta}")

    base_delta = max(
        math.dist(first, second)
        for first, second in zip(
            build_data["river_loops"][0][1],
            baseline["river_loops"][0][1],
            strict=True,
        )
    )
    if base_delta > 1e-12:
        raise ValueError(f"BREP_03 changed exact RIVER footprint: {base_delta}")
    ideal_delta_by_index = [
        math.dist(first, second)
        for first, second in zip(
            build_data["river_ideal_outer"],
            baseline["river_ideal_outer"],
            strict=True,
        )
    ]
    changed_indices = [
        index for index, delta in enumerate(ideal_delta_by_index) if delta > 1e-12
    ]
    if changed_indices != sorted(RIVER_SHOULDER_OFFSETS_M):
        raise ValueError(f"BREP_03 changed unauthorized RIVER controls: {changed_indices}")
    protected_indices = [0, 7, *range(8, 25), 25, 32]
    protected_delta = max(ideal_delta_by_index[index] for index in protected_indices)
    if protected_delta > 1e-12:
        raise ValueError(f"BREP_03 changed seam/bow/tangent controls: {protected_delta}")

    baseline_river_vertices = [
        tuple(blender_float(value) for value in (*point, z))
        for z, loop in baseline["river_loops"]
        for point in loop
    ]
    bottom_center = i1.base.polygon_centroid(baseline["river_loops"][0][1])
    top_center = i1.base.polygon_centroid(baseline["river_loops"][-1][1])
    baseline_river_vertices.extend(
        (
            tuple(
                blender_float(value)
                for value in (*bottom_center, baseline["river_loops"][0][0])
            ),
            tuple(
                blender_float(value)
                for value in (*top_center, baseline["river_loops"][-1][0])
            ),
        )
    )
    actual_river_vertices = [
        tuple(vertex.co) for vertex in objects["river"].data.vertices
    ]
    river_mesh_deltas = [
        math.dist(expected, actual)
        for expected, actual in zip(
            baseline_river_vertices, actual_river_vertices, strict=True
        )
    ]
    river_changed_mesh_vertices = sum(delta > 1e-9 for delta in river_mesh_deltas)
    expected_river_changed_mesh_vertices = (
        len(RIVER_SHOULDER_OFFSETS_M) * (len(i1.BODY_SECTIONS) - 1) + 1
    )
    if river_changed_mesh_vertices != expected_river_changed_mesh_vertices:
        raise ValueError(
            "BREP_03 unexpected RIVER mesh-coordinate change count: "
            f"{river_changed_mesh_vertices} != {expected_river_changed_mesh_vertices}"
        )

    self_intersections = [
        polygon_self_intersections(loop)
        for _, loop in build_data["river_loops"]
    ]
    if any(self_intersections):
        raise ValueError(
            f"BREP_03 RIVER shoulder loops self-intersect: {self_intersections}"
        )

    face_sets = json.loads(objects["river"]["face_sets"])
    if face_sets.get("RIVER_LOW_ROOF") != 40:
        raise ValueError(f"BREP_03 lost RIVER_LOW_ROOF face-set: {face_sets}")
    result["geometry"]["bounded_i3_change_audit"] = {
        "city_all_loops_max_delta_m": city_delta,
        "city_first_280_vertices_max_delta_m": first_280_delta,
        "city_crown_i2_max_delta_m": max(
            math.dist(first, second)
            for first, second in zip(
                build_data["city_crown_loop"],
                baseline["city_crown_loop"],
                strict=True,
            )
        ),
        "river_exact_base_max_delta_m": base_delta,
        "river_interface_bow_tangent_max_delta_m": protected_delta,
        "river_controlled_loop_vertex_changes": len(RIVER_SHOULDER_OFFSETS_M)
        * (len(i1.BODY_SECTIONS) - 1),
        "river_derived_low_roof_centroid_vertex_changes": 1,
        "river_total_changed_mesh_vertices": river_changed_mesh_vertices,
        "river_unchanged_mesh_vertices": len(river_mesh_deltas)
        - river_changed_mesh_vertices,
        "authorized_river_shoulder_indices": changed_indices,
        "authorized_river_shoulder_offsets_m": {
            str(index): list(RIVER_SHOULDER_OFFSETS_M[index])
            for index in changed_indices
        },
        "river_low_roof_face_set_face_count": face_sets["RIVER_LOW_ROOF"],
        "river_loop_self_intersections": self_intersections,
        "semantic_pass_source": "existing RIVER_LOW_ROOF top-cap face set",
        "semantic_pass_runtime_geometry": False,
    }
    result["known_risks"] = [
        "All non-GCBA shoulder dimensions remain camera-calibrated DEMO / NO VERIFICADO hypotheses.",
        "BREP_03 is the final Control6 iteration; a quantitative failure closes Control6 without PBR, GLB or runtime promotion.",
        "The RIVER_LOW_ROOF pass is a validation-only projection of the existing face set, not extra geometry in the saved asset.",
        "No Stage 2, PBR, GLB, runtime integration, logo or deployment is authorized by this build.",
    ]
    result["gates"]["visual_gate"] = "PENDING_CONTROL6_BREP03_FINAL_ENVELOPE_GATE"
    return result


def create_root(datum_sha256: str) -> bpy.types.Object:
    root = original_create_root(datum_sha256)
    root["control6_predecessor"] = "VMC_TOWER_CONTROL6_BREP_02 / QUANTITATIVE_FAIL"
    root["iteration"] = 3
    root["bounded_change"] = "RIVER_SHOULDER_AND_EXISTING_LOW_ROOF_FACE_SET_ONLY"
    root["visual_gate"] = "PENDING_CONTROL6_BREP03_FINAL_REVIEW"
    return root


def write_readme_text() -> None:
    text = bpy.data.texts.new(f"{ASSET_ID}_README")
    text.write(
        "\n".join(
            (
                ASSET_ID,
                CLASSIFICATION,
                "Final Control6 iteration 03: complete BREP_02 CITY solid frozen.",
                "Exact footprints/interface, official heights, RIVER bow/tangent guides, CITY fins and BREP_02 crown frozen.",
                "Only explicit RIVER shoulder vertices 1..6 and 26..31 change above the exact base.",
                "RIVER_LOW_ROOF semantic masks derive from the existing top-cap face set; no extra saved volume.",
                "No Stage 2, PBR, GLB, runtime integration, publication, logo or deployment.",
            )
        )
    )


def render_masks_with_semantic(
    cameras: dict[str, bpy.types.Object], envelope: bpy.types.Object
) -> list[str]:
    global _semantic_object

    alpha_outputs = original_render_masks(cameras, envelope)
    semantic = _semantic_object
    if semantic is None:
        raise RuntimeError("RIVER_LOW_ROOF semantic object was not built")
    scene = bpy.context.scene
    view_layer = bpy.context.view_layer
    material = i1.cage03.make_mask_material()
    prior_transparent = scene.render.film_transparent
    prior_override = view_layer.material_override
    mesh_objects = [object_ for object_ in scene.objects if object_.type == "MESH"]
    hide_state = {object_: object_.hide_render for object_ in mesh_objects}
    outputs: list[str] = []
    try:
        for object_ in mesh_objects:
            object_.hide_render = object_ is not semantic
        semantic.hide_render = False
        scene.render.film_transparent = True
        view_layer.material_override = material
        for name in ("C4_CITY", "C4_RIVER", "C4_OBLIQUE", "C4_ELEVATED"):
            scene.camera = cameras[name]
            scene.render.filepath = str(
                PREVIEW_DIR / f"{ASSET_ID}_{name}_RIVER_LOW_ROOF_MASK.png"
            )
            bpy.ops.render.render(write_still=True)
            outputs.append(str(Path(scene.render.filepath).relative_to(REPO_ROOT)))
    finally:
        view_layer.material_override = prior_override
        scene.render.film_transparent = prior_transparent
        for object_, hidden in hide_state.items():
            object_.hide_render = hidden
        mesh = semantic.data
        bpy.data.objects.remove(semantic, do_unlink=True)
        bpy.data.meshes.remove(mesh, do_unlink=True)
        _semantic_object = None
    scene["river_low_roof_semantic_masks"] = json.dumps(outputs)
    return alpha_outputs


override_identity()
i1.build_breps = build_breps
i1.validate = validate
i1.create_root = create_root
i1.write_readme_text = write_readme_text
i1.cage03.render_silhouette_masks = render_masks_with_semantic


def main() -> None:
    i1.main()
    validation = json.loads(VALIDATION_PATH.read_text(encoding="utf-8"))
    validation["artifacts"]["river_low_roof_semantic_masks"] = [
        str(
            (
                PREVIEW_DIR
                / f"{ASSET_ID}_{name}_RIVER_LOW_ROOF_MASK.png"
            ).relative_to(REPO_ROOT)
        )
        for name in ("C4_CITY", "C4_RIVER", "C4_OBLIQUE", "C4_ELEVATED")
    ]
    validation["geometry"]["mesh_object_count_saved"] = sum(
        object_.type == "MESH" for object_ in bpy.context.scene.objects
    )
    if validation["geometry"]["mesh_object_count_saved"] != 3:
        # The two solids plus the preview ground are expected; the transient
        # semantic face-set copy must already be gone.
        raise ValueError(
            "Transient low-roof semantic mesh leaked into the saved source"
        )
    VALIDATION_PATH.write_text(
        json.dumps(validation, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    bpy.context.scene["visual_gate"] = "PENDING_CONTROL6_BREP03_FINAL_REVIEW"
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE_BLEND), check_existing=False)


if __name__ == "__main__":
    main()
