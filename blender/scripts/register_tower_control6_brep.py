"""Register Control6 BREP_01 against the four public silhouette contracts."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
METRIC_SCRIPT = SCRIPT_PATH.with_name("register_tower_control5_cage04.py")
SPEC = importlib.util.spec_from_file_location(
    "vmc_control6_registration_metric_helpers", METRIC_SCRIPT
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load reviewed contour metrics from {METRIC_SCRIPT}")
metric = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = metric
SPEC.loader.exec_module(metric)


ASSET_ID = "VMC_TOWER_CONTROL6_BREP_01"
VALIDATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_validation.json"
REGISTRATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_registration.json"
PREVIEW_DIR = REPO_ROOT / "blender/previews"
P95_LIMIT_PERCENT = 3.0
MAXIMUM_LIMIT_PERCENT = 6.0

metric.ASSET_ID = ASSET_ID
metric.VALIDATION_PATH = VALIDATION_PATH
metric.REGISTRATION_PATH = REGISTRATION_PATH
metric.PREVIEW_DIR = PREVIEW_DIR
metric.base.ASSET_ID = ASSET_ID
metric.base.VALIDATION_PATH = VALIDATION_PATH
metric.base.REGISTRATION_PATH = REGISTRATION_PATH
metric.base.PREVIEW_DIR = PREVIEW_DIR


def redraw_banner(
    overlay_path: Path, view_name: str, metrics: dict[str, object], passed: bool
) -> None:
    image = Image.open(overlay_path).convert("RGB")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()
    draw.rectangle((0, 0, image.width, 80), fill=(5, 10, 14))
    draw.text(
        (12, 7),
        f"{ASSET_ID} · {view_name} · SCOREABLE ENVELOPE · {'PASS' if passed else 'FAIL'}",
        font=font,
        fill=(255, 255, 255),
    )
    draw.text(
        (12, 27),
        "cyan=model  magenta=public-reference landmark  yellow=occlusion",
        font=font,
        fill=(220, 225, 230),
    )
    draw.text(
        (12, 49),
        (
            f"P95={metrics['symmetric_p95_percent_height']:.2f}% / {P95_LIMIT_PERCENT:.0f}%  "
            f"max={metrics['symmetric_maximum_percent_height']:.2f}% / {MAXIMUM_LIMIT_PERCENT:.0f}%"
        ),
        font=font,
        fill=(150, 255, 175) if passed else (255, 165, 145),
    )
    image.save(overlay_path, quality=94)


def main() -> None:
    # Produce the exact same registered similarity transform and serialized
    # public landmarks as prior controls, then score only the envelope scope.
    metric.base.main()
    registration = json.loads(REGISTRATION_PATH.read_text(encoding="utf-8"))
    validation = json.loads(VALIDATION_PATH.read_text(encoding="utf-8"))
    p95_values: list[float] = []
    maximum_values: list[float] = []
    failed_views: list[str] = []

    for view_name, view in registration["views"].items():
        metrics = metric.envelope_metrics(view)
        p95 = metrics["symmetric_p95_percent_height"]
        maximum = metrics["symmetric_maximum_percent_height"]
        passed = p95 <= P95_LIMIT_PERCENT and maximum <= MAXIMUM_LIMIT_PERCENT
        metrics["envelope_metrics_scoreable"] = True
        metrics["full_control4_gate_scoreable"] = False
        metrics["thresholds"] = {
            "p95_percent_height_le": P95_LIMIT_PERCENT,
            "maximum_percent_height_le": MAXIMUM_LIMIT_PERCENT,
            "pass": passed,
        }
        metrics["reason_full_gate_blocked"] = (
            "Control6 iteration 01 is envelope-only; Stage 2 semantic geometry is not authorized"
        )
        view["metrics"] = metrics
        view["status"] = (
            "ENVELOPE_GATE_PASS_FULL_GATE_BLOCKED"
            if passed
            else "ENVELOPE_GATE_FAIL_FULL_GATE_BLOCKED"
        )
        view["scoreable"] = False
        view["envelope_metrics_scoreable"] = True
        view["full_control4_gate_scoreable"] = False
        view["blocking_reasons"] = [
            "Only the Control6 outer/crown envelope metric is scoreable in iteration 01.",
            "The full gate and Stage 2 remain blocked until quantitative and independent visual gates pass.",
            "The public photographs have no complete camera calibration; the allowed serialized 2D similarity anchors are used.",
            "Occluded contours were excluded and hidden points were not extrapolated.",
        ]
        if not passed:
            failed_views.append(view_name)
        p95_values.append(p95)
        maximum_values.append(maximum)
        redraw_banner(REPO_ROOT / view["overlay"], view_name, metrics, passed)

    quantitative_pass = not failed_views
    registration["status"] = (
        "CONTROL6_BREP01_ENVELOPE_GATE_PASS_FULL_GATE_BLOCKED"
        if quantitative_pass
        else "CONTROL6_BREP01_ENVELOPE_GATE_FAIL_FULL_GATE_BLOCKED"
    )
    registration["scoreable"] = False
    registration["envelope_metrics_scoreable"] = True
    registration["full_control4_gate_scoreable"] = False
    registration["threshold_policy"] = {
        "every_view_p95_percent_height_le": P95_LIMIT_PERCENT,
        "every_view_maximum_percent_height_le": MAXIMUM_LIMIT_PERCENT,
        "quantitative_gate_pass": quantitative_pass,
        "failed_views": failed_views,
    }
    registration["envelope_metric_summary"] = {
        "view_count": 4,
        "mean_symmetric_p95_percent_height": round(
            sum(p95_values) / len(p95_values), 6
        ),
        "maximum_symmetric_p95_percent_height": round(max(p95_values), 6),
        "maximum_symmetric_maximum_percent_height": round(max(maximum_values), 6),
        "scope": "scoreable Control6 outer/crown envelope; full gate blocked",
    }
    registration["visual_gate_policy"] = {
        "minimum_each_view": 4.0,
        "minimum_average": 4.2,
        "status": "PENDING_INDEPENDENT_REVIEW" if quantitative_pass else "BLOCKED_BY_QUANTITATIVE_GATE",
    }
    registration["iteration_policy"] = {
        "method": "Control6 polygon B-rep",
        "current_iteration": 1,
        "maximum_iterations": 3,
        "decision": (
            "PENDING_INDEPENDENT_VISUAL_REVIEW"
            if quantitative_pass
            else "ITERATION01_FAIL_RECALIBRATE_BREP_WITHIN_TWO_REMAINING_ITERATIONS"
        ),
    }
    registration["gate_result"] = (
        "BLOCKED_PENDING_INDEPENDENT_GE_4_EACH_AVG_GE_4_2"
        if quantitative_pass
        else "FAIL_QUANTITATIVE_ENVELOPE_GATE"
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
        "threshold_policy": registration["threshold_policy"],
        "envelope_metric_summary": registration["envelope_metric_summary"],
        "visual_gate_policy": registration["visual_gate_policy"],
        "iteration_policy": registration["iteration_policy"],
        "gate_result": registration["gate_result"],
    }
    validation["gates"]["control4_registration"] = (
        "PASS_SCOREABLE_ENVELOPE_FULL_GATE_BLOCKED"
        if quantitative_pass
        else "FAIL_SCOREABLE_ENVELOPE_FULL_GATE_BLOCKED"
    )
    validation["gates"]["independent_visual_gate"] = (
        "PENDING_GE_4_EACH_AVG_GE_4_2"
        if quantitative_pass
        else "BLOCKED_BY_QUANTITATIVE_GATE"
    )
    validation["gates"]["stage2"] = "BLOCKED"
    validation["gates"]["pbr_gate"] = "BLOCKED"
    validation["gates"]["glb_export"] = "BLOCKED"
    validation["gates"]["runtime_promotion"] = "BLOCKED"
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
