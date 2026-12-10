"""Get three different driving routes from OSRM.

OSRM usually returns only one or two. When it does, we ask again with a point to the side of the
main route that the truck has to pass through, and keep the result if it is a sensible,
genuinely different way to go.
"""

from dataclasses import dataclass

import numpy as np
import requests
from django.conf import settings
from django.core.cache import cache

from .errors import ServiceDown, TripError
from .geo import METERS_PER_MILE, cumulative_miles, miles_between

ROUTES_WANTED = 3
CACHE_SECONDS = 60 * 60 * 24
# An extra route may take up to 40% longer than the fastest, and share up to 80% of its road.
# Where there are few roads that finds nothing, so we also keep the best of what is left over.
MAX_SLOWDOWN = 1.4
MAX_SHARED = 0.8
LOOSE_SLOWDOWN = 2.0
LOOSE_SHARED = 0.9
SAME_ROAD_MILES = 1.5

# Where to push the route aside: (how far along, how far sideways), as fractions of the trip.
SIDE_POINTS = [(0.5, 0.12), (0.5, -0.12), (0.35, 0.2), (0.65, -0.2), (0.35, -0.2), (0.65, 0.2), (0.5, 0.35), (0.5, -0.35)]


@dataclass(frozen=True)
class Route:
    coordinates: np.ndarray  # [[lon, lat], ...] in driving order
    miles: np.ndarray  # how far along the route each coordinate is
    hours: np.ndarray  # how long it takes to reach each coordinate

    @property
    def distance_miles(self):
        return float(self.miles[-1])

    @property
    def duration_hours(self):
        return float(self.hours[-1])

    def position_at(self, mile):
        """[lon, lat] at this many miles from the start."""
        return [float(np.interp(mile, self.miles, self.coordinates[:, axis])) for axis in (0, 1)]

    def hours_at(self, mile):
        return float(np.interp(mile, self.miles, self.hours))

    def sample(self, spacing_miles):
        """Points roughly spacing_miles apart, including both ends."""
        count = max(2, int(self.distance_miles / spacing_miles) + 1)
        targets = np.linspace(0, self.distance_miles, count)
        return np.column_stack([np.interp(targets, self.miles, self.coordinates[:, axis]) for axis in (0, 1)])


def get_routes(start, finish):
    """Up to three different routes, fastest first."""
    key = f"routes:{start.lat:.4f}:{start.lon:.4f}:{finish.lat:.4f}:{finish.lon:.4f}"
    routes = cache.get(key)
    if routes is None:
        routes = _find_routes([start.lon, start.lat], [finish.lon, finish.lat])
        cache.set(key, routes, CACHE_SECONDS)
    return routes


def _find_routes(start, finish):
    routes = []
    for route in _fetch([start, finish], alternatives=ROUTES_WANTED):
        if _is_different(route, routes):
            routes.append(route)
    if routes[0].distance_miles < 1:
        raise TripError("The origin and destination are the same place.")

    leftovers = []
    for side_point in _side_points(routes[0], start, finish):
        if len(routes) >= ROUTES_WANTED:
            break
        route = _route_through(start, side_point, finish)
        if route is None:
            continue
        if route.duration_hours <= routes[0].duration_hours * MAX_SLOWDOWN and _is_different(route, routes):
            routes.append(route)
        else:
            leftovers.append(route)

    for route in sorted(leftovers, key=lambda r: r.duration_hours):
        is_ok = route.duration_hours <= routes[0].duration_hours * LOOSE_SLOWDOWN
        if is_ok and _is_different(route, routes, LOOSE_SHARED):
            routes.append(route)
    return sorted(routes[:ROUTES_WANTED], key=lambda r: r.duration_hours)


def _side_points(route, start, finish):
    start, finish = np.array(start), np.array(finish)
    # Work in a flat local projection, so "sideways" is a right angle on the ground.
    squash = np.array([np.cos(np.radians((start[1] + finish[1]) / 2)), 1.0])
    ahead = (finish - start) * squash
    sideways = np.array([-ahead[1], ahead[0]])
    for along, offset in SIDE_POINTS:
        middle = np.array(route.position_at(route.distance_miles * along))
        yield list(middle + sideways * offset / squash)


def _route_through(start, via, finish):
    """Route via a point, without the detour down side roads to reach that exact point."""
    try:
        for _ in range(3):
            route, via_mile = _fetch_via(start, via, finish)
            via = _turnoff(route, via_mile)
            if via is None:
                return route
    except ServiceDown:
        pass  # an extra route is nice to have, so never fail the trip over one
    return None


def _turnoff(route, via_mile, reach_miles=40, spacing=0.2, same_spot_miles=0.15, ignore_miles=1.5):
    """Where the route leaves the main road, if it goes out to the via point and back again."""
    before = np.arange(via_mile, max(0, via_mile - reach_miles), -spacing)
    after = np.arange(via_mile, min(route.distance_miles, via_mile + reach_miles), spacing)
    if len(before) < 2 or len(after) < 2:
        return None
    gaps = miles_between([route.position_at(m) for m in before], [route.position_at(m) for m in after])
    i, j = np.nonzero(gaps < same_spot_miles)
    if not len(i):
        return None
    widest = (i + j).argmax()
    if (i[widest] + j[widest]) * spacing < ignore_miles:
        return None
    return route.position_at(before[i[widest]])


def _is_different(route, others, max_shared=MAX_SHARED):
    return all(_shared(route, other) <= max_shared for other in others)


def _shared(route, other):
    """How much of a route runs along another one, from 0 to 1."""
    gaps = miles_between(route.sample(2), other.sample(2))
    return float((gaps.min(axis=1) < SAME_ROAD_MILES).mean())


def _fetch_via(start, via, finish):
    body = _call_osrm([start, via, finish], alternatives=False)
    route = body["routes"][0]
    return _to_route(route), route["legs"][0]["distance"] / METERS_PER_MILE


def _fetch(points, alternatives):
    return [_to_route(r) for r in _call_osrm(points, alternatives)["routes"]]


def _call_osrm(points, alternatives):
    path = ";".join(f"{lon:.6f},{lat:.6f}" for lon, lat in points)
    params = {"overview": "full", "geometries": "polyline", "annotations": "duration"}
    if alternatives:
        params["alternatives"] = alternatives
    try:
        response = requests.get(
            f"{settings.OSRM_URL}/route/v1/driving/{path}",
            params=params,
            headers={"User-Agent": "weather-route/1.0"},
            timeout=settings.SERVICE_TIMEOUT_SECONDS,
        )
        body = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise ServiceDown("The routing service is not responding. Please try again.") from exc
    if body.get("code") != "Ok":
        raise ServiceDown(f"No driving route found: {body.get('message', body.get('code', 'unknown error'))}")
    return body


def _to_route(raw):
    coordinates = decode_polyline(raw["geometry"])
    miles = cumulative_miles(coordinates)
    if miles[-1] > 0:
        miles *= raw["distance"] / METERS_PER_MILE / miles[-1]  # match OSRM's own distance exactly

    # OSRM gives the time for each piece of road, so ETAs follow real speeds instead of assuming
    # one average speed for the whole trip.
    seconds = np.concatenate([[0.0], *[leg["annotation"]["duration"] for leg in raw["legs"]]]).cumsum()
    if len(seconds) != len(coordinates):  # rare: OSRM merged a few points when it drew the line
        seconds = np.interp(np.linspace(0, 1, len(coordinates)), np.linspace(0, 1, len(seconds)), seconds)
    hours = seconds / 3600
    if hours[-1] > 0:
        hours *= raw["duration"] / 3600 / hours[-1]  # adds time spent turning and at junctions
    return Route(coordinates, miles, hours)


def decode_polyline(text):
    """Google's encoded polyline format, as [[lon, lat], ...].

    It makes OSRM's reply five times smaller than GeoJSON, which is most of the waiting time.
    """
    numbers, value, shift = [], 0, 0
    for char in text:
        chunk = ord(char) - 63
        value |= (chunk & 0x1F) << shift
        shift += 5
        if chunk < 0x20:  # last chunk of this number
            numbers.append(~(value >> 1) if value & 1 else value >> 1)
            value, shift = 0, 0
    steps = np.array(numbers, dtype=float).reshape(-1, 2)
    return steps.cumsum(axis=0)[:, ::-1] / 1e5
