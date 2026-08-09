"""Build the final Control5 CAGE_03 silhouette study.

This pass keeps one closed manifold envelope.  It preserves the continuous
city face and convex river bow seen in the licensed public references, adding
only two shallow urban edge setbacks so the real lateral fins can register in
the fixed cameras.  The crown is a single C1 height field with a high plateau,
a broad transition and a low plateau; there is no V, vertical riser or second
overlapping solid.

All authored dimensions except the official GCBA heights/envelope remain
``DEMO / NO VERIFICADO`` camera-matched hypotheses.  The winter-garden void,
facade systems, PBR, GLB, runtime integration and deployment are deliberately
out of scope.
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Callable

import bpy


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
CAGE02_SCRIPT = SCRIPT_PATH.with_name("build_tower_control5_cage02.py")
SPEC = importlib.util.spec_from_file_location("vmc_control5_cage02_base", CAGE02_SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load Control5 CAGE_02 helpers from {CAGE02_SCRIPT}")
cage02 = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = cage02
SPEC.loader.exec_module(cage02)
base = cage02.base


ASSET_ID = "VMC_TOWER_CONTROL5_CAGE_03"
CLASSIFICATION = (
    "CONTROL 5 CAGE 03 / GCBA DATUM + CAMERA-MATCHED DEMO / NO VERIFICADO"
)
SOURCE_BLEND = REPO_ROOT / f"blender/source/{ASSET_ID}.blend"
PREVIEW_DIR = REPO_ROOT / "blender/previews"
VALIDATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_validation.json"
REGISTRATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_registration.json"

# A denser perimeter is required for the shallow edge setbacks.  It remains a
# light cage, not facade/detail geometry.
GRID_SEGMENTS = 24
RIVER_SAGITTA_M = 3.0
RIVER_CHORD_M = 37.6

# The outer 8% of each city chord is the authored fin/read band.  Only 1.45 m
# of depth separates it from the continuous main face: this is a shallow
# setback, not a C/U-shaped plan or atrium hypothesis.
URBAN_FIN_CORE_RATIO = 0.035
URBAN_FIN_VISIBLE_RATIO = 0.08
URBAN_SETBACK_DEPTH_M = 1.45

# Opposed crown peaks are sampled exactly at 17/24 and 7/24.  The high wing
# remains a plateau through roughly 55% of the city-to-river depth; the low
# wing begins between 79% and 89%, joined by one smoothstep transition.
CITY_PEAK_V = 17.0 / GRID_SEGMENTS
RIVER_PEAK_V = 7.0 / GRID_SEGMENTS
CITY_EDGE_LOW_M = 156.7
CITY_EDGE_HIGH_M = 159.5
RIVER_EDGE_LOW_M = 141.5
RIVER_EDGE_HIGH_M = 142.6

FACE_SET_MATERIALS = {
    "BOTTOM_CAP": 0,
    "URBAN_FACADE": 0,
    "LOWER_SHOULDER_FACADE": 0,
    "RIVER_BOW_FACADE": 0,
    "UPPER_SHOULDER_FACADE": 0,
    "TOP_COONS_CAP": 0,
}


def _override_imported_identity() -> None:
    """Point imported deterministic helpers at the CAGE_03 artifact paths."""

    for module in (cage02, base):
        module.ASSET_ID = ASSET_ID
        module.CLASSIFICATION = CLASSIFICATION
        module.SOURCE_BLEND = SOURCE_BLEND
        module.PREVIEW_DIR = PREVIEW_DIR
        module.VALIDATION_PATH = VALIDATION_PATH
        module.RIVER_SAGITTA_M = RIVER_SAGITTA_M
        module.RIVER_CHORD_M = RIVER_CHORD_M
        module.FACE_SET_MATERIALS = FACE_SET_MATERIALS
    cage02.GRID_SEGMENTS = GRID_SEGMENTS
    cage02.CITY_EDGE_LOW_M = CITY_EDGE_LOW_M
    cage02.CITY_EDGE_HIGH_M = CITY_EDGE_HIGH_M
    cage02.RIVER_EDGE_LOW_M = RIVER_EDGE_LOW_M
    cage02.RIVER_EDGE_HIGH_M = RIVER_EDGE_HIGH_M


_override_imported_identity()


def smootherstep(value: float) -> float:
    value = max(0.0, min(1.0, value))
    return value * value * value * (value * (value * 6.0 - 15.0) + 10.0)


def urban_recess_weight(progress: float) -> float:
    """Return a C2 shallow-setback weight while retaining finite fin bands."""

    distance_to_edge = min(progress, 1.0 - progress)
    if distance_to_edge <= URBAN_FIN_CORE_RATIO:
        return 0.0
    if distance_to_edge >= URBAN_FIN_VISIBLE_RATIO:
        return 1.0
    local = (distance_to_edge - URBAN_FIN_CORE_RATIO) / (
        URBAN_FIN_VISIBLE_RATIO - URBAN_FIN_CORE_RATIO
    )
    return smootherstep(local)


def boundary_functions(datums: dict[int, base.Datum]) -> dict[str, object]:
    city = datums[base.CITY_ID]
    river = datums[base.RIVER_ID]
    urban_lower = (city.bbox[0], city.bbox[1])
    urban_upper = (city.bbox[0], city.bbox[3])
    union_lower_y = min(city.bbox[1], river.bbox[1])
    union_upper_y = max(city.bbox[3], river.bbox[3])
    bow_center_y = river.centroid[1]
    half_chord = RIVER_CHORD_M / 2.0
    bow_chord_x = river.bbox[2] - RIVER_SAGITTA_M
    river_lower = (bow_chord_x, bow_center_y - half_chord)
    river_upper = (bow_chord_x, bow_center_y + half_chord)

    bow_start_derivative = cage02.Vector((4.0 * RIVER_SAGITTA_M, RIVER_CHORD_M))
    bow_end_derivative = cage02.Vector((-4.0 * RIVER_SAGITTA_M, RIVER_CHORD_M))
    tangent_scale = 0.06
    lower_controls = (
        urban_lower,
        (urban_lower[0], union_lower_y),
        tuple(cage02.Vector(river_lower) - bow_start_derivative * tangent_scale),
        river_lower,
    )
    upper_controls = (
        urban_upper,
        (urban_upper[0], union_upper_y),
        tuple(cage02.Vector(river_upper) + bow_end_derivative * tangent_scale),
        river_upper,
    )

    def urban(progress: float) -> tuple[float, float]:
        return (
            urban_lower[0] + URBAN_SETBACK_DEPTH_M * urban_recess_weight(progress),
            cage02.mix(urban_lower[1], urban_upper[1], progress),
        )

    def river(progress: float) -> tuple[float, float]:
        centered = 2.0 * progress - 1.0
        return (
            bow_chord_x + RIVER_SAGITTA_M * (1.0 - centered * centered),
            bow_center_y - half_chord + RIVER_CHORD_M * progress,
        )

    def lower(progress: float) -> tuple[float, float]:
        return cage02.bezier_point(lower_controls, progress)

    def upper(progress: float) -> tuple[float, float]:
        return cage02.bezier_point(upper_controls, progress)

    return {
        "urban": urban,
        "river": river,
        "lower": lower,
        "upper": upper,
        "lower_controls": lower_controls,
        "upper_controls": upper_controls,
        "bow_start_derivative": tuple(bow_start_derivative),
        "bow_end_derivative": tuple(bow_end_derivative),
        "corners": {
            "urban_lower": urban_lower,
            "river_lower": river_lower,
            "urban_upper": urban_upper,
            "river_upper": river_upper,
        },
        "urban_setback": {
            "depth_m_demo": URBAN_SETBACK_DEPTH_M,
            "fin_core_ratio": URBAN_FIN_CORE_RATIO,
            "fin_visible_ratio": URBAN_FIN_VISIBLE_RATIO,
            "is_survey": False,
        },
    }


def city_edge_height(v: float) -> float:
    return CITY_EDGE_LOW_M + (CITY_EDGE_HIGH_M - CITY_EDGE_LOW_M) * cage02.peaked_smoothstep(
        v, CITY_PEAK_V
    )


def river_edge_height(v: float) -> float:
    return RIVER_EDGE_LOW_M + (
        RIVER_EDGE_HIGH_M - RIVER_EDGE_LOW_M
    ) * cage02.peaked_smoothstep(v, RIVER_PEAK_V)


def crown_transition_bounds(v: float) -> tuple[float, float]:
    lateral = v - 0.5
    high_plateau_end = 0.53 + 0.12 * lateral
    low_plateau_start = 0.84 + 0.10 * lateral
    return high_plateau_end, low_plateau_start


def crown_transition(u: float, v: float) -> float:
    high_end, low_start = crown_transition_bounds(v)
    if u <= high_end:
        return 0.0
    if u >= low_start:
        return 1.0
    return cage02.smoothstep((u - high_end) / (low_start - high_end))


def crown_height(u: float, v: float) -> float:
    return cage02.mix(city_edge_height(v), river_edge_height(v), crown_transition(u, v))


def one_clay_material() -> tuple[bpy.types.Material, ...]:
    return (
        base.make_clay_material(
            "MAT_C5_CAGE03_SINGLE_CLAY", (0.56, 0.60, 0.62, 1.0), 0.58
        ),
    )


# The CAGE_02 builder resolves these names from its module globals.  Replacing
# them keeps its already-audited one-skin construction and camera contract while
# changing only the approved CAGE_03 outline/crown functions.
cage02.boundary_functions = boundary_functions
cage02.city_edge_height = city_edge_height
cage02.river_edge_height = river_edge_height
cage02.crown_transition = crown_transition
cage02.crown_height = crown_height
cage02.one_clay_material = one_clay_material
base.build_clay_materials = one_clay_material


def create_root(datum_sha256: str) -> bpy.types.Object:
    root = base.create_root(datum_sha256)
    root["classification"] = CLASSIFICATION
    root["geometry_method"] = (
        "one GCBA-union-derived manifold skin; shallow urban edge setbacks; "
        "convex river bow; opposed high/low C1 crown plateaus"
    )
    root["control5_predecessor"] = "VMC_TOWER_CONTROL5_CAGE_02 / VISUAL FAIL"
    root["urban_setback_depth_m_demo"] = URBAN_SETBACK_DEPTH_M
    root["urban_fin_visible_ratio_demo"] = URBAN_FIN_VISIBLE_RATIO
    root["cage03_dimensions_are_survey"] = False
    root["winter_garden_built"] = False
    root["visual_gate"] = "FAIL_CAGE_ONLY_GARDEN_AND_FACADE_MISSING"
    return root


def build_envelope(
    datums: dict[int, base.Datum], parent: bpy.types.Object
) -> tuple[bpy.types.Object, base.MeshBuilder, dict[str, object]]:
    envelope, builder, build_data = cage02.build_envelope(datums, parent)
    envelope["vmc_role"] = (
        "single-c1-envelope-shallow-urban-edge-setbacks-opposed-crown-plateaus"
    )
    envelope["urban_face_continuous"] = True
    envelope["urban_c_or_u_plan"] = False
    envelope["urban_setback_depth_m_demo"] = URBAN_SETBACK_DEPTH_M
    envelope["urban_fin_visible_ratio_demo"] = URBAN_FIN_VISIBLE_RATIO
    envelope["crown_high_plateau"] = True
    envelope["crown_low_plateau"] = True
    envelope["vertical_crown_riser"] = False
    envelope["crown_valley"] = False
    envelope["winter_garden_built"] = False
    return envelope, builder, build_data


def _crown_c1_numeric_probe() -> dict[str, float]:
    epsilon = 1e-5
    samples = []
    for v in (0.0, RIVER_PEAK_V, 0.5, CITY_PEAK_V, 1.0):
        high_end, low_start = crown_transition_bounds(v)
        for boundary in (high_end, low_start):
            left = crown_transition(max(0.0, boundary - epsilon), v)
            center = crown_transition(boundary, v)
            right = crown_transition(min(1.0, boundary + epsilon), v)
            samples.extend(
                (
                    abs((center - left) / epsilon),
                    abs((right - center) / epsilon),
                )
            )
    return {
        "finite_difference_epsilon": epsilon,
        "maximum_abs_transition_slope_at_plateau_join": max(samples),
    }


def validate(
    envelope: bpy.types.Object,
    builder: base.MeshBuilder,
    build_data: dict[str, object],
    datums: dict[int, base.Datum],
    datum_sha256: str,
) -> dict[str, object]:
    result = cage02.validate(envelope, builder, build_data, datums, datum_sha256)
    boundaries = build_data["boundaries"]
    urban: Callable[[float], tuple[float, float]] = boundaries["urban"]
    urban_samples = [urban(index / 240.0) for index in range(241)]
    urban_chord = urban(1.0)[1] - urban(0.0)[1]
    setback_depth = max(point[0] for point in urban_samples) - min(
        point[0] for point in urban_samples
    )
    if not math.isclose(setback_depth, URBAN_SETBACK_DEPTH_M, abs_tol=1e-6):
        raise ValueError(f"Control5 CAGE_03 urban setback changed: {setback_depth}")
    if not 0.04 <= URBAN_FIN_VISIBLE_RATIO <= 0.10:
        raise ValueError("Control5 CAGE_03 authored fin band is outside the 4-10% gate")
    if URBAN_SETBACK_DEPTH_M > 1.5:
        raise ValueError("Control5 CAGE_03 setback became a deep plan indentation")

    crown_probe = _crown_c1_numeric_probe()
    # A cubic smoothstep has analytic zero first derivative at both joins.  The
    # one-sided finite-difference residual is O(epsilon), so 1e-3 is a strict
    # numerical guard at epsilon=1e-5 without pretending it is the derivative.
    if crown_probe["maximum_abs_transition_slope_at_plateau_join"] > 1e-3:
        raise ValueError(f"Control5 CAGE_03 crown plateau join is not C1: {crown_probe}")
    transition_bounds = [crown_transition_bounds(index / GRID_SEGMENTS) for index in range(GRID_SEGMENTS + 1)]
    high_range = [value[0] for value in transition_bounds]
    low_range = [value[1] for value in transition_bounds]
    if not (min(low_range) > max(high_range)):
        raise ValueError("Control5 CAGE_03 crown plateaus overlap/invert")

    result["geometry"]["method"] = (
        "one C1 manifold skin; continuous shallow-setback city edge, convex "
        "3.0 m DEMO river bow and one 25x25 C1 high-transition-low crown field"
    )
    result["geometry"]["urban_edge_fins_demo"] = {
        "front_remains_continuous": True,
        "c_or_u_plan": False,
        "setback_depth_m": round(setback_depth, 3),
        "setback_depth_is_survey": False,
        "each_visible_band_ratio": URBAN_FIN_VISIBLE_RATIO,
        "each_visible_band_width_m": round(urban_chord * URBAN_FIN_VISIBLE_RATIO, 3),
        "fin_core_ratio": URBAN_FIN_CORE_RATIO,
        "contract_band_ratio": [0.04, 0.10],
    }
    result["geometry"]["opposed_crown_plateaus_demo"] = {
        "single_height_field": True,
        "vertical_riser": False,
        "v_valley": False,
        "city_peak_v": round(CITY_PEAK_V, 6),
        "river_peak_v": round(RIVER_PEAK_V, 6),
        "peak_separation_ratio": round(CITY_PEAK_V - RIVER_PEAK_V, 6),
        "high_plateau_end_u_range": [round(min(high_range), 6), round(max(high_range), 6)],
        "low_plateau_start_u_range": [round(min(low_range), 6), round(max(low_range), 6)],
        "join": "cubic smoothstep; analytic zero first derivative at both joins",
        "numeric_c1_probe": {
            key: round(value, 12) for key, value in crown_probe.items()
        },
        "dimensions_are_survey": False,
    }
    result["geometry"]["garden_landmark_only"]["reason"] = (
        "CAGE_03 isolates the outer silhouette; a physical 5.5-6.5 floor void "
        "requires the reviewed Stage 2 bridged-shell topology"
    )
    result["gates"].update(
        {
            "urban_edge_fin_band": "PASS_DEMO_UNVERIFIED",
            "opposed_crown_plateau_continuity": "PASS_DEMO_UNVERIFIED",
            "visual_gate": "FAIL_CAGE_ONLY_GARDEN_AND_FACADE_MISSING",
            "control4_registration": "PENDING_DIAGNOSTIC_OVERLAYS",
            "runtime_promotion": "BLOCKED",
            "distribution": "BLOCKED_NOT_APPROVED",
        }
    )
    result["known_risks"] = [
        "The 1.45 m setbacks, 8% fin bands and crown plateau extents are camera-matched DEMO hypotheses, not survey evidence.",
        "CAGE_03 cannot pass the full Control4 visual gate because the physical winter-garden void, facade systems, base and pergola are intentionally absent.",
        "A real next fidelity step requires Stage 2 bridged-shell void and facade topology; further prism/cage distortion is not authorized.",
        "Diagnostic reference overlays do not become scoreable until all required semantic landmarks exist.",
        "No PBR, GLB, runtime integration, brand mark or deployment is authorized.",
    ]
    result["registration"] = {
        "schema": "vmc.control4.registration.v1",
        "status": "PENDING_DIAGNOSTIC_OVERLAYS",
        "path": str(REGISTRATION_PATH.relative_to(REPO_ROOT)),
        "scoreable": False,
    }
    return result


def make_mask_material() -> bpy.types.Material:
    material = bpy.data.materials.new("MAT_C5_CAGE03_MASK_ONLY")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    emission.inputs["Strength"].default_value = 1.0
    material.node_tree.links.new(emission.outputs["Emission"], output.inputs["Surface"])
    return material


def render_silhouette_masks(
    cameras: dict[str, bpy.types.Object], envelope: bpy.types.Object
) -> list[str]:
    scene = bpy.context.scene
    view_layer = bpy.context.view_layer
    mask_material = make_mask_material()
    ground = bpy.data.objects.get("C5_PREVIEW_GROUND_ONLY_NO_CONTEXT")
    prior_ground_hide = ground.hide_render if ground else False
    prior_transparent = scene.render.film_transparent
    prior_override = view_layer.material_override
    if ground:
        ground.hide_render = True
    scene.render.film_transparent = True
    view_layer.material_override = mask_material
    outputs = []
    try:
        for name in ("C4_CITY", "C4_RIVER", "C4_OBLIQUE", "C4_ELEVATED"):
            scene.camera = cameras[name]
            scene.render.filepath = str(PREVIEW_DIR / f"{ASSET_ID}_{name}_SILHOUETTE_MASK.png")
            bpy.ops.render.render(write_still=True)
            outputs.append(str(Path(scene.render.filepath).relative_to(REPO_ROOT)))
    finally:
        view_layer.material_override = prior_override
        scene.render.film_transparent = prior_transparent
        if ground:
            ground.hide_render = prior_ground_hide
    envelope["silhouette_masks_rendered"] = True
    return outputs


def write_readme_text() -> None:
    text = bpy.data.texts.new(f"{ASSET_ID}_README")
    text.write(
        "\n".join(
            (
                ASSET_ID,
                CLASSIFICATION,
                "One continuous city face with two shallow 8% edge-fin bands; no C/U-shaped plan.",
                "One convex 3.0 m / 37.6 m DEMO river bow.",
                "One C1 high-plateau / broad-transition / low-plateau crown; no V or vertical riser.",
                "Winter garden remains hidden landmarks only; physical void moves to reviewed Stage 2 topology.",
                "No private imagery, blocked geometry, PBR, GLB, runtime integration or deployment.",
                "Visual gate remains FAIL_CAGE_ONLY_GARDEN_AND_FACADE_MISSING.",
            )
        )
    )


def main() -> None:
    base.ensure_directories()
    base.clear_scene()
    datums, _, datum_sha256 = base.load_datums()
    base.configure_scene_metadata(datum_sha256)
    bpy.context.scene["visual_gate"] = "FAIL_CAGE_ONLY_GARDEN_AND_FACADE_MISSING"
    root = create_root(datum_sha256)
    envelope, builder, build_data = build_envelope(datums, root)
    guides = base.create_garden_guides(root, datums)
    if len(guides) != 4 or any(not guide.hide_render for guide in guides):
        raise ValueError("Control5 CAGE_03 garden guides must stay hidden")
    validation = validate(envelope, builder, build_data, datums, datum_sha256)
    cameras = base.configure_preview_scene()
    validation["camera_contract"] = cage02.camera_contract(cameras)
    write_readme_text()
    clean_previews = base.render_previews(cameras)
    mask_previews = render_silhouette_masks(cameras, envelope)
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE_BLEND), check_existing=False)
    validation["artifacts"] = {
        "source_blend": str(SOURCE_BLEND.relative_to(REPO_ROOT)),
        "previews_clean": clean_previews,
        "silhouette_masks": mask_previews,
        "registration": str(REGISTRATION_PATH.relative_to(REPO_ROOT)),
        "glb_exported": False,
        "runtime_touched": False,
    }
    VALIDATION_PATH.write_text(
        json.dumps(validation, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(validation["geometry"], indent=2, sort_keys=True))
    print(f"Saved {SOURCE_BLEND}")
    print(f"Saved {VALIDATION_PATH}")
    print("Control5 CAGE_03 remains DEMO / NO VERIFICADO and runtime-blocked.")


if __name__ == "__main__":
    main()
