from django.test import SimpleTestCase

from planner.recommend import explain, rank, score
from planner.risk import Risk

LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = Risk


class ScoreTests(SimpleTestCase):
    def test_average_is_weighted_by_miles(self):
        result = score([(LOW, 75), (NO_TRAVEL, 25)], hours=1)
        self.assertEqual(result.average_risk, 1.0)
        self.assertEqual(result.miles[NO_TRAVEL], 25)


class RankTests(SimpleTestCase):
    """Each test is decided by one rule, with every later rule pointing the other way."""

    def assert_first_wins(self, winner, loser):
        self.assertEqual(rank([loser, winner]), [1, 0])
        self.assertEqual(rank([winner, loser]), [0, 1])

    def test_no_travel_is_always_last(self):
        self.assert_first_wins(score([(SEVERE, 100)], 20), score([(LOW, 99), (NO_TRAVEL, 1)], 1))

    def test_1_fewest_severe_miles(self):
        self.assert_first_wins(score([(HIGH, 100)], 20), score([(LOW, 99), (SEVERE, 1)], 1))

    def test_2_fewest_high_miles(self):
        self.assert_first_wins(score([(MODERATE, 100)], 20), score([(LOW, 99), (HIGH, 1)], 1))

    def test_3_lowest_average_risk(self):
        self.assert_first_wins(score([(LOW, 100)], 20), score([(MODERATE, 100)], 1))

    def test_4_shortest_time(self):
        self.assert_first_wins(score([(LOW, 100)], 5), score([(LOW, 90)], 6))

    def test_a_tiny_difference_in_risk_does_not_beat_time(self):
        self.assert_first_wins(score([(LOW, 985), (MODERATE, 15)], 5), score([(LOW, 1000)], 9))


class ExplainTests(SimpleTestCase):
    def test_names_the_rule_that_decided_it(self):
        calm, snowy = score([(LOW, 100)], 9), score([(LOW, 58), (SEVERE, 42)], 8)
        self.assertEqual(explain(calm, snowy), "Fewest Severe miles: 0 against 42 on the next best route.")

    def test_time(self):
        self.assertIn("fastest", explain(score([(LOW, 1)], 5), score([(LOW, 1)], 6)))

    def test_identical_routes_do_not_crash(self):
        same = score([(LOW, 1)], 5)
        self.assertIn("fastest", explain(same, same))

    def test_only_one_route(self):
        self.assertIn("only route", explain(score([(LOW, 1)], 5), None))
