#!/usr/bin/env python3
"""Refresh the reviewed OSRM route snapshot used by the access maps."""
from datetime import date
import json
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/geo/osrm_routes.geojson"
ROUTES = {
    "airport_salekhard": ((66.611, 66.5908), (66.60955, 66.53373)),
    "salekhard_harp": ((66.60955, 66.53373), (65.80806, 66.80139)),
    "harp_plateau": ((65.80806, 66.80139), (65.492833, 66.954139)),
}


def main() -> None:
    features = []
    for route_id, (origin, destination) in ROUTES.items():
        url = (
            "https://router.project-osrm.org/route/v1/driving/"
            f"{origin[0]},{origin[1]};{destination[0]},{destination[1]}"
            "?overview=full&geometries=geojson&steps=false"
        )
        response = requests.get(
            url,
            headers={"User-Agent": "rave-iz-business-plan/1.0 (educational cartography)"},
            timeout=45,
        )
        response.raise_for_status()
        data = response.json()
        if data.get("code") != "Ok" or not data.get("routes"):
            raise ValueError(f"OSRM returned no route for {route_id}: {data.get('message')}")
        route = data["routes"][0]
        waypoints = data["waypoints"]
        coordinates = route["geometry"]["coordinates"]
        if len(coordinates) < 2:
            raise ValueError(f"OSRM returned an invalid geometry for {route_id}")
        features.append({
            "type": "Feature",
            "properties": {
                "route_id": route_id,
                "distance_m": route["distance"],
                "duration_s": route["duration"],
                "origin_snap_m": waypoints[0]["distance"],
                "destination_snap_m": waypoints[1]["distance"],
                "show_gap": route_id == "harp_plateau" and waypoints[1]["distance"] > 100,
                "source": "OSRM / OpenStreetMap",
                "source_url": url,
                "accessed_at": date.today().isoformat(),
                "status": "recalculated",
                "road_status": "unverified",
                "seasonality": "unverified",
            },
            "geometry": route["geometry"],
        })
        print(f"{route_id}: {route['distance'] / 1000:.1f} км")
    OUT.write_text(json.dumps({
        "type": "FeatureCollection",
        "name": "OSRM driving routes on the OpenStreetMap road network",
        "attribution": "© OpenStreetMap contributors; OSRM",
        "features": features,
    }, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"Saved {OUT}")


if __name__ == "__main__":
    main()
