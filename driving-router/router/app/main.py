"""Traffic-aware driving router: Valhalla for routes, TomTom for live speeds."""
import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .detour import exclude_polygons, is_jam
from .scoring import leg_sample_points, retime_leg
from .store import SampleStore
from .traffic import TomTomTraffic

VALHALLA_URL = os.getenv("VALHALLA_URL", "http://localhost:8002")
TOMTOM_KEY = os.getenv("TOMTOM_API_KEY", "")
DB_PATH = os.getenv("DB_PATH", "./router_data/traffic.sqlite")
TILE_URL = "https://api.tomtom.com/traffic/map/4/tile/flow/relative0/{z}/{x}/{y}.png"
WEB_DIR = Path(__file__).resolve().parent.parent / "web"

state: dict = {}


@asynccontextmanager
async def lifespan(_app):
    async with httpx.AsyncClient() as client:
        state["client"] = client
        state["traffic"] = TomTomTraffic(TOMTOM_KEY, client) if TOMTOM_KEY else None
        state["store"] = SampleStore(DB_PATH)
        yield


app = FastAPI(title="driving-router", lifespan=lifespan)


class Point(BaseModel):
    lat: float
    lon: float
    heading: float | None = None  # degrees from GPS; helps reroutes start in the direction you're driving


class RouteRequest(BaseModel):
    origin: Point
    destination: Point
    alternates: int = 2
    avoid_jams: bool = True


async def valhalla_route(req: RouteRequest, polygons=None) -> list[dict]:
    start = {"lat": req.origin.lat, "lon": req.origin.lon}
    if req.origin.heading is not None:
        start |= {"heading": req.origin.heading, "heading_tolerance": 45}
    body = {
        "locations": [start, {"lat": req.destination.lat, "lon": req.destination.lon}],
        "costing": "auto",
        "alternates": req.alternates,
        "units": "kilometers",
    }
    if polygons:
        body["exclude_polygons"] = polygons
    try:
        r = await state["client"].post(f"{VALHALLA_URL}/route", json=body, timeout=30)
    except httpx.HTTPError as e:
        raise HTTPException(502, f"Valhalla unreachable: {e}") from e
    if r.status_code != 200:
        raise HTTPException(r.status_code, r.json().get("error", r.text))
    data = r.json()
    return [data["trip"]] + [alt["trip"] for alt in data.get("alternates", [])]


async def score_trip(trip: dict, label: str) -> dict:
    result = {"label": label, "base_s": trip["summary"]["time"], "traffic_s": None,
              "km": trip["summary"]["length"], "legs": trip["legs"], "jams": []}
    traffic: TomTomTraffic | None = state["traffic"]
    if traffic is None:
        return result

    traffic_s = 0.0
    for leg in trip["legs"]:
        points = leg_sample_points(leg)
        flows = await asyncio.gather(*(traffic.flow_at(lat, lon) for lat, lon in points.values()))
        for (lat, lon), f in zip(points.values(), flows):
            if f is not None:
                state["store"].log(lat, lon, f)
            if is_jam(f):
                result["jams"].append((lat, lon, min(f.slowdown, 99.0)))
        traffic_s += retime_leg(leg, dict(zip(points.keys(), flows)))
    result["traffic_s"] = traffic_s
    return result


def eta(s: dict) -> float:
    return s["traffic_s"] if s["traffic_s"] is not None else s["base_s"]


@app.post("/route")
async def route(req: RouteRequest):
    trips = await valhalla_route(req)
    scored = list(await asyncio.gather(*(score_trip(t, "main" if i == 0 else "alternate") for i, t in enumerate(trips))))

    # Re-route around jams on the candidates and score the detour as another option.
    jams = [j for s in scored for j in s["jams"]]
    if req.avoid_jams and jams:
        polys = exclude_polygons(jams, (req.origin.lat, req.origin.lon), (req.destination.lat, req.destination.lon))
        if polys:
            try:
                detours = await valhalla_route(req.model_copy(update={"alternates": 0}), polys)
                scored.append(await score_trip(detours[0], "avoids traffic"))
            except HTTPException:
                pass  # no way around; keep what we have

    seen, ranked = set(), []
    for s in sorted(scored, key=eta):
        sig = tuple(leg["shape"] for leg in s["legs"])
        if sig not in seen:
            seen.add(sig)
            ranked.append(s)

    return {
        "traffic_enabled": state["traffic"] is not None,
        "routes": [
            {
                "label": s["label"],
                "km": round(s["km"], 2),
                "free_flow_min": round(s["base_s"] / 60, 1),
                "with_traffic_min": None if s["traffic_s"] is None else round(s["traffic_s"] / 60, 1),
                "jams": [{"lat": lat, "lon": lon, "slowdown": round(x, 1)} for lat, lon, x in s["jams"]],
                "shapes": [leg["shape"] for leg in s["legs"]],
                "steps": [m["instruction"] for leg in s["legs"] for m in leg["maneuvers"]],
            }
            for s in ranked
        ],
    }


@app.get("/traffic-tiles/{z}/{x}/{y}.png")
async def traffic_tile(z: int, x: int, y: int):
    """Proxies TomTom's live traffic overlay so the API key never reaches the browser."""
    if not TOMTOM_KEY:
        raise HTTPException(404, "No TomTom key configured")
    r = await state["client"].get(TILE_URL.format(z=z, x=x, y=y), params={"key": TOMTOM_KEY, "tileSize": 256}, timeout=10)
    if r.status_code != 200:
        raise HTTPException(r.status_code, "Tile unavailable")
    return Response(r.content, media_type="image/png", headers={"Cache-Control": "max-age=60"})


@app.get("/health")
async def health():
    return {"ok": True, "traffic_enabled": state.get("traffic") is not None}


if WEB_DIR.is_dir():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
