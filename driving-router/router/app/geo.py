"""Polyline decoding and distance helpers."""
import math


def decode_polyline(encoded: str, precision: int = 6) -> list[tuple[float, float]]:
    """Decode a Google-style encoded polyline (Valhalla uses precision 6) to (lat, lon)."""
    coords, index, lat, lon = [], 0, 0, 0
    factor = 10 ** precision
    while index < len(encoded):
        for which in (0, 1):
            shift = result = 0
            while True:
                b = ord(encoded[index]) - 63
                index += 1
                result |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            delta = ~(result >> 1) if result & 1 else result >> 1
            if which == 0:
                lat += delta
            else:
                lon += delta
        coords.append((lat / factor, lon / factor))
    return coords


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(h))


def sample_indices(shape: list[tuple[float, float]], every_km: float, max_samples: int) -> list[int]:
    """Shape indices roughly every `every_km` along the line (always includes the first point)."""
    if not shape:
        return []
    total = sum(haversine_km(shape[i], shape[i + 1]) for i in range(len(shape) - 1))
    step = max(every_km, total / max_samples) if total else every_km
    picks, travelled, next_at = [0], 0.0, step
    for i in range(1, len(shape)):
        travelled += haversine_km(shape[i - 1], shape[i])
        if travelled >= next_at:
            picks.append(i)
            next_at += step
    return picks
