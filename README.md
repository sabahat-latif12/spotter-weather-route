# Safe Haul

Helps a truck driver pick the safest route for the weather. Enter a trip, and it compares three
routes using the forecast for the time the truck will actually reach each point.

Built with React, TypeScript and MapLibre on the front, and Django on the back.

**Live:** https://safe-haul-roan.vercel.app

## Run it

Needs Python 3.12+ and Node 22+. No API keys and no database.

```bash
# Terminal 1: API
cd backend
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py runserver

# Terminal 2: app
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

Tests: `python manage.py test` in `backend`, `npm test` in `frontend`. They never use the internet.

## How it works

```
React app ── POST /api/plan/ ──> Django ──> OSRM         3 driving routes
                                       └──> Open-Meteo   hourly forecasts
```

| Step | File in `backend/planner/` |
|---|---|
| 1. Find three routes | `routing.py` |
| 2. Put a checkpoint every 10, 25 or 50 miles, with an arrival time | `checkpoints.py` |
| 3. Get the forecast for each checkpoint at that time | `weather.py` |
| 4. Turn weather and load into a risk level | `risk.py` |
| 5. Choose the best route | `recommend.py` |

`trip.py` runs the steps in order.

### Three routes

OSRM usually gives only one or two routes. When it does, I ask again with a point off to one side that
the truck must pass through. That can make the route leave the highway just to touch the point and
come straight back, so I find where it left the road and route through there instead. A new route
only counts if it is different enough and not too slow.

### Risk

The thresholds and load rules are the ones in the brief. A checkpoint's risk is the worst of its wind,
rain and snow. Each checkpoint stands for the road nearest to it, so the miles at each risk level add
up to the whole route.

### Recommendation

1. Fewest Severe miles
2. Fewest High miles
3. Lowest average risk
4. Shortest time

Two things the brief leaves open:

- **No Travel miles count first.** A road you can't drive is never the best choice. If every route has
  some, the app says there is no safe route.
- **Average risk is rounded to one decimal.** Otherwise a difference of 0.01 could send a truck hours
  out of its way.

### Heatmap

The forecast for all 48 hours arrives with the plan, so moving the slider needs no network. The colors
are drawn on a canvas. Which forecasts affect which pixel is worked out once, so each new moment is a
single quick pass, and it holds 60 frames per second on my laptop.

I didn't use MapLibre's built-in heatmap because it shows how many points are in an area, not how bad
the weather is.

The slider starts at departure. The truck moves with it, so you can see the weather around the truck
at that hour. The route's own colors don't change, because they already show the weather on arrival.

### Speed

A new trip takes about 5 seconds, or up to 15 where there are few roads. Changing the interval or
load on the same trip takes about 0.1 seconds, because routes and forecasts are cached.

Open-Meteo's free plan allows 600 locations a minute. Nearby checkpoints share weather, so I group
them into grid squares and ask once per square: about 7 miles wide on a 500 mile trip, and up to 70
miles wide coast to coast. That keeps every trip under 300 locations.

## Hosting

The live site runs on Vercel: the React app is served as static files, and `api/index.py` runs the
Django API as a serverless function. The `Dockerfile` runs the same app as one server anywhere else.
On Vercel the cache lives in each function instance, so a repeat trip is fast only when it reaches a
warm instance.

## Limits

- **Car routes.** OSRM doesn't know about low bridges or truck-only rules.
- **No breaks.** Arrival times assume non-stop driving. A real driver must rest after 11 hours.
- **Coarse weather on very long trips**, as above. A paid plan would remove this.
- **About 12 days ahead**, because forecasts don't go further.

Next I would add required rest stops, since they change every arrival time after them, and suggest a
better departure time when no route is safe.

## Credits

Routes: [OSRM](https://project-osrm.org). Weather: [Open-Meteo](https://open-meteo.com) (CC BY 4.0).
Map: [OpenFreeMap](https://openfreemap.org), © OpenStreetMap contributors. Town locations: US Census
Gazetteer and [GeoNames](https://www.geonames.org) (CC BY 4.0).
