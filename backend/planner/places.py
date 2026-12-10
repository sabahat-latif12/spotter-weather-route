"""Look up US towns in a local file, so finding a place never needs an API call."""

import csv
import re
from dataclasses import dataclass
from functools import lru_cache

from django.conf import settings

from .errors import TripError

ABBREVIATIONS = {"st": "saint", "ste": "sainte", "ft": "fort", "mt": "mount"}
MAX_SUGGESTIONS = 7

# Suggested first, because the file doesn't say how big each town is.
BIG_CITIES = """New York NY,Los Angeles CA,Chicago IL,Houston TX,Phoenix AZ,Philadelphia PA,San Antonio TX,San Diego CA,
Dallas TX,Austin TX,Jacksonville FL,Fort Worth TX,Columbus OH,Charlotte NC,Indianapolis IN,San Francisco CA,Seattle WA,
Denver CO,Oklahoma City OK,Nashville TN,Washington DC,El Paso TX,Las Vegas NV,Boston MA,Portland OR,Louisville KY,
Memphis TN,Detroit MI,Baltimore MD,Milwaukee WI,Albuquerque NM,Tucson AZ,Fresno CA,Sacramento CA,Kansas City MO,
Atlanta GA,Omaha NE,Raleigh NC,Miami FL,Minneapolis MN,Tulsa OK,New Orleans LA,Wichita KS,Cleveland OH,Tampa FL,
Salt Lake City UT,Cheyenne WY,Boise ID,Billings MT,Fargo ND,Des Moines IA,Little Rock AR,Saint Louis MO,
Pittsburgh PA,Cincinnati OH,Orlando FL,Buffalo NY,Richmond VA,Birmingham AL,Amarillo TX,Reno NV,Spokane WA"""

STATES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA",
    "colorado": "CO", "connecticut": "CT", "delaware": "DE", "district of columbia": "DC",
    "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID", "illinois": "IL",
    "indiana": "IN", "iowa": "IA", "kansas": "KS", "kentucky": "KY", "louisiana": "LA",
    "maine": "ME", "maryland": "MD", "massachusetts": "MA", "michigan": "MI", "minnesota": "MN",
    "mississippi": "MS", "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV",
    "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY",
    "north carolina": "NC", "north dakota": "ND", "ohio": "OH", "oklahoma": "OK", "oregon": "OR",
    "pennsylvania": "PA", "rhode island": "RI", "south carolina": "SC", "south dakota": "SD",
    "tennessee": "TN", "texas": "TX", "utah": "UT", "vermont": "VT", "virginia": "VA",
    "washington": "WA", "west virginia": "WV", "wisconsin": "WI", "wyoming": "WY",
}


@dataclass(frozen=True)
class Place:
    label: str
    lat: float
    lon: float


def normalize(city):
    """"St. Louis", "Saint Louis" and "ST LOUIS" must all give the same key."""
    words = re.sub(r"[.'’]", "", city.lower()).replace("-", " ").split()
    if words:
        words[0] = ABBREVIATIONS.get(words[0], words[0])
    return "".join(words)


def find(text):
    """The place someone typed, such as "Dallas, TX"."""
    city, state = _split(text)
    place = _places().get((normalize(city), state)) if state else None
    if place is None:
        raise TripError(f"Couldn't find “{text}”. Try a US city and state, like “Dallas, TX”.")
    return place


def suggest(text):
    """Places that start with what has been typed so far."""
    city, state = _split(text)
    prefix = normalize(city)
    if not prefix:
        return []
    matches = [
        ((key, st) not in _big_cities(), len(key), key, st)
        for key, st in _places()
        if key.startswith(prefix) and st.startswith(state)
    ]
    return [_places()[key, st].label for _, _, key, st in sorted(matches)[:MAX_SUGGESTIONS]]


def _split(text):
    city, _, state = text.partition(",")
    state = re.sub(r",?\s*(usa|us|united states)$", "", state.strip(), flags=re.I).strip()
    return city.strip(), STATES.get(state.lower(), state.upper())


@lru_cache(maxsize=1)
def _places():
    with open(settings.BASE_DIR / "data" / "places.csv", encoding="utf-8") as fh:
        return {
            (r["city_key"], r["state"]): Place(f"{r['city']}, {r['state']}", float(r["lat"]), float(r["lon"]))
            for r in csv.DictReader(fh)
        }


@lru_cache(maxsize=1)
def _big_cities():
    names = (name.strip().rsplit(" ", 1) for name in BIG_CITIES.split(","))
    return {(normalize(city), state) for city, state in names}
