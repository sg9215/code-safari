"""Shared dataclasses for the Everglades pipeline."""

from dataclasses import dataclass, field


@dataclass
class Reading:
    """One sensor beacon, normalized."""

    station: str
    level: float
    celsius: float = 20.0

    def is_plausible(self) -> bool:
        """True when the reading could physically occur."""
        return -1.0 <= self.level <= 12.0


@dataclass
class Aggregate:
    """A rolled-up window over many readings."""

    station: str
    mean_level: float
    samples: int = 0
    flags: list[str] = field(default_factory=list)

    def storm_flag(self) -> bool:
        """True when the mean is above the storm threshold."""
        return self.mean_level > 8.5
