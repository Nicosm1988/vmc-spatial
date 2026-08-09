"""Control7 metric preflight for the frozen Control6 BREP_03 evidence.

This module does not build or modify geometry.  It audits the metric before a
new tower method is allowed to start:

* exclusion polygons use a signed ray-intersection denominator;
* every 2D similarity is derived from the frozen datum axis and camera, never
  from a candidate silhouette bounding box;
* exterior alpha, low roof, mass joint and garden have explicit source rules;
* missing semantic passes fail closed instead of being approximated by alpha.

Running the module writes a new deterministic evidence artifact.  Historical
Control6 registration and validation JSON files are read-only inputs.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

from PIL import Image, ImageFilter


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
ASSET_ID = "VMC_TOWER_CONTROL6_BREP_03"
SOURCE_REGISTRATION_PATH = (
    REPO_ROOT / f"blender/exports/{ASSET_ID}_registration.json"
)
SOURCE_VALIDATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_validation.json"
OUTPUT_PATH = REPO_ROOT / "blender/exports/VMC_TOWER_CONTROL7_METRIC_PREFLIGHT.json"
DATUM_PATH = (
    REPO_ROOT / "references/public/gcba/tejido-urbano-torre-extract-epsg32721.geojson"
)

EXPECTED_DATUM_SHA256 = (
    "4cde999474319fd7bd1efddaf76c1a8abe3adb52b2bd20b822ac98657b9ae80a"
)
EXPECTED_VIEW_NAMES = ("C4_CITY", "C4_ELEVATED", "C4_OBLIQUE", "C4_RIVER")
P95_LIMIT_PERCENT_HEIGHT = 3.0
MAXIMUM_LIMIT_PERCENT_HEIGHT = 6.0
DISTANCE_SAMPLE_COUNT_PER_SOURCE = 1200


@dataclass(frozen=True)
class FrozenAxisDatum:
    """Candidate-independent vertical datum used by every Control7 fit."""

    x_m: float = 0.0
    y_m: float = 0.0
    bottom_z_m: float = 0.35
    top_z_m: float = 159.5


FROZEN_AXIS_DATUM = FrozenAxisDatum()


SEMANTIC_POLICY: dict[str, dict[str, Any]] = {
    "exterior_alpha": {
        "semantic_ids": ["outer_left", "outer_right", "crown_high"],
        "canonical_source": "EXTERIOR_ALPHA",
        "direction": "symmetric model/reference visible traces",
        "required_when_reference_visible": True,
    },
    "crown_low": {
        "semantic_ids": ["crown_low"],
        "canonical_source": "RIVER_ROOF",
        "existing_evidence_alias": "RIVER_LOW_ROOF",
        "direction": "visible reference trace to dedicated semantic pass",
        "required_when_reference_visible": True,
    },
    "mass_joint": {
        "semantic_ids": ["mass_joint"],
        "canonical_source": "MASS_JOINT",
        "direction": "visible reference trace to dedicated semantic pass",
        "required_when_reference_visible": True,
    },
    "garden": {
        "semantic_ids": ["garden"],
        "canonical_source": "GARDEN",
        "direction": "visible reference trace to dedicated semantic pass",
        "required_when_reference_visible": True,
    },
}


class PreflightBlocked(RuntimeError):
    """Raised when the frozen datum/camera contract cannot be proven."""


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _point_on_segment(
    point: tuple[float, float],
    start: tuple[float, float],
    end: tuple[float, float],
    tolerance: float = 1e-9,
) -> bool:
    px, py = point
    x0, y0 = start
    x1, y1 = end
    cross = (px - x0) * (y1 - y0) - (py - y0) * (x1 - x0)
    if abs(cross) > tolerance:
        return False
    return (
        min(x0, x1) - tolerance <= px <= max(x0, x1) + tolerance
        and min(y0, y1) - tolerance <= py <= max(y0, y1) + tolerance
    )


def point_in_polygon(
    point: tuple[float, float], polygon: Sequence[tuple[float, float]]
) -> bool:
    """Return whether ``point`` is inside or on ``polygon``.

    The ray crossing uses ``y1 - y0`` with its original sign.  Replacing that
    denominator with ``max(y1 - y0, epsilon)`` corrupts every descending edge.
    Horizontal edges do not enter the division because their Y ranges cannot
    straddle the test ray.
    """

    if len(polygon) < 3:
        raise ValueError("A polygon requires at least three points")
    x, y = point
    inside = False
    previous = polygon[-1]
    for current in polygon:
        if _point_on_segment(point, previous, current):
            return True
        x0, y0 = previous
        x1, y1 = current
        if (y0 > y) != (y1 > y):
            crossing_x = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
            if x < crossing_x:
                inside = not inside
        previous = current
    return inside


def percentile(values: Sequence[float], percentage: float) -> float:
    if not values:
        raise ValueError("Cannot compute a percentile from an empty sequence")
    if not 0.0 <= percentage <= 100.0:
        raise ValueError("Percentile must be in the inclusive range 0..100")
    ordered = sorted(values)
    position = (len(ordered) - 1) * percentage / 100.0
    lower = int(math.floor(position))
    upper = int(math.ceil(position))
    if lower == upper:
        return ordered[lower]
    weight = position - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def evaluate_gate_percent_height(values_percent_height: Sequence[float]) -> dict[str, Any]:
    """Evaluate values already expressed as percent of public axis height."""

    if not values_percent_height:
        raise ValueError("The percent-height gate requires at least one distance")
    p95 = percentile(values_percent_height, 95.0)
    maximum = max(values_percent_height)
    return {
        "units": "percent_of_registered_public_axis_height",
        "p95_percent_height": round(p95, 6),
        "maximum_percent_height": round(maximum, 6),
        "thresholds": {
            "p95_percent_height_le": P95_LIMIT_PERCENT_HEIGHT,
            "maximum_percent_height_le": MAXIMUM_LIMIT_PERCENT_HEIGHT,
        },
        "pass": (
            p95 <= P95_LIMIT_PERCENT_HEIGHT
            and maximum <= MAXIMUM_LIMIT_PERCENT_HEIGHT
        ),
    }


def project_blender_point(
    point: tuple[float, float, float], camera_contract: dict[str, Any]
) -> tuple[float, float]:
    """Project a Blender Z-up point with the serialized perspective camera."""

    if camera_contract.get("sensor_fit") != "VERTICAL":
        raise PreflightBlocked("Only the frozen VERTICAL camera contract is supported")
    matrix = camera_contract.get("matrix_world_blender_z_up")
    resolution = camera_contract.get("resolution_px")
    vertical_fov_deg = camera_contract.get("vertical_fov_deg")
    if (
        not isinstance(matrix, list)
        or len(matrix) != 4
        or any(not isinstance(row, list) or len(row) != 4 for row in matrix)
        or not isinstance(resolution, list)
        or len(resolution) != 2
        or vertical_fov_deg is None
    ):
        raise PreflightBlocked("Camera matrix, resolution or vertical FOV is incomplete")

    rotation = [[float(matrix[row][column]) for column in range(3)] for row in range(3)]
    translation = [float(matrix[row][3]) for row in range(3)]
    delta = [float(point[index]) - translation[index] for index in range(3)]
    # A rigid camera inverse is R-transpose followed by translation removal.
    camera_point = [
        sum(rotation[row][column] * delta[row] for row in range(3))
        for column in range(3)
    ]
    depth = -camera_point[2]
    near = float(camera_contract.get("near_m", 0.0))
    far = float(camera_contract.get("far_m", float("inf")))
    if depth <= near or depth >= far:
        raise PreflightBlocked("Frozen datum axis endpoint is outside camera clipping")

    width, height = (float(resolution[0]), float(resolution[1]))
    if width <= 0.0 or height <= 0.0:
        raise PreflightBlocked("Camera resolution must be positive")
    tangent_vertical = math.tan(math.radians(float(vertical_fov_deg)) * 0.5)
    if tangent_vertical <= 0.0:
        raise PreflightBlocked("Camera vertical FOV must be positive")
    aspect = width / height
    ndc_x = camera_point[0] / depth / (tangent_vertical * aspect)
    ndc_y = camera_point[1] / depth / tangent_vertical
    return ((ndc_x + 1.0) * width * 0.5, (1.0 - ndc_y) * height * 0.5)


def similarity_from_axes(
    model_top: tuple[float, float],
    model_bottom: tuple[float, float],
    reference_top: tuple[float, float],
    reference_bottom: tuple[float, float],
) -> dict[str, Any]:
    model_vector = (
        model_bottom[0] - model_top[0],
        model_bottom[1] - model_top[1],
    )
    reference_vector = (
        reference_bottom[0] - reference_top[0],
        reference_bottom[1] - reference_top[1],
    )
    model_length = math.hypot(*model_vector)
    reference_length = math.hypot(*reference_vector)
    if model_length <= 0.0 or reference_length <= 0.0:
        raise PreflightBlocked("Registration axis length must be positive")
    scale = reference_length / model_length
    roll = math.atan2(reference_vector[1], reference_vector[0]) - math.atan2(
        model_vector[1], model_vector[0]
    )
    cosine = math.cos(roll)
    sine = math.sin(roll)
    a = scale * cosine
    b = -scale * sine
    c = scale * sine
    d = scale * cosine
    tx = reference_top[0] - (a * model_top[0] + b * model_top[1])
    ty = reference_top[1] - (c * model_top[0] + d * model_top[1])
    return {
        "type": "similarity_2d_frozen_axis_camera",
        "translation_px": [round(tx, 9), round(ty, 9)],
        "uniform_scale": round(scale, 9),
        "roll_deg": round(math.degrees(roll), 9),
        "matrix_model_px_to_reference_px": [
            [round(a, 9), round(b, 9), round(tx, 9)],
            [round(c, 9), round(d, 9), round(ty, 9)],
            [0.0, 0.0, 1.0],
        ],
    }


def frozen_similarity_for_view(view: dict[str, Any]) -> dict[str, Any]:
    """Build a fit without reading candidate bbox, outline or candidate fit."""

    camera = view["camera_contract"]
    target = camera.get("blender_target_z_up_m")
    if (
        not isinstance(target, list)
        or len(target) != 3
        or not math.isclose(float(target[0]), FROZEN_AXIS_DATUM.x_m, abs_tol=1e-7)
        or not math.isclose(float(target[1]), FROZEN_AXIS_DATUM.y_m, abs_tol=1e-7)
    ):
        raise PreflightBlocked(
            "Camera target does not prove the frozen local datum axis x/y=(0,0)"
        )

    model_top = project_blender_point(
        (FROZEN_AXIS_DATUM.x_m, FROZEN_AXIS_DATUM.y_m, FROZEN_AXIS_DATUM.top_z_m),
        camera,
    )
    model_bottom = project_blender_point(
        (
            FROZEN_AXIS_DATUM.x_m,
            FROZEN_AXIS_DATUM.y_m,
            FROZEN_AXIS_DATUM.bottom_z_m,
        ),
        camera,
    )
    width, height = (float(value) for value in view["reference"]["size_px"])
    reference_top = tuple(
        float(value) * size
        for value, size in zip(
            view["reference"]["axis_top_normalized"], (width, height), strict=True
        )
    )
    reference_bottom = tuple(
        float(value) * size
        for value, size in zip(
            view["reference"]["axis_bottom_normalized"],
            (width, height),
            strict=True,
        )
    )
    result = similarity_from_axes(
        model_top, model_bottom, reference_top, reference_bottom
    )
    result["model_axis_projected_px"] = {
        "top": [round(value, 9) for value in model_top],
        "bottom": [round(value, 9) for value in model_bottom],
    }
    result["reference_axis_px"] = {
        "top": [round(value, 9) for value in reference_top],
        "bottom": [round(value, 9) for value in reference_bottom],
    }
    result["candidate_bbox_or_silhouette_axis_used"] = False
    result["serialized_control6_candidate_fit_used"] = False
    return result


def transform_point(
    point: tuple[float, float], matrix: Sequence[Sequence[float]]
) -> tuple[float, float]:
    return (
        matrix[0][0] * point[0] + matrix[0][1] * point[1] + matrix[0][2],
        matrix[1][0] * point[0] + matrix[1][1] * point[1] + matrix[1][2],
    )


def normalized_points(
    points: Sequence[Sequence[float]], size: Sequence[int]
) -> list[tuple[float, float]]:
    width, height = (float(size[0]), float(size[1]))
    return [(float(x) * width, float(y) * height) for x, y in points]


def sample_polyline(
    points: Sequence[tuple[float, float]], spacing_px: float = 2.0
) -> list[tuple[float, float]]:
    if not points:
        return []
    samples: list[tuple[float, float]] = []
    for start, end in zip(points, points[1:]):
        length = math.dist(start, end)
        count = max(1, int(math.ceil(length / spacing_px)))
        for index in range(count):
            progress = index / count
            samples.append(
                (
                    start[0] + (end[0] - start[0]) * progress,
                    start[1] + (end[1] - start[1]) * progress,
                )
            )
    samples.append(points[-1])
    return samples


def mask_outline(mask_path: Path) -> list[tuple[float, float]]:
    image = Image.open(mask_path).convert("RGBA")
    binary = image.getchannel("A").point(lambda value: 255 if value >= 96 else 0)
    bbox = binary.getbbox()
    if bbox is None:
        raise PreflightBlocked(f"Semantic evidence mask is empty: {mask_path}")
    eroded = binary.filter(ImageFilter.MinFilter(3))
    binary_pixels = binary.load()
    eroded_pixels = eroded.load()
    left, top, right, bottom = bbox
    return [
        (float(x), float(y))
        for y in range(top, bottom)
        for x in range(left, right)
        if binary_pixels[x, y] and not eroded_pixels[x, y]
    ]


@dataclass
class KdNode:
    point: tuple[float, float]
    axis: int
    left: "KdNode | None"
    right: "KdNode | None"


def build_kd(points: list[tuple[float, float]], depth: int = 0) -> KdNode | None:
    if not points:
        return None
    axis = depth % 2
    points.sort(key=lambda item: item[axis])
    middle = len(points) // 2
    return KdNode(
        point=points[middle],
        axis=axis,
        left=build_kd(points[:middle], depth + 1),
        right=build_kd(points[middle + 1 :], depth + 1),
    )


def nearest_distance_squared(
    node: KdNode | None,
    target: tuple[float, float],
    best: float = float("inf"),
) -> float:
    if node is None:
        return best
    dx = target[0] - node.point[0]
    dy = target[1] - node.point[1]
    distance = dx * dx + dy * dy
    best = min(best, distance)
    delta = target[node.axis] - node.point[node.axis]
    near = node.left if delta < 0.0 else node.right
    far = node.right if delta < 0.0 else node.left
    best = nearest_distance_squared(near, target, best)
    if delta * delta < best:
        best = nearest_distance_squared(far, target, best)
    return best


def _resample_exact(values: Sequence[float], count: int) -> list[float]:
    if not values:
        raise ValueError("Cannot resample an empty metric source")
    if count <= 0:
        raise ValueError("Metric source sample count must be positive")
    if len(values) == 1:
        return [float(values[0])] * count
    if count == 1:
        return [float(values[0])]
    return [
        float(values[round(index * (len(values) - 1) / (count - 1))])
        for index in range(count)
    ]


def equal_source_weighted_distances(
    sources: Iterable[Sequence[float]],
    count_per_source: int = DISTANCE_SAMPLE_COUNT_PER_SOURCE,
) -> list[float]:
    source_list = [source for source in sources if source]
    if not source_list:
        raise ValueError("At least one scoreable metric source is required")
    return [
        value
        for source in source_list
        for value in _resample_exact(source, count_per_source)
    ]


def _reference_height(view: dict[str, Any]) -> float:
    size = view["reference"]["size_px"]
    top = normalized_points([view["reference"]["axis_top_normalized"]], size)[0]
    bottom = normalized_points(
        [view["reference"]["axis_bottom_normalized"]], size
    )[0]
    height = math.dist(top, bottom)
    if height <= 0.0:
        raise PreflightBlocked("Public reference axis height must be positive")
    return height


def _exclusions(view: dict[str, Any]) -> list[list[tuple[float, float]]]:
    size = view["reference"]["size_px"]
    return [
        normalized_points(item["polygon"], size)
        for item in view["reference"]["exclusions_normalized"]
    ]


def _visible_reference_points(
    view: dict[str, Any], semantic_ids: Sequence[str]
) -> tuple[list[tuple[float, float]], list[str]]:
    size = view["reference"]["size_px"]
    semantics = view["reference"]["semantic_polylines_normalized"]
    points: list[tuple[float, float]] = []
    visible_ids: list[str] = []
    for semantic_id in semantic_ids:
        polyline = semantics.get(semantic_id)
        if polyline is None:
            continue
        visible_ids.append(semantic_id)
        points.extend(sample_polyline(normalized_points(polyline, size)))
    blocked = _exclusions(view)
    return (
        [
            point
            for point in points
            if not any(point_in_polygon(point, polygon) for polygon in blocked)
        ],
        visible_ids,
    )


def _transformed_outline(
    path: Path, matrix: Sequence[Sequence[float]]
) -> list[tuple[float, float]]:
    return [transform_point(point, matrix) for point in mask_outline(path)]


def _distances_to_tree(
    points: Sequence[tuple[float, float]], tree: KdNode | None
) -> list[float]:
    if tree is None:
        raise PreflightBlocked("Semantic source has no outline samples")
    return [math.sqrt(nearest_distance_squared(tree, point)) for point in points]


def _alpha_metrics(
    view: dict[str, Any], matrix: Sequence[Sequence[float]]
) -> tuple[dict[str, Any], list[float]]:
    policy = SEMANTIC_POLICY["exterior_alpha"]
    reference_points, visible_ids = _visible_reference_points(
        view, policy["semantic_ids"]
    )
    if not reference_points:
        raise PreflightBlocked("Exterior alpha has no visible reference samples")
    mask_path = REPO_ROOT / view["model_mask"]["path"]
    if not mask_path.is_file():
        raise PreflightBlocked(f"Missing exterior alpha evidence: {mask_path}")
    if sha256(mask_path) != view["model_mask"]["sha256"]:
        raise PreflightBlocked(f"Exterior alpha hash changed: {mask_path}")
    model_points = _transformed_outline(mask_path, matrix)
    blocked = _exclusions(view)
    height = _reference_height(view)
    model_points = [
        point
        for point in model_points
        if not any(point_in_polygon(point, polygon) for polygon in blocked)
    ]
    if not model_points:
        raise PreflightBlocked("Exterior alpha has no samples outside public exclusions")
    reference_tree = build_kd(list(reference_points))
    model_tree = build_kd(list(model_points))
    model_to_reference = _distances_to_tree(model_points, reference_tree)
    reference_to_model = _distances_to_tree(reference_points, model_tree)
    symmetric_percent = [
        100.0 * value / height
        for value in equal_source_weighted_distances(
            (model_to_reference, reference_to_model)
        )
    ]
    return (
        {
            "status": "SCOREABLE_CONTROL7_CONTRACT",
            "canonical_source": policy["canonical_source"],
            "source_path": str(mask_path.relative_to(REPO_ROOT)),
            "source_sha256": sha256(mask_path),
            "semantic_ids": visible_ids,
            "direction": policy["direction"],
            "visibility_filter": (
                "public exclusion polygons only; no candidate/reference bbox pruning"
            ),
            "model_visible_sample_count": len(model_points),
            "reference_visible_sample_count": len(reference_points),
            "normalization_height_px": round(height, 6),
            "gate": evaluate_gate_percent_height(symmetric_percent),
        },
        symmetric_percent,
    )


def _dedicated_semantic_metrics(
    view_name: str,
    view: dict[str, Any],
    policy_id: str,
    matrix: Sequence[Sequence[float]],
) -> tuple[dict[str, Any], list[float]]:
    policy = SEMANTIC_POLICY[policy_id]
    reference_points, visible_ids = _visible_reference_points(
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
        )

    suffix = {
        "crown_low": "RIVER_LOW_ROOF",
        "mass_joint": "MASS_JOINT",
        "garden": "GARDEN",
    }[policy_id]
    mask_path = (
        REPO_ROOT
        / f"blender/previews/{ASSET_ID}_{view_name}_{suffix}_MASK.png"
    )
    if not mask_path.is_file():
        reason = (
            "Control6 contains no garden geometry or GARDEN semantic pass"
            if policy_id == "garden"
            else (
                "Control6 serializes SHARED_INTERFACE_SIDE topology but provides no "
                "dedicated MASS_JOINT projection evidence"
            )
        )
        return (
            {
                "status": "FAIL_CLOSED_MISSING_DEDICATED_PASS",
                "canonical_source": policy["canonical_source"],
                "semantic_ids": visible_ids,
                "expected_path": str(mask_path.relative_to(REPO_ROOT)),
                "reason": reason,
                "alpha_substitution_allowed": False,
            },
            [],
        )

    model_points = _transformed_outline(mask_path, matrix)
    height = _reference_height(view)
    distances_percent = [
        100.0 * value / height
        for value in _distances_to_tree(reference_points, build_kd(model_points))
    ]
    return (
        {
            "status": "SCOREABLE_CONTROL7_CONTRACT",
            "canonical_source": policy["canonical_source"],
            "existing_evidence_alias": policy.get("existing_evidence_alias"),
            "source_path": str(mask_path.relative_to(REPO_ROOT)),
            "source_sha256": sha256(mask_path),
            "semantic_ids": visible_ids,
            "direction": policy["direction"],
            "model_outline_sample_count": len(model_points),
            "reference_visible_sample_count": len(reference_points),
            "normalization_height_px": round(height, 6),
            "gate": evaluate_gate_percent_height(distances_percent),
        },
        distances_percent,
    )


def _validate_frozen_evidence(
    registration: dict[str, Any], validation: dict[str, Any]
) -> dict[str, Any]:
    blockers: list[str] = []
    actual_datum_sha = sha256(DATUM_PATH)
    source_datum_sha = validation.get("source", {}).get("datum_sha256")
    if actual_datum_sha != EXPECTED_DATUM_SHA256:
        blockers.append("Reviewed GCBA datum hash no longer matches the frozen contract")
    if source_datum_sha != actual_datum_sha:
        blockers.append("Control6 validation does not point to the reviewed GCBA datum hash")

    datum = json.loads(DATUM_PATH.read_text(encoding="utf-8"))
    heights = [float(feature["properties"]["height_m"]) for feature in datum["features"]]
    if FROZEN_AXIS_DATUM.top_z_m not in heights:
        blockers.append("GCBA datum does not prove the frozen 159.5 m city height")
    validation_heights = validation.get("geometry", {}).get("heights_m", {})
    bounds = validation.get("geometry", {}).get("bounds", {})
    if not math.isclose(
        float(validation_heights.get("city_maximum", float("nan"))),
        FROZEN_AXIS_DATUM.top_z_m,
        abs_tol=1e-9,
    ):
        blockers.append("Control6 validation city maximum differs from frozen datum top")
    minimum = bounds.get("min_m", [])
    if len(minimum) != 3 or not math.isclose(
        float(minimum[2]), FROZEN_AXIS_DATUM.bottom_z_m, abs_tol=1e-9
    ):
        blockers.append("Control6 lower datum 0.35 m cannot be proven from validation")

    registration_views = registration.get("views", {})
    validation_cameras = validation.get("camera_contract", {})
    if tuple(sorted(registration_views)) != EXPECTED_VIEW_NAMES:
        blockers.append("Control6 registration view set changed")
    for view_name in EXPECTED_VIEW_NAMES:
        view = registration_views.get(view_name)
        if view is None:
            continue
        if view.get("camera_contract") != validation_cameras.get(view_name):
            blockers.append(f"{view_name} camera differs between registration and validation")
        reference_path = REPO_ROOT / view["reference"]["path"]
        if not reference_path.is_file() or sha256(reference_path) != view["reference"]["sha256"]:
            blockers.append(f"{view_name} public reference evidence is missing or changed")

    if blockers:
        raise PreflightBlocked("; ".join(blockers))
    return {
        "datum_sha256": actual_datum_sha,
        "axis_datum": asdict(FROZEN_AXIS_DATUM),
        "axis_anchor_evidence": (
            "all serialized Blender camera targets have local x/y=(0,0); "
            "top is GCBA city height 159.5 m; bottom is frozen Control6 datum 0.35 m"
        ),
        "camera_contract_cross_checked_between": [
            str(SOURCE_REGISTRATION_PATH.relative_to(REPO_ROOT)),
            str(SOURCE_VALIDATION_PATH.relative_to(REPO_ROOT)),
        ],
    }


def build_preflight() -> dict[str, Any]:
    registration = json.loads(SOURCE_REGISTRATION_PATH.read_text(encoding="utf-8"))
    validation = json.loads(SOURCE_VALIDATION_PATH.read_text(encoding="utf-8"))
    frozen_evidence = _validate_frozen_evidence(registration, validation)
    views: dict[str, Any] = {}
    views_with_missing_sources: list[str] = []

    for view_name in EXPECTED_VIEW_NAMES:
        view = registration["views"][view_name]
        fit = frozen_similarity_for_view(view)
        matrix = fit["matrix_model_px_to_reference_px"]
        alpha, alpha_distances = _alpha_metrics(view, matrix)
        source_results: dict[str, Any] = {"exterior_alpha": alpha}
        available_distances: list[Sequence[float]] = [alpha_distances]
        missing_sources: list[str] = []

        for policy_id in ("crown_low", "mass_joint", "garden"):
            result, distances = _dedicated_semantic_metrics(
                view_name, view, policy_id, matrix
            )
            source_results[policy_id] = result
            if distances:
                available_distances.append(distances)
            if result["status"] == "FAIL_CLOSED_MISSING_DEDICATED_PASS":
                missing_sources.append(policy_id)

        partial_distances = equal_source_weighted_distances(available_distances)
        full_gate_scoreable = not missing_sources
        if missing_sources:
            views_with_missing_sources.append(view_name)
        views[view_name] = {
            "status": (
                "CONTROL7_FULL_SEMANTIC_GATE_SCOREABLE"
                if full_gate_scoreable
                else "FAIL_CLOSED_MISSING_REQUIRED_SEMANTIC_EVIDENCE"
            ),
            "fixed_fit": fit,
            "ignored_control6_candidate_fit": view.get("fit"),
            "sources": source_results,
            "partial_available_source_composite": {
                "status": "DIAGNOSTIC_ONLY_NOT_A_FULL_GATE",
                "included_sources": [
                    source_id
                    for source_id, result in source_results.items()
                    if result["status"] == "SCOREABLE_CONTROL7_CONTRACT"
                ],
                "equal_sample_count_per_source": DISTANCE_SAMPLE_COUNT_PER_SOURCE,
                "gate": evaluate_gate_percent_height(partial_distances),
            },
            "historical_control6_reported_for_context_only": view.get("metrics", {}).get(
                "composite_equal_source_weighting"
            ),
            "full_semantic_gate": {
                "scoreable": full_gate_scoreable,
                "missing_required_sources": missing_sources,
                "pass": (
                    evaluate_gate_percent_height(partial_distances)["pass"]
                    if full_gate_scoreable
                    else False
                ),
            },
            "comparability": {
                "comparable_with_future_candidates_under_this_exact_control7_contract": True,
                "numerically_comparable_to_reported_control6_metrics": False,
                "reason": (
                    "Control7 replaces candidate-bbox registration, fixes descending-edge "
                    "exclusions and gives every semantic source equal sample weight."
                ),
            },
        }

    return {
        "schema": "vmc.tower.control7.metric-preflight.v1",
        "artifact_id": "VMC_TOWER_CONTROL7_METRIC_PREFLIGHT",
        "generated_utc": "2026-08-09",
        "subject_asset_id": ASSET_ID,
        "classification": "METRIC PREFLIGHT ONLY / DEMO / NO VERIFICADO",
        "status": "PASS_METRIC_CONTRACT_FROZEN_CONTROL6_RESCORE_PARTIAL",
        "historical_control6_records_modified": False,
        "geometry_or_render_generated": False,
        "inputs": {
            "control6_registration": {
                "path": str(SOURCE_REGISTRATION_PATH.relative_to(REPO_ROOT)),
                "sha256": sha256(SOURCE_REGISTRATION_PATH),
            },
            "control6_validation": {
                "path": str(SOURCE_VALIDATION_PATH.relative_to(REPO_ROOT)),
                "sha256": sha256(SOURCE_VALIDATION_PATH),
            },
            "datum": {
                "path": str(DATUM_PATH.relative_to(REPO_ROOT)),
                "sha256": sha256(DATUM_PATH),
            },
        },
        "frozen_registration_policy": {
            **frozen_evidence,
            "degrees_of_freedom": [
                "translation_x",
                "translation_y",
                "uniform_scale",
                "roll",
            ],
            "candidate_bbox_used": False,
            "candidate_silhouette_axis_used": False,
            "candidate_fit_used": False,
            "fail_closed_if_datum_or_camera_proof_changes": True,
        },
        "polygon_policy": {
            "algorithm": "ray crossing with signed denominator y1-y0",
            "descending_edges_supported": True,
            "boundary_points_are_inside": True,
        },
        "semantic_policy": SEMANTIC_POLICY,
        "threshold_policy": {
            "units": "percent_of_registered_public_axis_height",
            "every_view_p95_percent_height_le": P95_LIMIT_PERCENT_HEIGHT,
            "every_view_maximum_percent_height_le": MAXIMUM_LIMIT_PERCENT_HEIGHT,
            "inclusive_thresholds": True,
        },
        "comparability_contract": {
            "control7_rescores_are_comparable_to": (
                "future candidates using the same datum hash, cameras, reference hashes, "
                "semantic passes, directions, exclusions and equal-source weighting"
            ),
            "control7_rescores_are_not_comparable_to": (
                "historical Control6 P95/maximum values produced with a candidate-bbox "
                "axis, the descending-edge bug and incomplete semantic sources"
            ),
            "threshold_units_are_comparable": True,
            "historical_control6_terminal_decision_unchanged": True,
        },
        "metric_comparability": {
            "threshold_units": {
                "comparable": True,
                "reason": "both contracts use percent of registered public axis height",
            },
            "exterior_alpha_scores": {
                "rescored": True,
                "comparable_to_historical_control6_values": False,
                "comparable_to_future_exact_control7_contract": True,
            },
            "crown_low_scores": {
                "rescored_where_public_trace_exists": True,
                "comparable_to_historical_control6_values": False,
                "comparable_to_future_exact_control7_contract": True,
            },
            "mass_joint_scores": {
                "rescored": False,
                "reason": "dedicated MASS_JOINT projection pass is absent",
            },
            "garden_scores": {
                "rescored": False,
                "reason": "garden geometry and dedicated GARDEN projection pass are absent",
            },
            "full_semantic_composite": {
                "rescored": False,
                "reason": "required MASS_JOINT/GARDEN sources are incomplete",
            },
        },
        "preflight": {
            "pass": True,
            "datum_and_camera_contract_frozen": True,
            "metric_ready_for_future_control7_candidates": True,
            "future_candidate_requirements": [
                "dedicated EXTERIOR_ALPHA pass",
                "dedicated RIVER_ROOF pass when crown_low is visible",
                "dedicated MASS_JOINT pass when mass_joint is visible",
                "dedicated GARDEN pass when garden is visible",
            ],
            "decision": "PASS_CONTROL7_METRIC_PREFLIGHT_NO_GEOMETRY_EVALUATED",
        },
        "views": views,
        "full_gate": {
            "subject": "Control6 I3 retrospective rescore under the new contract",
            "scoreable": False,
            "pass": False,
            "views_with_missing_required_sources": views_with_missing_sources,
            "exact_blockers": [
                (
                    "MASS_JOINT: public traces exist in all four views, but Control6 has "
                    "no dedicated MASS_JOINT raster pass. Its validated shared-interface "
                    "topology is not projection evidence and exterior alpha cannot "
                    "substitute it."
                ),
                (
                    "GARDEN: public traces exist in CITY, ELEVATED and OBLIQUE, while "
                    "Control6 validation states garden_built=false and provides no GARDEN "
                    "semantic pass. No garden metric can be scored."
                ),
            ],
            "decision": (
                "CONTROL6_I3_FULL_RESCORE_FAIL_CLOSED_MISSING_DEDICATED_"
                "MASS_JOINT_AND_GARDEN_EVIDENCE"
            ),
        },
    }


def main() -> None:
    artifact = build_preflight()
    OUTPUT_PATH.write_text(
        json.dumps(artifact, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(artifact["full_gate"], indent=2, sort_keys=True))
    print(f"Saved {OUTPUT_PATH.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
