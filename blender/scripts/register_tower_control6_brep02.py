"""Register Control6 BREP_02 with the frozen four-view envelope gate."""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
I1_SCRIPT = SCRIPT_PATH.with_name("register_tower_control6_brep.py")
SPEC = importlib.util.spec_from_file_location("vmc_control6_brep01_registration", I1_SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load BREP_01 registration from {I1_SCRIPT}")
i1 = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = i1
SPEC.loader.exec_module(i1)


ASSET_ID = "VMC_TOWER_CONTROL6_BREP_02"
VALIDATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_validation.json"
REGISTRATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_registration.json"
PREVIEW_DIR = REPO_ROOT / "blender/previews"

i1.ASSET_ID = ASSET_ID
i1.VALIDATION_PATH = VALIDATION_PATH
i1.REGISTRATION_PATH = REGISTRATION_PATH
i1.PREVIEW_DIR = PREVIEW_DIR
i1.metric.ASSET_ID = ASSET_ID
i1.metric.VALIDATION_PATH = VALIDATION_PATH
i1.metric.REGISTRATION_PATH = REGISTRATION_PATH
i1.metric.PREVIEW_DIR = PREVIEW_DIR
i1.metric.base.ASSET_ID = ASSET_ID
i1.metric.base.VALIDATION_PATH = VALIDATION_PATH
i1.metric.base.REGISTRATION_PATH = REGISTRATION_PATH
i1.metric.base.PREVIEW_DIR = PREVIEW_DIR


def regional_reference_to_model_metrics(view: dict[str, object]) -> dict[str, object]:
    """Localize failures without changing the frozen aggregate gate metric."""

    reference_size = tuple(view["reference"]["size_px"])
    reference_height = math.dist(
        (
            view["reference"]["axis_top_normalized"][0] * reference_size[0],
            view["reference"]["axis_top_normalized"][1] * reference_size[1],
        ),
        (
            view["reference"]["axis_bottom_normalized"][0] * reference_size[0],
            view["reference"]["axis_bottom_normalized"][1] * reference_size[1],
        ),
    )
    outline, _ = i1.metric.base.mask_outline(REPO_ROOT / view["model_mask"]["path"])
    matrix = view["fit"]["matrix_model_px_to_reference_px"]
    model_points = [
        i1.metric.base.transform_point(point, matrix) for point in outline
    ]
    model_tree = i1.metric.build_kd(list(model_points))
    exclusions = [
        i1.metric.base.normalized_points(item["polygon"], reference_size)
        for item in view["reference"]["exclusions_normalized"]
    ]
    result: dict[str, object] = {}
    for semantic_id in ("outer_left", "outer_right", "crown_high", "crown_low"):
        polyline = view["reference"]["semantic_polylines_normalized"].get(
            semantic_id
        )
        if polyline is None:
            continue
        points = i1.metric.sample_polyline(
            i1.metric.base.normalized_points(polyline, reference_size)
        )
        points = [
            point
            for point in points
            if not any(
                i1.metric.point_in_polygon(point, polygon)
                for polygon in exclusions
            )
        ]
        distances = [
            100.0
            * math.sqrt(i1.metric.nearest_distance_squared(model_tree, point))
            / reference_height
            for point in points
        ]
        if not distances:
            continue
        p95 = i1.metric.percentile(distances, 95.0)
        maximum = max(distances)
        result[semantic_id] = {
            "sample_count": len(distances),
            "p50_percent_height": round(
                i1.metric.percentile(distances, 50.0), 6
            ),
            "p95_percent_height": round(p95, 6),
            "maximum_percent_height": round(maximum, 6),
            "passes_i2_limits": p95 <= 3.0 and maximum <= 6.0,
            "direction": "public-reference semantic polyline to registered model alpha outline",
        }
    return result


def main() -> None:
    i1.main()
    registration = json.loads(REGISTRATION_PATH.read_text(encoding="utf-8"))
    validation = json.loads(VALIDATION_PATH.read_text(encoding="utf-8"))
    quantitative_pass = registration["threshold_policy"]["quantitative_gate_pass"]
    for view in registration["views"].values():
        view["metrics"]["reason_full_gate_blocked"] = (
            "Control6 iteration 02 is envelope-only; Stage 2 semantic geometry is not authorized"
        )
        view["blocking_reasons"][0] = (
            "Only the Control6 outer/crown envelope metric is scoreable in iteration 02."
        )
        view["regional_reference_to_model_metrics"] = (
            regional_reference_to_model_metrics(view)
        )
    registration["iteration_policy"] = {
        "method": "Control6 polygon B-rep",
        "current_iteration": 2,
        "maximum_iterations": 3,
        "decision": (
            "PENDING_INDEPENDENT_VISUAL_REVIEW"
            if quantitative_pass
            else "ITERATION02_FAIL_RESERVE_I3_LOW_ROOF_EDGE_AND_SHOULDER_LOOPS_ONLY"
        ),
    }
    registration["failure_localization"] = {
        "passing_region": (
            "crown_high passes P95 <= 3% and maximum <= 6% in every view; "
            "freeze the BREP_02 crown control polygon"
        ),
        "dominant_regions": {
            "C4_CITY": ["outer_left", "outer_right"],
            "C4_RIVER": ["outer_right", "crown_low"],
            "C4_OBLIQUE": ["outer_left", "outer_right", "crown_low"],
            "C4_ELEVATED": ["outer_right", "crown_low"],
        },
        "measurement_constraint": (
            "crown_low is an internal/semantic low-roof edge in the public annotations, "
            "while the model source used by the frozen metric is only the exterior alpha-mask outline; "
            "that source cannot contain a visible internal roof edge"
        ),
        "single_iteration03_hypothesis": {
            "scope": (
                "freeze footprints, interface, heights, bow, fins and BREP_02 high crown; "
                "recalibrate only discrete outer shoulder/low-roof loops"
            ),
            "measurement": (
                "add a face-set semantic edge pass for RIVER_LOW_ROOF and compare crown_low "
                "to that pass; retain the alpha-outline metric for outer_left, outer_right and crown_high"
            ),
            "reason": (
                "separates the remaining geometric shoulder error from the current source/semantic mismatch "
                "without manufacturing a canopy, wing, cusp or floating mass"
            ),
        },
    }
    registration["status"] = (
        "CONTROL6_BREP02_ENVELOPE_GATE_PASS_FULL_GATE_BLOCKED"
        if quantitative_pass
        else "CONTROL6_BREP02_ENVELOPE_GATE_FAIL_FULL_GATE_BLOCKED"
    )
    registration["visual_gate_policy"]["status"] = (
        "PENDING_INDEPENDENT_REVIEW"
        if quantitative_pass
        else "BLOCKED_BY_QUANTITATIVE_GATE"
    )
    REGISTRATION_PATH.write_text(
        json.dumps(registration, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    validation["registration"] = {
        **validation["registration"],
        "status": registration["status"],
        "iteration_policy": registration["iteration_policy"],
        "failure_localization": registration["failure_localization"],
    }
    validation["gates"]["visual_gate"] = (
        "PENDING_INDEPENDENT_REVIEW"
        if quantitative_pass
        else "FAIL_QUANTITATIVE_ENVELOPE_GATE"
    )
    VALIDATION_PATH.write_text(
        json.dumps(validation, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(registration["threshold_policy"], indent=2, sort_keys=True))
    print(registration["iteration_policy"]["decision"])


if __name__ == "__main__":
    main()
