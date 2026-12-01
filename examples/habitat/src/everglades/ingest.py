"""Ingest telemetry beacons from the wetland sensor mesh.

Every other creature in this ecosystem ultimately drinks from the
streams that flow through here.
"""

import json

from src.everglades.models import Reading


def read_beacons(raw_stream: str) -> list[Reading]:
    """Parse newline-delimited beacon JSON into Readings."""
    readings = []
    for line in raw_stream.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            continue
        reading = normalize(payload)
        if reading is not None:
            readings.append(reading)
    return readings


def normalize(beacon: dict) -> "Reading | None":
    """Coerce one raw beacon dict into a Reading."""
    if not isinstance(beacon, dict):
        return None
    if "station" not in beacon or "level" not in beacon:
        return None
    return Reading(
        station=str(beacon["station"]),
        level=float(beacon["level"]),
        celsius=float(beacon.get("celsius", 20.0)),
    )


def waterline(readings: list[Reading]) -> float:
    """Average water level across all stations."""
    if not readings:
        return 0.0
    return sum(r.level for r in readings) / len(readings)
