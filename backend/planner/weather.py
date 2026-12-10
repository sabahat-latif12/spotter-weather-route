"""Hourly forecasts from Open-Meteo.

Open-Meteo's free plan allows 600 locations a minute, and three long routes with a checkpoint
every 10 miles can need more than that. Checkpoints close together have the same weather anyway,
so we put them all on a grid and ask once per grid square. The grid gets coarser on longer trips.
The heatmap uses the same squares, so it costs almost nothing extra.
"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import numpy as np
import requests
from django.conf import settings
from django.core.cache import cache

from .checkpoints import FINEST_SPACING_MILES
from .errors import ServiceBusy, ServiceDown, TripError

GRID_SIZES = (0.1, 0.15, 0.2, 0.3, 0.4, 0.6, 0.8, 1.0)  # degrees; 0.1 is about 7 miles
MAX_ROUTE_SQUARES = 220
MAX_SIDE_SQUARES = 60  # just off the routes, to give the heatmap some width
SIDE_MILES = 25

FORECAST_DAYS = 15
LOCATIONS_PER_CALL = 100
CACHE_SECONDS = 60 * 30


@dataclass(frozen=True)
class Weather:
    wind: float  # mph
    rain: float  # inches per hour
    snow: float  # inches per hour


@dataclass(frozen=True)
class Forecast:
    """The hourly forecast for one grid square."""

    first_hour: int  # unix time
    wind: np.ndarray
    rain: np.ndarray
    snow: np.ndarray
    timezone: str

    def at(self, unix_time):
        hours = (unix_time - self.first_hour) / 3600
        # Wind is a reading taken on the hour, so use the nearest one. Rain and snow are the total
        # for the hour that ends at each timestamp, so use the hour we are in.
        nearest, ending = int(hours + 0.5), int(np.ceil(hours))
        if hours < 0 or max(nearest, ending) >= len(self.wind):
            raise TripError("The forecast doesn't reach that far ahead. Please leave sooner.")
        values = self.wind[nearest], self.rain[ending], self.snow[ending]
        if np.isnan(values).any():
            raise ServiceDown("The weather service has a gap in its forecast. Please try again later.")
        return Weather(*(float(v) for v in values))


class Grid:
    """Groups nearby points into squares. A square is a (row, column) pair."""

    def __init__(self, size):
        self.size = size

    def square(self, lat, lon):
        return round(lat / self.size), round(lon / self.size)

    def center(self, square):
        return round(square[0] * self.size, 3), round(square[1] * self.size, 3)

    def squares(self, points):
        """points: [[lon, lat], ...]"""
        return {self.square(lat, lon) for lon, lat in points}


def choose_squares(routes):
    """The finest grid that stays within budget, and the squares to get forecasts for."""
    points = [p for route in routes for p in _checkpoint_positions(route)]
    for size in GRID_SIZES:
        grid = Grid(size)
        squares = grid.squares(points)
        if len(squares) <= MAX_ROUTE_SQUARES:
            break
    return grid, squares | _side_squares(grid, routes)


def get_forecasts(grid, squares, first_day, last_day):
    """{square: Forecast} covering first_day to last_day, dates in each square's own time zone."""
    keys = {s: "weather:{}:{}:{}:{}".format(*grid.center(s), first_day, last_day) for s in squares}
    saved = cache.get_many(keys.values())
    missing = [s for s in squares if keys[s] not in saved]

    def fetch(batch):
        new = dict(zip(batch, _fetch([grid.center(s) for s in batch], first_day, last_day)))
        # Saved straight away, so if another batch hits the rate limit, trying again needs fewer calls.
        cache.set_many({keys[s]: f for s, f in new.items()}, CACHE_SECONDS)
        return new

    batches = [missing[i : i + LOCATIONS_PER_CALL] for i in range(0, len(missing), LOCATIONS_PER_CALL)]
    forecasts = {s: saved[keys[s]] for s in squares if keys[s] in saved}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for new in pool.map(fetch, batches):
            forecasts.update(new)
    return forecasts


def forecast_window(departure_day, longest_hours):
    """First and last day to ask for. A day is added at each end to cover time zones."""
    last_available = datetime.now(timezone.utc).date() + timedelta(days=FORECAST_DAYS)
    last_needed = departure_day + timedelta(days=int(longest_hours // 24) + 2)
    return departure_day - timedelta(days=1), min(last_needed, last_available)


def _checkpoint_positions(route):
    marks = np.arange(0, route.distance_miles, FINEST_SPACING_MILES)
    return [route.position_at(m) for m in [*marks, route.distance_miles]]


def _side_squares(grid, routes):
    total = sum(r.distance_miles for r in routes)
    spacing = max(SIDE_MILES, 2 * total / MAX_SIDE_SQUARES)  # two sides
    squares = set()
    for route in routes:
        line = route.sample(spacing)
        squash = np.column_stack([np.cos(np.radians(line[:, 1])), np.ones(len(line))])
        ahead = np.gradient(line * squash, axis=0)
        ahead /= np.linalg.norm(ahead, axis=1, keepdims=True) + 1e-12
        sideways = np.column_stack([-ahead[:, 1], ahead[:, 0]]) * (SIDE_MILES / 69) / squash
        squares |= grid.squares(line + sideways) | grid.squares(line - sideways)
    return squares


def _fetch(centers, first_day, last_day):
    params = {
        "latitude": ",".join(str(lat) for lat, _ in centers),
        "longitude": ",".join(str(lon) for _, lon in centers),
        "hourly": "wind_speed_10m,rain,showers,snowfall",
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timeformat": "unixtime",
        "timezone": "auto",
        "start_date": first_day.isoformat(),
        "end_date": last_day.isoformat(),
    }
    try:
        response = requests.get(settings.OPEN_METEO_URL, params=params, timeout=settings.SERVICE_TIMEOUT_SECONDS)
        body = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise ServiceDown("The weather service is not responding. Please try again.") from exc
    if response.status_code == 429:
        raise ServiceBusy("The free weather service is busy. Please wait a minute and try again.")
    if response.status_code != 200:
        raise ServiceDown(f"The weather service returned an error: {body.get('reason', 'unknown error')}")
    return [_to_forecast(place) for place in (body if isinstance(body, list) else [body])]


def _to_forecast(place):
    hourly = {name: np.array(values, dtype=float) for name, values in place["hourly"].items() if name != "time"}
    return Forecast(
        first_hour=place["hourly"]["time"][0],
        wind=hourly["wind_speed_10m"],
        rain=hourly["rain"] + hourly["showers"],
        snow=hourly["snowfall"],
        timezone=place["timezone"],
    )
