"""The risk rules from the brief. No I/O here, so every threshold is easy to test."""

from enum import IntEnum


class Risk(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4

    @property
    def label(self):
        return self.name.replace("_", " ").title()


# Where Moderate, High, Severe and No Travel begin.
THRESHOLDS = {
    "wind": (25, 35, 45, 55),  # mph
    "rain": (0.10, 0.25, 0.50, 1.00),  # inches per hour
    "snow": (0.5, 1.0, 2.0, 3.0),  # inches per hour
}

SEVERE_WIND_LOAD_LB = 30_000
HIGH_WIND_LOAD_LB = 40_000


def wind_risk(mph, load_lb):
    risk = _classify(mph, THRESHOLDS["wind"])
    if risk == Risk.SEVERE and load_lb > SEVERE_WIND_LOAD_LB:
        return Risk.NO_TRAVEL
    if risk == Risk.HIGH and load_lb > HIGH_WIND_LOAD_LB:
        return Risk.SEVERE
    return risk


def rain_risk(inches_per_hour):
    return _classify(inches_per_hour, THRESHOLDS["rain"], top_is_inclusive=False)


def snow_risk(inches_per_hour):
    return _classify(inches_per_hour, THRESHOLDS["snow"], top_is_inclusive=False)


def assess(weather, load_lb):
    """The overall risk, and which condition caused it (None when everything is Low)."""
    risks = {
        "wind": wind_risk(weather.wind, load_lb),
        "rain": rain_risk(weather.rain),
        "snow": snow_risk(weather.snow),
    }
    cause = max(risks, key=risks.get)
    return risks[cause], (cause if risks[cause] > Risk.LOW else None)


def _classify(value, thresholds, top_is_inclusive=True):
    """Each level starts exactly at its threshold (25 mph is Moderate, 24.9 is Low).

    The one exception: the brief says No Travel is wind "≥55" but rain ">1.00" and snow ">3.0".
    """
    *lower, top = thresholds
    if value > top or (top_is_inclusive and value == top):
        return Risk.NO_TRAVEL
    return Risk(sum(value >= t for t in lower))
