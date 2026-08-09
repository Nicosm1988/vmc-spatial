"""Deterministic multi-view numerical prefit for the isolated Control8 tower.

This is deliberately a proposal stage, not an acceptance scorer.  It projects
a physically bounded parametric loft through the four frozen Control7 cameras,
rasterises low/high resolution diagnostic masks in memory, and minimizes the
same public traces with a tail-heavy objective.  Only real Blender renders are
allowed to open the quantitative gate.

No private image, copied model, PBR, GLB, runtime, public asset or brand is read
or written by this script.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import random
import sys
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any, Iterable, Sequence

from PIL import Image, ImageDraw, ImageFilter


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
METRIC_PATH = SCRIPT_PATH.with_name("control7_metric_preflight.py")
REGISTRATION_PATH = (
    REPO_ROOT / "blender/exports/VMC_TOWER_CONTROL6_BREP_03_registration.json"
)
CONTROL6_VALIDATION_PATH = (
    REPO_ROOT / "blender/exports/VMC_TOWER_CONTROL6_BREP_03_validation.json"
)
OUTPUT_PATH = REPO_ROOT / "blender/exports/VMC_TOWER_CONTROL8_NUMERICAL_PREFIT.json"
VIEW_ORDER = ("C4_CITY", "C4_RIVER", "C4_OBLIQUE", "C4_ELEVATED")
CITY_HEIGHT_M = 159.5
RIVER_HEIGHT_M = 142.6
BASE_Z_M = 0.35
LOBBY_TOP_M = 8.1
GARDEN_BOTTOM_M = 115.9
GARDEN_TOP_M = GARDEN_BOTTOM_M + RIVER_HEIGHT_M / 36.0 * 6.0
MAX_VALIDATED_CANDIDATES = 3


def _load_metric():
    spec = importlib.util.spec_from_file_location("vmc_control8_frozen_metric", METRIC_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load frozen metric: {METRIC_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


metric = _load_metric()


@dataclass(frozen=True)
class Control8Parameters:
    city_center_x_m: float = -8.8
    city_center_y_m: float = 8.2
    city_radius_x_m: float = 20.55
    city_radius_y_m: float = 19.9
    city_exponent: float = 4.1
    river_center_x_m: float = 7.7
    river_center_y_m: float = 0.0
    river_radius_x_m: float = 21.65
    river_radius_y_m: float = 26.0
    river_exponent: float = 2.35
    river_prow_taper: float = 0.12
    triangle_tip_x_m: float = 34.0
    triangle_base_x_m: float = -2.0
    triangle_half_span_y_m: float = 17.0
    triangle_strength: float = 0.7
    body_pressure_x: float = 1.012
    body_pressure_y: float = 1.012
    lower_body_axis_scale: float = 1.16
    lower_body_axis_deg: float = -45.0
    high_low_split_x_m: float = 2.0
    roof_transition_half_width_m: float = 0.0
    roof_axis_deg: float = -45.0
    high_roof_edge_drop_m: float = 9.0
    joint_angle_deg: float = 121.0
    joint_secondary_angle_deg: float = 232.0
    joint_outset_m: float = -0.08
    garden_center_y_m: float = -6.2
    garden_half_span_y_m: float = 10.8
    garden_front_x_fraction: float = 0.82
    garden_center_angle_deg: float = 195.0
    garden_edge_count: int = 18
    garden_depth_m: float = 9.5


BOUNDS: dict[str, tuple[float, float]] = {
    "city_center_x_m": (-15.0, -2.5),
    "city_center_y_m": (-1.0, 14.0),
    "city_radius_x_m": (16.0, 29.0),
    "city_radius_y_m": (15.0, 29.0),
    "city_exponent": (2.6, 6.2),
    "river_center_x_m": (2.0, 15.0),
    "river_center_y_m": (-9.0, 9.0),
    "river_radius_x_m": (17.0, 32.0),
    "river_radius_y_m": (16.0, 34.0),
    "river_exponent": (1.45, 3.8),
    "river_prow_taper": (0.0, 0.28),
    "triangle_tip_x_m": (24.0, 43.0),
    "triangle_base_x_m": (-10.0, 7.0),
    "triangle_half_span_y_m": (10.0, 29.0),
    "triangle_strength": (0.25, 1.0),
    "body_pressure_x": (0.88, 1.16),
    "body_pressure_y": (0.88, 1.16),
    "lower_body_axis_scale": (0.88, 1.26),
    "lower_body_axis_deg": (-72.0, -18.0),
    # The connected high-roof fan is anchored on the frozen local datum axis;
    # non-negative split keeps that supported peak inside the high mass.
    "high_low_split_x_m": (0.0, 9.0),
    "roof_axis_deg": (-78.0, -12.0),
    "high_roof_edge_drop_m": (0.0, 18.0),
    "joint_angle_deg": (80.0, 160.0),
    "joint_secondary_angle_deg": (190.0, 275.0),
    "garden_center_angle_deg": (150.0, 245.0),
    "garden_edge_count": (10.0, 30.0),
    "garden_depth_m": (4.0, 10.0),
}

SILHOUETTE_FIELDS = tuple(list(BOUNDS)[:22])
SEMANTIC_FIELDS = tuple(list(BOUNDS)[22:])


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def clamp_params(params: Control8Parameters) -> Control8Parameters:
    values = asdict(params)
    for name, (lower, upper) in BOUNDS.items():
        values[name] = max(lower, min(upper, float(values[name])))
    values["garden_edge_count"] = int(round(values["garden_edge_count"] / 2.0) * 2)
    values["garden_edge_count"] = max(10, min(30, values["garden_edge_count"]))
    return Control8Parameters(**values)


def smoothstep(value: float) -> float:
    t = max(0.0, min(1.0, value))
    return t * t * (3.0 - 2.0 * t)


def superellipse_implicit(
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


def _triangle_vertices(params: Control8Parameters) -> tuple[tuple[float, float], ...]:
    # Strength scales the expressly DEMO triangular prow around the frozen axis.
    tip = 14.0 + (params.triangle_tip_x_m - 14.0) * params.triangle_strength
    base = params.triangle_base_x_m * params.triangle_strength
    half = 8.0 + (params.triangle_half_span_y_m - 8.0) * params.triangle_strength
    return ((base, -half), (tip, 0.0), (base, half))


def _inside_triangle(x: float, y: float, vertices: Sequence[tuple[float, float]]) -> bool:
    signs = []
    for first, second in zip(vertices, (*vertices[1:], vertices[0]), strict=True):
        signs.append((second[0] - first[0]) * (y - first[1]) - (second[1] - first[1]) * (x - first[0]))
    return all(value >= -1e-9 for value in signs) or all(value <= 1e-9 for value in signs)


def union_contains(x: float, y: float, params: Control8Parameters) -> bool:
    city = superellipse_implicit(
        x, y, params.city_center_x_m, params.city_center_y_m,
        params.city_radius_x_m, params.city_radius_y_m, params.city_exponent,
    ) <= 0.0
    river_x = (x - params.river_center_x_m) / params.river_radius_x_m
    taper = max(0.70, 1.0 - params.river_prow_taper * max(0.0, river_x) ** 2)
    river = superellipse_implicit(
        x, y, params.river_center_x_m, params.river_center_y_m,
        params.river_radius_x_m, params.river_radius_y_m * taper,
        params.river_exponent,
    ) <= 0.0
    return city or river or _inside_triangle(x, y, _triangle_vertices(params))


def radial_contour(params: Control8Parameters, count: int) -> tuple[tuple[float, float], ...]:
    if not union_contains(0.0, 0.0, params):
        raise ValueError("Control8 analytic union must contain the frozen axis")
    result = []
    for index in range(count):
        angle = 2.0 * math.pi * index / count
        direction = (math.cos(angle), math.sin(angle))
        lower, upper = 0.0, 80.0
        if union_contains(direction[0] * upper, direction[1] * upper, params):
            raise ValueError("Control8 radial bound exceeds 80 m")
        for _ in range(56):
            middle = 0.5 * (lower + upper)
            if union_contains(direction[0] * middle, direction[1] * middle, params):
                lower = middle
            else:
                upper = middle
        result.append((direction[0] * lower, direction[1] * lower))
    return tuple(result)


def scale_xy(contour: Sequence[tuple[float, float]], sx: float, sy: float):
    return tuple((x * sx, y * sy) for x, y in contour)


def scale_axis(contour: Sequence[tuple[float, float]], scale: float, angle_deg: float):
    angle = math.radians(angle_deg)
    axis = (math.cos(angle), math.sin(angle))
    perp = (-axis[1], axis[0])
    output = []
    for x, y in contour:
        along = x * axis[0] + y * axis[1]
        across = x * perp[0] + y * perp[1]
        output.append((along * scale * axis[0] + across * perp[0], along * scale * axis[1] + across * perp[1]))
    return tuple(output)


def mix(first: Sequence[tuple[float, float]], second: Sequence[tuple[float, float]], t: float):
    return tuple((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for a, b in zip(first, second, strict=True))


def _roof_value(point: tuple[float, float], params: Control8Parameters) -> float:
    angle = math.radians(params.roof_axis_deg)
    return point[0] * math.cos(angle) + point[1] * math.sin(angle) - params.high_low_split_x_m


def build_proxy_faces(
    params: Control8Parameters, count: int
) -> dict[str, list[tuple[tuple[float, float, float], ...]]]:
    contour = radial_contour(params, count)
    pressured = scale_xy(contour, params.body_pressure_x, params.body_pressure_y)
    lower = scale_axis(pressured, params.lower_body_axis_scale, params.lower_body_axis_deg)
    rings = (
        (BASE_Z_M, lower),
        (LOBBY_TOP_M, lower),
        (32.0, lower),
        (80.0, mix(lower, pressured, 0.42)),
        (GARDEN_BOTTOM_M, mix(lower, pressured, 0.78)),
        (GARDEN_TOP_M, pressured),
        (RIVER_HEIGHT_M, pressured),
    )
    exterior: list[tuple[tuple[float, float, float], ...]] = []
    for (z0, first), (z1, second) in zip(rings[:-1], rings[1:], strict=True):
        for index in range(count):
            following = (index + 1) % count
            exterior.append(((first[index][0], first[index][1], z0), (first[following][0], first[following][1], z0), (second[following][0], second[following][1], z1), (second[index][0], second[index][1], z1)))
    exterior.append(tuple((x, y, BASE_Z_M) for x, y in reversed(lower)))
    high_indices = [index for index, point in enumerate(pressured) if _roof_value(point, params) <= 0.0]
    low_indices = [index for index, point in enumerate(pressured) if _roof_value(point, params) >= 0.0]
    if len(high_indices) < 3 or len(low_indices) < 3:
        raise ValueError("Control8 roof split collapsed a mass")
    maximum = max(math.hypot(*pressured[index]) for index in high_indices)
    peak = (0.0, 0.0, CITY_HEIGHT_M)
    high_top: dict[int, tuple[float, float, float]] = {}
    for index in high_indices:
        x, y = pressured[index]
        high_top[index] = (x, y, CITY_HEIGHT_M - params.high_roof_edge_drop_m * (math.hypot(x, y) / maximum) ** 0.72)
    for index in high_indices:
        following = (index + 1) % count
        if following in high_top:
            exterior.append(((pressured[index][0], pressured[index][1], RIVER_HEIGHT_M), (pressured[following][0], pressured[following][1], RIVER_HEIGHT_M), high_top[following], high_top[index]))
            exterior.append((peak, high_top[index], high_top[following]))
    low_roof = [tuple((x, y, RIVER_HEIGHT_M - 0.01) for x, y in pressured)]
    exterior.extend(low_roof)

    # Real facade reveals represented as narrow supported boxes.
    joints = []
    for angle_deg in (params.joint_angle_deg, params.joint_secondary_angle_deg):
        target = math.radians(angle_deg)
        index = min(range(count), key=lambda item: abs(math.atan2(math.sin(math.atan2(pressured[item][1], pressured[item][0]) - target), math.cos(math.atan2(pressured[item][1], pressured[item][0]) - target))))
        x, y = pressured[index]
        length = max(1e-6, math.hypot(x, y))
        x += x / length * params.joint_outset_m
        y += y / length * params.joint_outset_m
        half = 0.075
        joints.extend([
            ((x - half, y - half, BASE_Z_M), (x + half, y - half, BASE_Z_M), (x + half, y - half, CITY_HEIGHT_M), (x - half, y - half, CITY_HEIGHT_M)),
            ((x + half, y - half, BASE_Z_M), (x + half, y + half, BASE_Z_M), (x + half, y + half, CITY_HEIGHT_M), (x + half, y - half, CITY_HEIGHT_M)),
            ((x + half, y + half, BASE_Z_M), (x - half, y + half, BASE_Z_M), (x - half, y + half, CITY_HEIGHT_M), (x + half, y + half, CITY_HEIGHT_M)),
        ])

    target = math.radians(params.garden_center_angle_deg)
    center = min(range(count), key=lambda item: abs(math.atan2(math.sin(math.atan2(pressured[item][1], pressured[item][0]) - target), math.cos(math.atan2(pressured[item][1], pressured[item][0]) - target))))
    half_edges = params.garden_edge_count // 2
    chain = [(center - half_edges + offset) % count for offset in range(params.garden_edge_count + 1)]
    front = [pressured[index] for index in chain]
    back = [(x + params.garden_depth_m, y) for x, y in front]
    garden = []
    for index in range(len(front) - 1):
        garden.extend([
            ((back[index][0], back[index][1], GARDEN_BOTTOM_M), (back[index + 1][0], back[index + 1][1], GARDEN_BOTTOM_M), (back[index + 1][0], back[index + 1][1], GARDEN_TOP_M), (back[index][0], back[index][1], GARDEN_TOP_M)),
            ((front[index][0], front[index][1], GARDEN_BOTTOM_M), (front[index + 1][0], front[index + 1][1], GARDEN_BOTTOM_M), (back[index + 1][0], back[index + 1][1], GARDEN_BOTTOM_M), (back[index][0], back[index][1], GARDEN_BOTTOM_M)),
            ((front[index][0], front[index][1], GARDEN_TOP_M), (back[index][0], back[index][1], GARDEN_TOP_M), (back[index + 1][0], back[index + 1][1], GARDEN_TOP_M), (front[index + 1][0], front[index + 1][1], GARDEN_TOP_M)),
        ])
    garden.extend([
        ((front[0][0], front[0][1], GARDEN_BOTTOM_M), (back[0][0], back[0][1], GARDEN_BOTTOM_M), (back[0][0], back[0][1], GARDEN_TOP_M), (front[0][0], front[0][1], GARDEN_TOP_M)),
        ((front[-1][0], front[-1][1], GARDEN_BOTTOM_M), (front[-1][0], front[-1][1], GARDEN_TOP_M), (back[-1][0], back[-1][1], GARDEN_TOP_M), (back[-1][0], back[-1][1], GARDEN_BOTTOM_M)),
    ])
    return {"EXTERIOR_ALPHA": exterior, "RIVER_ROOF": low_roof, "MASS_JOINT": joints, "GARDEN": garden}


def _outline_from_image(image: Image.Image, scale: float) -> list[tuple[float, float]]:
    binary = image.convert("L").point(lambda value: 255 if value >= 96 else 0)
    bbox = binary.getbbox()
    if bbox is None:
        return []
    eroded = binary.filter(ImageFilter.MinFilter(3))
    pixels, eroded_pixels = binary.load(), eroded.load()
    left, top, right, bottom = bbox
    return [(x * scale, y * scale) for y in range(top, bottom) for x in range(left, right) if pixels[x, y] and not eroded_pixels[x, y]]


def raster_outline(
    faces: Sequence[Sequence[tuple[float, float, float]]],
    camera: dict[str, Any],
    resolution: int,
) -> list[tuple[float, float]]:
    scale = 1600.0 / resolution
    image = Image.new("L", (resolution, resolution), 0)
    draw = ImageDraw.Draw(image)
    for face in faces:
        try:
            projected = [metric.project_blender_point(point, camera) for point in face]
        except metric.PreflightBlocked:
            continue
        draw.polygon([(x / scale, y / scale) for x, y in projected], fill=255)
    return _outline_from_image(image, scale)


class ProxyEvaluator:
    def __init__(self, resolution: int, contour_count: int) -> None:
        self.resolution = resolution
        self.contour_count = contour_count
        self.registration = json.loads(REGISTRATION_PATH.read_text(encoding="utf-8"))
        control6_validation = json.loads(CONTROL6_VALIDATION_PATH.read_text(encoding="utf-8"))
        self.frozen = metric._validate_frozen_evidence(self.registration, control6_validation)
        self.views: dict[str, dict[str, Any]] = {}
        for name in VIEW_ORDER:
            view = self.registration["views"][name]
            fit = metric.frozen_similarity_for_view(view)
            references = {}
            for policy_id in ("exterior_alpha", "crown_low", "mass_joint", "garden"):
                refs, ids = metric._visible_reference_points(view, metric.SEMANTIC_POLICY[policy_id]["semantic_ids"])
                references[policy_id] = (refs, ids)
            self.views[name] = {"view": view, "fit": fit, "references": references}

    def evaluate(self, params: Control8Parameters) -> dict[str, Any]:
        params = clamp_params(params)
        faces = build_proxy_faces(params, self.contour_count)
        reports = {}
        for name in VIEW_ORDER:
            bundle = self.views[name]
            view, fit = bundle["view"], bundle["fit"]
            matrix = fit["matrix_model_px_to_reference_px"]
            height = metric._reference_height(view)
            exclusions = metric._exclusions(view)
            source_values: list[list[float]] = []
            source_reports = {}
            for policy_id, semantic in (("exterior_alpha", "EXTERIOR_ALPHA"), ("crown_low", "RIVER_ROOF"), ("mass_joint", "MASS_JOINT"), ("garden", "GARDEN")):
                references, ids = bundle["references"][policy_id]
                if not ids:
                    continue
                outline_native = raster_outline(faces[semantic], view["camera_contract"], self.resolution)
                model = [metric.transform_point(point, matrix) for point in outline_native]
                if policy_id == "exterior_alpha":
                    model = [point for point in model if not any(metric.point_in_polygon(point, polygon) for polygon in exclusions)]
                if not model:
                    return {"objective": 1e9, "blocked": f"empty {name}/{semantic}"}
                reference_to_model = metric._distances_to_tree(references, metric.build_kd(list(model)))
                if policy_id == "exterior_alpha":
                    model_to_reference = metric._distances_to_tree(model, metric.build_kd(list(references)))
                    distances = metric.equal_source_weighted_distances((model_to_reference, reference_to_model), 300)
                else:
                    distances = reference_to_model
                values = [100.0 * value / height for value in distances]
                source_values.append(values)
                gate = metric.evaluate_gate_percent_height(values)
                source_reports[policy_id] = {"p95": gate["p95_percent_height"], "maximum": gate["maximum_percent_height"]}
            composite = metric.evaluate_gate_percent_height(metric.equal_source_weighted_distances(source_values, 300))
            reports[name] = {"sources": source_reports, "p95": composite["p95_percent_height"], "maximum": composite["maximum_percent_height"], "pass_proxy": composite["pass"]}
        p95s = [value["p95"] for value in reports.values()]
        maximums = [value["maximum"] for value in reports.values()]
        worst_p95, worst_max = max(p95s), max(maximums)
        # Strong hinge penalties make the worst tail dominate the average.
        objective = (
            4.0 * worst_p95
            + 2.5 * worst_max
            + 10.0 * max(0.0, worst_p95 - 3.0) ** 2
            + 7.0 * max(0.0, worst_max - 6.0) ** 2
            + 0.75 * sum(p95s) / len(p95s)
            + 0.35 * sum(maximums) / len(maximums)
        )
        return {"objective": objective, "worst_p95": worst_p95, "worst_maximum": worst_max, "views": reports}


def halton(index: int, base: int) -> float:
    result, fraction = 0.0, 1.0
    while index > 0:
        fraction /= base
        result += fraction * (index % base)
        index //= base
    return result


PRIMES = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97, 101, 103)


def vary_halton(base: Control8Parameters, fields: Sequence[str], index: int, radius: float) -> Control8Parameters:
    values = asdict(base)
    for dimension, name in enumerate(fields):
        lower, upper = BOUNDS[name]
        center = float(values[name])
        offset = (halton(index, PRIMES[dimension]) * 2.0 - 1.0) * (upper - lower) * radius
        values[name] = center + offset
    return clamp_params(Control8Parameters(**values))


def optimize_stage(
    evaluator: ProxyEvaluator,
    start: Control8Parameters,
    fields: Sequence[str],
    samples: int,
    radius: float,
    pattern_scales: Sequence[float] = (0.11, 0.055, 0.0275),
) -> tuple[Control8Parameters, dict[str, Any], list[tuple[Control8Parameters, dict[str, Any]]]]:
    best, best_report = start, evaluator.evaluate(start)
    elite = [(best, best_report)]
    for index in range(1, samples + 1):
        candidate = vary_halton(start, fields, index, radius)
        report = evaluator.evaluate(candidate)
        elite.append((candidate, report))
        elite.sort(key=lambda item: item[1]["objective"])
        elite = elite[:8]
        if report["objective"] < best_report["objective"]:
            best, best_report = candidate, report
    # Deterministic bounded pattern search around the best Halton proposal.
    for shrink in pattern_scales:
        # One bounded sweep per scale.  A fixed evaluation count is important
        # for deterministic wall time and prevents a noisy raster proxy from
        # creating an accidental unbounded search.
        for name in fields:
            lower, upper = BOUNDS[name]
            local_best = (best, best_report)
            for direction in (-1.0, 1.0):
                values = asdict(best)
                values[name] = float(values[name]) + direction * (upper - lower) * shrink
                candidate = clamp_params(Control8Parameters(**values))
                report = evaluator.evaluate(candidate)
                if report["objective"] + 1e-9 < local_best[1]["objective"]:
                    local_best = (candidate, report)
            best, best_report = local_best
    return best, best_report, elite


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--low-samples", type=int, default=180)
    parser.add_argument("--semantic-samples", type=int, default=80)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    random.seed(8008)
    low = ProxyEvaluator(resolution=192, contour_count=48)
    initial = Control8Parameters()
    silhouette, low_report, low_elite = optimize_stage(low, initial, SILHOUETTE_FIELDS, args.low_samples, 0.48)
    semantic, semantic_report, semantic_elite = optimize_stage(low, silhouette, SEMANTIC_FIELDS, args.semantic_samples, 0.48)
    high = ProxyEvaluator(resolution=384, contour_count=96)
    final, high_report, high_elite = optimize_stage(
        high,
        semantic,
        tuple(BOUNDS),
        0,
        0.0,
        pattern_scales=(0.018,),
    )

    candidates: list[tuple[Control8Parameters, dict[str, Any]]] = [(final, high_report)]
    for candidate, _ in sorted((*low_elite, *semantic_elite, *high_elite), key=lambda item: item[1]["objective"]):
        high_candidate_report = high.evaluate(candidate)
        if any(all(abs(float(asdict(candidate)[field]) - float(asdict(existing)[field])) < 1e-7 for field in BOUNDS) for existing, _ in candidates):
            continue
        candidates.append((candidate, high_candidate_report))
        candidates.sort(key=lambda item: item[1]["objective"])
        candidates = candidates[:MAX_VALIDATED_CANDIDATES]

    artifact = {
        "schema": "vmc.tower.control8.numerical-prefit.v1",
        "artifact_id": "VMC_TOWER_CONTROL8_NUMERICAL_PREFIT",
        "classification": "NUMERICAL CAMERA-MATCHED PREFIT / DEMO / NO VERIFICADO",
        "generated_utc": "2026-08-09",
        "status": "PROPOSALS_ONLY_REQUIRES_REAL_BLENDER_RENDER_SCORE",
        "method": {
            "optimizer": "deterministic Halton bounded exploration followed by coordinate pattern search",
            "scipy_available": False,
            "random_seed": 8008,
            "low_resolution_px": 192,
            "high_resolution_px": 384,
            "low_contour_samples": 48,
            "high_contour_samples": 96,
            "low_samples": args.low_samples,
            "semantic_samples": args.semantic_samples,
            "objective": "4*worst_p95 + 2.5*worst_max + quadratic hinges over 3/6 + small cross-view means",
            "candidate_limit": MAX_VALIDATED_CANDIDATES,
        },
        "physical_bounds": BOUNDS,
        "frozen_contract": {
            "datum_sha256": sha256(metric.DATUM_PATH),
            "registration_path": str(REGISTRATION_PATH.relative_to(REPO_ROOT)),
            "registration_sha256": sha256(REGISTRATION_PATH),
            "control6_validation_sha256": sha256(CONTROL6_VALIDATION_PATH),
            "candidate_fit_used": False,
            "camera_or_datum_modified": False,
            "public_trace_modified": False,
        },
        "stages": {"initial": low.evaluate(initial), "low_silhouette": low_report, "low_semantic": semantic_report, "high_final": high_report},
        "candidate_proposals": [
            {"rank": index, "parameters_demo_not_survey": asdict(candidate), "proxy_score_not_acceptance": report}
            for index, (candidate, report) in enumerate(candidates, 1)
        ],
        "policy": {
            "real_blender_render_required": True,
            "gate_per_view": {"p95_percent_height_le": 3.0, "maximum_percent_height_le": 6.0},
            "no_glb_pbr_lod_runtime_public_brand": True,
        },
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(artifact, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(OUTPUT_PATH.relative_to(REPO_ROOT)), "candidates": artifact["candidate_proposals"]}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
