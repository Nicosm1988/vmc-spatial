"""Register CAGE_04 envelope silhouettes and report partial contour metrics.

The registration remains a 2D similarity (translation, uniform scale, roll)
against the four contractual public references.  Unlike the frozen CAGE_03
diagnostic, this script reports symmetric distances for the visible outer and
crown polylines.  Those values are explicitly envelope-only: they cannot pass
the full Control4 gate while garden/base/facade semantics are absent.
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from PIL import Image, ImageDraw, ImageFont


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
BASE_SCRIPT = SCRIPT_PATH.with_name("register_tower_control5_cage03.py")
SPEC = importlib.util.spec_from_file_location("vmc_register_cage03_base", BASE_SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load CAGE_03 registration helpers from {BASE_SCRIPT}")
base = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = base
SPEC.loader.exec_module(base)


ASSET_ID = "VMC_TOWER_CONTROL5_CAGE_04"
VALIDATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_validation.json"
REGISTRATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_registration.json"
PREVIEW_DIR = REPO_ROOT / "blender/previews"

base.ASSET_ID = ASSET_ID
base.VALIDATION_PATH = VALIDATION_PATH
base.REGISTRATION_PATH = REGISTRATION_PATH
base.PREVIEW_DIR = PREVIEW_DIR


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
    points.sort(key=lambda point: point[axis])
    middle = len(points) // 2
    return KdNode(
        point=points[middle],
        axis=axis,
        left=build_kd(points[:middle], depth + 1),
        right=build_kd(points[middle + 1 :], depth + 1),
    )


def nearest_distance_squared(node: KdNode | None, target: tuple[float, float], best: float = float("inf")) -> float:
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


def sample_polyline(points: Sequence[tuple[float, float]], spacing: float = 2.0) -> list[tuple[float, float]]:
    samples: list[tuple[float, float]] = []
    for start, end in zip(points, points[1:]):
        length = math.dist(start, end)
        count = max(1, int(math.ceil(length / spacing)))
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


def point_in_polygon(point: tuple[float, float], polygon: Sequence[tuple[float, float]]) -> bool:
    x, y = point
    inside = False
    previous = polygon[-1]
    for current in polygon:
        x0, y0 = previous
        x1, y1 = current
        intersects = ((y0 > y) != (y1 > y)) and (
            x < (x1 - x0) * (y - y0) / max(y1 - y0, 1e-12) + x0
        )
        if intersects:
            inside = not inside
        previous = current
    return inside


def percentile(values: Sequence[float], percentage: float) -> float:
    if not values:
        raise ValueError("Cannot compute percentile of an empty sequence")
    ordered = sorted(values)
    position = (len(ordered) - 1) * percentage / 100.0
    lower = int(math.floor(position))
    upper = int(math.ceil(position))
    if lower == upper:
        return ordered[lower]
    weight = position - lower
    return ordered[lower] * (1.0 - weight) + ordered[upper] * weight


def equal_weighted_distances(
    first: Sequence[float], second: Sequence[float], sample_count: int = 1200
) -> list[float]:
    def resample(values: Sequence[float]) -> list[float]:
        if len(values) <= sample_count:
            return list(values)
        return [values[round(index * (len(values) - 1) / (sample_count - 1))] for index in range(sample_count)]

    return [*resample(first), *resample(second)]


def envelope_metrics(view: dict[str, object]) -> dict[str, object]:
    reference_size = tuple(view["reference"]["size_px"])
    semantic = view["reference"]["semantic_polylines_normalized"]
    selected_ids = ("outer_left", "outer_right", "crown_high", "crown_low")
    reference_points: list[tuple[float, float]] = []
    visible_ids = []
    for semantic_id in selected_ids:
        polyline = semantic.get(semantic_id)
        if polyline is None:
            continue
        visible_ids.append(semantic_id)
        pixels = base.normalized_points(polyline, reference_size)
        reference_points.extend(sample_polyline(pixels))
    if not reference_points:
        raise ValueError("Envelope registration requires visible reference polylines")

    exclusions = [
        base.normalized_points(item["polygon"], reference_size)
        for item in view["reference"]["exclusions_normalized"]
    ]
    reference_points = [
        point
        for point in reference_points
        if not any(point_in_polygon(point, polygon) for polygon in exclusions)
    ]

    mask_path = REPO_ROOT / view["model_mask"]["path"]
    outline, _ = base.mask_outline(mask_path)
    matrix = view["fit"]["matrix_model_px_to_reference_px"]
    model_points = [base.transform_point(point, matrix) for point in outline]

    minimum_x = min(point[0] for point in reference_points)
    maximum_x = max(point[0] for point in reference_points)
    minimum_y = min(point[1] for point in reference_points)
    maximum_y = max(point[1] for point in reference_points)
    reference_height = math.dist(
        (
            view["reference"]["axis_top_normalized"][0] * reference_size[0],
            view["reference"]["axis_top_normalized"][1] * reference_size[1],
        ),
        (
            view["reference"]["axis_bottom_normalized"][0] * reference_size[0],
            view["reference"]["axis_bottom_normalized"][1] * reference_size[1],
        ),
    )
    buffer = 0.06 * reference_height
    model_points = [
        point
        for point in model_points
        if minimum_x - buffer <= point[0] <= maximum_x + buffer
        and minimum_y - buffer <= point[1] <= maximum_y + buffer
        and not any(point_in_polygon(point, polygon) for polygon in exclusions)
    ]
    if not model_points:
        raise ValueError("Registered model contour has no visible envelope samples")

    reference_tree = build_kd(list(reference_points))
    model_tree = build_kd(list(model_points))
    model_to_reference = [
        math.sqrt(nearest_distance_squared(reference_tree, point)) for point in model_points
    ]
    reference_to_model = [
        math.sqrt(nearest_distance_squared(model_tree, point)) for point in reference_points
    ]
    symmetric = equal_weighted_distances(model_to_reference, reference_to_model)
    return {
        "scope": "visible outer_left/outer_right/crown_high/crown_low only",
        "semantic_ids": visible_ids,
        "model_visible_sample_count": len(model_points),
        "reference_visible_sample_count": len(reference_points),
        "normalization_height_px": round(reference_height, 6),
        "model_to_reference_p95_percent_height": round(
            100.0 * percentile(model_to_reference, 95.0) / reference_height, 6
        ),
        "reference_to_model_p95_percent_height": round(
            100.0 * percentile(reference_to_model, 95.0) / reference_height, 6
        ),
        "symmetric_p50_percent_height": round(
            100.0 * percentile(symmetric, 50.0) / reference_height, 6
        ),
        "symmetric_p95_percent_height": round(
            100.0 * percentile(symmetric, 95.0) / reference_height, 6
        ),
        "symmetric_p99_percent_height": round(
            100.0 * percentile(symmetric, 99.0) / reference_height, 6
        ),
        "symmetric_maximum_percent_height": round(
            100.0 * max(symmetric) / reference_height, 6
        ),
        "full_control4_gate_scoreable": False,
        "reason_full_gate_blocked": (
            "garden, mass_joint, base and facade semantic geometry are intentionally absent"
        ),
    }


def annotate_metric_banner(
    overlay_path: Path, view_name: str, metrics: dict[str, object]
) -> None:
    image = Image.open(overlay_path).convert("RGB")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default()
    draw.rectangle((0, 0, image.width, 76), fill=(5, 10, 14))
    draw.text(
        (12, 7),
        f"{ASSET_ID} · {view_name} · ENVELOPE METRICS SCOREABLE / FULL GATE BLOCKED",
        font=font,
        fill=(255, 255, 255),
    )
    draw.text(
        (12, 27),
        "cyan=model  magenta=public-reference annotation  yellow=occlusion",
        font=font,
        fill=(220, 225, 230),
    )
    draw.text(
        (12, 49),
        (
            f"envelope-only symmetric P95={metrics['symmetric_p95_percent_height']:.2f}%  "
            f"P99={metrics['symmetric_p99_percent_height']:.2f}%  "
            f"max={metrics['symmetric_maximum_percent_height']:.2f}%"
        ),
        font=font,
        fill=(255, 255, 255),
    )
    image.save(overlay_path, quality=94)


def main() -> None:
    base.main()
    registration = json.loads(REGISTRATION_PATH.read_text(encoding="utf-8"))
    validation = json.loads(VALIDATION_PATH.read_text(encoding="utf-8"))
    p95_values = []
    for view_name, view in registration["views"].items():
        metrics = envelope_metrics(view)
        metrics["envelope_metrics_scoreable"] = True
        metrics["full_control4_gate_scoreable"] = False
        view["metrics"] = metrics
        view["status"] = "ENVELOPE_METRICS_SCOREABLE_FULL_CONTROL4_GATE_BLOCKED"
        view["scoreable"] = False
        view["envelope_metrics_scoreable"] = True
        view["full_control4_gate_scoreable"] = False
        view["blocking_reasons"] = [
            "Only the CAGE_04 outer/crown envelope contour is scoreable in this cage iteration.",
            "The full Control4 gate remains blocked until authorized Stage 2 semantic geometry exists.",
            "The public photographs retain no complete camera calibration; the allowed similarity anchors are serialized manual annotations.",
            "Occluded hidden contours were excluded and never extrapolated.",
        ]
        p95_values.append(metrics["symmetric_p95_percent_height"])
        annotate_metric_banner(REPO_ROOT / view["overlay"], view_name, metrics)

    registration["status"] = "ENVELOPE_METRICS_SCOREABLE_FULL_CONTROL4_GATE_BLOCKED"
    registration["scoreable"] = False
    registration["envelope_metrics_scoreable"] = True
    registration["full_control4_gate_scoreable"] = False
    registration["envelope_metric_summary"] = {
        "view_count": 4,
        "mean_symmetric_p95_percent_height": round(sum(p95_values) / len(p95_values), 6),
        "maximum_symmetric_p95_percent_height": round(max(p95_values), 6),
        "scope": "scoreable outer/crown envelope contour only; not the full Control4 gate",
    }
    registration["gate_result"] = "BLOCKED_PENDING_INDEPENDENT_GE_4_EACH_AVG_GE_4_2"
    REGISTRATION_PATH.write_text(
        json.dumps(registration, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    validation["registration"] = {
        "schema": registration["schema"],
        "status": registration["status"],
        "path": str(REGISTRATION_PATH.relative_to(REPO_ROOT)),
        "scoreable": False,
        "envelope_metrics_scoreable": True,
        "full_control4_gate_scoreable": False,
        "envelope_metric_summary": registration["envelope_metric_summary"],
        "gate_result": registration["gate_result"],
    }
    validation["gates"]["control4_registration"] = (
        "ENVELOPE_METRICS_SCOREABLE_FULL_CONTROL4_GATE_BLOCKED"
    )
    validation["gates"]["independent_visual_gate"] = (
        "FAIL_PENDING_REVIEW_GE_4_EACH_AVG_GE_4_2"
    )
    validation["artifacts"]["diagnostic_overlays"] = [
        view["overlay"] for view in registration["views"].values()
    ]
    VALIDATION_PATH.write_text(
        json.dumps(validation, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(registration["envelope_metric_summary"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
