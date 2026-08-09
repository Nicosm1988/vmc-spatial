"""Fail-closed aggregate report for the completed Control8 experiment."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
EXPORT_DIR = REPO_ROOT / "blender/exports"
OUTPUT_PATH = EXPORT_DIR / "VMC_TOWER_CONTROL8_FINAL_REPORT.json"
FINAL_DECISION = (
    "FINAL_ITERATION_FAIL_CLOSE_CONTROL8_REQUIRE_CAD_BIM_SURVEY_"
    "NO_STAGE2_PBR_GLB_RUNTIME"
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def artifact(path: Path) -> dict[str, object]:
    return {
        "path": str(path.relative_to(REPO_ROOT)),
        "sha256": sha256(path),
        "bytes": path.stat().st_size,
    }


def main() -> None:
    iterations = []
    for iteration in range(1, 4):
        candidate_id = f"VMC_TOWER_CONTROL8_OPTIMIZED_{iteration:02d}"
        validation_path = EXPORT_DIR / f"{candidate_id}_validation.json"
        score_path = EXPORT_DIR / f"{candidate_id}_metric_score.json"
        validation = json.loads(validation_path.read_text(encoding="utf-8"))
        score = json.loads(score_path.read_text(encoding="utf-8"))
        if score["status"] != "FAIL":
            raise ValueError(f"Control8 {iteration} unexpectedly passed")
        if validation["artifacts"]["glb_exported"]:
            raise ValueError(f"Control8 {iteration} illegally exported a GLB")
        if validation["artifacts"]["runtime_touched"] or validation["artifacts"]["public_touched"]:
            raise ValueError(f"Control8 {iteration} illegally touched distribution/runtime")
        geometry = validation["geometry"]["envelope"]
        if (
            geometry["connected_components"] != 1
            or geometry["non_manifold_edges"] != 0
            or geometry["degenerate_faces"] != 0
        ):
            raise ValueError(f"Control8 {iteration} topology is not clean")
        iterations.append(
            {
                "iteration": iteration,
                "asset_id": candidate_id,
                "status": score["status"],
                "decision": score["decision"],
                "metrics_percent_public_height": {
                    view_name: {
                        "p95": view["composite_equal_source_weighting"]["p95_percent_height"],
                        "maximum": view["composite_equal_source_weighting"]["maximum_percent_height"],
                        "pass": view["composite_equal_source_weighting"]["pass"],
                    }
                    for view_name, view in score["views"].items()
                },
                "geometry": {
                    "envelope": geometry,
                    "physical_garden_levels": validation["geometry"]["garden_recess"]["levels"],
                    "physical_river_roof_deck": validation["geometry"]["river_roof_datum_deck"]["physical_structural_deck"],
                    "physical_facade_reveals": validation["geometry"]["mass_joint"]["physical_facade_reveal"],
                },
                "artifacts": {
                    "validation": artifact(validation_path),
                    "score": artifact(score_path),
                    "blend": artifact(REPO_ROOT / validation["artifacts"]["source_blend"]["path"]),
                    "clean_previews": [artifact(REPO_ROOT / path) for path in validation["artifacts"]["clean_previews"]],
                    "semantic_masks": {
                        name: [artifact(REPO_ROOT / path) for path in paths]
                        for name, paths in validation["artifacts"]["semantic_masks"].items()
                    },
                    "overlays": [artifact(REPO_ROOT / path) for path in score["artifacts"]["fixed_registration_overlays"]],
                },
            }
        )

    if iterations[-1]["decision"] != FINAL_DECISION:
        raise ValueError("Control8 terminal decision changed")
    report = {
        "schema": "vmc.tower.control8.final-report.v1",
        "artifact_id": "VMC_TOWER_CONTROL8_FINAL_REPORT",
        "classification": "TERMINAL CONTROL8 EVIDENCE / DEMO / NO VERIFICADO",
        "generated_utc": "2026-08-09",
        "status": "FAIL_CLOSED",
        "decision": FINAL_DECISION,
        "method": {
            "break_from_control7": "joint numerical multi-view prefit; not a fourth manual Control7 deformation",
            "prefit": "deterministic bounded Halton exploration + coordinate pattern search, 192px to 384px",
            "acceptance": "real Blender 1600x1600 CLEAN and four dedicated semantic masks per view",
            "frozen_contract": "Control7 axis/camera/datum/exclusions/equal-source metric unchanged",
            "threshold_per_view": {"p95_percent_height_le": 3.0, "maximum_percent_height_le": 6.0},
            "validated_candidate_limit": 3,
        },
        "iterations": iterations,
        "best_diagnostic_iteration_not_approved": 1,
        "comparison_to_control7_i3": {
            "statement": "Control8 I1 reduces several river/oblique/elevated tails but cannot satisfy all four views simultaneously; no architectural approval follows.",
            "control7_i3_p95_max": {
                "C4_CITY": [3.791227, 8.084493],
                "C4_RIVER": [6.821519, 10.352007],
                "C4_OBLIQUE": [8.605158, 10.088025],
                "C4_ELEVATED": [5.552671, 8.398147],
            },
        },
        "terminal_blocker": {
            "reason": "The bounded physically plausible envelope cannot fit the sparse uncalibrated public traces within the 3/6 percent tail gate across all four views.",
            "required_evidence": [
                "authorized architectural CAD/BIM with explicit redistribution/use scope",
                "or an authorized measured survey / point cloud that reaches the tower and fixes hidden plan/roof geometry",
                "plus calibrated camera metadata or a formally reviewed semantic-trace compatibility update",
            ],
            "forbidden_inference": "Do not distort the mass, invent false shoulders/canopies, or relax the frozen gate to manufacture a pass.",
        },
        "blocked_outputs": {
            "independent_visual_approval": True,
            "stage2_pbr": True,
            "glb_lods": True,
            "runtime": True,
            "public_distribution": True,
            "brand_or_logo": True,
            "deployment": True,
        },
        "reproducibility": {
            "scripts": [
                artifact(REPO_ROOT / "blender/scripts/optimize_tower_control8_multiview.py"),
                artifact(REPO_ROOT / "blender/scripts/build_tower_control8_optimized.py"),
                artifact(REPO_ROOT / "blender/scripts/score_tower_control8_candidate.py"),
                artifact(REPO_ROOT / "blender/tests/test_control8_numerical_gate.py"),
            ],
            "prefit": artifact(EXPORT_DIR / "VMC_TOWER_CONTROL8_NUMERICAL_PREFIT.json"),
            "commands": [
                "python3 blender/scripts/optimize_tower_control8_multiview.py --low-samples 120 --semantic-samples 60",
                "blender --background --factory-startup --python blender/scripts/build_tower_control8_optimized.py -- --iteration 1",
                "python3 blender/scripts/score_tower_control8_candidate.py --iteration 1",
                "repeat builder/scorer for iterations 2 and 3",
                "python3 -m unittest blender.tests.test_control7_metric_preflight blender.tests.test_control7_analytic_gate blender.tests.test_control8_numerical_gate",
            ],
        },
    }
    OUTPUT_PATH.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"path": str(OUTPUT_PATH.relative_to(REPO_ROOT)), "sha256": sha256(OUTPUT_PATH), "decision": FINAL_DECISION}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
