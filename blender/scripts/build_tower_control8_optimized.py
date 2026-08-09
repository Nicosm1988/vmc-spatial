"""Build one isolated Control8 numerical proposal in real Blender.

Control8 is not a fourth Control7 deformation.  It consumes a proposal from
``VMC_TOWER_CONTROL8_NUMERICAL_PREFIT.json`` and replaces the prior radial
union with a bounded superellipse + triangular-prow loft.  The reviewed
Control7 utilities are reused only for the frozen GCBA base, watertight mesh,
physical six-level garden, real river deck, real reveals, cameras and renders.

Run from the repository root::

    blender --background --factory-startup \
      --python blender/scripts/build_tower_control8_optimized.py -- --iteration 1
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Sequence

import bpy


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
CONTROL7_BUILDER_PATH = SCRIPT_PATH.with_name("build_tower_control7_analytic.py")
PREFIT_PATH = REPO_ROOT / "blender/exports/VMC_TOWER_CONTROL8_NUMERICAL_PREFIT.json"
OPTIMIZER_PATH = SCRIPT_PATH.with_name("optimize_tower_control8_multiview.py")
PREVIEW_DIR = REPO_ROOT / "blender/previews"
EXPORT_DIR = REPO_ROOT / "blender/exports"
SOURCE_DIR = REPO_ROOT / "blender/source"
MAX_ITERATIONS = 3


def _load_control7():
    spec = importlib.util.spec_from_file_location("vmc_control8_reviewed_geometry", CONTROL7_BUILDER_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load reviewed geometry helpers: {CONTROL7_BUILDER_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


c7 = _load_control7()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--iteration", type=int, choices=range(1, MAX_ITERATIONS + 1), required=True)
    values = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    return parser.parse_args(values)


def _superellipse_implicit(
    x: float,
    y: float,
    center_x: float,
    center_y: float,
    radius_x: float,
    radius_y: float,
    exponent: float,
) -> float:
    return (
        abs((x - center_x) / radius_x) ** exponent
        + abs((y - center_y) / radius_y) ** exponent
    ) ** (1.0 / exponent) - 1.0


def _triangle_vertices(parameters) -> tuple[tuple[float, float], ...]:
    tip = 14.0 + (parameters.triangle_tip_x_m - 14.0) * parameters.triangle_strength
    base = parameters.triangle_base_x_m * parameters.triangle_strength
    half = 8.0 + (parameters.triangle_half_span_y_m - 8.0) * parameters.triangle_strength
    return ((base, -half), (tip, 0.0), (base, half))


def _inside_triangle(x: float, y: float, vertices: Sequence[tuple[float, float]]) -> bool:
    signs = []
    for first, second in zip(vertices, (*vertices[1:], vertices[0]), strict=True):
        signs.append(
            (second[0] - first[0]) * (y - first[1])
            - (second[1] - first[1]) * (x - first[0])
        )
    return all(value >= -1e-9 for value in signs) or all(value <= 1e-9 for value in signs)


def _union_contains(x: float, y: float, parameters) -> bool:
    city = _superellipse_implicit(
        x,
        y,
        parameters.city_center_x_m,
        parameters.city_center_y_m,
        parameters.city_radius_x_m,
        parameters.city_radius_y_m,
        parameters.city_exponent,
    ) <= 0.0
    river_x = (x - parameters.river_center_x_m) / parameters.river_radius_x_m
    taper = max(0.70, 1.0 - parameters.river_prow_taper * max(0.0, river_x) ** 2)
    river = _superellipse_implicit(
        x,
        y,
        parameters.river_center_x_m,
        parameters.river_center_y_m,
        parameters.river_radius_x_m,
        parameters.river_radius_y_m * taper,
        parameters.river_exponent,
    ) <= 0.0
    return city or river or _inside_triangle(x, y, _triangle_vertices(parameters))


def control8_contour(parameters, count: int) -> tuple[tuple[float, float], ...]:
    if not _union_contains(0.0, 0.0, parameters):
        raise ValueError("Control8 union does not contain frozen datum axis")
    points = []
    for index in range(count):
        angle = 2.0 * math.pi * index / count
        direction = (math.cos(angle), math.sin(angle))
        lower, upper = 0.0, 80.0
        if _union_contains(direction[0] * upper, direction[1] * upper, parameters):
            raise ValueError("Control8 radial bound exceeds 80 m")
        for _ in range(64):
            middle = 0.5 * (lower + upper)
            if _union_contains(direction[0] * middle, direction[1] * middle, parameters):
                lower = middle
            else:
                upper = middle
        points.append((direction[0] * lower, direction[1] * lower))
    return c7.ensure_ccw(points)


def _write_readme(asset_id: str, classification: str) -> None:
    text = bpy.data.texts.new(f"{asset_id}_README")
    text.write(
        "\n".join(
            (
                asset_id,
                classification,
                "Control8: deterministic multi-view numerical prefit, then real Blender gate.",
                "One superellipse/triangular-prow loft over exact reviewed GCBA base.",
                "Official 159.5/142.6 m anchors; physical garden, deck and facade reveals.",
                "No private image, copied geometry, PBR, GLB, runtime, public asset or brand.",
            )
        )
    )


def main() -> None:
    args = parse_args()
    prefit = json.loads(PREFIT_PATH.read_text(encoding="utf-8"))
    proposals = prefit.get("candidate_proposals", [])
    if len(proposals) > MAX_ITERATIONS:
        raise ValueError("Control8 prefit exceeded the hard three-candidate limit")
    if args.iteration > len(proposals):
        raise ValueError(f"Control8 proposal {args.iteration} is unavailable")
    parameters_dict = proposals[args.iteration - 1]["parameters_demo_not_survey"]
    parameters = SimpleNamespace(**parameters_dict)
    asset_id = f"VMC_TOWER_CONTROL8_OPTIMIZED_{args.iteration:02d}"
    classification = (
        f"CONTROL8 NUMERICALLY PREFIT ITERATION {args.iteration:02d} / "
        "GCBA-DERIVED ANALYTIC DEMO / NO VERIFICADO"
    )
    source_blend = SOURCE_DIR / f"{asset_id}.blend"
    validation_path = EXPORT_DIR / f"{asset_id}_validation.json"

    c7.ensure_directories()
    if sha256(c7.DATUM_PATH) != c7.EXPECTED_DATUM_SHA256:
        raise ValueError("Reviewed GCBA datum hash changed; Control8 fails closed")
    registration = json.loads(c7.CONTROL6_REGISTRATION.read_text(encoding="utf-8"))
    datums, _, datum_sha = c7.control4.load_datums()
    if datum_sha != c7.EXPECTED_DATUM_SHA256:
        raise ValueError("Datum loader disagrees with frozen Control8 contract")

    # Reuse the reviewed watertight loft builder but substitute the independent
    # Control8 plan generator.  This does not alter the imported Control7 file.
    original_contour = c7.analytic_union_contour
    c7.analytic_union_contour = control8_contour
    try:
        c7.clear_scene()
        scene = bpy.context.scene
        scene.unit_settings.system = "METRIC"
        scene.unit_settings.length_unit = "METERS"
        scene.unit_settings.scale_length = 1.0
        scene["asset_id"] = asset_id
        scene["classification"] = classification
        scene["datum_sha256"] = datum_sha
        scene["control8_metric_contract"] = "CONTROL7_FROZEN_AXIS_CAMERA_SEMANTIC_V1"
        scene["runtime_integrated"] = False
        scene["pbr_started"] = False
        scene["private_images_used"] = False
        scene["brand_used"] = False

        root = bpy.data.objects.new(f"{asset_id}_ROOT", None)
        scene.collection.objects.link(root)
        root["asset_id"] = asset_id
        root["classification"] = classification
        root["runtime_candidate"] = False
        root["distribution_approved"] = False
        root["metric_gate"] = "PENDING_REAL_RENDER_SCORE"
        root["parameters"] = json.dumps(parameters_dict, sort_keys=True)

        materials = {
            "clay": c7.create_material("MAT_C8_OPTIMIZED_CLAY", (0.57, 0.61, 0.63, 1.0), 0.57),
            "garden": c7.create_material("MAT_C8_GARDEN_RECESS", (0.10, 0.16, 0.14, 1.0), 0.72),
            "joint": c7.create_material("MAT_C8_MASS_JOINT", (0.16, 0.19, 0.20, 1.0), 0.48),
            "ground": c7.create_material("MAT_C8_GROUND", (0.18, 0.205, 0.225, 1.0), 0.86),
        }
        envelope, build_data = c7.build_envelope(datums, parameters, materials["clay"], materials["garden"], root)
        envelope["method"] = "Control8 bounded superellipse + triangular-prow multi-level loft"
        river_roof_deck = c7.build_river_roof_datum_deck(build_data["pressured_contour"], materials["clay"], root)
        joint, joint_data = c7.build_mass_joint(build_data["pressured_contour"], parameters, materials["joint"], root)
        cameras = c7.configure_scene(registration)
        for camera in cameras.values():
            camera.name = camera.name.replace("CONTROL7", "CONTROL8")
            camera.data.name = camera.data.name.replace("CONTROL7", "CONTROL8")
        ground = c7.add_preview_rig(materials)
        ground.name = "C8_PREVIEW_GROUND_ONLY_NO_CONTEXT"
        _write_readme(asset_id, classification)
        clean_outputs = c7.render_clean(asset_id, cameras)
        garden_semantic = c7.semantic_face_copy(envelope, build_data, root, "GARDEN", {"GARDEN_BACK", "GARDEN_FLOOR", "GARDEN_CEILING", "GARDEN_JAMB"})
        roof_interface_semantic = c7.semantic_face_copy(envelope, build_data, root, "RIVER_ROOF_INTERFACE", {"CONNECTED_ROOF_SADDLE"})
        mask_outputs = c7.render_mask_set(asset_id, cameras, ground, envelope, (river_roof_deck, roof_interface_semantic), joint, garden_semantic)
        bpy.data.objects.remove(garden_semantic, do_unlink=True)
        bpy.data.objects.remove(roof_interface_semantic, do_unlink=True)

        envelope_audit = c7.mesh_audit(envelope)
        deck_audit = c7.mesh_audit(river_roof_deck)
        joint_audit = c7.mesh_audit(joint)
        if envelope_audit["connected_components"] != 1 or envelope_audit["non_manifold_edges"] != 0 or envelope_audit["degenerate_faces"] != 0:
            raise ValueError(f"Control8 envelope topology failed: {envelope_audit}")
        maximum_z = max(vertex.co.z for vertex in envelope.data.vertices)
        if not math.isclose(maximum_z, c7.CITY_HEIGHT_M, abs_tol=1e-6):
            raise ValueError(f"Control8 city height changed: {maximum_z}")

        bpy.ops.wm.save_as_mainfile(filepath=str(source_blend), check_existing=False)
        validation = {
            "schema": "vmc.tower.control8.optimized-candidate.v1",
            "asset_id": asset_id,
            "classification": classification,
            "generated_utc": "2026-08-09",
            "iteration": args.iteration,
            "status": "PENDING_FROZEN_CONTRACT_REAL_RENDER_SCORE",
            "source": {
                "datum_path": str(c7.DATUM_PATH.relative_to(REPO_ROOT)),
                "datum_sha256": datum_sha,
                "dataset_url": c7.control4.SOURCE_URL,
                "license": c7.control4.SOURCE_LICENSE,
                "attribution": c7.control4.SOURCE_ATTRIBUTION,
                "public_multiview_notice": str(c7.control4.PUBLIC_REFERENCE_NOTICE.relative_to(REPO_ROOT)),
                "private_reference_used": False,
                "blocked_geometry_used": False,
                "copied_image_cad_or_model_used": False,
            },
            "contract": {
                "registration_source": str(c7.CONTROL6_REGISTRATION.relative_to(REPO_ROOT)),
                "registration_sha256": sha256(c7.CONTROL6_REGISTRATION),
                "candidate_derived_fit": False,
                "camera_contract_frozen": True,
                "datum_axis_frozen_m": {"x": 0.0, "y": 0.0, "bottom_z": c7.BASE_Z_M, "top_z": c7.CITY_HEIGHT_M},
                "semantic_passes": ["EXTERIOR_ALPHA", "RIVER_ROOF", "MASS_JOINT", "GARDEN"],
                "prefit_is_not_acceptance_evidence": True,
            },
            "parameters_demo_not_survey": parameters_dict,
            "geometry": {
                "method": "one continuous superellipse/triangular-prow multi-level loft over exact GCBA base",
                "units": "1 Blender unit = 1 meter",
                "up_axis": "Z",
                "bounds": c7.aggregate_bounds((envelope, river_roof_deck, joint)),
                "envelope": envelope_audit,
                "river_roof_datum_deck": {**deck_audit, "physical_structural_deck": True, "maximum_elevation_m": c7.RIVER_HEIGHT_M},
                "garden_recess": {
                    "levels": 6,
                    "physical_void": True,
                    "part_of_continuous_envelope_mesh": True,
                    "opening_edge_count": len(build_data["garden_chain"]),
                    "opening_width_m": round(build_data["garden_opening_width_m"], 6),
                },
                "mass_joint": {**joint_audit, **joint_data, "physical_facade_reveal": True},
                "raw_gcba_boundary_source_vertex_count": len(build_data["raw_boundary"]),
                "base_contour_vertex_count": len(build_data["base_contour"]),
                "all_gcba_outer_corners_retained": True,
                "analytic_contour_vertex_count": len(build_data["analytic_contour"]),
                "official_height_anchors_m": {"city": c7.CITY_HEIGHT_M, "river": c7.RIVER_HEIGHT_M},
                "facade_or_pbr_built": False,
            },
            "camera_contract": {name: registration["views"][name]["camera_contract"] for name in c7.VIEW_ORDER},
            "artifacts": {
                "source_blend": {"path": str(source_blend.relative_to(REPO_ROOT)), "sha256": sha256(source_blend)},
                "clean_previews": clean_outputs,
                "semantic_masks": mask_outputs,
                "prefit": {"path": str(PREFIT_PATH.relative_to(REPO_ROOT)), "sha256": sha256(PREFIT_PATH)},
                "optimizer": {"path": str(OPTIMIZER_PATH.relative_to(REPO_ROOT)), "sha256": sha256(OPTIMIZER_PATH)},
                "glb_exported": False,
                "runtime_touched": False,
                "public_touched": False,
                "asset_registry_touched": False,
                "brand_or_logo_used": False,
            },
            "gates": {
                "datum_and_camera_contract": "PASS_FROZEN",
                "one_continuous_skin": "PASS_GEOMETRY",
                "physical_garden_26_31": "PASS_GEOMETRY_PENDING_METRIC",
                "dedicated_semantic_passes": "PASS_RENDERED_PENDING_METRIC",
                "quantitative_multiview": "PENDING",
                "independent_visual_review": "BLOCKED_PENDING_QUANTITATIVE_PASS",
                "stage2_pbr": "BLOCKED",
                "glb_lods": "BLOCKED",
                "runtime": "BLOCKED",
                "distribution": "BLOCKED_NOT_APPROVED",
            },
            "known_limits": [
                "Only GCBA base coordinates and 142.6/159.5 m anchors are source-grounded; optimized upper parameters remain DEMO hypotheses.",
                "The low/high resolution prefit proposes parameters but cannot approve the real Blender raster gate.",
                "No physical-fidelity, official-brand or digital-twin claim is made.",
            ],
        }
        validation_path.write_text(json.dumps(validation, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(validation["geometry"], indent=2, sort_keys=True))
        print(f"Saved {source_blend.relative_to(REPO_ROOT)}")
        print(f"Saved {validation_path.relative_to(REPO_ROOT)}")
    finally:
        c7.analytic_union_contour = original_contour


if __name__ == "__main__":
    main()
