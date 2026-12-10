"""Ties the steps together: places -> routes -> weather -> risk -> recommendation."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np

from . import places, recommend, routing, weather
from .checkpoints import place_checkpoints
from .errors import TripError
from .risk import THRESHOLDS, Risk, assess

HEATMAP_HOURS = 48
LINE_POINTS = 1200
MAX_DAYS_AHEAD = weather.FORECAST_DAYS - 3  # leaves room for the trip itself


def plan_trip(origin, destination, departure, load_lb, interval_miles):
    """departure: if it has no time zone, it is local time at the origin."""
    start, finish = places.find(origin), places.find(destination)
    _check_date(departure)
    routes = routing.get_routes(start, finish)

    longest = max(HEATMAP_HOURS, *(r.duration_hours for r in routes))
    grid, squares = weather.choose_squares(routes)
    forecasts = weather.get_forecasts(grid, squares, *weather.forecast_window(departure.date(), longest))

    home = forecasts[grid.square(*_start_position(routes[0]))]
    if departure.tzinfo is None:
        departure = departure.replace(tzinfo=ZoneInfo(home.timezone))
    if departure < datetime.now(timezone.utc) - timedelta(hours=1):
        raise TripError("The departure time is in the past.")
    leaves = departure.timestamp()

    results, scores = [], []
    for route in routes:
        checkpoints = [
            _check(c, leaves, forecasts[grid.square(c.lat, c.lon)], load_lb)
            for c in place_checkpoints(route, interval_miles)
        ]
        score = recommend.score([(c["risk"], c["covers_miles"]) for c in checkpoints], route.duration_hours)
        scores.append(score)
        results.append(_describe_route(route, checkpoints, score, leaves))

    order = recommend.rank(scores)
    ranked = [{**results[i], "id": n, "name": f"Route {'ABC'[n]}"} for n, i in enumerate(order)]
    best = scores[order[0]]
    return {
        "origin": vars(start),
        "destination": vars(finish),
        "departure": departure.isoformat(),
        "departure_unix": int(leaves),
        "timezone": home.timezone,
        "load_lb": load_lb,
        "interval_miles": interval_miles,
        "routes": ranked,  # best first
        "reason": recommend.explain(best, scores[order[1]] if len(order) > 1 else None),
        "no_safe_route": best.miles[Risk.NO_TRAVEL] > 0,
        "thresholds": THRESHOLDS,
        "heatmap": _heatmap(grid, forecasts, leaves, load_lb),
    }


def _check_date(departure):
    today = datetime.now(timezone.utc).date()
    if departure.date() > today + timedelta(days=MAX_DAYS_AHEAD):
        raise TripError(f"Forecasts only reach so far. Please leave within {MAX_DAYS_AHEAD} days.")
    if departure.date() < today - timedelta(days=1):
        raise TripError("The departure time is in the past.")


def _start_position(route):
    lon, lat = route.position_at(0)
    return lat, lon


def _check(checkpoint, leaves, forecast, load_lb):
    arrives = leaves + checkpoint.hours * 3600
    conditions = forecast.at(arrives)
    risk, cause = assess(conditions, load_lb)
    return {
        "mile": round(checkpoint.mile, 1),
        "lat": round(checkpoint.lat, 5),
        "lon": round(checkpoint.lon, 5),
        "eta": int(arrives),
        "timezone": forecast.timezone,
        "wind": round(conditions.wind, 1),
        "rain": round(conditions.rain, 2),
        "snow": round(conditions.snow, 2),
        "risk": risk,
        "cause": cause,
        "covers_miles": checkpoint.covers_miles,
    }


def _describe_route(route, checkpoints, score, leaves):
    return {
        "distance_miles": round(route.distance_miles, 1),
        "duration_hours": round(route.duration_hours, 2),
        "arrival": int(leaves + route.duration_hours * 3600),
        "arrival_timezone": checkpoints[-1]["timezone"],
        "risk_miles": [round(score.miles[risk], 1) for risk in Risk],
        "average_risk": round(score.average_risk, 1),
        "worst_risk": max(c["risk"] for c in checkpoints),
        "checkpoints": checkpoints,
        "line": _thin(route),
    }


def _thin(route):
    """[lon, lat, mile] points for drawing. Fewer than the original, to keep the reply small."""
    keep = np.unique(np.linspace(0, len(route.coordinates) - 1, LINE_POINTS).astype(int))
    return [[round(x, 5), round(y, 5), round(m, 2)] for (x, y), m in zip(route.coordinates[keep], route.miles[keep])]


def _heatmap(grid, forecasts, leaves, load_lb):
    """The weather in every square for each of the next 48 hours, so the slider never has to wait."""
    points, hours = [], range(HEATMAP_HOURS + 1)
    for square, forecast in forecasts.items():
        lat, lon = grid.center(square)
        rows = [forecast.at(leaves + h * 3600) for h in hours]
        points.append(
            {
                "lat": lat,
                "lon": lon,
                "wind": [round(w.wind) for w in rows],
                "rain": [round(w.rain, 2) for w in rows],
                "snow": [round(w.snow, 2) for w in rows],
                "risk": [assess(w, load_lb)[0] for w in rows],
            }
        )
    return {"hours": HEATMAP_HOURS, "spacing_miles": round(grid.size * 69), "points": points}
