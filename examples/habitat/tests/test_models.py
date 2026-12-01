"""Guardians of the models."""

from src.everglades.models import Aggregate, Reading


def test_reading_plausibility():
    assert Reading("A1", 3.0).is_plausible()
    assert not Reading("A1", 30.0).is_plausible()


def test_aggregate_storm_flag():
    assert Aggregate("A1", 9.4).storm_flag()
    assert not Aggregate("A1", 2.0).storm_flag()
