#!/usr/bin/env python3
"""Prepare reviewed local inputs for the deterministic pilot context map."""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.map_components import SNOW, sample_tiles

DATA = ROOT / "data/geo/pilot_context"
POINTS = DATA / "points.csv"
ROUTES = ROOT / "data/geo/osrm_routes.geojson"
DATE = "2026-12-04"
FORWARD = Transformer.from_crs(4326, 32641, always_xy=True)
INVERSE = Transformer.from_crs(32641, 4326, always_xy=True)


def load_points():
    with POINTS.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def expand_bounds(coordinates, aspect: float, margin: float = 0.12):
    x, y = FORWARD.transform(*zip(*coordinates))
    west, east, south, north = min(x), max(x), min(y), max(y)
    dx, dy = (east - west) * margin, (north - south) * margin
    west, east, south, north = west - dx, east + dx, south - dy, north + dy
    width, height = east - west, north - south
    if width / height < aspect:
        extra = (height * aspect - width) / 2
        west, east = west - extra, east + extra
    else:
        extra = (width / aspect - height) / 2
        south, north = south - extra, north + extra
    return {"west": west, "east": east, "south": south, "north": north}


def build_connections(points):
    by_id = {row["object_id"]: row for row in points}
    routes = {
        feature["properties"]["route_id"]: feature
        for feature in json.loads(ROUTES.read_text(encoding="utf-8"))["features"]
    }

    def line(route_id, name, status, style, geometry, source_url, geometry_status):
        return {
            "type": "Feature",
            "properties": {
                "connection_id": route_id,
                "name": name,
                "status": status,
                "line_style": style,
                "source": "OSRM / OpenStreetMap" if style in {"confirmed", "context"} else "OpenStreetMap and cited transport sources",
                "source_url": source_url,
                "accessed_at": DATE,
                "geometry_status": geometry_status,
            },
            "geometry": {"type": "LineString", "coordinates": geometry},
        }

    def segment(first, second):
        return [
            [float(by_id[first]["lon"]), float(by_id[first]["lat"])],
            [float(by_id[second]["lon"]), float(by_id[second]["lat"])],
        ]

    features = [
        line(
            "airport_salekhard",
            "Аэропорт Салехард — Салехард",
            "recalculated",
            "confirmed",
            routes["airport_salekhard"]["geometry"]["coordinates"],
            "https://router.project-osrm.org/",
            "osrm_geometry",
        ),
        line(
            "salekhard_labytnangi",
            "Связь через Обь; режим и стоимость требуют подтверждения",
            "unverified",
            "potential",
            segment("salekhard", "labytnangi"),
            "https://yamal-media.ru/narrative/paromnaja-pereprava-salehard-labytnangi",
            "schematic_connection_not_navigation",
        ),
        line(
            "labytnangi_harp",
            "Ж/д связь Лабытнанги — Харп; расписание требует подтверждения",
            "unverified_geometry",
            "potential",
            segment("labytnangi", "harp"),
            "https://travel.yandex.ru/trains/labytnangi--kharp/",
            "schematic_connection_exact_osm_geometry_unavailable",
        ),
        line(
            "harp_plateau_context",
            "Контекст будущего курорта, не маршрут пилота",
            "unverified",
            "context",
            routes["harp_plateau"]["geometry"]["coordinates"],
            "https://router.project-osrm.org/",
            "osrm_geometry_context_only",
        ),
    ]
    document = {
        "type": "FeatureCollection",
        "name": "Pilot context connections; line styles encode verification status",
        "features": features,
    }
    (DATA / "connections.geojson").write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return features


def prepare_basemap(name, bounds, zoom):
    extent = [bounds["west"], bounds["east"], bounds["south"], bounds["north"]]
    xx, yy = np.meshgrid(
        np.linspace(extent[0], extent[1], 1200),
        np.linspace(extent[3], extent[2], 900),
    )
    lon, lat = INVERSE.transform(xx, yy)
    background = sample_tiles("osm", zoom, lon=lon, lat=lat, shape=xx.shape, osm=True)
    if background is None:
        raise RuntimeError(f"OSM tiles unavailable while preparing {name}; existing cache left unchanged")
    snow = np.array([int(SNOW.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)])
    muted = np.clip(background.astype(float) * 0.58 + snow * 0.42, 0, 255).astype("uint8")
    path = DATA / f"{name}_basemap.png"
    Image.fromarray(muted).save(path, optimize=True)
    return {
        "file": path.name,
        "bounds": bounds,
        "zoom": zoom,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def main():
    points = load_points()
    connections = build_connections(points)
    regional_coordinates = [
        [float(row["lon"]), float(row["lat"])]
        for row in points
        if row["scope"] == "regional"
    ]
    for feature in connections:
        regional_coordinates.extend(feature["geometry"]["coordinates"])
    local_coordinates = [
        [float(row["lon"]), float(row["lat"])]
        for row in points
        if row["scope"] == "local"
    ]
    regional_bounds = expand_bounds(regional_coordinates, aspect=1.46)
    local_bounds = expand_bounds(local_coordinates, aspect=1.12)
    metadata = {
        "source": "© OpenStreetMap contributors",
        "source_url": "https://www.openstreetmap.org/copyright",
        "license": "ODbL 1.0",
        "tile_url": "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        "accessed_at": DATE,
        "maps": {
            "regional": prepare_basemap("regional", regional_bounds, 11),
            "local": prepare_basemap("local", local_bounds, 15),
        },
    }
    (DATA / "basemaps.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Prepared {DATA / 'basemaps.json'}")


if __name__ == "__main__":
    main()
