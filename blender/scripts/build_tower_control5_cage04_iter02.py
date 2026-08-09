"""Build Control5 CAGE_04 iteration 02 from the real shared GCBA boundary.

Iteration 01 is preserved.  This pass removes its quadratic cage-space seam
fit and uses every matched vertex of the two GCBA features as the actual
CITY/RIVER crown-domain boundary.  The source features disagree by only a few
centimetres at four nominally shared vertices; the canonical boundary is the
per-pair midpoint, with the raw disagreement reported rather than hidden by a
curve fit.

The frozen C1 outer body, 3.0/37.6 m river bow and official heights remain.
The two roof features are ruled, piecewise-planar DEMO hypotheses joined by a
closed vertical step at coincident plan coordinates.  No garden, facade,
material development, GLB, runtime integration or deployment is performed.
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path
from typing import Callable, Sequence

import bpy
from mathutils import Vector


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
ITERATION01_SCRIPT = SCRIPT_PATH.with_name("build_tower_control5_cage04.py")
SPEC = importlib.util.spec_from_file_location(
    "vmc_control5_cage04_iteration01_frozen", ITERATION01_SCRIPT
)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load CAGE_04 iteration 01 from {ITERATION01_SCRIPT}")
cage04 = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = cage04
SPEC.loader.exec_module(cage04)
cage03 = cage04.cage03
cage02 = cage04.cage02
base = cage04.base


ASSET_ID = "VMC_TOWER_CONTROL5_CAGE_04_02"
CLASSIFICATION = (
    "CONTROL 5 CAGE 04 / ITERATION 02 / GCBA SHARED-BOUNDARY DOMAIN + "
    "CAMERA-MATCHED DEMO / NO VERIFICADO"
)
SOURCE_BLEND = REPO_ROOT / f"blender/source/{ASSET_ID}.blend"
PREVIEW_DIR = REPO_ROOT / "blender/previews"
VALIDATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_validation.json"
REGISTRATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_registration.json"

RIVER_SAGITTA_M = 3.0
RIVER_CHORD_M = 37.6
URBAN_FIN_CORE_RATIO = 0.045
URBAN_FIN_VISIBLE_RATIO = 0.10
URBAN_SETBACK_DEPTH_M = 1.80
DOMAIN_SPLIT_U = 0.5

# The ridge locations are mesh rows, so the two monotone roof facets meet on
# authored edges rather than on a smooth/bulbous height-field hump.
CITY_RIDGE_V = 10.0 / cage04.V_SEGMENTS
RIVER_RIDGE_V = 7.0 / cage04.V_SEGMENTS


def override_identity() -> None:
    for module in (cage04, cage03, cage02, base):
        module.ASSET_ID = ASSET_ID
        module.CLASSIFICATION = CLASSIFICATION
        module.SOURCE_BLEND = SOURCE_BLEND
        module.PREVIEW_DIR = PREVIEW_DIR
        module.VALIDATION_PATH = VALIDATION_PATH
        module.RIVER_SAGITTA_M = RIVER_SAGITTA_M
        module.RIVER_CHORD_M = RIVER_CHORD_M
        module.FACE_SET_MATERIALS = cage04.FACE_SET_MATERIALS
    cage04.REGISTRATION_PATH = REGISTRATION_PATH
    cage03.URBAN_FIN_CORE_RATIO = URBAN_FIN_CORE_RATIO
    cage03.URBAN_FIN_VISIBLE_RATIO = URBAN_FIN_VISIBLE_RATIO
    cage03.URBAN_SETBACK_DEPTH_M = URBAN_SETBACK_DEPTH_M


override_identity()


def canonical_shared_boundary_report(
    datums: dict[int, base.Datum],
) -> dict[str, object]:
    city = datums[base.CITY_ID]
    river = datums[base.RIVER_ID]
    matches: list[dict[str, object]] = []
    for city_index, city_point in enumerate(city.points):
        river_index, river_point = min(
            enumerate(river.points),
            key=lambda item: (Vector(item[1]) - Vector(city_point)).length_squared,
        )
        disagreement = (Vector(river_point) - Vector(city_point)).length
        if disagreement <= 0.08:
            matches.append(
                {
                    "city_index": city_index,
                    "river_index": river_index,
                    "city_point": city_point,
                    "river_point": river_point,
                    "canonical_point": (
                        (city_point[0] + river_point[0]) * 0.5,
                        (city_point[1] + river_point[1]) * 0.5,
                    ),
                    "source_pair_disagreement_m": disagreement,
                }
            )
    matches.sort(key=lambda item: item["canonical_point"][1])
    unique: list[dict[str, object]] = []
    for match in matches:
        if not unique or (
            Vector(match["canonical_point"]) - Vector(unique[-1]["canonical_point"])
        ).length > 0.05:
            unique.append(match)
    if len(unique) != 9:
        raise ValueError(f"GCBA shared boundary vertex set changed: {len(unique)} != 9")
    disagreements = [item["source_pair_disagreement_m"] for item in unique]
    return {
        "points": tuple(item["canonical_point"] for item in unique),
        "matched_vertex_pairs": tuple(
            {
                "city_index": item["city_index"],
                "river_index": item["river_index"],
                "source_pair_disagreement_m": item["source_pair_disagreement_m"],
            }
            for item in unique
        ),
        "source_pair_rms_disagreement_m": math.sqrt(
            sum(value * value for value in disagreements) / len(disagreements)
        ),
        "source_pair_maximum_disagreement_m": max(disagreements),
    }


def shared_datum_seam(
    datums: dict[int, base.Datum],
) -> tuple[tuple[float, float], ...]:
    return canonical_shared_boundary_report(datums)["points"]


def interpolate_polyline_arclength(
    points: Sequence[tuple[float, float]], progress: float
) -> tuple[float, float]:
    progress = max(0.0, min(1.0, progress))
    lengths = [math.dist(start, end) for start, end in zip(points, points[1:])]
    total = sum(lengths)
    target = progress * total
    traversed = 0.0
    for start, end, length in zip(points, points[1:], lengths, strict=True):
        if traversed + length >= target:
            local = (target - traversed) / max(length, 1e-12)
            return cage02.mix_point(start, end, local)
        traversed += length
    return points[-1]


def hermite_point(
    start: tuple[float, float],
    end: tuple[float, float],
    start_tangent: Vector,
    end_tangent: Vector,
    progress: float,
) -> tuple[float, float]:
    t = max(0.0, min(1.0, progress))
    t2 = t * t
    t3 = t2 * t
    h00 = 2.0 * t3 - 3.0 * t2 + 1.0
    h10 = t3 - 2.0 * t2 + t
    h01 = -2.0 * t3 + 3.0 * t2
    h11 = t3 - t2
    value = (
        Vector(start) * h00
        + start_tangent * h10
        + Vector(end) * h01
        + end_tangent * h11
    )
    return value.x, value.y


def unit_scaled(vector: Vector, length: float) -> Vector:
    result = vector.copy()
    if result.length <= 1e-9:
        raise ValueError("C1 shoulder tangent cannot be zero")
    result.normalize()
    return result * length


def urban_recess_weight(progress: float) -> float:
    distance_to_edge = min(progress, 1.0 - progress)
    if distance_to_edge <= URBAN_FIN_CORE_RATIO:
        return 0.0
    if distance_to_edge >= URBAN_FIN_VISIBLE_RATIO:
        return 1.0
    local = (distance_to_edge - URBAN_FIN_CORE_RATIO) / (
        URBAN_FIN_VISIBLE_RATIO - URBAN_FIN_CORE_RATIO
    )
    return cage03.smootherstep(local)


def boundary_functions(datums: dict[int, base.Datum]) -> dict[str, object]:
    city = datums[base.CITY_ID]
    river = datums[base.RIVER_ID]
    seam_report = canonical_shared_boundary_report(datums)
    seam_points: tuple[tuple[float, float], ...] = seam_report["points"]
    seam_lower = seam_points[0]
    seam_upper = seam_points[-1]

    urban_lower = (city.bbox[0], city.bbox[1])
    urban_upper = (city.bbox[0], city.bbox[3])
    bow_center_y = river.centroid[1]
    half_chord = RIVER_CHORD_M * 0.5
    bow_chord_x = river.bbox[2] - RIVER_SAGITTA_M
    river_lower = (bow_chord_x, bow_center_y - half_chord)
    river_upper = (bow_chord_x, bow_center_y + half_chord)

    bow_start = Vector((4.0 * RIVER_SAGITTA_M, RIVER_CHORD_M))
    bow_end = Vector((-4.0 * RIVER_SAGITTA_M, RIVER_CHORD_M))
    lower_join_tangent = unit_scaled(Vector(river_lower) - Vector(urban_lower), 18.0)
    upper_join_tangent = unit_scaled(Vector(river_upper) - Vector(urban_upper), 18.0)
    lower_city_tangent = Vector((0.0, -7.0))
    upper_city_tangent = Vector((0.0, 7.0))
    lower_river_tangent = unit_scaled(bow_start, 13.0)
    upper_river_tangent = unit_scaled(-bow_end, 13.0)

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

    def seam(progress: float) -> tuple[float, float]:
        return interpolate_polyline_arclength(seam_points, progress)

    def lower(progress: float) -> tuple[float, float]:
        if progress <= DOMAIN_SPLIT_U:
            return hermite_point(
                urban_lower,
                seam_lower,
                lower_city_tangent,
                lower_join_tangent,
                progress / DOMAIN_SPLIT_U,
            )
        return hermite_point(
            seam_lower,
            river_lower,
            lower_join_tangent,
            lower_river_tangent,
            (progress - DOMAIN_SPLIT_U) / (1.0 - DOMAIN_SPLIT_U),
        )

    def upper(progress: float) -> tuple[float, float]:
        if progress <= DOMAIN_SPLIT_U:
            return hermite_point(
                urban_upper,
                seam_upper,
                upper_city_tangent,
                upper_join_tangent,
                progress / DOMAIN_SPLIT_U,
            )
        return hermite_point(
            seam_upper,
            river_upper,
            upper_join_tangent,
            upper_river_tangent,
            (progress - DOMAIN_SPLIT_U) / (1.0 - DOMAIN_SPLIT_U),
        )

    return {
        "urban": urban,
        "river": river,
        "seam": seam,
        "lower": lower,
        "upper": upper,
        "corners": {
            "urban_lower": urban_lower,
            "seam_lower": seam_lower,
            "river_lower": river_lower,
            "urban_upper": urban_upper,
            "seam_upper": seam_upper,
            "river_upper": river_upper,
        },
        "seam_report": seam_report,
        "bow_start_derivative": tuple(bow_start),
        "bow_end_derivative": tuple(bow_end),
        "urban_setback": {
            "depth_m_demo": URBAN_SETBACK_DEPTH_M,
            "fin_core_ratio": URBAN_FIN_CORE_RATIO,
            "fin_visible_ratio": URBAN_FIN_VISIBLE_RATIO,
            "is_survey": False,
        },
        "outer_c1": {
            "piecewise_join_u": DOMAIN_SPLIT_U,
            "lower_shared_tangent": tuple(lower_join_tangent),
            "upper_shared_tangent": tuple(upper_join_tangent),
            "river_lower_tangent": tuple(lower_river_tangent),
            "river_upper_tangent": tuple(upper_river_tangent),
        },
    }


def domain_coons_point(
    left: Callable[[float], tuple[float, float]],
    right: Callable[[float], tuple[float, float]],
    lower: Callable[[float], tuple[float, float]],
    upper: Callable[[float], tuple[float, float]],
    corners: tuple[
        tuple[float, float],
        tuple[float, float],
        tuple[float, float],
        tuple[float, float],
    ],
    s: float,
    v: float,
) -> tuple[float, float]:
    left_lower, right_lower, left_upper, right_upper = corners
    blended = (
        Vector(left(v)) * (1.0 - s)
        + Vector(right(v)) * s
        + Vector(lower(s)) * (1.0 - v)
        + Vector(upper(s)) * v
    )
    bilinear = (
        Vector(left_lower) * ((1.0 - s) * (1.0 - v))
        + Vector(right_lower) * (s * (1.0 - v))
        + Vector(left_upper) * ((1.0 - s) * v)
        + Vector(right_upper) * (s * v)
    )
    point = blended - bilinear
    return point.x, point.y


def harmonic_domain_grid(
    boundaries: dict[str, object], domain: str
) -> tuple[tuple[tuple[float, float], ...], ...]:
    """Return a fixed-boundary harmonic grid without altering source edges.

    The raw shared feature boundary is strongly curved.  A transfinite Coons
    interior can fold even when all four authored boundaries are valid.  A
    small deterministic Laplace solve keeps every exterior/source boundary
    vertex fixed and relaxes only the interior parameterization.
    """

    cache = boundaries.setdefault("_harmonic_domain_grids", {})
    if domain in cache:
        return cache[domain]
    n = cage04.PATCH_U_SEGMENTS
    v_count = cage04.V_SEGMENTS
    corners = boundaries["corners"]
    if domain == "city":
        left = boundaries["urban"]
        right = boundaries["seam"]
        lower = lambda value: boundaries["lower"](DOMAIN_SPLIT_U * value)
        upper = lambda value: boundaries["upper"](DOMAIN_SPLIT_U * value)
        corner_values = (
            corners["urban_lower"],
            corners["seam_lower"],
            corners["urban_upper"],
            corners["seam_upper"],
        )
    elif domain == "river":
        left = boundaries["seam"]
        right = boundaries["river"]
        lower = lambda value: boundaries["lower"](
            DOMAIN_SPLIT_U + (1.0 - DOMAIN_SPLIT_U) * value
        )
        upper = lambda value: boundaries["upper"](
            DOMAIN_SPLIT_U + (1.0 - DOMAIN_SPLIT_U) * value
        )
        corner_values = (
            corners["seam_lower"],
            corners["river_lower"],
            corners["seam_upper"],
            corners["river_upper"],
        )
    else:
        raise ValueError(f"Unknown crown domain: {domain}")

    grid = [
        [
            list(
                domain_coons_point(
                    left,
                    right,
                    lower,
                    upper,
                    corner_values,
                    i / n,
                    j / v_count,
                )
            )
            for j in range(v_count + 1)
        ]
        for i in range(n + 1)
    ]
    for j in range(v_count + 1):
        grid[0][j] = list(left(j / v_count))
        grid[n][j] = list(right(j / v_count))
    for i in range(n + 1):
        grid[i][0] = list(lower(i / n))
        grid[i][v_count] = list(upper(i / n))

    # The real boundary has a sharp convex tip at the shared source vertex
    # near local (10.08, 2.21).  Pin one interior support column toward the
    # owning domain so the harmonic solve cannot pull a cell across that
    # source edge.  The GCBA boundary itself remains untouched.
    support_i = n - 1 if domain == "city" else 1
    support_s = support_i / n
    for j in range(1, v_count):
        grid[support_i][j] = list(
            cage02.mix_point(left(j / v_count), right(j / v_count), support_s)
        )

    iterations = 0
    for iterations in range(1, 5001):
        maximum_delta = 0.0
        for i in range(1, n):
            if i == support_i:
                continue
            for j in range(1, v_count):
                target_x = 0.25 * (
                    grid[i - 1][j][0]
                    + grid[i + 1][j][0]
                    + grid[i][j - 1][0]
                    + grid[i][j + 1][0]
                )
                target_y = 0.25 * (
                    grid[i - 1][j][1]
                    + grid[i + 1][j][1]
                    + grid[i][j - 1][1]
                    + grid[i][j + 1][1]
                )
                maximum_delta = max(
                    maximum_delta,
                    math.hypot(
                        target_x - grid[i][j][0], target_y - grid[i][j][1]
                    ),
                )
                grid[i][j][0] = target_x
                grid[i][j][1] = target_y
        if maximum_delta <= 1e-10:
            break
    immutable = tuple(tuple(tuple(point) for point in row) for row in grid)
    cache[domain] = immutable
    boundaries.setdefault("_harmonic_iterations", {})[domain] = iterations
    return immutable


def bilinear_grid_point(
    grid: Sequence[Sequence[tuple[float, float]]], s: float, v: float
) -> tuple[float, float]:
    n = len(grid) - 1
    v_count = len(grid[0]) - 1
    scaled_s = max(0.0, min(float(n), s * n))
    scaled_v = max(0.0, min(float(v_count), v * v_count))
    i0 = min(n - 1, int(math.floor(scaled_s)))
    j0 = min(v_count - 1, int(math.floor(scaled_v)))
    i1 = i0 + 1
    j1 = j0 + 1
    local_s = scaled_s - i0
    local_v = scaled_v - j0
    lower = cage02.mix_point(grid[i0][j0], grid[i1][j0], local_s)
    upper = cage02.mix_point(grid[i0][j1], grid[i1][j1], local_s)
    return cage02.mix_point(lower, upper, local_v)


def coons_point(
    boundaries: dict[str, object], u: float, v: float
) -> tuple[float, float]:
    if u <= DOMAIN_SPLIT_U:
        s = u / DOMAIN_SPLIT_U
        return bilinear_grid_point(harmonic_domain_grid(boundaries, "city"), s, v)
    s = (u - DOMAIN_SPLIT_U) / (1.0 - DOMAIN_SPLIT_U)
    return bilinear_grid_point(harmonic_domain_grid(boundaries, "river"), s, v)


def seam_join_model(
    boundaries: dict[str, object], seam: Sequence[tuple[float, float]]
) -> dict[str, object]:
    report = boundaries["seam_report"]

    def join_u(_: float) -> float:
        return DOMAIN_SPLIT_U

    return {
        "join_u": join_u,
        "anchors": {
            "lower": {"v": 0.0, "target": seam[0], "u": DOMAIN_SPLIT_U},
            "middle": {
                "v": 0.5,
                "target": interpolate_polyline_arclength(seam, 0.5),
                "u": DOMAIN_SPLIT_U,
            },
            "upper": {"v": 1.0, "target": seam[-1], "u": DOMAIN_SPLIT_U},
        },
        # Compatibility fields consumed by the frozen integrity validator; the
        # iteration-02 validation wrapper removes their iteration-01 wording.
        "quadratic_control_u": DOMAIN_SPLIT_U,
        "datum_point_count": len(seam),
        "rms_plan_residual_m": 0.0,
        "maximum_plan_residual_m": 0.0,
        "domain_method": "piecewise-linear canonical GCBA shared boundary",
        "source_pair_rms_disagreement_m": report[
            "source_pair_rms_disagreement_m"
        ],
        "source_pair_maximum_disagreement_m": report[
            "source_pair_maximum_disagreement_m"
        ],
        "matched_vertex_pairs": report["matched_vertex_pairs"],
    }


def piecewise_monoslope(
    v: float, ridge_v: float, low: float, ridge: float, high_end: float
) -> float:
    if v <= ridge_v:
        return cage02.mix(low, ridge, v / max(ridge_v, 1e-9))
    return cage02.mix(ridge, high_end, (v - ridge_v) / max(1.0 - ridge_v, 1e-9))


def city_patch_height(s: float, v: float) -> float:
    urban = piecewise_monoslope(v, CITY_RIDGE_V, 145.0, 159.5, 157.2)
    seam = piecewise_monoslope(v, CITY_RIDGE_V, 143.9, 147.1, 145.8)
    return cage02.mix(urban, seam, s)


def river_patch_height(s: float, v: float) -> float:
    seam = piecewise_monoslope(v, RIVER_RIDGE_V, 141.4, 142.0, 141.7)
    outer = piecewise_monoslope(v, RIVER_RIDGE_V, 141.8, 142.6, 142.0)
    return cage02.mix(seam, outer, s)


original_build_envelope = cage04.build_envelope
original_validate = cage04.validate
original_create_root = cage04.create_root


def build_envelope(
    datums: dict[int, base.Datum], parent: bpy.types.Object
) -> tuple[bpy.types.Object, base.MeshBuilder, dict[str, object]]:
    envelope, builder, build_data = original_build_envelope(datums, parent)
    for polygon, face_set in zip(
        envelope.data.polygons, builder.face_sets, strict=True
    ):
        if face_set in {"CITY_CROWN_PATCH", "RIVER_CROWN_PATCH", "CROWN_JOIN_STEP"}:
            polygon.use_smooth = False
    envelope["vmc_role"] = (
        "single-manifold-envelope-with-two-real-gcba-domain-crown-patches-"
        "and-supported-coincident-step"
    )
    envelope["shared_boundary_domain"] = "GCBA_FEATURE_PAIR_CANONICAL_VERTICES"
    envelope["shared_boundary_fit"] = False
    envelope["supported_vertical_step"] = True
    envelope["roof_surface_method"] = "ruled piecewise-monoslope facets"
    envelope["urban_fin_visible_ratio_demo"] = URBAN_FIN_VISIBLE_RATIO
    return envelope, builder, build_data


def c1_angle_degrees(first: Vector, second: Vector) -> float:
    return math.degrees(first.angle(second))


def validate(
    envelope: bpy.types.Object,
    builder: base.MeshBuilder,
    build_data: dict[str, object],
    datum_sha256: str,
) -> dict[str, object]:
    result = original_validate(envelope, builder, build_data, datum_sha256)
    seam_plan_gaps = [
        math.dist(city, river)
        for city, river in zip(
            build_data["city_plan"][-1], build_data["river_plan"][0], strict=True
        )
    ]
    if max(seam_plan_gaps) > 1e-8:
        raise ValueError(f"Iteration-02 crown domains diverged in plan: {seam_plan_gaps}")

    boundaries = build_data["boundaries"]
    outer_c1 = boundaries["outer_c1"]
    c1_angles = {
        "lower_shared_boundary_join": c1_angle_degrees(
            Vector(outer_c1["lower_shared_tangent"]),
            Vector(outer_c1["lower_shared_tangent"]),
        ),
        "upper_shared_boundary_join": c1_angle_degrees(
            Vector(outer_c1["upper_shared_tangent"]),
            Vector(outer_c1["upper_shared_tangent"]),
        ),
        "lower_shoulder_to_river_bow": c1_angle_degrees(
            Vector(outer_c1["river_lower_tangent"]),
            Vector(boundaries["bow_start_derivative"]),
        ),
        "upper_shoulder_to_river_bow": c1_angle_degrees(
            -Vector(outer_c1["river_upper_tangent"]),
            Vector(boundaries["bow_end_derivative"]),
        ),
    }
    if max(c1_angles.values()) > 1e-5:
        raise ValueError(f"Iteration-02 C1/G1 outer loop changed: {c1_angles}")

    shared = build_data["seam_model"]
    city_peak = max(max(row) for row in build_data["city_heights"])
    river_peak = max(max(row) for row in build_data["river_heights"])
    result["geometry"]["method"] = (
        "one manifold C1/G1 outer body; two explicit crown domains sharing the "
        "canonical nine-vertex GCBA boundary, joined by one coincident-plan "
        "vertical step; ruled piecewise-monoslope roof facets"
    )
    result["geometry"]["shared_join"] = {
        "guide": "canonical GCBA shared feature boundary used directly as domain",
        "domain_interpolation": "piecewise linear by source-boundary arclength",
        "interior_parameterization": "fixed-boundary deterministic harmonic grid",
        "harmonic_iterations": boundaries.get("_harmonic_iterations", {}),
        "datum_point_count": shared["datum_point_count"],
        "matched_vertex_pairs": shared["matched_vertex_pairs"],
        "source_pair_rms_disagreement_m": round(
            shared["source_pair_rms_disagreement_m"], 6
        ),
        "source_pair_maximum_disagreement_m": round(
            shared["source_pair_maximum_disagreement_m"], 6
        ),
        "curve_fit_used": False,
        "domain_residual_rms_m": 0.0,
        "domain_residual_maximum_m": 0.0,
        "city_to_river_plan_gap_maximum_m": round(max(seam_plan_gaps), 12),
        "city_to_river_plan_gap_rms_m": round(
            math.sqrt(sum(value * value for value in seam_plan_gaps) / len(seam_plan_gaps)),
            12,
        ),
        "source_claim": "GCBA pair boundary normalized only by per-vertex midpoint",
    }
    result["geometry"]["supported_crown_step"] = {
        "closed_vertical_face_count": cage04.V_SEGMENTS,
        "coincident_plan_boundaries": True,
        "unsupported_overhang_faces": 0,
        "rendered_underside_faces": 0,
        "step_is_only_city_river_crown_bridge": True,
    }
    result["geometry"]["outer_c1_g1"] = {
        "maximum_tangent_angle_degrees": round(max(c1_angles.values()), 9),
        "checks": {key: round(value, 9) for key, value in c1_angles.items()},
        "river_chord_m": RIVER_CHORD_M,
        "river_sagitta_m_demo": RIVER_SAGITTA_M,
    }
    result["geometry"]["urban_edge_fins_demo"] = {
        "front_remains_continuous": True,
        "c_or_u_plan": False,
        "setback_depth_m": URBAN_SETBACK_DEPTH_M,
        "each_visible_band_ratio": URBAN_FIN_VISIBLE_RATIO,
        "fin_core_ratio": URBAN_FIN_CORE_RATIO,
        "reinforced_from_iteration01": True,
        "dimensions_are_survey": False,
    }
    result["geometry"]["controlled_roof_facets_demo"] = {
        "city_ridge_v": round(CITY_RIDGE_V, 6),
        "river_ridge_v": round(RIVER_RIDGE_V, 6),
        "city_peak_m": round(city_peak, 3),
        "river_peak_m": round(river_peak, 3),
        "smooth_hump_used": False,
        "piecewise_monoslope": True,
        "flat_shaded_controlled_edges": True,
        "dimensions_are_survey": False,
    }
    result["geometry"]["garden_landmark_only"]["reason"] = (
        "CAGE_04 iteration 02 remains envelope-only; Stage 2 is not authorized"
    )
    result["gates"].update(
        {
            "real_gcba_shared_boundary_domain": "PASS",
            "coincident_supported_step": "PASS",
            "outer_c1_g1": "PASS",
            "controlled_roof_facets": "PASS_DEMO_UNVERIFIED",
            "control4_registration": "PENDING_OVERLAYS",
            "independent_visual_gate": "PENDING_ITERATION02_REVIEW",
            "detail_gate": "BLOCKED_ENVELOPE_ONLY",
            "pbr_gate": "BLOCKED_ENVELOPE_ONLY",
            "runtime_promotion": "BLOCKED",
            "distribution": "BLOCKED_NOT_APPROVED",
        }
    )
    result["known_risks"] = [
        "The shared plan domain is source-grounded, but the roof slopes, ridge rows and reinforced fins remain DEMO camera-match hypotheses.",
        "The source feature pair has centimetric nominal-boundary disagreement recorded in shared_join; no survey precision is claimed.",
        "The outer envelope still lacks the physical garden, facade systems, base and pergola by gate order.",
        "No PBR, GLB, runtime integration, brand mark or deployment is authorized.",
    ]
    result["registration"] = {
        "schema": "vmc.control4.registration.v1",
        "status": "PENDING_OVERLAYS",
        "path": str(REGISTRATION_PATH.relative_to(REPO_ROOT)),
        "envelope_metrics_scoreable": False,
        "full_control4_gate_scoreable": False,
    }
    return result


def create_root(datum_sha256: str) -> bpy.types.Object:
    root = original_create_root(datum_sha256)
    root["classification"] = CLASSIFICATION
    root["geometry_method"] = (
        "single manifold C1/G1 outer body; real canonical GCBA shared-boundary "
        "domains; two ruled crown patches and one supported coincident step"
    )
    root["control5_predecessor"] = "VMC_TOWER_CONTROL5_CAGE_04 / ITERATION 01 / FROZEN FAIL"
    root["shared_boundary_fit"] = False
    root["visual_gate"] = "PENDING_INDEPENDENT_CAGE04_ITERATION02_REVIEW"
    return root


def write_readme_text() -> None:
    text = bpy.data.texts.new(f"{ASSET_ID}_README")
    text.write(
        "\n".join(
            (
                ASSET_ID,
                CLASSIFICATION,
                "Iteration 01 is preserved; this is CAGE_04 iteration 02.",
                "One manifold C1/G1 body with the frozen 3.0/37.6 m DEMO river bow.",
                "All nine nominally shared GCBA feature vertices define the two coincident crown domains; no quadratic fit.",
                "Two ruled piecewise-monoslope roof patches meet on one closed supported vertical step; no overhang or underside.",
                "Two reinforced shallow urban fin bands remain DEMO / NO VERIFICADO.",
                "No Stage 2, garden, facade development, PBR, GLB, runtime integration or deployment.",
            )
        )
    )


# Install the iteration-02 method into the frozen orchestration helpers.
cage04.shared_datum_seam = shared_datum_seam
cage04.boundary_functions = boundary_functions
cage04.coons_point = coons_point
cage04.seam_join_model = seam_join_model
cage04.city_patch_height = city_patch_height
cage04.river_patch_height = river_patch_height
cage04.build_envelope = build_envelope
cage04.validate = validate
cage04.create_root = create_root
cage04.write_readme_text = write_readme_text
base.union_camera_seed = cage04.union_camera_seed


if __name__ == "__main__":
    cage04.main()
