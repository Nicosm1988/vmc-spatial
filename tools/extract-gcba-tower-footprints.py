#!/usr/bin/env python3
"""Extract and reproject the two GCBA Tejido Urbano tower features.

The complete official archive is intentionally never copied into the repository.
This script reads the ZIP in-place, selects exactly two shapefile records, converts
their EPSG:4326 coordinates to EPSG:32721 and writes one deterministic, compact
GeoJSON extract suitable for the offline Blender build.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import BinaryIO
from zipfile import ZipFile


SOURCE_URL = (
    "https://cdn.buenosaires.gob.ar/datosabiertos/datasets/"
    "secretaria-de-desarrollo-urbano/tejido-urbano/tejido.zip"
)
DATASET_URL = "https://data.buenosaires.gob.ar/es/dataset/tejido-urbano"
LICENSE_URL = "https://creativecommons.org/licenses/by/2.5/ar/"
EXPECTED_SOURCE_SHA256 = "236b942949f38be196af2d48c8e8c2666504238e8135b74a8f4f0a89d92acbd2"
TARGETS = {
    1_841_514: {"smp": "98-005L-001", "height_m": Decimal("142.6")},
    1_841_515: {"smp": "98-005L-002", "height_m": Decimal("159.5")},
}
EXPECTED_SOURCE_BBOX = (
    -58.362554675211676,
    -34.60566705963381,
    -58.36191379942059,
    -34.60525721510265,
)

# WGS 84 / UTM zone 21S (EPSG:32721).
WGS84_A = 6_378_137.0
WGS84_F = 1.0 / 298.257223563
UTM_SCALE = 0.9996
UTM_CENTRAL_MERIDIAN_RAD = math.radians(-57.0)


@dataclass(frozen=True)
class DbfField:
    name: str
    type_code: str
    offset: int
    length: int
    decimals: int


@dataclass(frozen=True)
class SourceRecord:
    record_index: int
    properties: dict[str, str]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(1_048_576):
            digest.update(chunk)
    return digest.hexdigest()


def decode_dbf(raw: bytes) -> str:
    value = raw.rstrip(b"\x00 ")
    if not value:
        return ""
    try:
        return value.decode("utf-8")
    except UnicodeDecodeError:
        return value.decode("cp1252")


def read_dbf_fields(source: BinaryIO) -> tuple[int, int, int, list[DbfField]]:
    header = source.read(32)
    if len(header) != 32:
        raise ValueError("The DBF header is truncated")
    _, _, _, _, record_count, header_length, record_length = struct.unpack(
        "<BBBBIHH20x", header
    )

    fields: list[DbfField] = []
    offset = 1  # deletion marker
    while True:
        descriptor = source.read(32)
        if not descriptor:
            raise ValueError("The DBF field list is truncated")
        if descriptor[0] == 0x0D:
            break
        name = descriptor[:11].split(b"\x00", 1)[0].decode("ascii")
        length = descriptor[16]
        fields.append(
            DbfField(
                name=name,
                type_code=chr(descriptor[11]),
                offset=offset,
                length=length,
                decimals=descriptor[17],
            )
        )
        offset += length
    return record_count, header_length, record_length, fields


def read_source_records(archive: ZipFile) -> dict[int, SourceRecord]:
    selected: dict[int, SourceRecord] = {}
    with archive.open("tejido/tejido.dbf") as source:
        record_count, header_length, record_length, fields = read_dbf_fields(source)
        source.seek(header_length)
        id_field = next(field for field in fields if field.name.lower() == "id")

        for record_index in range(record_count):
            record = source.read(record_length)
            if len(record) != record_length:
                raise ValueError(f"The DBF ended at record {record_index:,}")
            if record[0:1] == b"*":
                continue
            raw_id = decode_dbf(
                record[id_field.offset : id_field.offset + id_field.length]
            )
            if not raw_id or int(raw_id) not in TARGETS:
                continue
            properties = {
                field.name: decode_dbf(
                    record[field.offset : field.offset + field.length]
                )
                for field in fields
            }
            selected[int(raw_id)] = SourceRecord(record_index, properties)

    if set(selected) != set(TARGETS):
        raise ValueError(
            f"Expected source IDs {sorted(TARGETS)}, found {sorted(selected)}"
        )
    return selected


def parse_polygon_record(content: bytes) -> list[list[tuple[float, float]]]:
    shape_type = struct.unpack_from("<i", content, 0)[0]
    if shape_type != 5:
        raise ValueError(f"Expected Polygon shapefile records, received type {shape_type}")
    _, _, _, _, part_count, point_count = struct.unpack_from("<4d2i", content, 4)
    part_starts = list(struct.unpack_from(f"<{part_count}i", content, 44))
    point_offset = 44 + 4 * part_count
    points = [
        struct.unpack_from("<2d", content, point_offset + point_index * 16)
        for point_index in range(point_count)
    ]
    rings: list[list[tuple[float, float]]] = []
    for part_index, start in enumerate(part_starts):
        end = part_starts[part_index + 1] if part_index + 1 < part_count else point_count
        ring = points[start:end]
        if len(ring) < 4 or ring[0] != ring[-1]:
            raise ValueError("Every selected footprint must be a closed polygon ring")
        rings.append(ring)
    return rings


def read_source_geometry(
    archive: ZipFile, records: dict[int, SourceRecord]
) -> dict[int, list[list[tuple[float, float]]]]:
    shape_index = archive.read("tejido/tejido.shx")
    if struct.unpack_from("<i", shape_index, 32)[0] != 5:
        raise ValueError("The Tejido Urbano shapefile is no longer a Polygon layer")

    locations: list[tuple[int, int, int]] = []
    for feature_id, record in records.items():
        entry_offset = 100 + record.record_index * 8
        offset_words, length_words = struct.unpack_from(">2i", shape_index, entry_offset)
        locations.append((offset_words * 2, length_words * 2, feature_id))

    geometry: dict[int, list[list[tuple[float, float]]]] = {}
    with archive.open("tejido/tejido.shp") as source:
        for byte_offset, byte_length, feature_id in sorted(locations):
            source.seek(byte_offset)
            record_header = source.read(8)
            _, content_words = struct.unpack(">2i", record_header)
            if content_words * 2 != byte_length:
                raise ValueError(f"SHX/SHP length mismatch for source ID {feature_id}")
            geometry[feature_id] = parse_polygon_record(source.read(byte_length))
    return geometry


def lonlat_to_epsg32721(longitude: float, latitude: float) -> tuple[float, float]:
    eccentricity_squared = WGS84_F * (2.0 - WGS84_F)
    second_eccentricity_squared = eccentricity_squared / (1.0 - eccentricity_squared)
    latitude_rad = math.radians(latitude)
    longitude_rad = math.radians(longitude)
    sine = math.sin(latitude_rad)
    cosine = math.cos(latitude_rad)
    tangent = math.tan(latitude_rad)
    radius = WGS84_A / math.sqrt(1.0 - eccentricity_squared * sine * sine)
    t = tangent * tangent
    c = second_eccentricity_squared * cosine * cosine
    a = cosine * (longitude_rad - UTM_CENTRAL_MERIDIAN_RAD)
    meridional_arc = WGS84_A * (
        (1 - eccentricity_squared / 4 - 3 * eccentricity_squared**2 / 64 - 5 * eccentricity_squared**3 / 256)
        * latitude_rad
        - (3 * eccentricity_squared / 8 + 3 * eccentricity_squared**2 / 32 + 45 * eccentricity_squared**3 / 1024)
        * math.sin(2 * latitude_rad)
        + (15 * eccentricity_squared**2 / 256 + 45 * eccentricity_squared**3 / 1024)
        * math.sin(4 * latitude_rad)
        - (35 * eccentricity_squared**3 / 3072) * math.sin(6 * latitude_rad)
    )
    easting = 500_000.0 + UTM_SCALE * radius * (
        a
        + (1 - t + c) * a**3 / 6
        + (5 - 18 * t + t * t + 72 * c - 58 * second_eccentricity_squared)
        * a**5
        / 120
    )
    northing = UTM_SCALE * (
        meridional_arc
        + radius
        * tangent
        * (
            a * a / 2
            + (5 - t + 9 * c + 4 * c * c) * a**4 / 24
            + (61 - 58 * t + t * t + 600 * c - 330 * second_eccentricity_squared)
            * a**6
            / 720
        )
    ) + 10_000_000.0
    return easting, northing


def rounded_coordinate(value: float) -> float:
    return round(value, 6)


def validate_source(
    records: dict[int, SourceRecord],
    geometry: dict[int, list[list[tuple[float, float]]]],
) -> None:
    all_points: list[tuple[float, float]] = []
    for feature_id, expected in TARGETS.items():
        source_properties = records[feature_id].properties
        if source_properties["smp"] != expected["smp"]:
            raise ValueError(f"Unexpected SMP for source ID {feature_id}")
        if abs(Decimal(source_properties["altura"]) - expected["height_m"]) > Decimal(
            "0.000000001"
        ):
            raise ValueError(f"Unexpected official height for source ID {feature_id}")
        rings = geometry[feature_id]
        if len(rings) != 1:
            raise ValueError(
                f"Source ID {feature_id} changed from one footprint ring to {len(rings)}"
            )
        all_points.extend(rings[0])

    actual_bbox = (
        min(point[0] for point in all_points),
        min(point[1] for point in all_points),
        max(point[0] for point in all_points),
        max(point[1] for point in all_points),
    )
    if any(abs(actual - expected) > 1e-10 for actual, expected in zip(actual_bbox, EXPECTED_SOURCE_BBOX)):
        raise ValueError(f"Unexpected source bbox: {actual_bbox!r}")


def build_extract(
    archive_hash: str,
    records: dict[int, SourceRecord],
    geometry: dict[int, list[list[tuple[float, float]]]],
) -> dict[str, object]:
    projected: dict[int, list[list[tuple[float, float]]]] = {}
    all_projected: list[tuple[float, float]] = []
    for feature_id in sorted(TARGETS):
        projected[feature_id] = []
        for ring in geometry[feature_id]:
            projected_ring = [lonlat_to_epsg32721(*coordinate) for coordinate in ring]
            projected[feature_id].append(projected_ring)
            all_projected.extend(projected_ring)

    projected_bbox = (
        min(point[0] for point in all_projected),
        min(point[1] for point in all_projected),
        max(point[0] for point in all_projected),
        max(point[1] for point in all_projected),
    )
    local_origin = (
        (projected_bbox[0] + projected_bbox[2]) / 2,
        (projected_bbox[1] + projected_bbox[3]) / 2,
    )

    features: list[dict[str, object]] = []
    for feature_id in sorted(TARGETS):
        source_properties = records[feature_id].properties
        rings = [
            [[rounded_coordinate(x), rounded_coordinate(y)] for x, y in ring]
            for ring in projected[feature_id]
        ]
        features.append(
            {
                "type": "Feature",
                "id": feature_id,
                "properties": {
                    "id": feature_id,
                    "smp": source_properties["smp"],
                    "height_m": float(TARGETS[feature_id]["height_m"]),
                    "source_origin": source_properties["origen"],
                    "source_type": source_properties["tipo"],
                    "source_department": source_properties["fuente"],
                    "classification": "GCBA SOURCE + DEMO / NO VERIFICADO ADAPTATION",
                },
                "geometry": {"type": "Polygon", "coordinates": rings},
            }
        )

    return {
        "type": "FeatureCollection",
        "name": "GCBA_Tejido_Urbano_Torre_Extract_EPSG32721",
        "crs": {"type": "name", "properties": {"name": "EPSG:32721"}},
        "bbox": [rounded_coordinate(value) for value in projected_bbox],
        "source_bbox_epsg4326": [
            rounded_coordinate(value) for value in EXPECTED_SOURCE_BBOX
        ],
        "vmc_local_origin": {
            "easting_m": rounded_coordinate(local_origin[0]),
            "northing_m": rounded_coordinate(local_origin[1]),
            "up_axis": "Z",
            "unit": "meter",
        },
        "attribution": (
            "Geometría base de huella y altura derivada de ‘Tejido Urbano’, "
            "DG Antropología Urbana · Subsecretaría de Planeamiento · Ministerio "
            "de Infraestructura, Gobierno de la Ciudad Autónoma de Buenos Aires, "
            "CC BY 2.5 AR. Recortada y reproyectada por VMC Spatial. Sin respaldo "
            "ni aprobación de GCBA."
        ),
        "source": {
            "dataset_title": "Tejido Urbano",
            "dataset_url": DATASET_URL,
            "resource_url": SOURCE_URL,
            "resource_sha256": archive_hash,
            "source_crs": "EPSG:4326",
            "target_crs": "EPSG:32721",
            "license": "CC-BY-2.5-AR",
            "license_url": LICENSE_URL,
            "responsible_party": (
                "DG Antropología Urbana · Subsecretaría de Planeamiento · "
                "Ministerio de Infraestructura · GCBA"
            ),
            "changes": [
                "Selected source feature IDs 1841514 and 1841515 only.",
                "Reprojected WGS 84 coordinates to WGS 84 / UTM zone 21S.",
                "Rounded projected coordinates to six decimal places.",
            ],
        },
        "features": features,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("source_zip", type=Path)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(
            "references/public/gcba/"
            "tejido-urbano-torre-extract-epsg32721.geojson"
        ),
    )
    parser.add_argument(
        "--allow-source-update",
        action="store_true",
        help="Permit a reviewed archive hash update; entity invariants still apply.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    archive_hash = sha256(args.source_zip)
    if archive_hash != EXPECTED_SOURCE_SHA256 and not args.allow_source_update:
        raise ValueError(
            "The official archive hash changed. Review the source before extracting: "
            f"expected {EXPECTED_SOURCE_SHA256}, received {archive_hash}"
        )

    with ZipFile(args.source_zip) as archive:
        records = read_source_records(archive)
        geometry = read_source_geometry(archive, records)
    validate_source(records, geometry)
    extract = build_extract(archive_hash, records, geometry)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    encoded = (json.dumps(extract, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode(
        "utf-8"
    )
    args.output.write_bytes(encoded)
    print(f"Wrote {args.output} ({len(encoded)} bytes)")
    print(f"extract sha256={hashlib.sha256(encoded).hexdigest()}")


if __name__ == "__main__":
    main()
