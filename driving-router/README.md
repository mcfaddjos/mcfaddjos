# driving-router

Self-hosted, traffic-aware driving directions. **Valhalla** (on OpenStreetMap) finds
candidate routes; **TomTom live traffic** re-times them; the fastest comes first.
Every traffic sample is logged to SQLite so you can build historical speed profiles later.

## Run

```bash
cp .env.example .env        # set your region + TomTom key
docker compose up -d        # first start builds routing tiles (minutes for a small state)
curl -s localhost:8000/route -H 'content-type: application/json' \
  -d '{"origin":{"lat":41.824,"lon":-71.413},"destination":{"lat":41.49,"lon":-71.31}}'
```

Response: routes sorted by `with_traffic_min` (or `free_flow_min` with no key), with
turn-by-turn `steps` and encoded `shapes` (polyline, precision 6).

## How it works

1. Ask Valhalla for the route plus up to 2 alternates.
2. Sample each route every ~1.5 km (max 40 points) and query TomTom flow at each.
3. Each maneuver's time is multiplied by `free_flow_speed / current_speed` near it.
   Road closures make a route infinitely slow.

## Next steps

- Feed speeds into Valhalla itself (traffic tiles) so it *finds* jam-avoiding routes,
  not just ranks the ones it already found.
- Use `router_data/traffic.sqlite` to build time-of-day speed profiles for predicted ETAs.
- A map front end (MapLibre + OSM tiles) to draw the `shapes`.

## Tests

```bash
cd router && pip install -r requirements.txt pytest && python -m pytest -q
```
