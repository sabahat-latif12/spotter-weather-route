from unittest.mock import patch

import numpy as np
from django.core.cache import cache
from django.test import SimpleTestCase

from planner import weather
from planner.checkpoints import place_checkpoints
from planner.errors import TripError
from planner.weather import Forecast, choose_squares, get_forecasts

from .test_routes import straight_route

START = 1_800_000_000


def forecast(**changes):
    hours = np.arange(5, dtype=float)
    return Forecast(**{"first_hour": START, "wind": hours * 10, "rain": hours, "snow": hours, "timezone": "UTC", **changes})


class ForecastTests(SimpleTestCase):
    def test_uses_the_weather_at_arrival(self):
        self.assertEqual(forecast().at(START + 2 * 3600).wind, 20)

    def test_wind_uses_the_nearest_hour(self):
        self.assertEqual(forecast().at(START + 2 * 3600 + 1000).wind, 20)
        self.assertEqual(forecast().at(START + 2 * 3600 + 2000).wind, 30)

    def test_rain_and_snow_use_the_hour_we_are_in(self):
        # Open-Meteo's 03:00 value is what fell between 02:00 and 03:00.
        at_0215 = forecast().at(START + 2 * 3600 + 900)
        self.assertEqual((at_0215.rain, at_0215.snow), (3, 3))

    def test_past_the_end_of_the_forecast(self):
        with self.assertRaisesMessage(TripError, "doesn't reach that far"):
            forecast().at(START + 10 * 3600)


class GridTests(SimpleTestCase):
    def test_every_checkpoint_at_every_interval_is_in_a_square(self):
        routes = [straight_route(), straight_route(0.3)]
        grid, squares = choose_squares(routes)
        for route in routes:
            for interval in (10, 25, 50):
                for c in place_checkpoints(route, interval):
                    self.assertIn(grid.square(c.lat, c.lon), squares)

    def test_grid_gets_coarser_to_stay_within_budget(self):
        with patch.object(weather, "MAX_ROUTE_SQUARES", 5):
            grid, _ = choose_squares([straight_route()])
        self.assertGreater(grid.size, choose_squares([straight_route()])[0].size)


class FetchTests(SimpleTestCase):
    def test_asks_in_batches_and_never_twice(self):
        cache.clear()
        grid, squares = weather.Grid(1.0), {(30, n) for n in range(250)}
        with patch.object(weather, "_fetch", side_effect=lambda centers, *_: [forecast()] * len(centers)) as fetch:
            self.assertEqual(len(get_forecasts(grid, squares, "a", "b")), 250)
            self.assertEqual(fetch.call_count, 3)
            get_forecasts(grid, squares, "a", "b")
            self.assertEqual(fetch.call_count, 3)
