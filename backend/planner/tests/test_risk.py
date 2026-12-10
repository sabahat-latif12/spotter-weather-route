from django.test import SimpleTestCase

from planner.risk import Risk, assess, rain_risk, snow_risk, wind_risk
from planner.weather import Weather

LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = Risk


class ThresholdTests(SimpleTestCase):
    """Every boundary in the brief, just below and exactly on it."""

    def check(self, classify, cases):
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(classify(value), expected)

    def test_wind(self):
        self.check(
            lambda mph: wind_risk(mph, load_lb=0),
            [(0, LOW), (24.9, LOW), (25, MODERATE), (34.9, MODERATE), (35, HIGH), (44.9, HIGH),
             (45, SEVERE), (54.9, SEVERE), (55, NO_TRAVEL), (80, NO_TRAVEL)],
        )  # fmt: skip

    def test_rain(self):
        self.check(
            rain_risk,
            [(0, LOW), (0.09, LOW), (0.10, MODERATE), (0.24, MODERATE), (0.25, HIGH), (0.49, HIGH),
             (0.50, SEVERE), (1.00, SEVERE), (1.01, NO_TRAVEL)],
        )  # fmt: skip

    def test_snow(self):
        self.check(
            snow_risk,
            [(0, LOW), (0.49, LOW), (0.5, MODERATE), (0.99, MODERATE), (1.0, HIGH), (1.99, HIGH),
             (2.0, SEVERE), (3.0, SEVERE), (3.01, NO_TRAVEL)],
        )  # fmt: skip


class LoadRuleTests(SimpleTestCase):
    def test_load_rules(self):
        for mph, load, expected in [
            (55, 0, NO_TRAVEL),  # 55 and up: any load
            (45, 30_000, SEVERE),  # "more than 30,000 lb", so exactly 30,000 is not enough
            (45, 30_001, NO_TRAVEL),
            (54.9, 30_001, NO_TRAVEL),
            (44.9, 30_001, HIGH),
            (35, 40_000, HIGH),
            (35, 40_001, SEVERE),
            (44.9, 40_001, SEVERE),
            (34.9, 80_000, MODERATE),  # below 35 mph the load doesn't matter
        ]:
            with self.subTest(mph=mph, load=load):
                self.assertEqual(wind_risk(mph, load), expected)


class AssessTests(SimpleTestCase):
    def test_worst_condition_wins(self):
        self.assertEqual(assess(Weather(wind=30, rain=0.6, snow=0.7), 0), (SEVERE, "rain"))

    def test_calm_weather_has_no_cause(self):
        self.assertEqual(assess(Weather(wind=5, rain=0, snow=0), 45_000), (LOW, None))
