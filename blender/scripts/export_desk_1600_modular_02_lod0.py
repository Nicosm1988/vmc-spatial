#!/usr/bin/env python3
"""Export the independently reviewed desk source as an offline LOD0 GLB.

The script is intentionally a post-gate step.  It hash-guards the reviewed
Blender source, exports only the semantic asset collection and never writes to
public/ or runtime source.

Run from the repository root:

    blender --background --factory-startup \
      --python blender/scripts/export_desk_1600_modular_02_lod0.py
"""

from __future__ import annotations

import hashlib
import importlib.util
from pathlib import Path

import bpy


SCRIPT_PATH = Path(__file__).resolve()
REPO_ROOT = SCRIPT_PATH.parents[2]
SOURCE_PATH = REPO_ROOT / "blender/source/VMC_DESK_1600_MODULAR_02_I1.blend"
OUTPUT_PATH = REPO_ROOT / "blender/exports/VMC_DESK_1600_MODULAR_02_LOD0.working.glb"
REVIEWED_SOURCE_SHA256 = "aa3f52d2919dcacb7601ad6d496dcbc423f707ef476fcb02b45391128c74b307"
COLLECTION_NAME = "VMC_DESK_1600_MODULAR_02"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


if sha256(SOURCE_PATH) != REVIEWED_SOURCE_SHA256:
    raise RuntimeError("Reviewed desk source changed; repeat the independent visual gate")

base_path = REPO_ROOT / "blender/scripts/generate_workstation_modular.py"
spec = importlib.util.spec_from_file_location("vmc_workstation_base", base_path)
if spec is None or spec.loader is None:
    raise RuntimeError(f"Unable to load export harness: {base_path}")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)

bpy.ops.wm.open_mainfile(filepath=str(SOURCE_PATH))
collection = bpy.data.collections.get(COLLECTION_NAME)
if collection is None:
    raise RuntimeError(f"Missing semantic collection: {COLLECTION_NAME}")

OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
# Export by explicit collection name.  Selection export is intentionally not
# used here: Blender's saved review file preserves a partial selection state
# and would silently omit three of the seven semantic material batches.
bpy.ops.export_scene.gltf(
    filepath=str(OUTPUT_PATH),
    check_existing=False,
    export_format="GLB",
    collection=COLLECTION_NAME,
    use_selection=False,
    export_apply=True,
    export_yup=True,
    export_texcoords=True,
    export_normals=True,
    export_tangents=False,
    export_materials="EXPORT",
    export_extras=True,
    export_cameras=False,
    export_lights=False,
    export_animations=False,
    export_shared_accessors=True,
    export_meshopt_compression_enable=True,
    export_meshopt_extension="EXT_meshopt_compression",
    export_copyright="Original VMC Spatial Studio asset; DEMO / NO VERIFICADO",
)
print(
    {
        "source": SOURCE_PATH.relative_to(REPO_ROOT).as_posix(),
        "sourceSha256": REVIEWED_SOURCE_SHA256,
        "output": OUTPUT_PATH.relative_to(REPO_ROOT).as_posix(),
        "outputSha256": sha256(OUTPUT_PATH),
    }
)
