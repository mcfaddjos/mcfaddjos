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

Then open **http://localhost:8000** for the live map: tap to set a destination.

Response: routes sorted by `with_traffic_min` (or `free_flow_min` with no key), with
turn-by-turn `steps` and encoded `shapes` (polyline, precision 6).

## How it works

1. Ask Valhalla for the route plus up to 2 alternates.
2. Sample each route every ~1.5 km (max 40 points) and query TomTom flow at each.
3. Each maneuver's time is multiplied by `free_flow_speed / current_speed` near it.
   Road closures make a route infinitely slow.
4. **Jam avoidance:** wherever traffic is at half speed or worse (or the road is closed), the
   service asks Valhalla again with small `exclude_polygons` around those spots, scores
   that detour too, and returns it if it's faster (labelled `avoids traffic`).

## Live map (`router/web/index.html`)

- Live TomTom traffic overlay (green → red), proxied through the server so your key stays private.
  It refreshes every 2 minutes.
- Follows your GPS. If you leave the route (more than 60 m off for 3 fixes), it **reroutes from where you are**,
  using your heading so it doesn't tell you to U-turn.
- Every 2 minutes it re-checks traffic and switches to a faster route if it saves at least 1 minute.
- Says "Rerouting" or "Faster route found, saves N minutes" out loud (Voice button toggles this).

**On your phone:** browsers only allow GPS over HTTPS (or on localhost). The easiest way is
[Tailscale](https://tailscale.com): `tailscale serve 8000` on the server, then open the https URL it
prints on your phone. `cloudflared tunnel --url http://localhost:8000` works too.

## Next steps

- Build Valhalla traffic tiles from live speeds, so jams are part of the routing cost itself
  instead of being avoided with exclusion boxes.
- Use `router_data/traffic.sqlite` to build time-of-day speed profiles for predicted ETAs.
- A map front end (MapLibre + OSM tiles) to draw the `shapes`.

## Tests

```bash
cd router && pip install -r requirements.txt pytest && python -m pytest -q
```
