"""Build Control6 BREP iteration 02 with a full-depth supported crown.

This bounded iteration imports the audited BREP_01 construction and changes
only the upper CITY crown loop and its straight loft.  GCBA footprints, the
nine-point vertical interface, both official heights, the 3.0/37.6 m river
bow, bilateral city fins and all lower BODY_SECTIONS remain byte-for-byte
defined by BREP_01.  The new crown is an explicit six-edge polygon resampled
along straight segments for one-to-one loft correspondence; it is not a curve,
patch, fit or floating slab.
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path
from typing import Sequence

import bpy


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
I1_SCRIPT = SCRIPT_PATH.with_name("build_tower_control6_brep.py")
SPEC = importlib.util.spec_from_file_location("vmc_control6_brep01_base", I1_SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load audited BREP_01 builder from {I1_SCRIPT}")
i1 = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = i1
SPEC.loader.exec_module(i1)


ASSET_ID = "VMC_TOWER_CONTROL6_BREP_02"
CLASSIFICATION = (
    "CONTROL 6 BREP 02 / EXACT GCBA BASE + FULL-DEPTH POLYGON CROWN / "
    "DEMO / NO VERIFICADO"
)
SOURCE_BLEND = REPO_ROOT / f"blender/source/{ASSET_ID}.blend"
PREVIEW_DIR = REPO_ROOT / "blender/previews"
VALIDATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_validation.json"
REGISTRATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_registration.json"
CROWN_VERTICAL_START_M = 143.2

# Clockwise/CCW is normalized before resampling.  Every corner is explicitly
# inside the unchanged CITY spring loop, so the crown remains fully supported.
CROWN_CONTROL_POLYGON = (
    (-27.00, -18.00),
    (-16.00, -18.50),
    (-5.00, -8.00),
    (-8.00, 13.00),
    (-18.00, 19.00),
    (-27.00, 18.00),
)


def override_identity() -> None:
    i1.ASSET_ID = ASSET_ID
    i1.CLASSIFICATION = CLASSIFICATION
    i1.SOURCE_BLEND = SOURCE_BLEND
    i1.PREVIEW_DIR = PREVIEW_DIR
    i1.VALIDATION_PATH = VALIDATION_PATH
    i1.REGISTRATION_PATH = REGISTRATION_PATH
    i1.CROWN_VERTICAL_START_M = CROWN_VERTICAL_START_M
    i1.override_helper_identity()


def allocate_closed_intervals(
    polygon: Sequence[tuple[float, float]], target_count: int
) -> list[int]:
    edges = list(zip(polygon, (*polygon[1:], polygon[0]), strict=True))
    if target_count < len(edges):
        raise ValueError("Crown correspondence cannot drop a control corner")
    lengths = [math.dist(start, end) for start, end in edges]
    extras = target_count - len(edges)
    exact = [extras * length / sum(lengths) for length in lengths]
    assigned = [1 + int(math.floor(value)) for value in exact]
    remainder = target_count - sum(assigned)
    order = sorted(
        range(len(edges)),
        key=lambda index: (exact[index] - math.floor(exact[index]), lengths[index]),
        reverse=True,
    )
    for index in order[:remainder]:
        assigned[index] += 1
    return assigned


def resample_closed_polygon(
    polygon: Sequence[tuple[float, float]], target_count: int
) -> tuple[tuple[float, float], ...]:
    polygon = i1.ensure_ccw(polygon)
    intervals = allocate_closed_intervals(polygon, target_count)
    result: list[tuple[float, float]] = []
    for (start, end), count in zip(
        zip(polygon, (*polygon[1:], polygon[0]), strict=True), intervals, strict=True
    ):
        for index in range(count):
            result.append(i1.cage02.mix_point(start, end, index / count))
    if len(result) != target_count:
        raise ValueError(f"Crown correspondence changed: {len(result)} != {target_count}")
    return tuple(result)


def build_breps(datums: dict[int, object], root: bpy.types.Object):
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
    city_spring_loop = city_body_loops[-1][1]
    crown_loop = resample_closed_polygon(
        CROWN_CONTROL_POLYGON, len(city_spring_loop)
    )
    unsupported = [
        point for point in crown_loop if not i1.point_in_polygon(point, city_spring_loop)
    ]
    if unsupported:
        raise ValueError(f"BREP_02 crown left its CITY support: {unsupported[:3]}")
    city_loops = [
        *city_body_loops,
        (CROWN_VERTICAL_START_M, crown_loop),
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
    }


def validate(objects, build_data, datum_sha256):
    result = original_validate(objects, build_data, datum_sha256)
    result["geometry"]["city_crown_demo"] = {
        "spring_height_m": i1.CROWN_SPRING_M,
        "vertical_start_m": CROWN_VERTICAL_START_M,
        "top_height_m": i1.base.CITY_HEIGHT_M,
        "control_polygon_m": [list(point) for point in CROWN_CONTROL_POLYGON],
        "resampled_vertex_count": len(build_data["city_crown_loop"]),
        "construction": "six explicit corners resampled only along straight edges",
        "full_depth_directional_read": True,
        "contained_by_spring_loop": True,
        "overhang_faces": 0,
        "underside_faces": 0,
        "floating_masses": 0,
        "top_cap": "flat coplanar triangles bounded by explicit polygon loop",
        "dimensions_are_survey": False,
    }
    result["known_risks"] = [
        "Only the exact base/interface and official heights are source-grounded; the BREP_02 upper crown remains a DEMO camera-calibration hypothesis.",
        "BREP_02 changes only the CITY crown loop and its straight loft; every lower loop and protected bow/fin feature remains inherited from BREP_01.",
        "No Stage 2, PBR, GLB, runtime integration, logo or deployment is authorized.",
    ]
    result["gates"]["visual_gate"] = "PENDING_CONTROL6_BREP02_ENVELOPE_GATE"
    return result


def create_root(datum_sha256: str) -> bpy.types.Object:
    root = original_create_root(datum_sha256)
    root["control6_predecessor"] = (
        "VMC_TOWER_CONTROL6_BREP_01 / ITERATION01_FAIL_RECALIBRATE_BREP"
    )
    root["iteration"] = 2
    root["bounded_change"] = "UPPER_CITY_CROWN_LOOP_AND_STRAIGHT_LOFT_ONLY"
    root["visual_gate"] = "PENDING_CONTROL6_BREP02_REVIEW"
    return root


def write_readme_text() -> None:
    text = bpy.data.texts.new(f"{ASSET_ID}_README")
    text.write(
        "\n".join(
            (
                ASSET_ID,
                CLASSIFICATION,
                "Control6 iteration 02: BREP_01 lower solids frozen.",
                "Only the supported full-depth CITY crown loop and straight loft changed.",
                "Six explicit plan corners are resampled along straight edges; no patches, harmonic map, quadratic fit or spline.",
                "Exact GCBA footprints/interface, heights, river bow and bilateral fins remain unchanged.",
                "No Stage 2, PBR, GLB, runtime integration, publication, logo or deployment.",
            )
        )
    )


override_identity()
original_validate = i1.validate
original_create_root = i1.create_root
i1.build_breps = build_breps
i1.validate = validate
i1.create_root = create_root
i1.write_readme_text = write_readme_text


def main() -> None:
    i1.main()
    bpy.context.scene["visual_gate"] = "PENDING_CONTROL6_BREP02_REVIEW"
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE_BLEND), check_existing=False)


if __name__ == "__main__":
    main()
