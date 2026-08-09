#!/usr/bin/env python3
"""Build the corrected offline 34-inch 21:9 monitor candidate.

This iteration reuses the validated deterministic packaging harness from
iteration 02, but corrects the observable screen class to a 34-inch 21:9
envelope and the previously over-tall mounting geometry.  It never reads the
restricted photo set and it does not write to public/ or runtime source.

Run from the repository root:

    blender --background --factory-startup \
      --python blender/scripts/generate_monitor_curved_34_03.py
"""

from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path
from typing import Any

import bpy


SCRIPT_PATH = Path(__file__).resolve()
SOURCE_SCRIPT = SCRIPT_PATH.with_name("generate_monitor_curved_34_02.py")
SPEC = importlib.util.spec_from_file_location("vmc_monitor_curved_34_02", SOURCE_SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load monitor harness: {SOURCE_SCRIPT}")
harness = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(harness)


PACKAGE_ID = "VMC_MONITOR_CURVED_34_03"

# Measured 34-inch 21:9 class envelope.  The dimensions intentionally remain
# generic and unbranded because no confirmed SKU or physical survey exists.
harness.SCRIPT_PATH = SCRIPT_PATH
harness.PACKAGE_ID = PACKAGE_ID
harness.GENERATOR_VERSION = "3.0.0"
harness.OUTER_WIDTH_M = 0.8114
harness.OUTER_HEIGHT_M = 0.3607
harness.ACTIVE_WIDTH_M = 0.79722
harness.ACTIVE_HEIGHT_M = 0.33372
harness.CURVE_RADIUS_M = 1.800
harness.SCREEN_CENTER_Z_M = 0.270
harness.SHELL_EDGE_DEPTH_M = 0.017
harness.SHELL_CENTER_DEPTH_M = 0.044

harness.VIEWS = {
    "FRONT": {
        "camera": (0.0, -1.72, 0.335),
        "target": (0.0, -0.005, 0.245),
        "lens": 68.0,
    },
    "FRONT_3Q": {
        "camera": (1.14, -1.48, 0.555),
        "target": (0.0, 0.000, 0.245),
        "lens": 66.0,
    },
    "REAR_3Q": {
        "camera": (-1.12, 1.46, 0.545),
        "target": (0.0, 0.025, 0.245),
        "lens": 66.0,
    },
    "SIDE": {
        "camera": (1.48, 0.025, 0.355),
        "target": (0.0, 0.000, 0.235),
        "lens": 72.0,
    },
}

harness.ASSETS = tuple(
    {
        **asset,
        "id": f"{PACKAGE_ID}_LOD{asset['lod']}",
    }
    for asset in harness.ASSETS
)


def add_mount_boss(
    asset: dict[str, Any],
    collection: bpy.types.Collection,
    material: bpy.types.Material,
) -> None:
    harness.base.sphere(
        collection,
        f"{asset['id']}_LOW_PROFILE_MOUNT_BOSS",
        radius=1.0,
        segments=int(asset["bossSegments"]),
        rings=int(asset["bossRings"]),
        location=(0.0, 0.046, 0.247),
        material=material,
    )
    boss = collection.objects[f"{asset['id']}_LOW_PROFILE_MOUNT_BOSS"]
    boss.scale = (0.069, 0.014, 0.036)
    harness.base.apply_transforms(boss)


def add_stand(
    asset: dict[str, Any],
    collection: bpy.types.Collection,
    materials: dict[str, bpy.types.Material],
) -> None:
    lod = int(asset["lod"])
    sides = int(asset["standSides"])
    harness.ellipse_sweep(
        collection,
        f"{asset['id']}_TAPERED_STAND_STEM",
        (
            (0.0, 0.052, 0.029),
            (0.0, 0.067, 0.092),
            (0.0, 0.062, 0.168),
            (0.0, 0.047, 0.240),
        )
        if lod < 2
        else (
            (0.0, 0.052, 0.029),
            (0.0, 0.065, 0.133),
            (0.0, 0.047, 0.240),
        ),
        (0.025, 0.024, 0.021, 0.018) if lod < 2 else (0.025, 0.022, 0.018),
        (0.014, 0.013, 0.011, 0.009) if lod < 2 else (0.014, 0.012, 0.009),
        sides,
        materials["stand"],
    )
    if lod < 2:
        foot_stations = 3
        widths = (0.020, 0.016, 0.012)
        centre_heights = (0.020, 0.014, 0.009)
        half_heights = (0.012, 0.009, 0.006)
    else:
        foot_stations = 2
        widths = (0.020, 0.012)
        centre_heights = (0.020, 0.009)
        half_heights = (0.012, 0.006)

    destinations = ((-0.152, -0.082), (0.152, -0.082), (0.0, 0.125))
    for index, destination in enumerate(destinations):
        centres: list[tuple[float, float]] = []
        for station in range(foot_stations):
            t = station / (foot_stations - 1)
            if foot_stations == 3 and station == 1:
                t = 0.56
            centres.append(
                (
                    destination[0] * t,
                    0.052 + (destination[1] - 0.052) * t,
                )
            )
        harness.tapered_foot(
            collection,
            f"{asset['id']}_SCULPTED_FOOT_{index + 1}",
            centres,
            widths,
            centre_heights,
            half_heights,
            materials["stand"],
        )

    for index, (x, y) in enumerate(destinations):
        harness.base.rounded_box(
            collection,
            f"{asset['id']}_RUBBER_FOOT_{index + 1}",
            (0.034 if index < 2 else 0.032, 0.025, 0.003),
            (x, y, 0.0015),
            materials["detail"],
            bevel=0.0,
            bevel_segments=1,
        )


def add_rear_vents(
    asset: dict[str, Any],
    collection: bpy.types.Collection,
    material: bpy.types.Material,
) -> None:
    count = int(asset["ventCount"])
    total_width = 0.225
    slot_width = 0.026 if count > 1 else 0.160
    for index in range(count):
        x = 0.0 if count == 1 else -total_width * 0.5 + index * total_width / (count - 1)
        xn = x / (harness.OUTER_WIDTH_M * 0.5)
        back_depth = harness.SHELL_EDGE_DEPTH_M + (
            harness.SHELL_CENTER_DEPTH_M - harness.SHELL_EDGE_DEPTH_M
        ) * max(0.0, 1.0 - xn * xn) ** 1.55 * 0.74
        y = harness.curve_y(x) + back_depth + 0.0015
        vent = harness.base.rounded_box(
            collection,
            f"{asset['id']}_REAR_VENT_{index + 1}",
            (slot_width, 0.003, 0.006),
            (x, y, 0.385),
            material,
            bevel=0.0,
            bevel_segments=1,
            rotation_z=math.atan2(
                -x, math.sqrt(harness.CURVE_RADIUS_M**2 - x**2)
            ),
        )
        harness.base.shade_by_angle(vent, 35.0)


def root_empty(
    collection: bpy.types.Collection, asset: dict[str, Any]
) -> bpy.types.Object:
    root = bpy.data.objects.new(f"{asset['id']}_ROOT", None)
    collection.objects.link(root)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.10
    root["vmc_status"] = harness.STATUS
    root["vmc_units"] = "metres"
    root["vmc_lod"] = int(asset["lod"])
    root["vmc_front"] = "+Z glTF / -Y Blender"
    root["vmc_pivot"] = "desk-contact centre of stand base"
    root["vmc_monitor_count_contract"] = harness.MONITOR_COUNT_CONTRACT
    root["vmc_runtime_state"] = "OFFLINE_ONLY_NOT_PROMOTED"
    root["vmc_revision"] = "corrected 34-inch 21:9 monitor iteration 03"
    return root


original_write_manifest = harness.write_manifest


def write_manifest(*args: Any, **kwargs: Any) -> Path:
    manifest_path = original_write_manifest(*args, **kwargs)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["source"]["modifications"] = [
        "Authored from scratch by deterministic Blender scripts at 1 unit = 1 metre.",
        "Generic unbranded 34-inch-class curved monitor; no manufacturer mesh, logo or texture embedded.",
        "Restricted user photographs and quarantined assets are not read, imported or referenced by the generator.",
        "Approximate observable proportions only; measurements and SKU remain DEMO / NO VERIFICADO.",
        "Iteration 03 corrects the screen to an 811.4 x 360.7 mm 21:9-class envelope with a 797.22 x 333.72 mm active area and 1800 mm radius.",
        "The screen centre is 270 mm above the desk-contact pivot; rear mount, stem, vents and base were re-authored to that vertical contract.",
        "The rear shell, low-profile mount boss and compact three-foot stand remain generic and unbranded.",
        "The asset is consolidated into four semantic PBR materials for instancing review.",
        "The root contract stays desk-contact centre with +Z glTF front; no layout, runtime or placement transform is modified.",
        "Working GLB only; not copied to public, registered in runtime or approved for production.",
    ]
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return manifest_path


harness.add_mount_boss = add_mount_boss
harness.add_stand = add_stand
harness.add_rear_vents = add_rear_vents
harness.root_empty = root_empty
harness.write_manifest = write_manifest


if __name__ == "__main__":
    harness.main()
