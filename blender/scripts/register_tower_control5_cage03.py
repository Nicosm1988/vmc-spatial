"""Create reproducible diagnostic Control4 silhouette overlays for CAGE_03.

The four public photographs do not retain full camera calibration and the cage
does not yet contain every semantic landmark required by the binary gate.  The
script therefore performs only the allowed 2D similarity fit (translation,
uniform scale and roll), serializes the exact transform and annotations, and
labels every result ``DIAGNOSTIC / NOT SCORED``.  It never embeds a reference
image in the Blend or runtime asset.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from statistics import median
from typing import Iterable, Sequence

from PIL import Image, ImageDraw, ImageFilter, ImageFont


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
ASSET_ID = "VMC_TOWER_CONTROL5_CAGE_03"
PREVIEW_DIR = REPO_ROOT / "blender/previews"
VALIDATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_validation.json"
REGISTRATION_PATH = REPO_ROOT / f"blender/exports/{ASSET_ID}_registration.json"
REFERENCE_ROOT = REPO_ROOT / "references/public/torre-ypf/control4"


# Coordinates are normalized against each original reference file.  They are
# intentionally sparse: occluded landmarks remain null and no hidden outline is
# extrapolated.  The axis pairs are manual diagnostic anchors, not survey or
# photogrammetric calibration.
VIEW_SPECS = {
    "C4_CITY": {
        "reference": "01-city-garden-full.jpg",
        "axis_top": (0.550, 0.082),
        "axis_bottom": (0.548, 0.792),
        "semantic_polylines": {
            "outer_left": [(0.414, 0.083), (0.390, 0.110), (0.386, 0.748)],
            "outer_right": [(0.690, 0.092), (0.713, 0.132), (0.724, 0.605)],
            "crown_high": [(0.414, 0.083), (0.575, 0.079), (0.690, 0.092)],
            "crown_low": None,
            "mass_joint": [(0.390, 0.110), (0.386, 0.748)],
            "garden": [
                (0.501, 0.157),
                (0.647, 0.172),
                (0.650, 0.290),
                (0.501, 0.283),
                (0.501, 0.157),
            ],
        },
        "exclusions": [
            {
                "reason": "trees and street foreground obscure the base",
                "polygon": [(0.0, 0.715), (0.70, 0.715), (0.70, 1.0), (0.0, 1.0)],
            },
            {
                "reason": "adjacent building and crane obscure the lower-right contour",
                "polygon": [(0.61, 0.55), (1.0, 0.48), (1.0, 1.0), (0.61, 1.0)],
            },
        ],
    },
    "C4_RIVER": {
        "reference": "07-river-side.jpg",
        "axis_top": (0.625, 0.130),
        "axis_bottom": (0.625, 0.812),
        "semantic_polylines": {
            "outer_left": [(0.503, 0.232), (0.498, 0.748)],
            "outer_right": [(0.762, 0.188), (0.816, 0.240), (0.820, 0.720)],
            "crown_high": [(0.614, 0.130), (0.760, 0.156)],
            "crown_low": [(0.503, 0.232), (0.660, 0.201), (0.762, 0.188)],
            "mass_joint": [(0.762, 0.188), (0.762, 0.315)],
            "garden": None,
        },
        "exclusions": [
            {
                "reason": "vegetation obscures the lower tower and base",
                "polygon": [(0.33, 0.650), (0.89, 0.650), (0.89, 1.0), (0.33, 1.0)],
            }
        ],
    },
    "C4_OBLIQUE": {
        "reference": "03-city-oblique.jpg",
        "axis_top": (0.510, 0.128),
        "axis_bottom": (0.480, 0.965),
        "semantic_polylines": {
            "outer_left": [(0.510, 0.128), (0.340, 0.196), (0.154, 0.875)],
            "outer_right": [(0.510, 0.128), (0.690, 0.198), (0.816, 0.910)],
            "crown_high": [(0.420, 0.155), (0.510, 0.128), (0.610, 0.160)],
            "crown_low": [(0.350, 0.207), (0.650, 0.245), (0.690, 0.198)],
            "mass_joint": [(0.340, 0.196), (0.154, 0.875)],
            "garden": [(0.430, 0.170), (0.655, 0.190), (0.650, 0.270)],
        },
        "exclusions": [
            {
                "reason": "trees obscure the base and pergola in this public crop",
                "polygon": [(0.0, 0.865), (1.0, 0.865), (1.0, 1.0), (0.0, 1.0)],
            }
        ],
    },
    "C4_ELEVATED": {
        "reference": "08-aerial-oblique.jpg",
        "axis_top": (0.592, 0.145),
        "axis_bottom": (0.586, 0.820),
        "semantic_polylines": {
            "outer_left": [(0.550, 0.145), (0.516, 0.204), (0.502, 0.742)],
            "outer_right": [(0.612, 0.145), (0.655, 0.285), (0.650, 0.748)],
            "crown_high": [(0.550, 0.145), (0.590, 0.135), (0.620, 0.158)],
            "crown_low": [(0.516, 0.204), (0.650, 0.205)],
            "mass_joint": [(0.620, 0.158), (0.650, 0.310)],
            "garden": [(0.592, 0.235), (0.642, 0.245), (0.638, 0.358)],
        },
        "exclusions": [
            {
                "reason": "foreground roofs and adjacent towers obscure the base and left contour",
                "polygon": [(0.0, 0.770), (1.0, 0.770), (1.0, 1.0), (0.0, 1.0)],
            },
            {
                "reason": "adjacent white towers overlap the left side of the target",
                "polygon": [(0.20, 0.18), (0.52, 0.18), (0.52, 0.82), (0.20, 0.82)],
            },
        ],
    },
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def mask_outline(mask_path: Path) -> tuple[list[tuple[int, int]], tuple[int, int, int, int]]:
    image = Image.open(mask_path).convert("RGBA")
    alpha = image.getchannel("A")
    binary = alpha.point(lambda value: 255 if value >= 96 else 0)
    bbox = binary.getbbox()
    if bbox is None:
        raise ValueError(f"Empty silhouette mask: {mask_path}")
    eroded = binary.filter(ImageFilter.MinFilter(3))
    edge = Image.new("L", binary.size, 0)
    edge_pixels = edge.load()
    binary_pixels = binary.load()
    eroded_pixels = eroded.load()
    left, top, right, bottom = bbox
    points: list[tuple[int, int]] = []
    for y in range(top, bottom):
        for x in range(left, right):
            if binary_pixels[x, y] and not eroded_pixels[x, y]:
                edge_pixels[x, y] = 255
                points.append((x, y))
    return points, bbox


def model_axis(
    outline: Sequence[tuple[int, int]], bbox: tuple[int, int, int, int]
) -> tuple[tuple[float, float], tuple[float, float]]:
    _, top, _, bottom = bbox
    top_x = [x for x, y in outline if y <= top + 4]
    bottom_x = [x for x, y in outline if y >= bottom - 5]
    if not top_x or not bottom_x:
        raise ValueError("Silhouette lacks top/bottom axis samples")
    return (float(median(top_x)), float(top)), (
        float(median(bottom_x)),
        float(bottom - 1),
    )


def similarity_from_axes(
    model_top: tuple[float, float],
    model_bottom: tuple[float, float],
    reference_top: tuple[float, float],
    reference_bottom: tuple[float, float],
) -> dict[str, object]:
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
        raise ValueError("Registration axis length must be positive")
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
        "translation_px": [tx, ty],
        "uniform_scale": scale,
        "roll_deg": math.degrees(roll),
        "matrix_model_px_to_reference_px": [
            [a, b, tx],
            [c, d, ty],
            [0.0, 0.0, 1.0],
        ],
    }


def transform_point(
    point: tuple[float, float], matrix: Sequence[Sequence[float]]
) -> tuple[float, float]:
    return (
        matrix[0][0] * point[0] + matrix[0][1] * point[1] + matrix[0][2],
        matrix[1][0] * point[0] + matrix[1][1] * point[1] + matrix[1][2],
    )


def normalized_points(
    points: Sequence[tuple[float, float]], size: tuple[int, int]
) -> list[tuple[float, float]]:
    width, height = size
    return [(x * width, y * height) for x, y in points]


def rounded_matrix(matrix: Sequence[Sequence[float]]) -> list[list[float]]:
    return [[round(value, 9) for value in row] for row in matrix]


def draw_overlay(
    view_name: str,
    reference_path: Path,
    output_path: Path,
    outline: Sequence[tuple[int, int]],
    transform: dict[str, object],
    spec: dict[str, object],
) -> None:
    reference = Image.open(reference_path).convert("RGBA")
    overlay = Image.new("RGBA", reference.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay, "RGBA")
    matrix = transform["matrix_model_px_to_reference_px"]

    for point in outline:
        x, y = transform_point(point, matrix)
        if 0 <= x < reference.width and 0 <= y < reference.height:
            draw.ellipse((x - 1.4, y - 1.4, x + 1.4, y + 1.4), fill=(0, 255, 255, 230))

    for polyline in spec["semantic_polylines"].values():
        if polyline is None:
            continue
        pixels = normalized_points(polyline, reference.size)
        if len(pixels) >= 2:
            draw.line(pixels, fill=(255, 0, 210, 235), width=max(2, reference.width // 480), joint="curve")

    for exclusion in spec["exclusions"]:
        polygon = normalized_points(exclusion["polygon"], reference.size)
        draw.polygon(polygon, fill=(255, 215, 0, 28), outline=(255, 215, 0, 225), width=max(2, reference.width // 520))

    font = ImageFont.load_default()
    label_height = 58
    draw.rectangle((0, 0, reference.width, label_height), fill=(5, 10, 14, 210))
    draw.text((12, 8), f"{ASSET_ID} · {view_name} · DIAGNOSTIC / NOT SCORED", font=font, fill=(255, 255, 255, 255))
    draw.text((12, 28), "cyan=model  magenta=public-reference annotation  yellow=occlusion", font=font, fill=(220, 225, 230, 255))
    Image.alpha_composite(reference, overlay).convert("RGB").save(output_path, quality=94)


def rounded(value: object) -> object:
    if isinstance(value, float):
        return round(value, 9)
    if isinstance(value, list):
        return [rounded(item) for item in value]
    if isinstance(value, dict):
        return {key: rounded(item) for key, item in value.items()}
    return value


def main() -> None:
    validation = json.loads(VALIDATION_PATH.read_text(encoding="utf-8"))
    views: dict[str, object] = {}
    overlay_paths: list[str] = []
    for view_name, spec in VIEW_SPECS.items():
        reference_path = REFERENCE_ROOT / spec["reference"]
        mask_path = PREVIEW_DIR / f"{ASSET_ID}_{view_name}_SILHOUETTE_MASK.png"
        output_path = PREVIEW_DIR / f"{ASSET_ID}_{view_name}_DIAGNOSTIC_OVERLAY.jpg"
        outline, bbox = mask_outline(mask_path)
        model_top, model_bottom = model_axis(outline, bbox)
        with Image.open(reference_path) as reference_probe:
            reference_size = reference_probe.size
        reference_top = (
            spec["axis_top"][0] * reference_size[0],
            spec["axis_top"][1] * reference_size[1],
        )
        reference_bottom = (
            spec["axis_bottom"][0] * reference_size[0],
            spec["axis_bottom"][1] * reference_size[1],
        )
        transform = similarity_from_axes(
            model_top, model_bottom, reference_top, reference_bottom
        )
        transform["matrix_model_px_to_reference_px"] = rounded_matrix(
            transform["matrix_model_px_to_reference_px"]
        )
        draw_overlay(
            view_name,
            reference_path,
            output_path,
            outline,
            transform,
            spec,
        )
        overlay_paths.append(str(output_path.relative_to(REPO_ROOT)))
        views[view_name] = {
            "status": "DIAGNOSTIC_NOT_SCORED",
            "scoreable": False,
            "blocking_reasons": [
                "CAGE_03 lacks the physical winter-garden, base, pergola and facade semantic edges required by the full gate.",
                "The public preview retains no complete camera calibration and the similarity anchors are manual diagnostic annotations.",
                "Occlusion prevents complete paired outer contours; hidden points were not extrapolated.",
            ],
            "camera_contract": validation["camera_contract"][view_name],
            "reference": {
                "path": str(reference_path.relative_to(REPO_ROOT)),
                "sha256": sha256(reference_path),
                "size_px": list(reference_size),
                "axis_top_normalized": list(spec["axis_top"]),
                "axis_bottom_normalized": list(spec["axis_bottom"]),
                "semantic_polylines_normalized": spec["semantic_polylines"],
                "exclusions_normalized": spec["exclusions"],
            },
            "model_mask": {
                "path": str(mask_path.relative_to(REPO_ROOT)),
                "sha256": sha256(mask_path),
                "size_px": [1600, 1600],
                "bbox_px": list(bbox),
                "axis_top_px": list(model_top),
                "axis_bottom_px": list(model_bottom),
                "outline_sample_count": len(outline),
            },
            "fit": {
                "type": "similarity_2d",
                "degrees_of_freedom": ["translation_x", "translation_y", "uniform_scale", "roll"],
                "independent_axis_scale": False,
                "shear": False,
                "lens_correction": False,
                "homography": False,
                **rounded(transform),
            },
            "metrics": {
                "p95_percent_height": None,
                "p99_percent_height": None,
                "maximum_percent_height": None,
                "reason": "not computed because semantic paired coverage is incomplete",
            },
            "overlay": str(output_path.relative_to(REPO_ROOT)),
        }

    registration = {
        "schema": "vmc.control4.registration.v1",
        "asset_id": ASSET_ID,
        "classification": validation["classification"],
        "generated_utc": "2026-08-09",
        "status": "DIAGNOSTIC_COMPLETE_NOT_SCOREABLE",
        "scoreable": False,
        "fit_policy": {
            "allowed": ["translation", "uniform_scale", "roll"],
            "forbidden": ["independent_axis_scale", "shear", "lens_correction", "deforming_crop"],
            "hidden_points_extrapolated": False,
        },
        "source_policy": {
            "public_licensed_references_only": True,
            "private_reference_used": False,
            "reference_embedded_in_blend": False,
            "reference_used_as_texture": False,
        },
        "views": views,
        "gate_result": "BLOCKED_CAGE_ONLY_MISSING_REQUIRED_SEMANTIC_GEOMETRY",
    }
    REGISTRATION_PATH.write_text(
        json.dumps(registration, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    validation["registration"] = {
        "schema": registration["schema"],
        "status": registration["status"],
        "path": str(REGISTRATION_PATH.relative_to(REPO_ROOT)),
        "scoreable": False,
        "gate_result": registration["gate_result"],
    }
    validation["gates"]["control4_registration"] = (
        "DIAGNOSTIC_OVERLAYS_COMPLETE_NOT_SCOREABLE"
    )
    validation["gates"]["visual_gate"] = (
        "FAIL_CAGE_ONLY_GARDEN_AND_FACADE_MISSING"
    )
    validation["artifacts"]["diagnostic_overlays"] = overlay_paths
    validation["artifacts"]["registration"] = str(
        REGISTRATION_PATH.relative_to(REPO_ROOT)
    )
    VALIDATION_PATH.write_text(
        json.dumps(validation, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(validation["registration"], indent=2, sort_keys=True))
    for path in overlay_paths:
        print(f"Saved {path}")
    print(f"Saved {REGISTRATION_PATH.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
