from app.detour import exclude_polygons, is_jam
from app.traffic import Flow


def test_is_jam():
    assert is_jam(Flow(30, 90, 0.9, False))
    assert not is_jam(Flow(70, 90, 0.9, False))
    assert not is_jam(Flow(30, 90, 0.2, False))  # low confidence
    assert is_jam(Flow(0, 90, 0.1, True))        # closures always count
    assert not is_jam(None)


def test_polygons_skip_endpoints_and_are_closed_lon_lat():
    origin, dest = (41.80, -71.40), (42.00, -71.40)
    jams = [(41.801, -71.40, 5.0), (41.90, -71.40, 3.0)]  # first is next to origin
    polys = exclude_polygons(jams, origin, dest)
    assert len(polys) == 1
    ring = polys[0]
    assert ring[0] == ring[-1]
    assert -71.41 < ring[0][0] < -71.39 and 41.89 < ring[0][1] < 41.91  # [lon, lat]
