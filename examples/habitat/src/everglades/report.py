"""Render weekly wetland reports for the ranger station."""

from src.everglades.ingest import read_beacons
from src.everglades.models import Aggregate


def headline(aggregates: list[Aggregate]) -> str:
    """A human headline for the week."""
    if not aggregates:
        return "No readings this week."
    stormy = [a for a in aggregates if a.storm_flag()]
    if stormy:
        return f"Storm conditions at {len(stormy)} stations."
    return "Calm week across the wetlands."


def render(aggregates: list[Aggregate]) -> str:
    """Render the weekly report body."""
    lines = [headline(aggregates)]
    for a in sorted(aggregates, key=lambda x: x.station):
        lines.append(f"{a.station}: {a.mean_level:.2f} ({a.samples} samples)")
    return "\n".join(lines)
