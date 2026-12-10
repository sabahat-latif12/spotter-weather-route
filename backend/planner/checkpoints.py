"""Split a route into checkpoints."""

from dataclasses import dataclass

# Every interval we offer is a multiple of this, so forecasts fetched for these points
# cover all the intervals.
FINEST_SPACING_MILES = 5


@dataclass(frozen=True)
class Checkpoint:
    mile: float
    lat: float
    lon: float
    hours: float  # driving time from the start
    covers_miles: float  # the stretch of road this checkpoint stands for


def place_checkpoints(route, interval_miles):
    """One at the start, one every interval_miles, and one at the finish.

    Each checkpoint stands for the road nearest to it: halfway back to the one before and
    halfway on to the one after. So the stretches always add up to the whole route.
    """
    miles = _marks(route.distance_miles, interval_miles)
    checkpoints = []
    for i, mile in enumerate(miles):
        begins = (miles[i - 1] + mile) / 2 if i > 0 else mile
        ends = (mile + miles[i + 1]) / 2 if i < len(miles) - 1 else mile
        lon, lat = route.position_at(mile)
        checkpoints.append(Checkpoint(mile, lat, lon, route.hours_at(mile), ends - begins))
    return checkpoints


def _marks(distance, interval):
    marks = [float(m) for m in range(0, int(distance) + 1, interval)]
    if distance - marks[-1] > 0.01:
        marks.append(distance)
    return marks
