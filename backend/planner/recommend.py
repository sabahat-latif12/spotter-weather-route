"""Score each route and put them in order, following the brief."""

from dataclasses import dataclass

from .risk import Risk


LAST = 4  # position of the travel time in Score.sort_key


@dataclass(frozen=True)
class Score:
    miles: dict  # Risk -> miles of road at that risk
    average_risk: float  # 0 (all Low) to 4 (all No Travel), weighted by miles
    hours: float

    @property
    def sort_key(self):
        """Smallest wins. No Travel comes first: a road you can't drive is never the best choice."""
        return (
            round(self.miles[Risk.NO_TRAVEL], 1),
            round(self.miles[Risk.SEVERE], 1),
            round(self.miles[Risk.HIGH], 1),
            # One decimal, so a route isn't sent hours out of its way over a tiny difference.
            round(self.average_risk, 1),
            self.hours,
        )


def score(stretches, hours):
    """stretches: [(Risk, miles), ...] for one route."""
    miles = {risk: 0.0 for risk in Risk}
    for risk, length in stretches:
        miles[risk] += length
    total = sum(miles.values())
    average = sum(risk * length for risk, length in miles.items()) / total if total else 0.0
    return Score(miles, average, hours)


def rank(scores):
    """Positions in scores, best route first."""
    return sorted(range(len(scores)), key=lambda i: scores[i].sort_key)


def explain(best, runner_up):
    """One sentence on why the best route won."""
    if runner_up is None:
        return "This is the only route we found."

    descriptions = [
        ("No Travel miles", best.miles[Risk.NO_TRAVEL], runner_up.miles[Risk.NO_TRAVEL]),
        ("Severe miles", best.miles[Risk.SEVERE], runner_up.miles[Risk.SEVERE]),
        ("High-risk miles", best.miles[Risk.HIGH], runner_up.miles[Risk.HIGH]),
    ]
    decided_by = next(i for i, (a, b) in enumerate(zip(best.sort_key, runner_up.sort_key)) if a != b or i == LAST)
    if decided_by < len(descriptions):
        name, mine, theirs = descriptions[decided_by]
        return f"Fewest {name}: {_miles(mine)} against {_miles(theirs)} on the next best route."
    if decided_by == 3:
        return (
            f"Lowest average risk: {best.average_risk:.1f} against {runner_up.average_risk:.1f} "
            "on the next best route (0 is Low, 4 is No Travel)."
        )
    return "Weather risk is about the same on the top routes, so the fastest one wins."


def _miles(value):
    return f"{value:.0f}" if value >= 1 or value == 0 else f"{value:.1f}"
