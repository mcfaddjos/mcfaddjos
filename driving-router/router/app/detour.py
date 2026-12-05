"""Turn jammed traffic samples into Valhalla exclude_polygons so it routes around them."""
from .geo import haversine_km

JAM_SLOWDOWN = 2.0      # current speed at or below half of free flow
MIN_CONFIDENCE = 0.5
BOX_DEG = 0.0015        # ~150 m half-width
KEEP_CLEAR_KM = 0.4     # never exclude near origin/destination (Valhalla would fail)
MAX_POLYGONS = 12


def is_jam(flow) -> bool:
    return flow is not None and (flow.closed or (flow.slowdown >= JAM_SLOWDOWN and flow.confidence >= MIN_CONFIDENCE))


def exclude_polygons(jams, origin, destination) -> list[list[list[float]]]:
    """Small square rings ([lon, lat] order, as Valhalla expects) around the worst jams."""
    jams = sorted(jams, key=lambda j: -j[2])  # (lat, lon, slowdown): worst first
    polys = []
    for lat, lon, _ in jams:
        if min(haversine_km((lat, lon), origin), haversine_km((lat, lon), destination)) < KEEP_CLEAR_KM:
            continue
        d = BOX_DEG
        polys.append([[lon - d, lat - d], [lon + d, lat - d], [lon + d, lat + d], [lon - d, lat + d], [lon - d, lat - d]])
        if len(polys) >= MAX_POLYGONS:
            break
    return polys
