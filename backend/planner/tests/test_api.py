from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import numpy as np
from django.core.cache import cache
from django.test import SimpleTestCase

from planner import routing, weather
from planner.weather import Forecast

from .test_routes import straight_route

TOMORROW = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")


def fake_weather(wind_north=0.0, wind=0.0):
    """Different wind for places north of the straight route, so one route is worse than another."""

    def fetch(centers, first_day, last_day):
        midnight = int(datetime(first_day.year, first_day.month, first_day.day, 6, tzinfo=timezone.utc).timestamp())
        hours = 24 * ((last_day - first_day).days + 1)
        return [
            Forecast(midnight, np.full(hours, wind_north if lat > 30.05 else wind), *np.zeros((2, hours)), "America/Chicago")
            for lat, _ in centers
        ]

    return fetch


class PlanTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def plan(self, weather_source, routes, **changes):
        trip = {
            "origin": "Dallas, TX",
            "destination": "Austin, TX",
            "departure": f"{TOMORROW}T08:00",
            "load_lb": 20_000,
            "interval_miles": 10,
            **changes,
        }
        with patch.object(routing, "_find_routes", return_value=routes), patch.object(weather, "_fetch", weather_source):
            response = self.client.post("/api/plan/", trip, content_type="application/json")
        return response.status_code, response.json()

    def test_recommends_the_safer_route_even_though_it_is_slower(self):
        windy_fast, calm_slow = straight_route(0.4, hours=2), straight_route(-0.4, hours=2.5)
        status, plan = self.plan(fake_weather(wind_north=48), [windy_fast, calm_slow])
        self.assertEqual(status, 200)
        self.assertEqual([r["duration_hours"] for r in plan["routes"]], [2.5, 2.0])
        self.assertIn("Severe miles", plan["reason"])

    def test_a_heavier_load_changes_the_risk(self):
        routes = [straight_route(0)]
        _, light = self.plan(fake_weather(wind=40), routes, load_lb=40_000)
        _, heavy = self.plan(fake_weather(wind=40), routes, load_lb=40_001)
        self.assertEqual([p["routes"][0]["worst_risk"] for p in (light, heavy)], [2, 3])

    def test_warns_when_no_route_is_safe(self):
        _, plan = self.plan(fake_weather(wind=60, wind_north=60), [straight_route(0)])
        self.assertTrue(plan["no_safe_route"])

    def test_departure_is_local_time_at_the_origin(self):
        _, plan = self.plan(fake_weather(), [straight_route(0)])
        self.assertRegex(plan["departure"], r"T08:00:00-0[56]:00$")
        self.assertEqual(plan["routes"][0]["checkpoints"][0]["eta"], plan["departure_unix"])

    def test_heatmap_covers_hours_0_to_48(self):
        _, plan = self.plan(fake_weather(wind=10, wind_north=10), [straight_route(0)])
        self.assertTrue(plan["heatmap"]["points"])
        for point in plan["heatmap"]["points"]:
            self.assertEqual(len(point["risk"]), 49)

    def test_bad_input_gets_a_clear_message(self):
        far, past = datetime.now() + timedelta(days=30), datetime.now() - timedelta(days=3)
        for changes, message in [
            ({"origin": "Nowhereville, TX"}, "Couldn't find"),
            ({"departure": "soon"}, "Use a date and time"),
            ({"departure": far.isoformat()}, "within 12 days"),
            ({"departure": past.isoformat()}, "in the past"),
            ({"load_lb": -1}, "Load lb"),
            ({"interval_miles": 7}, "Interval miles"),
        ]:
            with self.subTest(**changes):
                status, body = self.plan(fake_weather(), [straight_route(0)], **changes)
                self.assertEqual(status, 400)
                self.assertIn(message, body["error"])


class PlacesTests(SimpleTestCase):
    def suggest(self, text):
        return self.client.get("/api/places/", {"q": text}).json()

    def test_big_cities_come_first(self):
        self.assertEqual(self.suggest("dalla")[0], "Dallas, TX")

    def test_state_narrows_it_down(self):
        self.assertEqual(self.suggest("dallas, ga"), ["Dallas, GA"])
