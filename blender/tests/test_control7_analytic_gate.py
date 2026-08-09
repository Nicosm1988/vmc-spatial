from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

from PIL import Image


REPO_ROOT = Path(__file__).resolve().parents[2]
ASSET_ID = "VMC_TOWER_CONTROL7_ANALYTIC_03"
VALIDATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_validation.json"
SCORE_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_metric_score.json"
PREFLIGHT_PATH = REPO_ROOT / "blender/exports/VMC_TOWER_CONTROL7_METRIC_PREFLIGHT.json"
VIEW_NAMES = {"C4_CITY", "C4_RIVER", "C4_OBLIQUE", "C4_ELEVATED"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class Control7AnalyticGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.validation = json.loads(VALIDATION_PATH.read_text(encoding="utf-8"))
        cls.score = json.loads(SCORE_PATH.read_text(encoding="utf-8"))
        cls.preflight = json.loads(PREFLIGHT_PATH.read_text(encoding="utf-8"))

    def test_terminal_fail_is_explicit_and_blocks_every_downstream_gate(self) -> None:
        self.assertEqual(
            self.validation["status"], "FINAL_QUANTITATIVE_FAIL_CONTROL7_CLOSED"
        )
        self.assertEqual(
            self.score["decision"],
            "FINAL_ITERATION_FAIL_CLOSE_CONTROL7_NO_STAGE2_PBR_GLB_RUNTIME",
        )
        self.assertEqual(self.score["status"], "FAIL")
        for gate in ("stage2_pbr", "glb_lods", "runtime"):
            self.assertEqual(self.validation["gates"][gate], "BLOCKED")
        self.assertEqual(
            self.validation["gates"]["distribution"], "BLOCKED_NOT_APPROVED"
        )
        self.assertFalse(self.validation["artifacts"]["glb_exported"])
        self.assertFalse(self.validation["artifacts"]["runtime_touched"])
        self.assertFalse(self.validation["artifacts"]["public_touched"])

    def test_geometry_is_real_manifold_and_semantic_sources_are_physical(self) -> None:
        geometry = self.validation["geometry"]
        self.assertEqual(geometry["envelope"]["connected_components"], 1)
        self.assertEqual(geometry["envelope"]["non_manifold_edges"], 0)
        self.assertEqual(geometry["envelope"]["degenerate_faces"], 0)
        self.assertTrue(geometry["garden_recess"]["physical_void"])
        self.assertTrue(
            geometry["garden_recess"]["part_of_continuous_envelope_mesh"]
        )
        self.assertEqual(geometry["garden_recess"]["levels"], 6)
        self.assertTrue(
            geometry["river_roof_datum_deck"]["physical_structural_deck"]
        )
        self.assertTrue(geometry["mass_joint"]["physical_facade_reveal"])
        self.assertEqual(
            geometry["official_height_anchors_m"], {"city": 159.5, "river": 142.6}
        )

    def test_frozen_fit_and_all_required_semantic_passes_are_scoreable(self) -> None:
        self.assertEqual(set(self.score["views"]), VIEW_NAMES)
        for view in self.score["views"].values():
            self.assertFalse(view["fixed_fit"]["candidate_bbox_or_silhouette_axis_used"])
            self.assertFalse(view["fixed_fit"]["serialized_control6_candidate_fit_used"])
            self.assertTrue(view["full_semantic_gate"]["scoreable"])
            self.assertEqual(view["full_semantic_gate"]["missing_required_sources"], [])
            self.assertFalse(view["full_semantic_gate"]["pass"])
            composite = view["composite_equal_source_weighting"]
            self.assertEqual(composite["units"], "percent_of_registered_public_axis_height")
            self.assertFalse(composite["pass"])

    def test_masks_exist_are_nonempty_and_score_hashes_match(self) -> None:
        for view_name, view in self.score["views"].items():
            for source in view["sources"].values():
                if source["status"] != "SCOREABLE_CONTROL7_CONTRACT":
                    continue
                path = REPO_ROOT / source["source_path"]
                self.assertTrue(path.is_file(), path)
                self.assertEqual(sha256(path), source["source_sha256"])
                alpha = Image.open(path).convert("RGBA").getchannel("A")
                self.assertIsNotNone(alpha.getbbox(), f"empty mask {view_name}: {path}")

    def test_control6_frozen_inputs_still_match_preflight(self) -> None:
        for source in ("control6_registration", "control6_validation", "datum"):
            record = self.preflight["inputs"][source]
            path = REPO_ROOT / record["path"]
            self.assertEqual(sha256(path), record["sha256"])

    def test_no_control7_glb_was_created(self) -> None:
        self.assertEqual(
            list((REPO_ROOT / "blender/exports").glob("VMC_TOWER_CONTROL7*.glb")),
            [],
        )


if __name__ == "__main__":
    unittest.main()
