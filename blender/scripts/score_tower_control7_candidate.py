"""Score a rendered Control7 candidate against the frozen metric preflight.

The scorer imports the reviewed Control7 preflight implementation so the
signed point-in-polygon routine, datum-axis fit, exclusions, normalization,
thresholds and equal-source weighting cannot silently diverge.  Candidate
paths are substituted only after the frozen Control6 evidence has been
revalidated.  Every dedicated source is measured public trace -> real semantic
pass; exterior alpha remains symmetric.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from pathlib import Path
from typing import Any, Sequence

from PIL import Image, ImageDraw


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
PREFLIGHT_SCRIPT = SCRIPT_PATH.with_name("control7_metric_preflight.py")
REGISTRATION_PATH = (
    REPO_ROOT / "blender/exports/VMC_TOWER_CONTROL6_BREP_03_registration.json"
)
VALIDATION_PATH = (
    REPO_ROOT / "blender/exports/VMC_TOWER_CONTROL6_BREP_03_validation.json"
)
PREVIEW_DIR = REPO_ROOT / "blender/previews"
EXPORT_DIR = REPO_ROOT / "blender/exports"
VIEW_ORDER = ("C4_CITY", "C4_RIVER", "C4_OBLIQUE", "C4_ELEVATED")


def load_preflight_module():
    spec = importlib.util.spec_from_file_location(
        "vmc_control7_frozen_metric", PREFLIGHT_SCRIPT
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load frozen metric: {PREFLIGHT_SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


metric = load_preflight_module()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--iteration", type=int, required=True)
    return parser.parse_args()


def candidate_asset_id(iteration: int) -> str:
    return f"VMC_TOWER_CONTROL7_ANALYTIC_{iteration:02d}"


def mask_path(asset_id: str, view_name: str, semantic: str) -> Path:
    suffix = "SILHOUETTE" if semantic == "EXTERIOR_ALPHA" else semantic
    return PREVIEW_DIR / f"{asset_id}_{view_name}_{suffix}_MASK.png"


def score_alpha(
    view: dict[str, Any],
    matrix: Sequence[Sequence[float]],
    path: Path,
) -> tuple[dict[str, Any], list[float], dict[str, Any]]:
    reference_points, visible_ids = metric._visible_reference_points(
        view, metric.SEMANTIC_POLICY["exterior_alpha"]["semantic_ids"]
    )
    if not reference_points:
        raise metric.PreflightBlocked("Exterior alpha has no visible public traces")
    if not path.is_file():
        raise metric.PreflightBlocked(f"Missing Control7 exterior alpha: {path}")
    model_points = metric._transformed_outline(path, matrix)
    blocked = metric._exclusions(view)
    model_points = [
        point
        for point in model_points
        if not any(metric.point_in_polygon(point, polygon) for polygon in blocked)
    ]
    if not model_points:
        raise metric.PreflightBlocked("Control7 alpha has no visible samples")
    height = metric._reference_height(view)
    model_to_reference = metric._distances_to_tree(
        model_points, metric.build_kd(list(reference_points))
    )
    reference_to_model = metric._distances_to_tree(
        reference_points, metric.build_kd(list(model_points))
    )
    values = [
        100.0 * distance / height
        for distance in metric.equal_source_weighted_distances(
            (model_to_reference, reference_to_model)
        )
    ]
    diagnostics = {
        "model_bbox_reference_px": [
            round(min(point[0] for point in model_points), 3),
            round(min(point[1] for point in model_points), 3),
            round(max(point[0] for point in model_points), 3),
            round(max(point[1] for point in model_points), 3),
        ],
        "public_trace_bbox_px": [
            round(min(point[0] for point in reference_points), 3),
            round(min(point[1] for point in reference_points), 3),
            round(max(point[0] for point in reference_points), 3),
            round(max(point[1] for point in reference_points), 3),
        ],
        "directional_gate": {
            "model_to_public": metric.evaluate_gate_percent_height(
                [100.0 * value / height for value in model_to_reference]
            ),
            "public_to_model": metric.evaluate_gate_percent_height(
                [100.0 * value / height for value in reference_to_model]
            ),
        },
    }
    return (
        {
            "status": "SCOREABLE_CONTROL7_CONTRACT",
            "canonical_source": "EXTERIOR_ALPHA",
            "source_path": str(path.relative_to(REPO_ROOT)),
            "source_sha256": metric.sha256(path),
            "semantic_ids": visible_ids,
            "direction": "symmetric model/reference visible traces",
            "visibility_filter": "public exclusion polygons only; no candidate/reference bbox pruning",
            "model_visible_sample_count": len(model_points),
            "reference_visible_sample_count": len(reference_points),
            "normalization_height_px": round(height, 6),
            "gate": metric.evaluate_gate_percent_height(values),
            "diagnostics": diagnostics,
        },
        values,
        {"model": model_points, "reference": reference_points},
    )


def score_semantic(
    view: dict[str, Any],
    matrix: Sequence[Sequence[float]],
    path: Path,
    policy_id: str,
) -> tuple[dict[str, Any], list[float], dict[str, Any] | None]:
    policy = metric.SEMANTIC_POLICY[policy_id]
    reference_points, visible_ids = metric._visible_reference_points(
        view, policy["semantic_ids"]
    )
    if not visible_ids:
        return (
            {
                "status": "NOT_APPLICABLE_NO_VISIBLE_PUBLIC_TRACE",
                "canonical_source": policy["canonical_source"],
                "semantic_ids": [],
            },
            [],
            None,
        )
    if not path.is_file():
        return (
            {
                "status": "FAIL_CLOSED_MISSING_DEDICATED_PASS",
                "canonical_source": policy["canonical_source"],
                "semantic_ids": visible_ids,
                "expected_path": str(path.relative_to(REPO_ROOT)),
                "alpha_substitution_allowed": False,
            },
            [],
            None,
        )
    model_points = metric._transformed_outline(path, matrix)
    if not model_points:
        return (
            {
                "status": "FAIL_CLOSED_EMPTY_DEDICATED_PASS",
                "canonical_source": policy["canonical_source"],
                "semantic_ids": visible_ids,
                "source_path": str(path.relative_to(REPO_ROOT)),
            },
            [],
            None,
        )
    height = metric._reference_height(view)
    distances_px = metric._distances_to_tree(
        reference_points, metric.build_kd(list(model_points))
    )
    values = [100.0 * distance / height for distance in distances_px]
    return (
        {
            "status": "SCOREABLE_CONTROL7_CONTRACT",
            "canonical_source": policy["canonical_source"],
            "source_path": str(path.relative_to(REPO_ROOT)),
            "source_sha256": metric.sha256(path),
            "semantic_ids": visible_ids,
            "direction": policy["direction"],
            "model_outline_sample_count": len(model_points),
            "reference_visible_sample_count": len(reference_points),
            "normalization_height_px": round(height, 6),
            "gate": metric.evaluate_gate_percent_height(values),
            "diagnostics": {
                "model_bbox_reference_px": [
                    round(min(point[0] for point in model_points), 3),
                    round(min(point[1] for point in model_points), 3),
                    round(max(point[0] for point in model_points), 3),
                    round(max(point[1] for point in model_points), 3),
                ],
                "public_trace_bbox_px": [
                    round(min(point[0] for point in reference_points), 3),
                    round(min(point[1] for point in reference_points), 3),
                    round(max(point[0] for point in reference_points), 3),
                    round(max(point[1] for point in reference_points), 3),
                ],
            },
        },
        values,
        {"model": model_points, "reference": reference_points},
    )


def draw_overlay(
    asset_id: str,
    view_name: str,
    view: dict[str, Any],
    sources: dict[str, dict[str, Any] | None],
    composite_gate: dict[str, Any],
) -> str:
    reference_path = REPO_ROOT / view["reference"]["path"]
    image = Image.open(reference_path).convert("RGB")
    draw = ImageDraw.Draw(image)
    colors = {
        "exterior_alpha": (0, 235, 255),
        "crown_low": (255, 214, 60),
        "mass_joint": (255, 78, 194),
        "garden": (82, 255, 108),
    }
    # Draw only a deterministic subsample of dense model outlines.
    for source_id, payload in sources.items():
        if payload is None:
            continue
        model = payload["model"]
        stride = max(1, len(model) // 1800)
        color = colors[source_id]
        for x, y in model[::stride]:
            draw.point((round(x), round(y)), fill=color)
        reference = payload["reference"]
        if len(reference) >= 2:
            draw.line(reference, fill=(255, 65, 55), width=3)
    label = (
        f"{asset_id} {view_name}  P95 {composite_gate['p95_percent_height']:.3f}%  "
        f"MAX {composite_gate['maximum_percent_height']:.3f}%  "
        f"{'PASS' if composite_gate['pass'] else 'FAIL'}"
    )
    draw.rectangle((10, 10, min(image.width - 10, 900), 52), fill=(15, 18, 24))
    draw.text((20, 22), label, fill=(255, 255, 255))
    path = PREVIEW_DIR / f"{asset_id}_{view_name}_CONTROL7_FIXED_OVERLAY.jpg"
    image.save(path, quality=92)
    return str(path.relative_to(REPO_ROOT))


def main() -> None:
    args = parse_args()
    asset_id = candidate_asset_id(args.iteration)
    source_validation_path = EXPORT_DIR / f"{asset_id}_validation.json"
    if not source_validation_path.is_file():
        raise FileNotFoundError(source_validation_path)
    source_validation = json.loads(source_validation_path.read_text(encoding="utf-8"))
    registration = json.loads(REGISTRATION_PATH.read_text(encoding="utf-8"))
    control6_validation = json.loads(VALIDATION_PATH.read_text(encoding="utf-8"))
    frozen = metric._validate_frozen_evidence(registration, control6_validation)
    if source_validation["source"]["datum_sha256"] != frozen["datum_sha256"]:
        raise metric.PreflightBlocked("Candidate datum hash differs from frozen contract")

    views: dict[str, Any] = {}
    all_pass = True
    overlays: list[str] = []
    for view_name in VIEW_ORDER:
        view = registration["views"][view_name]
        fit = metric.frozen_similarity_for_view(view)
        matrix = fit["matrix_model_px_to_reference_px"]
        alpha, alpha_values, alpha_overlay = score_alpha(
            view, matrix, mask_path(asset_id, view_name, "EXTERIOR_ALPHA")
        )
        source_results: dict[str, Any] = {"exterior_alpha": alpha}
        source_values: list[Sequence[float]] = [alpha_values]
        overlay_sources: dict[str, dict[str, Any] | None] = {
            "exterior_alpha": alpha_overlay
        }
        missing: list[str] = []
        for policy_id in ("crown_low", "mass_joint", "garden"):
            semantic_name = {
                "crown_low": "RIVER_ROOF",
                "mass_joint": "MASS_JOINT",
                "garden": "GARDEN",
            }[policy_id]
            result, values, overlay = score_semantic(
                view,
                matrix,
                mask_path(asset_id, view_name, semantic_name),
                policy_id,
            )
            source_results[policy_id] = result
            overlay_sources[policy_id] = overlay
            if values:
                source_values.append(values)
            if result["status"].startswith("FAIL_CLOSED"):
                missing.append(policy_id)
        composite_values = metric.equal_source_weighted_distances(source_values)
        composite_gate = metric.evaluate_gate_percent_height(composite_values)
        scoreable = not missing
        passed = scoreable and composite_gate["pass"]
        all_pass = all_pass and passed
        views[view_name] = {
            "status": "PASS" if passed else ("FAIL_METRIC" if scoreable else "FAIL_CLOSED"),
            "fixed_fit": fit,
            "sources": source_results,
            "composite_equal_source_weighting": {
                "included_sources": [
                    source_id
                    for source_id, result in source_results.items()
                    if result["status"] == "SCOREABLE_CONTROL7_CONTRACT"
                ],
                "equal_sample_count_per_source": metric.DISTANCE_SAMPLE_COUNT_PER_SOURCE,
                **composite_gate,
            },
            "full_semantic_gate": {
                "scoreable": scoreable,
                "missing_required_sources": missing,
                "pass": passed,
            },
        }
        overlays.append(
            draw_overlay(asset_id, view_name, view, overlay_sources, composite_gate)
        )

    decision = (
        f"ITERATION_{args.iteration:02d}_PASS_OPEN_INDEPENDENT_VISUAL_REVIEW"
        if all_pass
        else (
            f"ITERATION_{args.iteration:02d}_FAIL_METRIC_RECALIBRATE"
            if args.iteration < 3
            else "FINAL_ITERATION_FAIL_CLOSE_CONTROL7_NO_STAGE2_PBR_GLB_RUNTIME"
        )
    )
    output_path = EXPORT_DIR / f"{asset_id}_metric_score.json"
    source_validation["status"] = (
        "PASS_FROZEN_CONTRACT_PENDING_INDEPENDENT_VISUAL_REVIEW"
        if all_pass
        else (
            "FINAL_QUANTITATIVE_FAIL_CONTROL7_CLOSED"
            if args.iteration >= 3
            else "QUANTITATIVE_FAIL_ITERATION_RECALIBRATE"
        )
    )
    source_validation["metric_decision"] = decision
    source_validation["metric_summary_percent_height"] = {
        view_name: {
            "p95": view["composite_equal_source_weighting"]["p95_percent_height"],
            "maximum": view["composite_equal_source_weighting"]["maximum_percent_height"],
            "pass": view["composite_equal_source_weighting"]["pass"],
        }
        for view_name, view in views.items()
    }
    source_validation["artifacts"]["metric_score"] = str(
        output_path.relative_to(REPO_ROOT)
    )
    source_validation["artifacts"]["reproducibility"] = {
        "builder_script": {
            "path": "blender/scripts/build_tower_control7_analytic.py",
            "sha256": metric.sha256(
                REPO_ROOT / "blender/scripts/build_tower_control7_analytic.py"
            ),
        },
        "scorer_script": {
            "path": str(SCRIPT_PATH.relative_to(REPO_ROOT)),
            "sha256": metric.sha256(SCRIPT_PATH),
        },
        "frozen_metric_script": {
            "path": str(PREFLIGHT_SCRIPT.relative_to(REPO_ROOT)),
            "sha256": metric.sha256(PREFLIGHT_SCRIPT),
        },
        "commands": [
            (
                "blender --background --factory-startup --python "
                "blender/scripts/build_tower_control7_analytic.py -- "
                f"--iteration {args.iteration}"
            ),
            (
                "python3 blender/scripts/score_tower_control7_candidate.py "
                f"--iteration {args.iteration}"
            ),
        ],
    }
    source_validation["gates"]["quantitative_multiview"] = (
        "PASS" if all_pass else "FAIL"
    )
    source_validation["gates"]["dedicated_semantic_passes"] = (
        "PASS_RENDERED_AND_SCORED" if not any(
            view["full_semantic_gate"]["missing_required_sources"]
            for view in views.values()
        ) else "FAIL_CLOSED_MISSING_REQUIRED_SOURCE"
    )
    source_validation["gates"]["physical_garden_26_31"] = (
        "PASS_GEOMETRY_AND_METRIC" if all_pass else "PASS_GEOMETRY_FAIL_METRIC"
    )
    source_validation["gates"]["independent_visual_review"] = (
        "OPEN" if all_pass else "BLOCKED_BY_QUANTITATIVE_FAIL"
    )
    source_validation["gates"]["stage2_pbr"] = "BLOCKED"
    source_validation["gates"]["glb_lods"] = "BLOCKED"
    source_validation["gates"]["runtime"] = "BLOCKED"
    source_validation["gates"]["distribution"] = "BLOCKED_NOT_APPROVED"
    source_validation_path.write_text(
        json.dumps(source_validation, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    artifact = {
        "schema": "vmc.tower.control7.metric-score.v1",
        "asset_id": asset_id,
        "classification": "CONTROL7 FROZEN-CONTRACT SCORE / DEMO / NO VERIFICADO",
        "generated_utc": "2026-08-09",
        "iteration": args.iteration,
        "status": "PASS" if all_pass else "FAIL",
        "decision": decision,
        "frozen_registration_policy": frozen,
        "contract": {
            "candidate_bbox_used": False,
            "candidate_silhouette_axis_used": False,
            "candidate_fit_used": False,
            "polygon_algorithm": "ray crossing with signed denominator y1-y0",
            "source_weighting": "exactly 1200 samples per scoreable semantic source",
            "thresholds": {
                "p95_percent_height_le": metric.P95_LIMIT_PERCENT_HEIGHT,
                "maximum_percent_height_le": metric.MAXIMUM_LIMIT_PERCENT_HEIGHT,
                "inclusive": True,
            },
        },
        "inputs": {
            "candidate_validation": {
                "path": str(source_validation_path.relative_to(REPO_ROOT)),
                "sha256": metric.sha256(source_validation_path),
            },
            "frozen_registration": {
                "path": str(REGISTRATION_PATH.relative_to(REPO_ROOT)),
                "sha256": metric.sha256(REGISTRATION_PATH),
            },
            "frozen_control6_validation": {
                "path": str(VALIDATION_PATH.relative_to(REPO_ROOT)),
                "sha256": metric.sha256(VALIDATION_PATH),
            },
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
    print(
        json.dumps(
            {
                name: view["composite_equal_source_weighting"]
                for name, view in views.items()
            },
            indent=2,
            sort_keys=True,
        )
    )
    print(decision)
    print(f"Saved {output_path.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
