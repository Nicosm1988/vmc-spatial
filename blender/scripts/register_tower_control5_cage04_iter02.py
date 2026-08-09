"""Register scoreable envelope contours for CAGE_04 iteration 02.

The envelope-only symmetric contour metric is scoreable because the four
public references, fixed cameras, masks, exclusions and 2D-similarity policy
are serialized.  The *full* Control4 gate remains unscoreable/blocked because
the garden, base, mass-joint and facade semantic geometry are out of scope.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
BASE_SCRIPT = SCRIPT_PATH.with_name("register_tower_control5_cage04.py")
SPEC = importlib.util.spec_from_file_location(
    "vmc_register_cage04_iteration01_frozen", BASE_SCRIPT
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load CAGE_04 registration from {BASE_SCRIPT}")
base = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = base
SPEC.loader.exec_module(base)


ASSET_ID = "VMC_TOWER_CONTROL5_CAGE_04_02"
VALIDATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_validation.json"
REGISTRATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_registration.json"
PREVIEW_DIR = REPO_ROOT / "blender/previews"

base.ASSET_ID = ASSET_ID
base.VALIDATION_PATH = VALIDATION_PATH
base.REGISTRATION_PATH = REGISTRATION_PATH
base.PREVIEW_DIR = PREVIEW_DIR
base.base.ASSET_ID = ASSET_ID
base.base.VALIDATION_PATH = VALIDATION_PATH
base.base.REGISTRATION_PATH = REGISTRATION_PATH
base.base.PREVIEW_DIR = PREVIEW_DIR


def redraw_overlay_banner(
    overlay_path: Path, view_name: str, metrics: dict[str, object]
) -> None:
    image = Image.open(overlay_path).convert("RGB")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()
    draw.rectangle((0, 0, image.width, 76), fill=(5, 10, 14))
    draw.text(
        (12, 7),
        f"{ASSET_ID} · {view_name} · ENVELOPE METRICS SCOREABLE / FULL GATE BLOCKED",
        font=font,
        fill=(255, 255, 255),
    )
    draw.text(
        (12, 27),
        "cyan=model  magenta=public-reference annotation  yellow=occlusion",
        font=font,
        fill=(220, 225, 230),
    )
    draw.text(
        (12, 49),
        (
            f"symmetric P95={metrics['symmetric_p95_percent_height']:.2f}%  "
            f"P99={metrics['symmetric_p99_percent_height']:.2f}%  "
            f"max={metrics['symmetric_maximum_percent_height']:.2f}%"
        ),
        font=font,
        fill=(255, 255, 255),
    )
    image.save(overlay_path, quality=94)


def main() -> None:
    # Reuse the frozen, auditable similarity transform and contour-distance
    # implementation, then correct iteration identity and scoreability scope.
    base.base.main()
    registration = json.loads(REGISTRATION_PATH.read_text(encoding="utf-8"))
    validation = json.loads(VALIDATION_PATH.read_text(encoding="utf-8"))
    p95_values: list[float] = []
    maximum_values: list[float] = []

    for view_name, view in registration["views"].items():
        metrics = base.envelope_metrics(view)
        metrics["envelope_metrics_scoreable"] = True
        metrics["full_control4_gate_scoreable"] = False
        metrics["reason_full_gate_blocked"] = (
            "Stage 2 garden, base, mass-joint and facade semantic geometry are intentionally absent"
        )
        view["metrics"] = metrics
        view["status"] = "ENVELOPE_METRICS_SCOREABLE_FULL_CONTROL4_GATE_BLOCKED"
        view["envelope_metrics_scoreable"] = True
        view["full_control4_gate_scoreable"] = False
        view["scoreable"] = False
        view["blocking_reasons"] = [
            "Only the outer/crown envelope contour is scoreable in this cage iteration.",
            "The full Control4 gate remains blocked until authorized Stage 2 semantic geometry exists.",
            "The public photographs retain no complete camera calibration; the allowed similarity anchors are serialized manual annotations.",
            "Occluded hidden contours were excluded and never extrapolated.",
        ]
        p95_values.append(metrics["symmetric_p95_percent_height"])
        maximum_values.append(metrics["symmetric_maximum_percent_height"])
        redraw_overlay_banner(REPO_ROOT / view["overlay"], view_name, metrics)

    over_five_views = [
        name
        for name, view in registration["views"].items()
        if view["metrics"]["symmetric_p95_percent_height"] > 5.0
    ]
    objective_pass = all(value <= 3.0 for value in p95_values)
    river_metrics = registration["views"]["C4_RIVER"]["metrics"]
    river_objective_pass = (
        river_metrics["symmetric_p95_percent_height"] <= 3.0
        and river_metrics["symmetric_maximum_percent_height"] <= 6.0
    )
    freeze_recommend_brep = len(over_five_views) >= 2

    registration["status"] = "ENVELOPE_METRICS_SCOREABLE_FULL_CONTROL4_GATE_BLOCKED"
    registration["scoreable"] = False
    registration["envelope_metrics_scoreable"] = True
    registration["full_control4_gate_scoreable"] = False
    registration["envelope_metric_summary"] = {
        "view_count": 4,
        "mean_symmetric_p95_percent_height": round(
            sum(p95_values) / len(p95_values), 6
        ),
        "maximum_symmetric_p95_percent_height": round(max(p95_values), 6),
        "maximum_symmetric_maximum_percent_height": round(max(maximum_values), 6),
        "views_above_p95_5_percent": over_five_views,
        "all_four_p95_le_3_percent": objective_pass,
        "river_p95_le_3_and_max_le_6": river_objective_pass,
        "scope": "scoreable outer/crown envelope contour only; not the full Control4 gate",
    }
    registration["iteration_decision"] = (
        "FREEZE_ITERATION02_RECOMMEND_BREP"
        if freeze_recommend_brep
        else "PENDING_INDEPENDENT_CANOPY_AND_FOUR_VIEW_REVIEW"
    )
    registration["gate_result"] = (
        "BLOCKED_FREEZE_RECOMMEND_BREP_TWO_OR_MORE_VIEWS_P95_GT_5"
        if freeze_recommend_brep
        else "BLOCKED_PENDING_INDEPENDENT_GE_4_EACH_AVG_GE_4_2"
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
        "envelope_metric_summary": registration["envelope_metric_summary"],
        "iteration_decision": registration["iteration_decision"],
        "gate_result": registration["gate_result"],
    }
    validation["gates"]["control4_registration"] = (
        "ENVELOPE_METRICS_SCOREABLE_FULL_CONTROL4_GATE_BLOCKED"
    )
    validation["gates"]["independent_visual_gate"] = (
        "FREEZE_RECOMMEND_BREP_PENDING_CANOPY_CONFIRMATION"
        if freeze_recommend_brep
        else "PENDING_REVIEW_GE_4_EACH_AVG_GE_4_2"
    )
    validation["artifacts"]["diagnostic_overlays"] = [
        view["overlay"] for view in registration["views"].values()
    ]
    VALIDATION_PATH.write_text(
        json.dumps(validation, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(registration["envelope_metric_summary"], indent=2, sort_keys=True))
    print(registration["iteration_decision"])


if __name__ == "__main__":
    main()
