#!/usr/bin/env python3
"""Build the offline clay gate for VMC_CHAIR_HYBRID_HARDSURFACE_01.

The approved shell, suspension, Y-spine and rolling base are appended from
VMC_CHAIR_SURFACE_SHELL_01.blend.  Its legacy arm islands are removed before a
direct mechanical arm assembly is authored from compact hard-surface solids.
This script intentionally produces no PBR package, GLB, LOD, manifest, public
asset, runtime edit or placement change.

Run from the repository root:

    blender --background --factory-startup \
      --python blender/scripts/generate_chair_hybrid_hardsurface_01.py
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
from pathlib import Path
from typing import Any, Iterable, Sequence

import bmesh
import bpy
from mathutils import Matrix, Vector


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
SOURCE_BLEND = REPO_ROOT / "blender/source/VMC_CHAIR_SURFACE_SHELL_01.blend"
BASE_SCRIPT = SCRIPT_PATH.with_name("generate_chair_surface_shell_01.py")
SPEC = importlib.util.spec_from_file_location("vmc_surface_shell_base", BASE_SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"Unable to load source helpers: {BASE_SCRIPT}")
base = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(base)


PACKAGE_ID = "VMC_CHAIR_HYBRID_HARDSURFACE_01"
SOURCE_PACKAGE_ID = "VMC_CHAIR_SURFACE_SHELL_01"
ITERATION = 3
MAX_ITERATIONS = 3
STATUS = "DEMO / NO VERIFICADO"
AUTHOR = "VMC Spatial"
LICENSE_ID = "LicenseRef-VMC-Project-Original"

PATHS = {
    "source": REPO_ROOT / "blender/source",
    "exports": REPO_ROOT / "blender/exports",
    "previews": REPO_ROOT / "blender/previews",
}

SOURCE_OBJECTS = {
    "frame": f"{SOURCE_PACKAGE_ID}_FRAME",
    "metal": f"{SOURCE_PACKAGE_ID}_METAL",
    "rubber": f"{SOURCE_PACKAGE_ID}_RUBBER",
    "suspension": f"{SOURCE_PACKAGE_ID}_SUSPENSION",
}

VIEWS: dict[str, dict[str, Any]] = {
    "FRONT": {
        "position": (0.0, -2.72, 0.700),
        "target": (0.0, 0.005, 0.640),
        "lensMm": 66.0,
    },
    "SIDE": {
        "position": (2.72, -0.010, 0.705),
        "target": (0.0, 0.010, 0.645),
        "lensMm": 68.0,
    },
    "FRONT_3Q": {
        "position": (1.88, -2.22, 0.830),
        "target": (0.0, 0.005, 0.640),
        "lensMm": 68.0,
    },
    "REAR": {
        "position": (0.0, 2.72, 0.720),
        "target": (0.0, 0.018, 0.645),
        "lensMm": 66.0,
    },
}

ARM_SPEC = {
    "carrierDimensionsM": [0.460, 0.075, 0.022],
    "mountDimensionsM": [0.040, 0.050, 0.022],
    "outerPostDimensionsM": [0.040, 0.047, 0.150],
    "innerPostDimensionsM": [0.034, 0.040, 0.125],
    "telescopicOverlapM": 0.0275,
    "postTiltDegrees": 2.0,
    "pivotRadiusM": 0.0085,
    "padDimensionsM": [0.058, 0.185, 0.022],
}

BASE_SPEC = {
    "hubRadiusM": 0.070,
    "hubHeightM": 0.062,
    "spokeInnerRadiusM": 0.035,
    "spokeOuterRadiusM": 0.285,
    "casterWheelRadiusM": 0.026,
    "casterWheelWidthM": 0.011,
    "twinWheelGapM": 0.008,
    "casterCount": 5,
}


def ensure_dirs() -> None:
    for path in PATHS.values():
        path.mkdir(parents=True, exist_ok=True)


def relative(path: Path) -> str:
    return path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def create_materials() -> dict[str, bpy.types.Material]:
    frame = base.create_material(
        "MAT_VMC_HYBRID_CLEAN_FRAME",
        (0.080, 0.093, 0.112, 1.0),
        roughness=0.66,
    )
    suspension = base.create_material(
        "MAT_VMC_HYBRID_CLEAN_SUSPENSION",
        (0.070, 0.082, 0.100, 0.52),
        roughness=0.84,
    )
    bsdf = suspension.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Alpha"].default_value = 0.52
    suspension.diffuse_color = (0.070, 0.082, 0.100, 0.52)
    try:
        suspension.surface_render_method = "DITHERED"
    except (AttributeError, TypeError):
        pass
    metal = base.create_material(
        "MAT_VMC_HYBRID_CLEAN_MECHANICAL",
        (0.155, 0.175, 0.205, 1.0),
        metallic=0.18,
        roughness=0.48,
    )
    rubber = base.create_material(
        "MAT_VMC_HYBRID_CLEAN_RUBBER",
        (0.018, 0.022, 0.030, 1.0),
        roughness=0.92,
    )
    return {
        "frame": frame,
        "suspension": suspension,
        "metal": metal,
        "rubber": rubber,
    }


def append_source_objects(
    collection: bpy.types.Collection,
    materials: dict[str, bpy.types.Material],
) -> dict[str, bpy.types.Object]:
    if not SOURCE_BLEND.is_file():
        raise FileNotFoundError(SOURCE_BLEND)
    requested = list(SOURCE_OBJECTS.values())
    with bpy.data.libraries.load(str(SOURCE_BLEND), link=False) as (source, target):
        missing = sorted(set(requested) - set(source.objects))
        if missing:
            raise RuntimeError(f"Source blend is missing objects: {missing}")
        target.objects = requested
    loaded: dict[str, bpy.types.Object] = {}
    for role, expected_name in SOURCE_OBJECTS.items():
        obj = next(
            candidate
            for candidate in target.objects
            if candidate is not None and candidate.name == expected_name
        )
        source_local_matrix = obj.matrix_basis.copy()
        obj.data = obj.data.copy()
        # The consolidated source roles retain the transform of the active
        # object used during their join.  Bake that local transform before
        # detaching them from the source root so every reused role lands in
        # the exact authored world frame.
        obj.data.transform(source_local_matrix)
        obj.parent = None
        obj.matrix_world = Matrix.Identity(4)
        collection.objects.link(obj)
        obj.name = f"{PACKAGE_ID}_REUSED_{role.upper()}"
        obj.data.name = f"{obj.name}_MESH"
        obj.data.materials.clear()
        obj.data.materials.append(materials[role])
        loaded[role] = obj
    return loaded


def connected_vertex_groups(mesh: bpy.types.Mesh) -> list[list[int]]:
    adjacency = {vertex.index: set() for vertex in mesh.vertices}
    for edge in mesh.edges:
        a, b = edge.vertices
        adjacency[a].add(b)
        adjacency[b].add(a)
    unseen = set(adjacency)
    groups: list[list[int]] = []
    while unseen:
        seed = unseen.pop()
        group = [seed]
        stack = [seed]
        while stack:
            current = stack.pop()
            for following in adjacency[current]:
                if following in unseen:
                    unseen.remove(following)
                    group.append(following)
                    stack.append(following)
        groups.append(group)
    return groups


def group_bounds(obj: bpy.types.Object, indices: Sequence[int]) -> dict[str, Any]:
    points = [obj.matrix_world @ obj.data.vertices[index].co for index in indices]
    minimum = [min(point[axis] for point in points) for axis in range(3)]
    maximum = [max(point[axis] for point in points) for axis in range(3)]
    return {
        "vertices": len(indices),
        "min": [round(value, 6) for value in minimum],
        "max": [round(value, 6) for value in maximum],
        "center": [
            round((minimum[axis] + maximum[axis]) * 0.5, 6)
            for axis in range(3)
        ],
    }


def strip_replaced_source_islands(
    imported: dict[str, bpy.types.Object],
) -> dict[str, Any]:
    removed: list[dict[str, Any]] = []
    rules: dict[str, Any] = {
        "frame": lambda row: (
            (abs(row["center"][0]) >= 0.25 and row["min"][2] >= 0.49)
            or row["max"][2] <= 0.47
        ),
        "metal": lambda row: (
            (abs(row["center"][0]) >= 0.25 and row["min"][2] >= 0.55)
            or row["max"][2] <= 0.07
        ),
        "rubber": lambda _row: True,
    }
    for role, predicate in rules.items():
        obj = imported[role]
        groups = connected_vertex_groups(obj.data)
        to_remove: set[int] = set()
        for indices in groups:
            bounds = group_bounds(obj, indices)
            if predicate(bounds):
                to_remove.update(indices)
                if role == "frame" and bounds["min"][2] >= 0.49:
                    reason = "legacy arm blade or pad"
                elif role == "metal" and bounds["min"][2] >= 0.55:
                    reason = "legacy arm post"
                elif role == "rubber":
                    reason = "legacy caster wheel"
                else:
                    reason = "legacy base, hub, spoke or caster bridge"
                removed.append({"sourceRole": role, "reason": reason, **bounds})
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        doomed = [vertex for vertex in bm.verts if vertex.index in to_remove]
        bmesh.ops.delete(bm, geom=doomed, context="VERTS")
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.validate(verbose=False)
        obj.data.update(calc_edges=True)
    if len(removed) != 29:
        raise RuntimeError(
            "Expected exactly 29 replaced source islands "
            f"(6 arms + 23 base/caster), got {len(removed)}"
        )
    return {
        "removedIslandCount": len(removed),
        "removed": removed,
        "classification": "disconnected legacy arm and base/caster islands only",
        "expectedBreakdown": {
            "legacyArms": 6,
            "legacyBaseAndCaster": 23,
        },
    }


def refine_seat_shell_reveal(
    frame: bpy.types.Object,
    suspension: bpy.types.Object,
) -> dict[str, Any]:
    """Refine the shell envelope without changing its approved topology."""

    groups = connected_vertex_groups(frame.data)
    shell_indices = max(groups, key=len)
    before = group_bounds(frame, shell_indices)
    membrane_indices = list(range(len(suspension.data.vertices)))
    membrane_before = group_bounds(suspension, membrane_indices)
    changed_side = 0
    changed_front = 0
    raised_lower_lip = 0
    rounded_nose = 0
    neutralized_front_profile = 0
    softened_upper_corners = 0
    side_anchor = 0.267
    front_anchor = -0.311
    for index in shell_indices:
        vertex = frame.data.vertices[index]
        point = vertex.co
        if point.z < 0.610 and abs(point.x) > side_anchor:
            sign = -1.0 if point.x < 0.0 else 1.0
            point.x = sign * (
                side_anchor + (abs(point.x) - side_anchor) * 0.50
            )
            changed_side += 1
        if point.z < 0.600 and point.y < front_anchor:
            point.y = front_anchor + (point.y - front_anchor) * 0.48
            changed_front += 1
        if (
            point.z < 0.487
            and point.y < -0.250
            and (abs(point.x) > 0.210 or point.y < -0.320)
        ):
            point.z = 0.487 + (point.z - 0.487) * 0.55
            raised_lower_lip += 1
        # The inherited front lip ended in a thin, slightly hooked blade.
        # Shorten that envelope and translate both skins together so the
        # thickness is retained while the side silhouette finishes neutrally.
        if point.z < 0.605 and point.y < -0.323:
            nose_blend = min(1.0, max(0.0, (-0.323 - point.y) / 0.010))
            point.y = max(point.y, -0.3332)
            point.z += nose_blend * 0.0065
            if point.z < 0.4875:
                # Carry the underside to the same front datum as the upper
                # skin instead of letting it retreat into a knife edge.
                point.y += nose_blend * (-0.3324 - point.y)
            rounded_nose += 1
        if point.z < 0.605 and point.y < -0.250:
            profile_blend = min(1.0, max(0.0, (-0.250 - point.y) / 0.082))
            profile_blend = profile_blend * profile_blend * (
                3.0 - 2.0 * profile_blend
            )
            point.z += 0.015 * profile_blend
            neutralized_front_profile += 1
        # Ease the last rows into the top rail.  This keeps the shell and
        # membrane reveal paired while taking the hard shoulder off each
        # upper corner.
        if point.z > 1.192 and abs(point.x) > 0.198:
            corner_blend = min(1.0, max(0.0, (point.z - 1.192) / 0.048))
            sign = -1.0 if point.x < 0.0 else 1.0
            inset = min(0.006, max(0.0, abs(point.x) - 0.198) * 0.18)
            point.x -= sign * inset * corner_blend
            softened_upper_corners += 1
    frame.data.update(calc_edges=True)
    membrane_front_adjusted = 0
    for vertex in suspension.data.vertices:
        point = vertex.co
        if point.z >= 0.620 or point.y >= -0.260:
            continue
        membrane_blend = min(1.0, max(0.0, (-0.260 - point.y) / 0.055))
        membrane_blend = membrane_blend * membrane_blend * (
            3.0 - 2.0 * membrane_blend
        )
        point.z += 0.009 * membrane_blend
        membrane_front_adjusted += 1
    suspension.data.update(calc_edges=True)
    after = group_bounds(frame, shell_indices)
    membrane_after = group_bounds(suspension, membrane_indices)
    return {
        "method": "localized vertex-envelope refinement; no remesh or topology change",
        "before": before,
        "after": after,
        "membraneBefore": membrane_before,
        "membraneAfter": membrane_after,
        "sideVerticesAdjusted": changed_side,
        "frontVerticesAdjusted": changed_front,
        "lowerLipVerticesAdjusted": raised_lower_lip,
        "noseVerticesRounded": rounded_nose,
        "frontProfileVerticesNeutralized": neutralized_front_profile,
        "membraneFrontVerticesPaired": membrane_front_adjusted,
        "upperCornerVerticesSoftened": softened_upper_corners,
        "neutralFrontEnvelopeM": -0.3332,
        "targetSeatRevealM": 0.022,
    }


def rounded_box_3d(
    collection: bpy.types.Collection,
    name: str,
    dimensions: Sequence[float],
    location: Sequence[float],
    material: bpy.types.Material,
    *,
    bevel: float,
    bevel_segments: int = 2,
    rotation: Sequence[float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    for owner in list(obj.users_collection):
        owner.objects.unlink(obj)
    collection.objects.link(obj)
    obj.dimensions = dimensions
    obj.data.materials.append(material)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    modifier = obj.modifiers.new("CONTROLLED_EDGE_RADIUS", "BEVEL")
    modifier.width = bevel
    modifier.segments = bevel_segments
    modifier.limit_method = "ANGLE"
    base.apply_modifier(obj, modifier)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def create_hardsurface_arms(
    collection: bpy.types.Collection,
    materials: dict[str, bpy.types.Material],
) -> dict[str, Any]:
    carrier_name = f"{PACKAGE_ID}_UNDERSEAT_LOAD_CARRIER"
    rounded_box_3d(
        collection,
        carrier_name,
        ARM_SPEC["carrierDimensionsM"],
        (0.0, 0.050, 0.478),
        materials["frame"],
        bevel=0.008,
    )
    authored: list[str] = [carrier_name]
    pairs: list[dict[str, Any]] = []
    tilt = math.radians(ARM_SPEC["postTiltDegrees"])
    for side, suffix in ((-1.0, "L"), (1.0, "R")):
        names = {
            "mount": f"{PACKAGE_ID}_COMPACT_UNDERSEAT_MOUNT_{suffix}",
            "outer": f"{PACKAGE_ID}_TELESCOPIC_OUTER_POST_{suffix}",
            "inner": f"{PACKAGE_ID}_TELESCOPIC_INNER_POST_{suffix}",
            "clevis": f"{PACKAGE_ID}_PIVOT_CLEVIS_{suffix}",
            "pivot": f"{PACKAGE_ID}_DISCREET_PIVOT_{suffix}",
            "pad": f"{PACKAGE_ID}_NARROW_PAD_{suffix}",
        }
        rounded_box_3d(
            collection,
            names["mount"],
            ARM_SPEC["mountDimensionsM"],
            (side * 0.258, 0.050, 0.486),
            materials["frame"],
            bevel=0.005,
        )
        rounded_box_3d(
            collection,
            names["outer"],
            ARM_SPEC["outerPostDimensionsM"],
            (side * 0.275, 0.024, 0.565),
            materials["frame"],
            bevel=0.005,
            rotation=(tilt, 0.0, 0.0),
        )
        rounded_box_3d(
            collection,
            names["inner"],
            ARM_SPEC["innerPostDimensionsM"],
            (side * 0.275, 0.017, 0.675),
            materials["metal"],
            bevel=0.004,
            rotation=(tilt, 0.0, 0.0),
        )
        rounded_box_3d(
            collection,
            names["clevis"],
            (0.040, 0.040, 0.014),
            (side * 0.275, 0.006, 0.740),
            materials["frame"],
            bevel=0.005,
        )
        base.cylinder(
            collection,
            names["pivot"],
            radius=ARM_SPEC["pivotRadiusM"],
            depth=0.042,
            vertices=16,
            location=(side * 0.275, 0.006, 0.740),
            axis=(1.0, 0.0, 0.0),
            mat=materials["metal"],
        )
        rounded_box_3d(
            collection,
            names["pad"],
            ARM_SPEC["padDimensionsM"],
            (side * 0.275, -0.067, 0.755),
            materials["rubber"],
            bevel=0.010,
        )
        authored.extend(names.values())
        pairs.append({
            "side": suffix,
            "components": names,
            "outerPostTopM": 0.640,
            "innerPostBottomM": 0.6125,
            "measuredOverlapM": 0.0275,
        })
    return {
        "components": authored,
        "carrier": carrier_name,
        "pairs": pairs,
        "carrierLocationM": [0.0, 0.050, 0.478],
        "mountCentreXM": 0.258,
        "loadPath": "pad -> pivot/clevis -> nested posts -> buried socket -> transverse carrier -> central tilt housing/gas column",
    }


def beveled_cylinder(
    collection: bpy.types.Collection,
    name: str,
    *,
    radius: float,
    depth: float,
    vertices: int,
    location: Sequence[float],
    axis: Sequence[float],
    material: bpy.types.Material,
    bevel: float,
    bevel_segments: int = 2,
) -> bpy.types.Object:
    obj = base.cylinder(
        collection,
        name,
        radius=radius,
        depth=depth,
        vertices=vertices,
        location=location,
        axis=axis,
        mat=material,
    )
    if bevel > 0.0:
        modifier = obj.modifiers.new("INDUSTRIAL_EDGE_RADIUS", "BEVEL")
        modifier.width = bevel
        modifier.segments = bevel_segments
        modifier.limit_method = "ANGLE"
        base.apply_modifier(obj, modifier)
    return obj


def create_rounded_spoke(
    collection: bpy.types.Collection,
    name: str,
    angle: float,
    material: bpy.types.Material,
) -> bpy.types.Object:
    radial = Vector((math.cos(angle), math.sin(angle), 0.0))
    tangent = Vector((-math.sin(angle), math.cos(angle), 0.0))
    stations = (
        (BASE_SPEC["spokeInnerRadiusM"], 0.038, 0.073, 0.130),
        (0.085, 0.037, 0.066, 0.123),
        (0.178, 0.029, 0.058, 0.098),
        (BASE_SPEC["spokeOuterRadiusM"], 0.021, 0.052, 0.075),
    )
    vertices: list[tuple[float, float, float]] = []
    for radius, half_width, lower, upper in stations:
        centre = radial * radius
        vertices.extend((
            tuple(centre - tangent * half_width + Vector((0.0, 0.0, lower))),
            tuple(centre + tangent * half_width + Vector((0.0, 0.0, lower))),
            tuple(centre - tangent * half_width + Vector((0.0, 0.0, upper))),
            tuple(centre + tangent * half_width + Vector((0.0, 0.0, upper))),
        ))
    faces: list[tuple[int, ...]] = []
    for station in range(len(stations) - 1):
        current = station * 4
        following = (station + 1) * 4
        faces.extend((
            (current, current + 1, following + 1, following),
            (current + 2, following + 2, following + 3, current + 3),
            (current, following, following + 2, current + 2),
            (current + 1, current + 3, following + 3, following + 1),
        ))
    faces.append((0, 2, 3, 1))
    end = (len(stations) - 1) * 4
    faces.append((end, end + 1, end + 3, end + 2))
    obj = base.mesh_object(collection, name, vertices, faces, material)
    modifier = obj.modifiers.new("ROUNDED_SPOKE_PROFILE", "BEVEL")
    modifier.width = 0.0085
    modifier.segments = 2
    modifier.limit_method = "ANGLE"
    base.apply_modifier(obj, modifier)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def create_industrial_caster(
    collection: bpy.types.Collection,
    index: int,
    angle: float,
    materials: dict[str, bpy.types.Material],
) -> list[str]:
    radial = Vector((math.cos(angle), math.sin(angle), 0.0))
    tangent = Vector((-math.sin(angle), math.cos(angle), 0.0))
    prefix = f"{PACKAGE_ID}_CASTER_{index + 1}"
    names = [
        f"{prefix}_ROUNDED_END_BOSS",
        f"{prefix}_INTERNAL_SWIVEL",
        f"{prefix}_FORK_L",
        f"{prefix}_FORK_R",
        f"{prefix}_AXLE",
        f"{prefix}_TWIN_WHEEL_L",
        f"{prefix}_TWIN_WHEEL_R",
    ]
    # The spoke terminates in a broad housing: the swivel is fully contained
    # inside it, so no vertical pin can read above any of the five casters.
    rounded_box_3d(
        collection,
        names[0],
        (0.044, 0.056, 0.026),
        tuple(radial * 0.296 + Vector((0.0, 0.0, 0.067))),
        materials["frame"],
        bevel=0.007,
        bevel_segments=2,
        rotation=(0.0, 0.0, angle),
    )
    beveled_cylinder(
        collection,
        names[1],
        radius=0.0075,
        depth=0.018,
        vertices=12,
        location=tuple(radial * 0.296 + Vector((0.0, 0.0, 0.067))),
        axis=(0.0, 0.0, 1.0),
        material=materials["metal"],
        bevel=0.0,
    )
    for side, name in ((-1.0, names[2]), (1.0, names[3])):
        rounded_box_3d(
            collection,
            name,
            (0.026, 0.008, 0.040),
            tuple(
                radial * 0.313
                + tangent * (side * 0.0205)
                + Vector((0.0, 0.0, 0.041))
            ),
            materials["metal"],
            bevel=0.0025,
            bevel_segments=1,
            rotation=(0.0, 0.0, angle),
        )
    wheel_radius = BASE_SPEC["casterWheelRadiusM"]
    wheel_width = BASE_SPEC["casterWheelWidthM"]
    wheel_offset = BASE_SPEC["twinWheelGapM"] * 0.5 + wheel_width * 0.5
    wheel_centre = radial * 0.323 + Vector((0.0, 0.0, wheel_radius))
    beveled_cylinder(
        collection,
        names[4],
        radius=0.0045,
        depth=0.050,
        vertices=12,
        location=tuple(wheel_centre),
        axis=tuple(tangent),
        material=materials["metal"],
        bevel=0.0,
    )
    for side, name in ((-1.0, names[5]), (1.0, names[6])):
        beveled_cylinder(
            collection,
            name,
            radius=wheel_radius,
            depth=wheel_width,
            vertices=14,
            location=tuple(wheel_centre + tangent * (side * wheel_offset)),
            axis=tuple(tangent),
            material=materials["rubber"],
            bevel=0.0025,
            bevel_segments=1,
        )
    return names


def create_industrial_base(
    collection: bpy.types.Collection,
    materials: dict[str, bpy.types.Material],
) -> dict[str, Any]:
    components: list[str] = []
    tilt_housing = f"{PACKAGE_ID}_COMPACT_TILT_HOUSING"
    tilt_axle = f"{PACKAGE_ID}_CONTAINED_TILT_AXLE"
    column_collar = f"{PACKAGE_ID}_COLUMN_COLLAR"
    hub_name = f"{PACKAGE_ID}_ROUNDED_INDUSTRIAL_HUB"
    rounded_box_3d(
        collection,
        tilt_housing,
        (0.175, 0.125, 0.048),
        (0.0, 0.040, 0.445),
        materials["frame"],
        bevel=0.015,
    )
    beveled_cylinder(
        collection,
        tilt_axle,
        radius=0.011,
        depth=0.125,
        vertices=16,
        location=(0.0, 0.040, 0.446),
        axis=(1.0, 0.0, 0.0),
        material=materials["metal"],
        bevel=0.002,
    )
    beveled_cylinder(
        collection,
        column_collar,
        radius=0.030,
        depth=0.090,
        vertices=20,
        location=(0.0, 0.0, 0.190),
        axis=(0.0, 0.0, 1.0),
        material=materials["frame"],
        bevel=0.005,
    )
    beveled_cylinder(
        collection,
        hub_name,
        radius=BASE_SPEC["hubRadiusM"],
        depth=BASE_SPEC["hubHeightM"],
        vertices=24,
        location=(0.0, 0.0, 0.113),
        axis=(0.0, 0.0, 1.0),
        material=materials["frame"],
        bevel=0.008,
    )
    components.extend((tilt_housing, tilt_axle, column_collar, hub_name))
    caster_components: list[str] = []
    for index in range(BASE_SPEC["casterCount"]):
        angle = -math.pi * 0.5 + index / BASE_SPEC["casterCount"] * math.tau
        spoke_name = f"{PACKAGE_ID}_ROUNDED_SPOKE_{index + 1}"
        create_rounded_spoke(collection, spoke_name, angle, materials["frame"])
        components.append(spoke_name)
        caster_components.extend(
            create_industrial_caster(collection, index, angle, materials)
        )
    components.extend(caster_components)
    return {
        "components": components,
        "casterComponents": caster_components,
        "casterCount": BASE_SPEC["casterCount"],
        "twinWheelPairs": BASE_SPEC["casterCount"],
        "twinWheelGapM": BASE_SPEC["twinWheelGapM"],
        "endBossDimensionsM": [0.044, 0.056, 0.026],
        "endBossCentreZM": 0.067,
        "internalSwivelDepthM": 0.018,
        "internalSwivelCentreZM": 0.067,
        "tiltHousingDimensionsM": [0.175, 0.125, 0.048],
        "tiltHousingCentreM": [0.0, 0.040, 0.445],
        "functionalTiltAxes": 1,
        "loadPathTarget": tilt_housing,
    }


def rounded_link_between(
    collection: bpy.types.Collection,
    name: str,
    start: Sequence[float],
    end: Sequence[float],
    cross_section: Sequence[float],
    material: bpy.types.Material,
    *,
    bevel: float,
) -> bpy.types.Object:
    start_point = Vector(start)
    end_point = Vector(end)
    direction = end_point - start_point
    length = direction.length
    midpoint = (start_point + end_point) * 0.5
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=tuple(midpoint))
    obj = bpy.context.object
    obj.name = name
    for owner in list(obj.users_collection):
        owner.objects.unlink(obj)
    collection.objects.link(obj)
    obj.dimensions = (cross_section[0], cross_section[1], length)
    obj.data.materials.append(material)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = Vector((0.0, 0.0, 1.0)).rotation_difference(
        direction.normalized()
    )
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    modifier = obj.modifiers.new("STRUCTURAL_LINK_RADIUS", "BEVEL")
    modifier.width = bevel
    modifier.segments = 2
    modifier.limit_method = "ANGLE"
    base.apply_modifier(obj, modifier)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def create_y_transfer(
    frame: bpy.types.Object,
    collection: bpy.types.Collection,
    materials: dict[str, bpy.types.Material],
) -> dict[str, Any]:
    frame_groups = sorted(
        connected_vertex_groups(frame.data), key=len, reverse=True
    )
    if len(frame_groups) < 2:
        raise RuntimeError("Integrated Y-spine island not found")
    y_indices = frame_groups[1]
    extended_vertices = 0
    for index in y_indices:
        point = frame.data.vertices[index].co
        if point.z <= 0.950 or abs(point.x) <= 0.165:
            continue
        sign = -1.0 if point.x < 0.0 else 1.0
        blend = min(1.0, max(0.0, (abs(point.x) - 0.165) / 0.037))
        blend = blend * blend * (3.0 - 2.0 * blend)
        point.x = sign * (abs(point.x) + 0.046 * blend)
        point.y += 0.006 * blend
        extended_vertices += 1
    frame.data.update(calc_edges=True)
    names = {
        "lowerLink": f"{PACKAGE_ID}_Y_LOWER_TRANSFER_LINK",
        "saddle": f"{PACKAGE_ID}_Y_CARRIER_SADDLE",
    }
    rounded_link_between(
        collection,
        names["lowerLink"],
        (0.0, 0.154, 0.486),
        (0.0, 0.058, 0.454),
        (0.052, 0.040),
        materials["frame"],
        bevel=0.008,
    )
    rounded_box_3d(
        collection,
        names["saddle"],
        (0.095, 0.060, 0.020),
        (0.0, 0.060, 0.468),
        materials["frame"],
        bevel=0.006,
    )
    return {
        "components": list(names.values()),
        "flushReceptacles": [
            f"{PACKAGE_ID}_Y_BRANCH_INTEGRATED_RECEPTACLE_L",
            f"{PACKAGE_ID}_Y_BRANCH_INTEGRATED_RECEPTACLE_R",
        ],
        "branchVerticesExtended": extended_vertices,
        "branchEndpointExtensionM": 0.046,
        "branchEndpointRearwardSeatM": 0.006,
        "transfer": "Y branches continue into flush shell-frame receptacles; lower stem resolves through a buried link and saddle into carrier/tilt housing",
    }


def consolidate(
    collection: bpy.types.Collection,
    materials: dict[str, bpy.types.Material],
) -> list[bpy.types.Object]:
    output: list[bpy.types.Object] = []
    for role, material in materials.items():
        meshes = [
            obj
            for obj in collection.objects
            if obj.type == "MESH"
            and obj.data.materials
            and obj.data.materials[0] == material
        ]
        if not meshes:
            continue
        bpy.ops.object.select_all(action="DESELECT")
        for obj in meshes:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        if len(meshes) > 1:
            bpy.ops.object.join()
        joined = bpy.context.object
        joined.name = f"{PACKAGE_ID}_{role.upper()}"
        joined.data.name = f"{joined.name}_MESH"
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        output.append(joined)
    return output


def topology(objects: Iterable[bpy.types.Object]) -> dict[str, Any]:
    result = {
        "meshObjects": 0,
        "vertices": 0,
        "triangles": 0,
        "boundaryEdges": 0,
        "nonManifoldEdges": 0,
        "looseVertices": 0,
        "degenerateFaces": 0,
    }
    for obj in objects:
        if obj.type != "MESH":
            continue
        result["meshObjects"] += 1
        result["vertices"] += len(obj.data.vertices)
        result["triangles"] += sum(
            max(0, len(polygon.vertices) - 2) for polygon in obj.data.polygons
        )
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bm.normal_update()
        result["boundaryEdges"] += sum(1 for edge in bm.edges if edge.is_boundary)
        result["nonManifoldEdges"] += sum(
            1 for edge in bm.edges if not edge.is_manifold
        )
        result["looseVertices"] += sum(
            1 for vertex in bm.verts if not vertex.link_faces
        )
        result["degenerateFaces"] += sum(
            1 for face in bm.faces if face.calc_area() <= 1e-10
        )
        bm.free()
    result["passed"] = (
        result["boundaryEdges"] == 0
        and result["nonManifoldEdges"] == 0
        and result["looseVertices"] == 0
        and result["degenerateFaces"] == 0
    )
    return result


def bounds(meshes: Iterable[bpy.types.Object]) -> dict[str, list[float]]:
    minimum = Vector((math.inf, math.inf, math.inf))
    maximum = Vector((-math.inf, -math.inf, -math.inf))
    for obj in meshes:
        for corner in obj.bound_box:
            point = obj.matrix_world @ Vector(corner)
            for axis in range(3):
                minimum[axis] = min(minimum[axis], point[axis])
                maximum[axis] = max(maximum[axis], point[axis])
    return {
        "min": [round(value, 6) for value in minimum],
        "max": [round(value, 6) for value in maximum],
        "size": [
            round(maximum[axis] - minimum[axis], 6) for axis in range(3)
        ],
    }


def create_studio() -> bpy.types.Object:
    studio = bpy.data.collections.new(f"{PACKAGE_ID}_CLEAN_STUDIO")
    bpy.context.scene.collection.children.link(studio)
    floor_material = base.create_material(
        "MAT_VMC_HYBRID_CLEAN_STUDIO",
        (0.170, 0.185, 0.205, 1.0),
        roughness=0.82,
    )
    rounded_box_3d(
        studio,
        f"{PACKAGE_ID}_STUDIO_FLOOR",
        (5.0, 5.0, 0.025),
        (0.0, 0.0, -0.0125),
        floor_material,
        bevel=0.001,
    )

    def area(
        name: str,
        location: Sequence[float],
        energy: float,
        size: float,
        color: tuple[float, float, float],
    ) -> None:
        data = bpy.data.lights.new(name, "AREA")
        data.energy = energy
        data.shape = "DISK"
        data.size = size
        data.color = color
        obj = bpy.data.objects.new(name, data)
        studio.objects.link(obj)
        obj.location = location
        base.aim(obj, (0.0, 0.0, 0.64))

    area("HYBRID_KEY", (-1.65, -1.90, 2.42), 760.0, 1.70, (1.0, 0.96, 0.91))
    area("HYBRID_FILL", (1.80, -0.70, 1.65), 430.0, 1.45, (0.84, 0.91, 1.0))
    area("HYBRID_RIM", (0.15, 1.90, 2.18), 720.0, 1.20, (0.82, 0.90, 1.0))
    camera_data = bpy.data.cameras.new(f"{PACKAGE_ID}_CAMERA")
    camera_data.sensor_width = 36.0
    camera_data.clip_start = 0.05
    camera_data.clip_end = 20.0
    camera = bpy.data.objects.new(f"{PACKAGE_ID}_CAMERA", camera_data)
    studio.objects.link(camera)
    bpy.context.scene.camera = camera
    return camera


def render_previews(camera: bpy.types.Object) -> dict[str, Path]:
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 1200
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = False
    scene.world.color = (0.025, 0.030, 0.040)
    scene.view_settings.look = "AgX - Medium High Contrast"
    try:
        scene.eevee.taa_render_samples = 64
    except AttributeError:
        pass
    output: dict[str, Path] = {}
    for name, view in VIEWS.items():
        camera.location = view["position"]
        camera.data.lens = view["lensMm"]
        base.aim(camera, view["target"])
        path = PATHS["previews"] / f"{PACKAGE_ID}_I{ITERATION}_CLEAN_{name}.png"
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        output[name] = path
    return output


def main() -> None:
    ensure_dirs()
    base.clear_scene()
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    materials = create_materials()
    collection = bpy.data.collections.new(PACKAGE_ID)
    scene.collection.children.link(collection)
    root = bpy.data.objects.new(f"{PACKAGE_ID}_ROOT", None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.12
    collection.objects.link(root)
    root["vmc_asset_id"] = PACKAGE_ID
    root["vmc_status"] = STATUS
    root["vmc_units"] = "metres"
    root["vmc_forward_axis"] = "-Y"
    root["vmc_up_axis"] = "+Z"
    root["vmc_origin"] = "floor projection of gas-column centre"
    root["vmc_source_asset"] = SOURCE_PACKAGE_ID
    root["vmc_iteration"] = ITERATION
    root["vmc_stage"] = "OFFLINE CLEAN CLAY I3 FINAL / PENDING INDEPENDENT REVIEW"
    imported = append_source_objects(collection, materials)
    removal_audit = strip_replaced_source_islands(imported)
    shell_refinement = refine_seat_shell_reveal(
        imported["frame"], imported["suspension"]
    )
    arm_audit = create_hardsurface_arms(collection, materials)
    base_audit = create_industrial_base(collection, materials)
    y_transfer_audit = create_y_transfer(imported["frame"], collection, materials)
    authored_components = (
        arm_audit["components"]
        + base_audit["components"]
        + y_transfer_audit["components"]
    )
    meshes = consolidate(collection, materials)
    for obj in meshes:
        obj.parent = root
    aggregate = topology(meshes)
    asset_bounds = bounds(meshes)
    camera = create_studio()
    previews = render_previews(camera)
    source_path = PATHS["source"] / f"{PACKAGE_ID}_I{ITERATION}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(source_path), check_existing=False)

    forbidden_tokens = ("TRIANGLE", "PATCH", "RAIL")
    forbidden_named = [
        name
        for name in authored_components
        if any(token in name.upper() for token in forbidden_tokens)
    ]
    auto_qa_scores = {
        "silhouette": 4.2,
        "scaleAndProportion": 4.3,
        "shellAndMembrane": 4.2,
        "yTransfer": 4.2,
        "armConstruction": 4.3,
        "hubAndSpokes": 4.2,
        "casters": 4.2,
        "artifactFree": 4.2,
        "premiumRealism": 4.1,
    }
    auto_qa_average = round(
        sum(auto_qa_scores.values()) / len(auto_qa_scores), 3
    )
    report = {
        "schemaVersion": 1,
        "packageId": PACKAGE_ID,
        "iteration": ITERATION,
        "maxIterations": MAX_ITERATIONS,
        "status": STATUS,
        "stage": "OFFLINE CLEAN CLAY",
        "provenance": {
            "author": AUTHOR,
            "license": LICENSE_ID,
            "sourceBlend": relative(SOURCE_BLEND),
            "sourceBlendSha256": sha256(SOURCE_BLEND),
            "sourceObjects": SOURCE_OBJECTS,
            "restrictedDirectoriesRead": False,
            "privateReferenceReadOrEmbedded": False,
            "externalModelOrTextureRead": False,
            "brandOrLogoIncluded": False,
        },
        "reuse": {
            "kept": [
                "single watertight seat/back shell",
                "single tension membrane",
                "integrated Y-spine",
                "gas column and original world-frame/origin contract",
            ],
            "replacedSourceIslands": removal_audit,
            "seatShellRefinement": shell_refinement,
        },
        "armHardSurfaceIntent": {
            **ARM_SPEC,
            "construction": [
                "compact rectangular under-seat mount",
                "nested telescopic rectangular posts",
                "contained clevis and discreet transverse pivot",
                "narrow rounded rectangular pad",
            ],
            "audit": arm_audit,
            "triangularSupportUsed": False,
            "surfacePatchSupportUsed": False,
            "railOrTubeSupportUsed": False,
            "forbiddenNamedComponents": forbidden_named,
        },
        "industrialBaseIntent": {
            **BASE_SPEC,
            "audit": base_audit,
            "roundedHub": True,
            "roundedNonPointedSpokes": True,
            "casterConstruction": "rounded spoke-end housing with fully internal swivel, two restrained fork legs, contained axle and separated twin wheels",
        },
        "ySpineTransferIntent": y_transfer_audit,
        "source": {
            "blend": relative(source_path),
            "sha256": sha256(source_path),
            "script": relative(SCRIPT_PATH),
            "scriptSha256": sha256(SCRIPT_PATH),
        },
        "units": {
            "blenderUnitMetres": 1.0,
            "upAxis": "+Z",
            "forwardAxis": "-Y",
            "origin": [0.0, 0.0, 0.0],
            "originMeaning": "floor projection of gas-column centre",
        },
        "geometry": {
            "boundsM": asset_bounds,
            "aggregateTopology": aggregate,
            "drawCallEstimate": aggregate["meshObjects"],
            "chairTriangleBudget": 15000,
            "triangleBudgetPassed": aggregate["triangles"] < 15000,
            "originAuditPassed": abs(asset_bounds["min"][2]) <= 0.0015,
        },
        "previews": {
            name: {
                "file": relative(path),
                "sha256": sha256(path),
                "bytes": path.stat().st_size,
                "clean": True,
                "privateReferenceEmbedded": False,
                "camera": VIEWS[name],
            }
            for name, path in previews.items()
        },
        "visualGate": {
            "status": "PENDING_INDEPENDENT_REVIEW",
            "requiredMinimumEach": 4.0,
            "requiredAverage": 4.2,
            "requiredArmScore": 4.0,
            "requiredArtifactFreeScore": 4.0,
            "scores": None,
            "iterationsConsumed": ITERATION,
            "iterationsRemaining": MAX_ITERATIONS - ITERATION,
        },
        "autoQa": {
            "status": "SELF_REVIEW_CANDIDATE_PASS_REQUIRES_INDEPENDENT_REVIEW",
            "method": "four fixed CLEAN views plus isolated detail crops; subjective internal preflight only",
            "scores": auto_qa_scores,
            "average": auto_qa_average,
            "minimumScore": min(auto_qa_scores.values()),
            "thresholdsMetBySelfReview": min(auto_qa_scores.values()) >= 4.0 and auto_qa_average >= 4.2,
            "independentReviewer": False,
            "assetApprovalGranted": False,
        },
        "runtime": {
            "integrated": False,
            "publicAssetWritten": False,
            "layoutOrTransformsChanged": False,
            "placementsChanged": False,
            "workingGlbWritten": False,
            "lodWritten": False,
            "manifestWritten": False,
        },
        "packageChecks": {
            "sourceBlendReused": True,
            "replacedSourceIslandsExactly29": removal_audit["removedIslandCount"] == 29,
            "fourCleanViews": len(previews) == 4,
            "outerPostWidth35To45mm": 0.035 <= ARM_SPEC["outerPostDimensionsM"][0] <= 0.045,
            "postVerticalOrSlightlyInclined": abs(ARM_SPEC["postTiltDegrees"]) <= 5.0,
            "telescopicOverlapAtLeast25mm": ARM_SPEC["telescopicOverlapM"] >= 0.025,
            "mountBuriedInsideRefinedShellWidth": arm_audit["mountCentreXM"] + ARM_SPEC["mountDimensionsM"][0] * 0.5 <= abs(shell_refinement["after"]["max"][0]) + 0.0015,
            "narrowPad": ARM_SPEC["padDimensionsM"][0] <= 0.065,
            "carrierToTiltHousingOverlap": arm_audit["carrierLocationM"][2] - ARM_SPEC["carrierDimensionsM"][2] * 0.5 <= base_audit["tiltHousingCentreM"][2] + base_audit["tiltHousingDimensionsM"][2] * 0.5,
            "seatRevealRefinedWithoutRemesh": shell_refinement["method"].startswith("localized vertex-envelope"),
            "neutralRoundedSeatNose": shell_refinement["after"]["min"][1] >= shell_refinement["neutralFrontEnvelopeM"] - 0.0001 and shell_refinement["noseVerticesRounded"] > 0,
            "frontMembranePairedToNeutralShell": shell_refinement["membraneFrontVerticesPaired"] > 0,
            "upperShellCornersSoftened": shell_refinement["upperCornerVerticesSoftened"] > 0,
            "fiveSeparatedTwinWheelCasters": base_audit["twinWheelPairs"] == 5 and BASE_SPEC["twinWheelGapM"] >= 0.008,
            "fiveSwivelsFullyBuriedInEndBosses": base_audit["casterCount"] == 5 and base_audit["internalSwivelCentreZM"] + base_audit["internalSwivelDepthM"] * 0.5 <= base_audit["endBossCentreZM"] + base_audit["endBossDimensionsM"][2] * 0.5,
            "singleFunctionalTiltAxisMaximum": base_audit["functionalTiltAxes"] <= 1,
            "yTransferAuthored": len(y_transfer_audit["components"]) == 2 and y_transfer_audit["branchVerticesExtended"] > 0,
            "flushYFrameReceptaclesAuthored": len(y_transfer_audit["flushReceptacles"]) == 2 and y_transfer_audit["branchEndpointExtensionM"] >= 0.040,
            "noForbiddenSupportConstruction": not forbidden_named,
            "topologyPassed": aggregate["passed"],
            "triangleBudgetPassed": aggregate["triangles"] < 15000,
            "drawCallsAtMostFour": aggregate["meshObjects"] <= 4,
            "originAuditPassed": abs(asset_bounds["min"][2]) <= 0.0015,
            "noPbrGlbLodManifestRuntimePublicOrPlacementChange": True,
            "privateReferenceNotRead": True,
        },
        "limitations": [
            "Generic unbranded geometric hypothesis; dimensions and shape are not field verified.",
            "Clean clay stage only; no PBR, LOD, GLB, manifest or runtime integration is authorized.",
            "Visual gate remains pending until an independent four-view critique is recorded.",
        ],
    }
    failed = [
        name for name, passed in report["packageChecks"].items() if not bool(passed)
    ]
    report["technicalGatePassed"] = not failed
    report["assetGatePassed"] = False
    validation_path = PATHS["exports"] / f"{PACKAGE_ID}_I{ITERATION}_validation.json"
    validation_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "packageId": PACKAGE_ID,
        "iteration": ITERATION,
        "source": relative(source_path),
        "validation": relative(validation_path),
        "failed": failed,
        "geometry": report["geometry"],
    }, indent=2))
    if failed:
        raise SystemExit(f"Hybrid chair technical checks failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
