"""Risk levels. The integer value is the score used for distance-weighted averages."""

from enum import IntEnum


class RiskLevel(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


UNKNOWN = "UNKNOWN"
"""Label for miles or checkpoints with no forecast (ETA beyond the forecast horizon)."""

LEVEL_KEYS: tuple[str, ...] = tuple(level.name for level in RiskLevel) + (UNKNOWN,)
