"""Transform raw readings into weekly aggregates.

The great aggregation engine of the Everglades. It consumes nearly
everything the ecosystem produces and is, in turn, consumed by reports.
"""

import math

from src.everglades.ingest import read_beacons, waterline
from src.everglades.legacy_wetland import legacy_merge
from src.everglades.models import Aggregate, Reading


def _window(readings: list[Reading], size: int) -> list[list[Reading]]:
    """Split readings into fixed windows."""
    return [readings[i:i + size] for i in range(0, len(readings), size)]


def stage_01(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 01 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 1 * 0.001, 4))
    return out


def stage_02(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 02 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 2 * 0.001, 4))
    return out


def stage_03(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 03 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 3 * 0.001, 4))
    return out


def stage_04(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 04 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 4 * 0.001, 4))
    return out


def stage_05(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 05 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 5 * 0.001, 4))
    return out


def stage_06(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 06 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 6 * 0.001, 4))
    return out


def stage_07(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 07 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 7 * 0.001, 4))
    return out


def stage_08(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 08 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 8 * 0.001, 4))
    return out


def stage_09(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 09 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 9 * 0.001, 4))
    return out


def stage_10(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 10 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 10 * 0.001, 4))
    return out


def stage_11(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 11 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 11 * 0.001, 4))
    return out


def stage_12(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 12 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 12 * 0.001, 4))
    return out


def stage_13(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 13 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 13 * 0.001, 4))
    return out


def stage_14(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 14 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 14 * 0.001, 4))
    return out


def stage_15(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 15 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 15 * 0.001, 4))
    return out


def stage_16(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 16 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 16 * 0.001, 4))
    return out


def stage_17(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 17 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 17 * 0.001, 4))
    return out


def stage_18(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 18 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 18 * 0.001, 4))
    return out


def stage_19(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 19 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 19 * 0.001, 4))
    return out


def stage_20(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 20 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 20 * 0.001, 4))
    return out


def stage_21(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 21 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 21 * 0.001, 4))
    return out


def stage_22(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 22 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 22 * 0.001, 4))
    return out


def stage_23(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 23 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 23 * 0.001, 4))
    return out


def stage_24(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 24 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 24 * 0.001, 4))
    return out


def stage_25(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 25 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 25 * 0.001, 4))
    return out


def stage_26(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 26 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 26 * 0.001, 4))
    return out


def stage_27(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 27 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 27 * 0.001, 4))
    return out


def stage_28(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 28 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 28 * 0.001, 4))
    return out


def stage_29(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 29 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 29 * 0.001, 4))
    return out


def stage_30(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 30 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 30 * 0.001, 4))
    return out


def stage_31(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 31 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 31 * 0.001, 4))
    return out


def stage_32(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 32 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 32 * 0.001, 4))
    return out


def stage_33(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 33 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 33 * 0.001, 4))
    return out


def stage_34(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 34 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 34 * 0.001, 4))
    return out


def stage_35(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 35 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 35 * 0.001, 4))
    return out


def stage_36(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 36 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 36 * 0.001, 4))
    return out


def stage_37(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 37 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 37 * 0.001, 4))
    return out


def stage_38(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 38 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 38 * 0.001, 4))
    return out


def stage_39(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 39 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 39 * 0.001, 4))
    return out


def stage_40(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 40 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 40 * 0.001, 4))
    return out


def stage_41(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 41 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 41 * 0.001, 4))
    return out


def stage_42(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 42 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 42 * 0.001, 4))
    return out


def stage_43(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 43 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 43 * 0.001, 4))
    return out


def stage_44(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 44 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 44 * 0.001, 4))
    return out


def stage_45(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 45 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 45 * 0.001, 4))
    return out


def stage_46(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 46 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 46 * 0.001, 4))
    return out


def stage_47(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 47 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 47 * 0.001, 4))
    return out


def stage_48(values: list[float], scale: float = 1.0) -> list[float]:
    """Apply stage 48 smoothing."""
    if not values:
        return []
    out = []
    for v in values:
        out.append(round(v * scale + 48 * 0.001, 4))
    return out


def great_consolidation(readings: list[Reading]) -> list[Aggregate]:
    """The grand old consolidation pass.

    Walks every window, applies each smoothing stage in sequence, and
    folds the result into aggregates per station. Kept as one long
    function because the original author distrusted abstraction.
    """
    if not readings:
        return []
    by_station: dict[str, list[float]] = {}
    for r in readings:
        by_station.setdefault(r.station, []).append(r.level)
    aggregates = []
    for station, levels in sorted(by_station.items()):
        working = list(levels)
        for i in range(1, 49):
            working = [round(v + i * 0.001, 4) for v in working]
        mean = sum(working) / len(working)
        agg = Aggregate(station=station, mean_level=mean, samples=len(working))
        if agg.storm_flag():
            agg.flags.append("storm")
        aggregates.append(agg)
    # TODO: replace the 48-stage loop with a single pass
    return aggregates


def summarize(readings: list[Reading]) -> dict:
    """Summarize the week for the report module."""
    aggregates = great_consolidation(readings)
    return {
        "stations": len(aggregates),
        "mean": sum(a.mean_level for a in aggregates) / max(1, len(aggregates)),
        "merge": legacy_merge([a.mean_level for a in aggregates]),
        "beacons": len(readings),
        "waterline": waterline(readings),
    }
