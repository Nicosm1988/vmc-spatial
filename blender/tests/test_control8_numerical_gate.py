from __future__ import annotations

import importlib.util
import json
import sys
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
OPTIMIZER_PATH = REPO_ROOT / "blender/scripts/optimize_tower_control8_multiview.py"
PREFIT_PATH = REPO_ROOT / "blender/exports/VMC_TOWER_CONTROL8_NUMERICAL_PREFIT.json"


def load_optimizer():
    spec = importlib.util.spec_from_file_location("vmc_control8_test_optimizer", OPTIMIZER_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(OPTIMIZER_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class Control8NumericalGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.optimizer = load_optimizer()
        cls.prefit = json.loads(PREFIT_PATH.read_text(encoding="utf-8"))

    def test_candidate_limit_is_hard_three(self) -> None:
        self.assertEqual(self.optimizer.MAX_VALIDATED_CANDIDATES, 3)
        self.assertLessEqual(len(self.prefit["candidate_proposals"]), 3)
        self.assertGreaterEqual(len(self.prefit["candidate_proposals"]), 1)

    def test_prefit_is_explicitly_not_acceptance(self) -> None:
        self.assertEqual(
            self.prefit["status"],
            "PROPOSALS_ONLY_REQUIRES_REAL_BLENDER_RENDER_SCORE",
        )
        self.assertTrue(self.prefit["policy"]["real_blender_render_required"])
        self.assertTrue(self.prefit["policy"]["no_glb_pbr_lod_runtime_public_brand"])
        self.assertFalse(self.prefit["frozen_contract"]["candidate_fit_used"])
        self.assertFalse(self.prefit["frozen_contract"]["camera_or_datum_modified"])

    def test_all_proposals_are_inside_physical_bounds(self) -> None:
        for proposal in self.prefit["candidate_proposals"]:
            parameters = proposal["parameters_demo_not_survey"]
            for name, (lower, upper) in self.optimizer.BOUNDS.items():
                self.assertGreaterEqual(float(parameters[name]), lower, name)
                self.assertLessEqual(float(parameters[name]), upper, name)
            self.assertEqual(parameters["garden_edge_count"] % 2, 0)
            self.assertTrue(self.optimizer.union_contains(0.0, 0.0, self.optimizer.Control8Parameters(**parameters)))

    def test_proxy_has_physical_semantic_sources(self) -> None:
        parameters = self.optimizer.Control8Parameters(
            **self.prefit["candidate_proposals"][0]["parameters_demo_not_survey"]
        )
        faces = self.optimizer.build_proxy_faces(parameters, 48)
        self.assertEqual(set(faces), {"EXTERIOR_ALPHA", "RIVER_ROOF", "MASS_JOINT", "GARDEN"})
        self.assertTrue(all(faces[name] for name in faces))

    def test_control8_does_not_enter_runtime_or_public(self) -> None:
        forbidden = []
        for root in (REPO_ROOT / "src", REPO_ROOT / "public"):
            for path in root.rglob("*"):
                if path.is_file() and "control8" in path.name.lower():
                    forbidden.append(str(path.relative_to(REPO_ROOT)))
        self.assertEqual(forbidden, [])

    def test_tail_heavy_objective_is_serialized(self) -> None:
        objective = self.prefit["method"]["objective"]
        self.assertIn("worst_p95", objective)
        self.assertIn("worst_max", objective)
        self.assertIn("quadratic hinges", objective)

    def test_three_real_blender_scores_fail_closed(self) -> None:
        for iteration in range(1, 4):
            asset_id = f"VMC_TOWER_CONTROL8_OPTIMIZED_{iteration:02d}"
            score = json.loads(
                (REPO_ROOT / f"blender/exports/{asset_id}_metric_score.json").read_text(
                    encoding="utf-8"
                )
            )
            validation = json.loads(
                (REPO_ROOT / f"blender/exports/{asset_id}_validation.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(score["status"], "FAIL")
            self.assertFalse(score["gates"]["all_four_views_p95_le_3_and_max_le_6"])
            self.assertFalse(validation["artifacts"]["glb_exported"])
            self.assertFalse(validation["artifacts"]["runtime_touched"])
            self.assertFalse(validation["artifacts"]["public_touched"])
            envelope = validation["geometry"]["envelope"]
            self.assertEqual(envelope["connected_components"], 1)
            self.assertEqual(envelope["non_manifold_edges"], 0)
            self.assertEqual(envelope["degenerate_faces"], 0)
        self.assertEqual(
            score["decision"],
            "FINAL_ITERATION_FAIL_CLOSE_CONTROL8_REQUIRE_CAD_BIM_SURVEY_NO_STAGE2_PBR_GLB_RUNTIME",
        )


if __name__ == "__main__":
    unittest.main()
