"""Score a real Blender Control8 render under the frozen Control7 contract."""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
CONTROL7_SCORER_PATH = SCRIPT_PATH.with_name("score_tower_control7_candidate.py")
BUILDER_PATH = SCRIPT_PATH.with_name("build_tower_control8_optimized.py")
OPTIMIZER_PATH = SCRIPT_PATH.with_name("optimize_tower_control8_multiview.py")
PREFIT_PATH = REPO_ROOT / "blender/exports/VMC_TOWER_CONTROL8_NUMERICAL_PREFIT.json"
PREVIEW_DIR = REPO_ROOT / "blender/previews"
EXPORT_DIR = REPO_ROOT / "blender/exports"
VIEW_ORDER = ("C4_CITY", "C4_RIVER", "C4_OBLIQUE", "C4_ELEVATED")
MAX_ITERATIONS = 3


def _load_base():
    spec = importlib.util.spec_from_file_location("vmc_control8_frozen_scorer", CONTROL7_SCORER_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load frozen scorer: {CONTROL7_SCORER_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


base = _load_base()
metric = base.metric


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--iteration", type=int, choices=range(1, MAX_ITERATIONS + 1), required=True)
    return parser.parse_args()


def asset_id(iteration: int) -> str:
    return f"VMC_TOWER_CONTROL8_OPTIMIZED_{iteration:02d}"


def mask_path(candidate_id: str, view_name: str, semantic: str) -> Path:
    suffix = "SILHOUETTE" if semantic == "EXTERIOR_ALPHA" else semantic
    return PREVIEW_DIR / f"{candidate_id}_{view_name}_{suffix}_MASK.png"


def draw_overlay(
    candidate_id: str,
    view_name: str,
    view: dict[str, Any],
    sources: dict[str, dict[str, Any] | None],
    gate: dict[str, Any],
) -> str:
    image = Image.open(REPO_ROOT / view["reference"]["path"]).convert("RGB")
    draw = ImageDraw.Draw(image)
    colors = {
        "exterior_alpha": (0, 235, 255),
        "crown_low": (255, 214, 60),
        "mass_joint": (255, 78, 194),
        "garden": (82, 255, 108),
    }
    for source_id, payload in sources.items():
        if payload is None:
            continue
        model = payload["model"]
        stride = max(1, len(model) // 1800)
        for x, y in model[::stride]:
            draw.point((round(x), round(y)), fill=colors[source_id])
        reference = payload["reference"]
        if len(reference) >= 2:
            draw.line(reference, fill=(255, 65, 55), width=3)
    label = (
        f"{candidate_id} {view_name} P95 {gate['p95_percent_height']:.3f}% "
        f"MAX {gate['maximum_percent_height']:.3f}% "
        f"{'PASS' if gate['pass'] else 'FAIL'}"
    )
    draw.rectangle((10, 10, min(image.width - 10, 920), 52), fill=(15, 18, 24))
    draw.text((20, 22), label, fill=(255, 255, 255))
    path = PREVIEW_DIR / f"{candidate_id}_{view_name}_CONTROL8_FIXED_OVERLAY.jpg"
    image.save(path, quality=92)
    return str(path.relative_to(REPO_ROOT))


def main() -> None:
    args = parse_args()
    candidate_id = asset_id(args.iteration)
    validation_path = EXPORT_DIR / f"{candidate_id}_validation.json"
    if not validation_path.is_file():
        raise FileNotFoundError(validation_path)
    validation = json.loads(validation_path.read_text(encoding="utf-8"))
    registration = json.loads(base.REGISTRATION_PATH.read_text(encoding="utf-8"))
    control6_validation = json.loads(base.VALIDATION_PATH.read_text(encoding="utf-8"))
    frozen = metric._validate_frozen_evidence(registration, control6_validation)
    if validation["source"]["datum_sha256"] != frozen["datum_sha256"]:
        raise metric.PreflightBlocked("Control8 datum differs from frozen contract")

    views: dict[str, Any] = {}
    all_pass = True
    overlays = []
    for view_name in VIEW_ORDER:
        view = registration["views"][view_name]
        fit = metric.frozen_similarity_for_view(view)
        matrix = fit["matrix_model_px_to_reference_px"]
        alpha, alpha_values, alpha_overlay = base.score_alpha(
            view, matrix, mask_path(candidate_id, view_name, "EXTERIOR_ALPHA")
        )
        results = {"exterior_alpha": alpha}
        values = [alpha_values]
        overlay_sources: dict[str, dict[str, Any] | None] = {"exterior_alpha": alpha_overlay}
        missing = []
        for policy_id, semantic in (
            ("crown_low", "RIVER_ROOF"),
            ("mass_joint", "MASS_JOINT"),
            ("garden", "GARDEN"),
        ):
            result, source_values, overlay = base.score_semantic(
                view, matrix, mask_path(candidate_id, view_name, semantic), policy_id
            )
            results[policy_id] = result
            overlay_sources[policy_id] = overlay
            if source_values:
                values.append(source_values)
            if result["status"].startswith("FAIL_CLOSED"):
                missing.append(policy_id)
        composite = metric.evaluate_gate_percent_height(
            metric.equal_source_weighted_distances(values)
        )
        scoreable = not missing
        passed = scoreable and composite["pass"]
        all_pass = all_pass and passed
        views[view_name] = {
            "status": "PASS" if passed else ("FAIL_METRIC" if scoreable else "FAIL_CLOSED"),
            "fixed_fit": fit,
            "sources": results,
            "composite_equal_source_weighting": {
                "included_sources": [name for name, result in results.items() if result["status"] == "SCOREABLE_CONTROL7_CONTRACT"],
                "equal_sample_count_per_source": metric.DISTANCE_SAMPLE_COUNT_PER_SOURCE,
                **composite,
            },
            "full_semantic_gate": {"scoreable": scoreable, "missing_required_sources": missing, "pass": passed},
        }
        overlays.append(draw_overlay(candidate_id, view_name, view, overlay_sources, composite))

    decision = (
        f"ITERATION_{args.iteration:02d}_PASS_OPEN_INDEPENDENT_VISUAL_REVIEW"
        if all_pass
        else (
            f"ITERATION_{args.iteration:02d}_FAIL_METRIC_RECALIBRATE"
            if args.iteration < MAX_ITERATIONS
            else "FINAL_ITERATION_FAIL_CLOSE_CONTROL8_REQUIRE_CAD_BIM_SURVEY_NO_STAGE2_PBR_GLB_RUNTIME"
        )
    )
    output_path = EXPORT_DIR / f"{candidate_id}_metric_score.json"
    validation["status"] = (
        "PASS_FROZEN_CONTRACT_PENDING_INDEPENDENT_VISUAL_REVIEW"
        if all_pass
        else (
            "QUANTITATIVE_FAIL_ITERATION_RECALIBRATE"
            if args.iteration < MAX_ITERATIONS
            else "FINAL_QUANTITATIVE_FAIL_CONTROL8_CLOSED"
        )
    )
    validation["metric_decision"] = decision
    validation["metric_summary_percent_height"] = {
        name: {
            "p95": item["composite_equal_source_weighting"]["p95_percent_height"],
            "maximum": item["composite_equal_source_weighting"]["maximum_percent_height"],
            "pass": item["composite_equal_source_weighting"]["pass"],
        }
        for name, item in views.items()
    }
    validation["artifacts"]["metric_score"] = str(output_path.relative_to(REPO_ROOT))
    validation["artifacts"]["reproducibility"] = {
        "optimizer": {"path": str(OPTIMIZER_PATH.relative_to(REPO_ROOT)), "sha256": metric.sha256(OPTIMIZER_PATH)},
        "prefit": {"path": str(PREFIT_PATH.relative_to(REPO_ROOT)), "sha256": metric.sha256(PREFIT_PATH)},
        "builder": {"path": str(BUILDER_PATH.relative_to(REPO_ROOT)), "sha256": metric.sha256(BUILDER_PATH)},
        "scorer": {"path": str(SCRIPT_PATH.relative_to(REPO_ROOT)), "sha256": metric.sha256(SCRIPT_PATH)},
        "frozen_metric": {"path": str(base.PREFLIGHT_SCRIPT.relative_to(REPO_ROOT)), "sha256": metric.sha256(base.PREFLIGHT_SCRIPT)},
        "commands": [
            f"blender --background --factory-startup --python blender/scripts/build_tower_control8_optimized.py -- --iteration {args.iteration}",
            f"python3 blender/scripts/score_tower_control8_candidate.py --iteration {args.iteration}",
        ],
    }
    validation["gates"]["quantitative_multiview"] = "PASS" if all_pass else "FAIL"
    validation["gates"]["dedicated_semantic_passes"] = (
        "PASS_RENDERED_AND_SCORED"
        if not any(item["full_semantic_gate"]["missing_required_sources"] for item in views.values())
        else "FAIL_CLOSED_MISSING_REQUIRED_SOURCE"
    )
    validation["gates"]["physical_garden_26_31"] = "PASS_GEOMETRY_AND_METRIC" if all_pass else "PASS_GEOMETRY_FAIL_METRIC"
    validation["gates"]["independent_visual_review"] = "OPEN" if all_pass else "BLOCKED_BY_QUANTITATIVE_FAIL"
    validation["gates"]["stage2_pbr"] = "BLOCKED"
    validation["gates"]["glb_lods"] = "BLOCKED"
    validation["gates"]["runtime"] = "BLOCKED"
    validation["gates"]["distribution"] = "BLOCKED_NOT_APPROVED"
    validation_path.write_text(json.dumps(validation, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    artifact = {
        "schema": "vmc.tower.control8.metric-score.v1",
        "asset_id": candidate_id,
        "classification": "CONTROL8 REAL-BLENDER FROZEN-CONTRACT SCORE / DEMO / NO VERIFICADO",
        "generated_utc": "2026-08-09",
        "iteration": args.iteration,
        "status": "PASS" if all_pass else "FAIL",
        "decision": decision,
        "frozen_registration_policy": frozen,
        "contract": {
            "candidate_bbox_used": False,
            "candidate_silhouette_axis_used": False,
            "candidate_fit_used": False,
            "prefit_score_used_for_acceptance": False,
            "source_weighting": "exactly 1200 samples per scoreable semantic source",
            "thresholds": {"p95_percent_height_le": metric.P95_LIMIT_PERCENT_HEIGHT, "maximum_percent_height_le": metric.MAXIMUM_LIMIT_PERCENT_HEIGHT, "inclusive": True},
        },
        "inputs": {
            "candidate_validation": {"path": str(validation_path.relative_to(REPO_ROOT)), "sha256": metric.sha256(validation_path)},
            "frozen_registration": {"path": str(base.REGISTRATION_PATH.relative_to(REPO_ROOT)), "sha256": metric.sha256(base.REGISTRATION_PATH)},
            "frozen_control6_validation": {"path": str(base.VALIDATION_PATH.relative_to(REPO_ROOT)), "sha256": metric.sha256(base.VALIDATION_PATH)},
        },
        "views": views,
        "artifacts": {"fixed_registration_overlays": overlays},
        "gates": {
            "all_four_views_p95_le_3_and_max_le_6": all_pass,
            "independent_visual_review": "OPEN" if all_pass else "BLOCKED",
            "stage2_pbr": "BLOCKED_PENDING_VISUAL" if all_pass else "BLOCKED",
            "glb_lods": "BLOCKED_PENDING_VISUAL" if all_pass else "BLOCKED",
            "runtime": "BLOCKED",
            "distribution": "BLOCKED_NOT_APPROVED",
        },
    }
    output_path.write_text(json.dumps(artifact, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({name: item["composite_equal_source_weighting"] for name, item in views.items()}, indent=2, sort_keys=True))
    print(decision)
    print(f"Saved {output_path.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
