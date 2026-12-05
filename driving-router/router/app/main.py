"""Traffic-aware driving router: Valhalla for routes, TomTom for live speeds."""
import asyncio
import os
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from .scoring import leg_sample_points, retime_leg
from .store import SampleStore
from .traffic import TomTomTraffic

VALHALLA_URL = os.getenv("VALHALLA_URL", "http://localhost:8002")
TOMTOM_KEY = os.getenv("TOMTOM_API_KEY", "")
DB_PATH = os.getenv("DB_PATH", "./router_data/traffic.sqlite")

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


class RouteRequest(BaseModel):
    origin: Point
    destination: Point
    alternates: int = 2


async def score_trip(trip: dict) -> dict:
    base_s = trip["summary"]["time"]
    traffic: TomTomTraffic | None = state["traffic"]
    if traffic is None:
        return {"base_s": base_s, "traffic_s": None, "km": trip["summary"]["length"], "legs": trip["legs"]}

    traffic_s = 0.0
    for leg in trip["legs"]:
        points = leg_sample_points(leg)
        flows = await asyncio.gather(*(traffic.flow_at(lat, lon) for lat, lon in points.values()))
        samples = dict(zip(points.keys(), flows))
        for (lat, lon), f in zip(points.values(), flows):
            if f is not None:
                state["store"].log(lat, lon, f)
        traffic_s += retime_leg(leg, samples)
    return {"base_s": base_s, "traffic_s": traffic_s, "km": trip["summary"]["length"], "legs": trip["legs"]}


@app.post("/route")
async def route(req: RouteRequest):
    body = {
        "locations": [
            {"lat": req.origin.lat, "lon": req.origin.lon},
            {"lat": req.destination.lat, "lon": req.destination.lon},
        ],
        "costing": "auto",
        "alternates": req.alternates,
        "units": "kilometers",
    }
    try:
        r = await state["client"].post(f"{VALHALLA_URL}/route", json=body, timeout=30)
    except httpx.HTTPError as e:
        raise HTTPException(502, f"Valhalla unreachable: {e}") from e
    if r.status_code != 200:
        raise HTTPException(r.status_code, r.json().get("error", r.text))

    data = r.json()
    trips = [data["trip"]] + [alt["trip"] for alt in data.get("alternates", [])]
    scored = await asyncio.gather(*(score_trip(t) for t in trips))
    key = lambda s: s["traffic_s"] if s["traffic_s"] is not None else s["base_s"]
    ranked = sorted(scored, key=key)
    return {
        "traffic_enabled": state["traffic"] is not None,
        "best": 0,
        "routes": [
            {
                "km": round(s["km"], 2),
                "free_flow_min": round(s["base_s"] / 60, 1),
                "with_traffic_min": None if s["traffic_s"] is None else round(s["traffic_s"] / 60, 1),
                "shapes": [leg["shape"] for leg in s["legs"]],
                "steps": [m["instruction"] for leg in s["legs"] for m in leg["maneuvers"]],
            }
            for s in ranked
        ],
    }


@app.get("/health")
async def health():
    return {"ok": True, "traffic_enabled": state.get("traffic") is not None}
