"""Move archival beacons between storage seasons."""

from src.everglades.ingest import read_beacons


def season_of(timestamp: str) -> str:
    """Return the storage season for an ISO timestamp."""
    year, month = timestamp[:4], int(timestamp[5:7])
    half = "early" if month <= 6 else "late"
    return f"{year}-{half}"


def plan_moves(records: list[tuple[str, str]], target_season: str) -> list[str]:
    """Plan which archives must move to reach the target season."""
    moves = []
    for name, timestamp in records:
        if season_of(timestamp) != target_season:
            moves.append(name)
    return moves
