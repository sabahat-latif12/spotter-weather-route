from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from django.core.cache import cache
from django.test import SimpleTestCase

from planner import routing
from planner.checkpoints import place_checkpoints
from planner.geo import cumulative_miles
from planner.routing import Route, decode_polyline, get_routes


def straight_route(offset=0.0, hours=2.0, points=200):
    """From (30, -100) to (30, -98), about 120 miles, bulging north by offset degrees."""
    x = np.linspace(0, 1, points)
    coordinates = np.column_stack([-100 + 2 * x, 30 + offset * np.sin(np.pi * x)])
    return Route(coordinates, cumulative_miles(coordinates), x * hours)


class CheckpointTests(SimpleTestCase):
    def test_one_every_interval_plus_the_finish(self):
        route = straight_route()
        miles = [c.mile for c in place_checkpoints(route, 50)]
        self.assertEqual(miles[:3], [0, 50, 100])
        self.assertAlmostEqual(miles[3], route.distance_miles)

    def test_stretches_add_up_to_the_whole_route(self):
        route = straight_route()
        for interval in (10, 25, 50):
            total = sum(c.covers_miles for c in place_checkpoints(route, interval))
            self.assertAlmostEqual(total, route.distance_miles)

    def test_arrival_time_follows_the_speed_of_each_part(self):
        # Slow first half, fast second half.
        route = straight_route()
        slow_start = Route(route.coordinates, route.miles, np.interp(route.miles, [0, 60, route.distance_miles], [0, 3, 4]))
        checkpoints = place_checkpoints(slow_start, 10)
        self.assertAlmostEqual(checkpoints[3].hours, 1.5, places=2)  # mile 30: a quarter of the way in distance
        self.assertAlmostEqual(checkpoints[-1].hours, 4)

    def test_trip_shorter_than_the_interval(self):
        route = straight_route()
        short = Route(route.coordinates[:20], route.miles[:20], route.hours[:20])
        self.assertEqual(len(place_checkpoints(short, 50)), 2)


class PolylineTests(SimpleTestCase):
    def test_example_from_googles_documentation(self):
        decoded = decode_polyline("_p~iF~ps|U_ulLnnqC_mqNvxq`@")
        np.testing.assert_allclose(decoded, [[-120.2, 38.5], [-120.95, 40.7], [-126.453, 43.252]])


class ThreeRoutesTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.start, self.finish = SimpleNamespace(lat=30, lon=-100), SimpleNamespace(lat=30, lon=-98)

    def find(self, from_osrm, through_side_points):
        with (
            patch.object(routing, "_fetch", return_value=from_osrm),
            patch.object(routing, "_route_through", side_effect=through_side_points) as extra,
        ):
            return get_routes(self.start, self.finish), extra.call_count

    def test_uses_osrms_own_routes_when_there_are_enough(self):
        routes, extra_calls = self.find([straight_route(0), straight_route(0.2), straight_route(-0.2)], [])
        self.assertEqual((len(routes), extra_calls), (3, 0))

    def test_fills_in_missing_routes(self):
        routes, _ = self.find([straight_route(0)], [straight_route(0.2, 2.3), straight_route(-0.2, 2.1)])
        self.assertEqual([r.duration_hours for r in routes], [2.0, 2.1, 2.3])

    def test_skips_routes_that_are_the_same_too_slow_or_failed(self):
        nearly_same, too_slow, failed = straight_route(0.005), straight_route(0.2, hours=5), None
        routes, _ = self.find([straight_route(0)], [nearly_same, too_slow, failed] * 3)
        self.assertEqual(len(routes), 1)

    def test_settles_for_a_slow_route_when_there_is_nothing_better(self):
        slow = straight_route(0.2, hours=3.5)
        routes, _ = self.find([straight_route(0)], [slow] + [None] * 7)
        self.assertEqual([r.duration_hours for r in routes], [2.0, 3.5])

    def test_second_request_uses_the_saved_routes(self):
        self.find([straight_route(0), straight_route(0.2), straight_route(-0.2)], [])
        with patch.object(routing, "_fetch") as fetch:
            get_routes(self.start, self.finish)
        fetch.assert_not_called()


class TurnoffTests(SimpleTestCase):
    def test_finds_where_an_out_and_back_detour_leaves_the_road(self):
        road_in = [[-100 + 0.01 * i, 30.0] for i in range(101)]
        up = [[-99, 30 + 0.01 * i] for i in range(1, 11)]  # about 7 miles up a side road...
        back_and_on = up[::-1] + [[-99 + 0.01 * i, 30.0] for i in range(101)]  # ...and back
        coordinates = np.array(road_in + up + back_and_on)
        miles = cumulative_miles(coordinates)
        route = Route(coordinates, miles, miles / 60)
        lon, lat = routing._turnoff(route, via_mile=miles[len(road_in) + len(up) - 1])
        self.assertAlmostEqual(lon, -99, places=2)
        self.assertAlmostEqual(lat, 30, places=2)

    def test_a_normal_road_has_none(self):
        self.assertIsNone(routing._turnoff(straight_route(), via_mile=60))
