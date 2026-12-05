"""Live traffic from TomTom Flow Segment Data, with a small in-memory cache."""
import asyncio
import time
from dataclasses import dataclass

import httpx

FLOW_URL = "https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json"
CACHE_TTL_S = 120


@dataclass
class Flow:
    current_kph: float
    free_flow_kph: float
    confidence: float
    closed: bool

    @property
    def slowdown(self) -> float:
        """Multiplier on free-flow travel time (1.0 = no traffic)."""
        if self.closed:
            return float("inf")
        if self.current_kph <= 0:
            return 10.0
        return max(1.0, self.free_flow_kph / self.current_kph)


class TomTomTraffic:
    def __init__(self, api_key: str, client: httpx.AsyncClient, concurrency: int = 8):
        self.api_key = api_key
        self.client = client
        self.sem = asyncio.Semaphore(concurrency)
        self.cache: dict[tuple[float, float], tuple[float, Flow | None]] = {}

    async def flow_at(self, lat: float, lon: float) -> Flow | None:
        key = (round(lat, 4), round(lon, 4))
        hit = self.cache.get(key)
        if hit and time.time() - hit[0] < CACHE_TTL_S:
            return hit[1]
        async with self.sem:
            try:
                r = await self.client.get(
                    FLOW_URL, params={"point": f"{lat},{lon}", "unit": "KMPH", "key": self.api_key}, timeout=10
                )
                r.raise_for_status()
                d = r.json()["flowSegmentData"]
                flow = Flow(
                    current_kph=float(d["currentSpeed"]),
                    free_flow_kph=float(d["freeFlowSpeed"]),
                    confidence=float(d.get("confidence", 1.0)),
                    closed=bool(d.get("roadClosure", False)),
                )
            except (httpx.HTTPError, KeyError, ValueError):
                flow = None  # no data for this point (e.g. off-network); treat as unknown
        self.cache[key] = (time.time(), flow)
        return flow
