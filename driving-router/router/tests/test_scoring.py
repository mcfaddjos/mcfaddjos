import math

from app.geo import decode_polyline, sample_indices
from app.scoring import retime_leg, slowdown_for_range
from app.traffic import Flow


def encode(coords, precision=6):
    out, plat, plon, f = [], 0, 0, 10**precision
    for lat, lon in coords:
        for v, prev in ((round(lat * f), plat), (round(lon * f), plon)):
            d = v - prev
            d = ~(d << 1) if d < 0 else d << 1
            while d >= 0x20:
                out.append(chr((0x20 | (d & 0x1F)) + 63))
                d >>= 5
            out.append(chr(d + 63))
        plat, plon = round(lat * f), round(lon * f)
    return "".join(out)


def test_polyline_roundtrip():
    pts = [(41.8240, -71.4128), (41.8300, -71.4000), (41.7000, -71.5000)]
    got = decode_polyline(encode(pts))
    assert all(math.isclose(a, b, abs_tol=1e-6) for p, q in zip(pts, got) for a, b in zip(p, q))


def test_sampling_spacing():
    line = [(41.0 + i * 0.01, -71.0) for i in range(100)]  # ~110 km north
    idx = sample_indices(line, every_km=10, max_samples=40)
    assert idx[0] == 0 and 10 <= len(idx) <= 13


def test_slowdown_and_retime():
    jam = Flow(current_kph=30, free_flow_kph=90, confidence=1, closed=False)
    clear = Flow(current_kph=90, free_flow_kph=90, confidence=1, closed=False)
    samples = {0: clear, 5: jam, 9: None}
    assert slowdown_for_range(samples, 4, 6) == 3.0
    assert slowdown_for_range(samples, 8, 9) == 3.0  # nearest known sample
    leg = {"maneuvers": [
        {"time": 60, "begin_shape_index": 0, "end_shape_index": 2},
        {"time": 60, "begin_shape_index": 3, "end_shape_index": 7},
    ]}
    assert retime_leg(leg, samples) == 60 + 180


def test_closure_is_infinite():
    assert Flow(0, 50, 1, closed=True).slowdown == float("inf")
