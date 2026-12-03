import json
import math
from pathlib import Path

import pytest


ROUTES = Path(__file__).resolve().parents[1] / "data/geo/osrm_routes.geojson"


def load_routes():
    return json.loads(ROUTES.read_text(encoding="utf-8"))


def test_osrm_routes_are_real_geometries_with_sources():
    data = load_routes()
    features = {feature["properties"]["route_id"]: feature for feature in data["features"]}
    assert set(features) == {"airport_salekhard", "salekhard_harp", "harp_plateau"}
    for route_id, feature in features.items():
        properties = feature["properties"]
        coordinates = feature["geometry"]["coordinates"]
        assert feature["geometry"]["type"] == "LineString"
        assert len(coordinates) > 100, route_id
        assert properties["distance_m"] > 0
        assert properties["source"] == "OSRM / OpenStreetMap"
        assert len(properties["accessed_at"]) == 10
        assert properties["seasonality"] == "unverified"
        assert all(math.isfinite(value) for point in coordinates for value in point)


@pytest.mark.parametrize(
    ("route_id", "expected_km"),
    [("airport_salekhard", 12.4), ("salekhard_harp", 56.1), ("harp_plateau", 33.9)],
)
def test_osrm_route_distances(route_id, expected_km):
    data = load_routes()
    feature = next(item for item in data["features"] if item["properties"]["route_id"] == route_id)
    assert feature["properties"]["distance_m"] == pytest.approx(expected_km * 1000, abs=100)


def test_plateau_route_does_not_imply_a_road_to_the_reference_point():
    data = load_routes()
    feature = next(item for item in data["features"] if item["properties"]["route_id"] == "harp_plateau")
    assert feature["properties"]["destination_snap_m"] > 1600
    assert feature["properties"]["show_gap"] is True
