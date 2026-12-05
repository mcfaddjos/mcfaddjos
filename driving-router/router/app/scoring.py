"""Re-time a Valhalla route using live traffic samples."""
from .geo import decode_polyline, sample_indices
from .traffic import Flow


def slowdown_for_range(samples: dict[int, Flow | None], begin: int, end: int) -> float:
    """Average slowdown of samples inside [begin, end]; falls back to the nearest sample."""
    inside = [f.slowdown for i, f in samples.items() if begin <= i <= end and f is not None]
    if inside:
        return sum(inside) / len(inside)
    known = [(abs(i - begin), f) for i, f in samples.items() if f is not None]
    return min(known, key=lambda t: t[0])[1].slowdown if known else 1.0


def retime_leg(leg: dict, samples: dict[int, Flow | None]) -> float:
    """Traffic-adjusted seconds for one Valhalla leg (sum over maneuvers)."""
    total = 0.0
    for m in leg["maneuvers"]:
        total += m["time"] * slowdown_for_range(samples, m["begin_shape_index"], m["end_shape_index"])
    return total


def leg_sample_points(leg: dict, every_km: float = 1.5, max_samples: int = 40):
    shape = decode_polyline(leg["shape"])
    return {i: shape[i] for i in sample_indices(shape, every_km, max_samples)}
