"""Register final Control6 BREP_03 with split alpha/face-set sources.

The exterior alpha outline remains the source for outer_left, outer_right and
crown_high.  The sparse crown_low public trace is compared reference-to-model
against a validation render of the existing RIVER_LOW_ROOF top-cap face set;
this avoids pretending that an internal roof edge can exist in exterior alpha.
No hidden public contour is extrapolated and the frozen 2D similarity fit is
the only registration transform.
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path
from typing import Sequence

from PIL import Image, ImageDraw, ImageFont


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
I2_SCRIPT = SCRIPT_PATH.with_name("register_tower_control6_brep02.py")
SPEC = importlib.util.spec_from_file_location(
    "vmc_control6_brep02_registration_base", I2_SCRIPT
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load BREP_02 registration from {I2_SCRIPT}")
i2 = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = i2
SPEC.loader.exec_module(i2)

metric = i2.i1.metric
base = metric.base

ASSET_ID = "VMC_TOWER_CONTROL6_BREP_03"
VALIDATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_validation.json"
REGISTRATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_registration.json"
PREVIEW_DIR = REPO_ROOT / "blender/previews"
P95_LIMIT_PERCENT = 3.0
MAXIMUM_LIMIT_PERCENT = 6.0
ALPHA_IDS = ("outer_left", "outer_right", "crown_high")

for module in (i2, i2.i1, metric, base):
    module.ASSET_ID = ASSET_ID
    module.VALIDATION_PATH = VALIDATION_PATH
    module.REGISTRATION_PATH = REGISTRATION_PATH
    module.PREVIEW_DIR = PREVIEW_DIR


def reference_height(view: dict[str, object]) -> float:
    size = tuple(view["reference"]["size_px"])
    return math.dist(
        (
            view["reference"]["axis_top_normalized"][0] * size[0],
            view["reference"]["axis_top_normalized"][1] * size[1],
        ),
        (
            view["reference"]["axis_bottom_normalized"][0] * size[0],
            view["reference"]["axis_bottom_normalized"][1] * size[1],
        ),
    )


def exclusions(view: dict[str, object]) -> list[list[tuple[float, float]]]:
    size = tuple(view["reference"]["size_px"])
    return [
        base.normalized_points(item["polygon"], size)
        for item in view["reference"]["exclusions_normalized"]
    ]


def visible_reference_points(
    view: dict[str, object], semantic_ids: Sequence[str]
) -> tuple[list[tuple[float, float]], list[str]]:
    size = tuple(view["reference"]["size_px"])
    semantic = view["reference"]["semantic_polylines_normalized"]
    points: list[tuple[float, float]] = []
    visible_ids: list[str] = []
    for semantic_id in semantic_ids:
        polyline = semantic.get(semantic_id)
        if polyline is None:
            continue
        visible_ids.append(semantic_id)
        points.extend(metric.sample_polyline(base.normalized_points(polyline, size)))
    blocked = exclusions(view)
    return (
        [
            point
            for point in points
            if not any(metric.point_in_polygon(point, polygon) for polygon in blocked)
        ],
        visible_ids,
    )


def transformed_outline(
    view: dict[str, object], mask_path: Path
) -> list[tuple[float, float]]:
    outline, _ = base.mask_outline(mask_path)
    matrix = view["fit"]["matrix_model_px_to_reference_px"]
    return [base.transform_point(point, matrix) for point in outline]


def alpha_symmetric_metrics(
    view: dict[str, object]
) -> tuple[dict[str, object], list[float]]:
    reference_points, visible_ids = visible_reference_points(view, ALPHA_IDS)
    if not reference_points:
        raise ValueError("BREP_03 alpha metric has no visible public samples")
    mask_path = REPO_ROOT / view["model_mask"]["path"]
    model_points = transformed_outline(view, mask_path)
    blocked = exclusions(view)
    height = reference_height(view)
    buffer = 0.06 * height
    minimum_x = min(point[0] for point in reference_points)
    maximum_x = max(point[0] for point in reference_points)
    minimum_y = min(point[1] for point in reference_points)
    maximum_y = max(point[1] for point in reference_points)
    model_points = [
        point
        for point in model_points
        if minimum_x - buffer <= point[0] <= maximum_x + buffer
        and minimum_y - buffer <= point[1] <= maximum_y + buffer
        and not any(metric.point_in_polygon(point, polygon) for polygon in blocked)
    ]
    if not model_points:
        raise ValueError("BREP_03 alpha contour has no visible samples")
    reference_tree = metric.build_kd(list(reference_points))
    model_tree = metric.build_kd(list(model_points))
    model_to_reference_px = [
        math.sqrt(metric.nearest_distance_squared(reference_tree, point))
        for point in model_points
    ]
    reference_to_model_px = [
        math.sqrt(metric.nearest_distance_squared(model_tree, point))
        for point in reference_points
    ]
    symmetric_px = metric.equal_weighted_distances(
        model_to_reference_px, reference_to_model_px
    )
    normalized = [100.0 * value / height for value in symmetric_px]
    result = {
        "source": "registered exterior alpha-mask outline",
        "scope": "visible outer_left/outer_right/crown_high",
        "semantic_ids": visible_ids,
        "direction": "symmetric model-alpha to public-reference polylines",
        "model_visible_sample_count": len(model_points),
        "reference_visible_sample_count": len(reference_points),
        "normalization_height_px": round(height, 6),
        "model_to_reference_p95_percent_height": round(
            100.0 * metric.percentile(model_to_reference_px, 95.0) / height, 6
        ),
        "reference_to_model_p95_percent_height": round(
            100.0 * metric.percentile(reference_to_model_px, 95.0) / height, 6
        ),
        "symmetric_p95_percent_height": round(metric.percentile(normalized, 95.0), 6),
        "symmetric_maximum_percent_height": round(max(normalized), 6),
    }
    return result, normalized


def low_roof_semantic_metrics(
    view_name: str, view: dict[str, object]
) -> tuple[dict[str, object] | None, list[float]]:
    reference_points, visible_ids = visible_reference_points(view, ("crown_low",))
    if not visible_ids:
        return None, []
    mask_path = PREVIEW_DIR / f"{ASSET_ID}_{view_name}_RIVER_LOW_ROOF_MASK.png"
    model_points = transformed_outline(view, mask_path)
    model_tree = metric.build_kd(list(model_points))
    height = reference_height(view)
    distances_px = [
        math.sqrt(metric.nearest_distance_squared(model_tree, point))
        for point in reference_points
    ]
    normalized = [100.0 * value / height for value in distances_px]
    return (
        {
            "source": "validation render of existing RIVER_LOW_ROOF top-cap face set",
            "mask_path": str(mask_path.relative_to(REPO_ROOT)),
            "mask_sha256": base.sha256(mask_path),
            "scope": "visible crown_low public trace",
            "semantic_ids": visible_ids,
            "direction": "public-reference crown_low trace to model face-set outline",
            "direction_reason": (
                "the public annotation is a sparse visible trace; unannotated/hidden "
                "roof-perimeter edges are not extrapolated or scored"
            ),
            "model_outline_sample_count": len(model_points),
            "reference_visible_sample_count": len(reference_points),
            "normalization_height_px": round(height, 6),
            "p95_percent_height": round(metric.percentile(normalized, 95.0), 6),
            "maximum_percent_height": round(max(normalized), 6),
        },
        normalized,
    )


def regional_reference_to_source_metrics(
    view_name: str, view: dict[str, object]
) -> dict[str, object]:
    height = reference_height(view)
    alpha_path = REPO_ROOT / view["model_mask"]["path"]
    alpha_tree = metric.build_kd(transformed_outline(view, alpha_path))
    low_roof_path = PREVIEW_DIR / f"{ASSET_ID}_{view_name}_RIVER_LOW_ROOF_MASK.png"
    low_roof_tree = (
        metric.build_kd(transformed_outline(view, low_roof_path))
        if view["reference"]["semantic_polylines_normalized"].get("crown_low")
        else None
    )
    result: dict[str, object] = {}
    for semantic_id in (*ALPHA_IDS, "crown_low"):
        reference_points, visible_ids = visible_reference_points(view, (semantic_id,))
        if not visible_ids:
            continue
        tree = low_roof_tree if semantic_id == "crown_low" else alpha_tree
        if tree is None:
            continue
        values = [
            100.0
            * math.sqrt(metric.nearest_distance_squared(tree, point))
            / height
            for point in reference_points
        ]
        p95 = metric.percentile(values, 95.0)
        maximum = max(values)
        result[semantic_id] = {
            "source": "RIVER_LOW_ROOF face-set" if semantic_id == "crown_low" else "alpha outline",
            "direction": "public-reference semantic trace to registered model source",
            "sample_count": len(values),
            "p95_percent_height": round(p95, 6),
            "maximum_percent_height": round(maximum, 6),
            "passes_limits": p95 <= P95_LIMIT_PERCENT and maximum <= MAXIMUM_LIMIT_PERCENT,
        }
    return result


def draw_final_banner_and_semantic(
    view_name: str,
    view: dict[str, object],
    p95: float,
    maximum: float,
    passed: bool,
) -> None:
    overlay_path = REPO_ROOT / view["overlay"]
    image = Image.open(overlay_path).convert("RGB")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()
    if view["reference"]["semantic_polylines_normalized"].get("crown_low"):
        mask_path = PREVIEW_DIR / f"{ASSET_ID}_{view_name}_RIVER_LOW_ROOF_MASK.png"
        for x, y in transformed_outline(view, mask_path):
            if 0 <= x < image.width and 0 <= y < image.height:
                draw.ellipse((x - 1.2, y - 1.2, x + 1.2, y + 1.2), fill=(80, 255, 100))
    draw.rectangle((0, 0, image.width, 96), fill=(5, 10, 14))
    draw.text(
        (12, 7),
        f"{ASSET_ID} · {view_name} · FINAL CONTROL6 · {'PASS' if passed else 'FAIL'}",
        font=font,
        fill=(255, 255, 255),
    )
    draw.text(
        (12, 29),
        "cyan=alpha  green=RIVER_LOW_ROOF face-set  magenta=public trace  yellow=occlusion",
        font=font,
        fill=(220, 225, 230),
    )
    draw.text(
        (12, 51),
        (
            f"composite P95={p95:.2f}% / {P95_LIMIT_PERCENT:.0f}%  "
            f"max={maximum:.2f}% / {MAXIMUM_LIMIT_PERCENT:.0f}%"
        ),
        font=font,
        fill=(150, 255, 175) if passed else (255, 165, 145),
    )
    draw.text(
        (12, 73),
        "alpha is symmetric; sparse crown_low is reference-to-face-set (no hidden edge extrapolation)",
        font=font,
        fill=(220, 225, 230),
    )
    image.save(overlay_path, quality=94)


def main() -> None:
    base.main()
    registration = json.loads(REGISTRATION_PATH.read_text(encoding="utf-8"))
    validation = json.loads(VALIDATION_PATH.read_text(encoding="utf-8"))
    failed_views: list[str] = []
    p95_values: list[float] = []
    maximum_values: list[float] = []

    for view_name, view in registration["views"].items():
        alpha, alpha_distances = alpha_symmetric_metrics(view)
        low_roof, low_roof_distances = low_roof_semantic_metrics(view_name, view)
        composite = metric.equal_weighted_distances(
            alpha_distances, low_roof_distances
        ) if low_roof_distances else alpha_distances
        p95 = metric.percentile(composite, 95.0)
        maximum = max(composite)
        passed = p95 <= P95_LIMIT_PERCENT and maximum <= MAXIMUM_LIMIT_PERCENT
        if not passed:
            failed_views.append(view_name)
        p95_values.append(p95)
        maximum_values.append(maximum)
        view["metrics"] = {
            "alpha_outer_and_high_crown": alpha,
            "river_low_roof_face_set": low_roof,
            "composite_equal_source_weighting": {
                "p95_percent_height": round(p95, 6),
                "maximum_percent_height": round(maximum, 6),
                "thresholds": {
                    "p95_percent_height_le": P95_LIMIT_PERCENT,
                    "maximum_percent_height_le": MAXIMUM_LIMIT_PERCENT,
                    "pass": passed,
                },
            },
            "regional_reference_to_source": regional_reference_to_source_metrics(
                view_name, view
            ),
        }
        view["status"] = "FINAL_CONTROL6_GATE_PASS" if passed else "FINAL_CONTROL6_GATE_FAIL"
        view["scoreable"] = True
        view["envelope_metrics_scoreable"] = True
        view["full_control4_gate_scoreable"] = False
        view["blocking_reasons"] = [
            "The full Control4 semantic gate remains outside Control6 envelope scope.",
            "No complete public camera calibration exists; only the serialized 2D similarity anchors are allowed.",
            "Occluded/hidden contours are excluded and never extrapolated.",
        ]
        draw_final_banner_and_semantic(view_name, view, p95, maximum, passed)

    quantitative_pass = not failed_views
    registration["status"] = (
        "CONTROL6_BREP03_FINAL_ENVELOPE_GATE_PASS_PENDING_INDEPENDENT_REVIEW"
        if quantitative_pass
        else "CONTROL6_BREP03_FINAL_ENVELOPE_GATE_FAIL_CONTROL6_CLOSED"
    )
    registration["scoreable"] = False
    registration["envelope_metrics_scoreable"] = True
    registration["full_control4_gate_scoreable"] = False
    registration["metric_policy"] = {
        "outer_left_outer_right_crown_high_source": "registered exterior alpha-mask outline",
        "outer_and_high_crown_direction": "symmetric model/reference",
        "crown_low_source": "existing RIVER_LOW_ROOF top-cap face-set semantic render",
        "crown_low_direction": "visible public trace to model face-set outline",
        "crown_low_direction_reason": "sparse visible trace; hidden roof perimeter is not extrapolated",
        "view_aggregation": "equal-weighted alpha symmetric samples and crown_low trace samples",
        "normalization": "registered public tower axis height",
    }
    registration["threshold_policy"] = {
        "every_view_p95_percent_height_le": P95_LIMIT_PERCENT,
        "every_view_maximum_percent_height_le": MAXIMUM_LIMIT_PERCENT,
        "quantitative_gate_pass": quantitative_pass,
        "failed_views": failed_views,
    }
    registration["envelope_metric_summary"] = {
        "view_count": 4,
        "mean_composite_p95_percent_height": round(
            sum(p95_values) / len(p95_values), 6
        ),
        "maximum_composite_p95_percent_height": round(max(p95_values), 6),
        "maximum_composite_maximum_percent_height": round(max(maximum_values), 6),
        "scope": "final Control6 outer/crown envelope only; not full Control4 semantics",
    }
    registration["iteration_policy"] = {
        "method": "Control6 polygon B-rep",
        "current_iteration": 3,
        "maximum_iterations": 3,
        "decision": (
            "PENDING_INDEPENDENT_VISUAL_REVIEW"
            if quantitative_pass
            else "FINAL_ITERATION_FAIL_CLOSE_CONTROL6_NO_STAGE2_PBR_GLB_RUNTIME"
        ),
        "further_control6_geometry_iterations_authorized": False,
    }
    registration["visual_gate_policy"] = {
        "minimum_each_view": 4.0,
        "minimum_average": 4.2,
        "status": "PENDING_INDEPENDENT_REVIEW" if quantitative_pass else "BLOCKED_BY_FINAL_QUANTITATIVE_FAIL",
    }
    registration["gate_result"] = (
        "BLOCKED_PENDING_INDEPENDENT_GE_4_EACH_AVG_GE_4_2"
        if quantitative_pass
        else "FAIL_FINAL_QUANTITATIVE_ENVELOPE_GATE_CONTROL6_CLOSED"
    )
    REGISTRATION_PATH.write_text(
        json.dumps(registration, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    validation["registration"] = {
        "schema": registration["schema"],
        "status": registration["status"],
        "path": str(REGISTRATION_PATH.relative_to(REPO_ROOT)),
        "scoreable": False,
        "envelope_metrics_scoreable": True,
        "full_control4_gate_scoreable": False,
        "metric_policy": registration["metric_policy"],
        "threshold_policy": registration["threshold_policy"],
        "envelope_metric_summary": registration["envelope_metric_summary"],
        "iteration_policy": registration["iteration_policy"],
        "visual_gate_policy": registration["visual_gate_policy"],
        "gate_result": registration["gate_result"],
    }
    validation["gates"]["control4_registration"] = (
        "PASS_SCOREABLE_ENVELOPE_FULL_GATE_BLOCKED"
        if quantitative_pass
        else "FAIL_FINAL_SCOREABLE_ENVELOPE_CONTROL6_CLOSED"
    )
    validation["gates"]["independent_visual_gate"] = (
        "PENDING_GE_4_EACH_AVG_GE_4_2"
        if quantitative_pass
        else "BLOCKED_BY_FINAL_QUANTITATIVE_FAIL"
    )
    validation["gates"]["visual_gate"] = (
        "PENDING_INDEPENDENT_REVIEW"
        if quantitative_pass
        else "FAIL_FINAL_QUANTITATIVE_ENVELOPE_GATE"
    )
    validation["gates"]["stage2"] = (
        "OFFLINE_PREPARATION_ONLY_PENDING_VISUAL_REVIEW"
        if quantitative_pass
        else "BLOCKED_CONTROL6_CLOSED"
    )
    validation["gates"]["pbr_gate"] = "BLOCKED"
    validation["gates"]["glb_export"] = "BLOCKED"
    validation["gates"]["runtime_promotion"] = "BLOCKED"
    validation["gates"]["distribution"] = "BLOCKED_NOT_APPROVED"
    validation["artifacts"]["diagnostic_overlays"] = [
        view["overlay"] for view in registration["views"].values()
    ]
    VALIDATION_PATH.write_text(
        json.dumps(validation, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(registration["threshold_policy"], indent=2, sort_keys=True))
    print(json.dumps(registration["envelope_metric_summary"], indent=2, sort_keys=True))
    print(registration["iteration_policy"]["decision"])


if __name__ == "__main__":
    main()
