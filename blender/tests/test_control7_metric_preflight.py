from __future__ import annotations

import copy
import importlib.util
import json
import sys
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = REPO_ROOT / "blender/scripts/control7_metric_preflight.py"
SPEC = importlib.util.spec_from_file_location("vmc_control7_metric_preflight", MODULE_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load {MODULE_PATH}")
metric = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = metric
SPEC.loader.exec_module(metric)


class PointInPolygonTests(unittest.TestCase):
    def test_ascending_and_descending_edges_are_orientation_invariant(self) -> None:
        counter_clockwise = [(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)]
        clockwise = list(reversed(counter_clockwise))

        for polygon in (counter_clockwise, clockwise):
            self.assertTrue(metric.point_in_polygon((2.0, 1.5), polygon))
            self.assertFalse(metric.point_in_polygon((5.0, 1.5), polygon))
            self.assertTrue(metric.point_in_polygon((4.0, 1.5), polygon))

    def test_descending_diagonal_keeps_its_signed_denominator(self) -> None:
        triangle = [(0.0, 0.0), (5.0, 5.0), (6.0, 0.0)]
        self.assertTrue(metric.point_in_polygon((4.5, 2.0), triangle))
        self.assertTrue(metric.point_in_polygon((4.5, 2.0), list(reversed(triangle))))
        self.assertFalse(metric.point_in_polygon((1.0, 4.0), triangle))


class FrozenSimilarityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.registration = json.loads(
            metric.SOURCE_REGISTRATION_PATH.read_text(encoding="utf-8")
        )

    def test_candidate_bbox_and_candidate_axis_cannot_change_fit(self) -> None:
        original = copy.deepcopy(self.registration["views"]["C4_CITY"])
        mutated = copy.deepcopy(original)
        mutated["model_mask"]["bbox_px"] = [-9999, -9999, 9999, 9999]
        mutated["model_mask"]["axis_top_px"] = [17.0, 23.0]
        mutated["model_mask"]["axis_bottom_px"] = [1501.0, 1499.0]
        mutated["fit"]["uniform_scale"] = 999.0

        self.assertEqual(
            metric.frozen_similarity_for_view(original),
            metric.frozen_similarity_for_view(mutated),
        )

    def test_projected_datum_axis_is_centered_and_vertical(self) -> None:
        view = self.registration["views"]["C4_RIVER"]
        fit = metric.frozen_similarity_for_view(view)
        top = fit["model_axis_projected_px"]["top"]
        bottom = fit["model_axis_projected_px"]["bottom"]
        self.assertAlmostEqual(top[0], 800.0, delta=0.002)
        self.assertAlmostEqual(bottom[0], 800.0, delta=0.002)
        self.assertLess(top[1], bottom[1])
        self.assertFalse(fit["candidate_bbox_or_silhouette_axis_used"])


class GateUnitTests(unittest.TestCase):
    def test_gate_uses_inclusive_percent_height_limits(self) -> None:
        at_limits = metric.evaluate_gate_percent_height([3.0] * 20 + [6.0])
        self.assertEqual(at_limits["units"], "percent_of_registered_public_axis_height")
        self.assertTrue(at_limits["pass"])

        above_p95 = metric.evaluate_gate_percent_height([3.000001] * 20)
        self.assertFalse(above_p95["pass"])

        above_max = metric.evaluate_gate_percent_height([0.0] * 19 + [6.000001])
        self.assertFalse(above_max["pass"])


class Control6RescoreTests(unittest.TestCase):
    def test_rescore_is_deterministic_and_fails_closed(self) -> None:
        first = metric.build_preflight()
        second = metric.build_preflight()
        self.assertEqual(first, second)
        self.assertTrue(first["preflight"]["pass"])
        self.assertTrue(first["preflight"]["datum_and_camera_contract_frozen"])
        self.assertFalse(first["full_gate"]["scoreable"])
        self.assertFalse(first["full_gate"]["pass"])
        self.assertEqual(
            first["full_gate"]["views_with_missing_required_sources"],
            list(metric.EXPECTED_VIEW_NAMES),
        )
        for view in first["views"].values():
            self.assertFalse(
                view["fixed_fit"]["candidate_bbox_or_silhouette_axis_used"]
            )
            self.assertFalse(
                view["comparability"]["numerically_comparable_to_reported_control6_metrics"]
            )
            self.assertEqual(
                view["sources"]["mass_joint"]["status"],
                "FAIL_CLOSED_MISSING_DEDICATED_PASS",
            )


if __name__ == "__main__":
    unittest.main()
