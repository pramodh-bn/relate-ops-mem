"""Detector configuration (frozen PREREG defaults, recorded in every result)."""

from __future__ import annotations

from dataclasses import dataclass

DETECTOR_VERSION = "opsmem-detector-m2-0.1.0"

N_MIN_DEFAULT = 20
FRESHNESS_SECONDS_DEFAULT = 60


class ConfigError(ValueError):
    """Invalid detector configuration."""


@dataclass(frozen=True)
class DetectorConfig:
    n_min: int = N_MIN_DEFAULT
    freshness_seconds: int | float = FRESHNESS_SECONDS_DEFAULT

    def __post_init__(self) -> None:
        if isinstance(self.n_min, bool) or not isinstance(self.n_min, int):
            raise ConfigError(f"n_min must be an integer, got {self.n_min!r}")
        if self.n_min < 1:
            raise ConfigError(f"n_min must be >= 1, got {self.n_min}")
        fs = self.freshness_seconds
        if isinstance(fs, bool) or not isinstance(fs, (int, float)):
            raise ConfigError(f"freshness_seconds must be a number, got {fs!r}")
        if fs != fs or fs < 0 or fs == float("inf"):
            raise ConfigError(f"freshness_seconds must be finite and >= 0, got {fs!r}")

    def to_dict(self) -> dict:
        return {"n_min": self.n_min, "freshness_seconds": self.freshness_seconds}
