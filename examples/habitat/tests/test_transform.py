"""Guardians of the transform engine."""

from src.everglades.models import Reading
from src.everglades.transform import great_consolidation, summarize


def test_consolidation_groups_stations():
    readings = [Reading("A1", 2.0), Reading("A2", 3.0), Reading("A1", 4.0)]
    aggregates = great_consolidation(readings)
    assert sorted(a.station for a in aggregates) == ["A1", "A2"]


def test_summarize_handles_empty():
    assert summarize([])["stations"] == 0
