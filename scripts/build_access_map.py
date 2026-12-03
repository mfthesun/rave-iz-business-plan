"""Location map in UTM 41N. GeoNames town centres and published plateau reference.

Exports 2400×1350 px PNGs with projector-readable cartography:
true-north arrow, metric scale bar, legend, source line, CRS note.
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from PIL import Image
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.map_components import (
    FALLBACK_BG,
    NIGHT,
    SIGNAL,
    SNOW,
    INK,
    SAND,
    px,
    EXPORT_W,
    EXPORT_H,
    _DPI,
    draw_north_arrow,
    draw_scale_bar,
    geographic_north_vector,
)

# ---------------------------------------------------------------------------
# Geographic setup
# ---------------------------------------------------------------------------
forward = Transformer.from_crs(4326, 32641, always_xy=True)
inverse = Transformer.from_crs(32641, 4326, always_xy=True)

sites = [
    ("Салехард", 66.60955, 66.53373),
    ("Харп", 65.80806, 66.80139),
    ("Плато Рай‑Из", 65.492833, 66.954139),
]

local = "--arrival" in sys.argv
offline = "--offline" in sys.argv
if local:
    sites = [sites[0], ("Аэропорт Салехард", 66.611, 66.5908)]

# Centre point (lon, lat) then transform to UTM
centre_lon, centre_lat = (66.61, 66.562) if local else (65.99, 66.75)
x, y = forward.transform(centre_lon, centre_lat)

# Extent in metres (west, east, south, north)
extent = [x - 55000, x + 55000, y - 31000, y + 31000]
scale_length_m = 20000
scale_label = "20 км"
if local:
    extent = [x - 10000, x + 10000, y - 5625, y + 5625]
    scale_length_m = 5000
    scale_label = "5 км"

zoom = 13 if local else 11

# Resolution for tile sampling
nx, ny = 1600, 1200
xx, yy = np.meshgrid(np.linspace(*extent[:2], nx), np.linspace(extent[3], extent[2], ny))
lon, lat = inverse.transform(xx, yy)


# ---------------------------------------------------------------------------
# Tile sampling (with graceful offline fallback)
# ---------------------------------------------------------------------------
def sample_tiles(service: str, level: int, osm: bool = False) -> np.ndarray | None:
    world = 256 * 2**level
    tile_px = ((lon + 180) / 360 * world).astype(int)
    tile_py = (
        (1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) * world / 2
    ).astype(int)
    tiles = [
        (i, j)
        for i in range(tile_px.min() // 256, tile_px.max() // 256 + 1)
        for j in range(tile_py.min() // 256, tile_py.max() // 256 + 1)
    ]

    def tile_url(i: int, j: int) -> str:
        if osm:
            return f"https://tile.openstreetmap.org/{level}/{i}/{j}.png"
        return (
            f"https://services.arcgisonline.com/arcgis/rest/services/"
            f"{service}/MapServer/tile/{level}/{j}/{i}?blankTile=false"
        )

    def fetch(url: str, timeout: int):
        request = Request(url, headers={"User-Agent": "rave-iz-business-plan/1.0 (educational cartography)"})
        return urlopen(request, timeout=timeout)

    try:
        with fetch(tile_url(*tiles[0]), timeout=5) as resp:
            if resp.status != 200:
                return None
    except URLError:
        return None

    def tile(pair):
        i, j = pair
        try:
            with fetch(tile_url(i, j), timeout=8) as resp:
                return pair, np.asarray(Image.open(BytesIO(resp.read())).convert("RGB"))
        except URLError:
            return pair, None

    bg = np.empty((*xx.shape, 3), dtype=np.uint8)
    bg.fill(220)
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(tile, tiles))

    ok = 0
    for (i, j), img in results:
        if img is None:
            continue
        mask = (tile_px // 256 == i) & (tile_py // 256 == j)
        bg[mask] = img[tile_py[mask] % 256, tile_px[mask] % 256]
        ok += 1

    if ok == 0:
        return None
    return bg


# Muted relief supplies terrain context; OSM supplies the real road network.
tiles_ok = False
roads_ok = False
bg = None if offline else sample_tiles("Elevation/World_Hillshade", zoom)
if bg is not None:
    tiles_ok = True
    shade = bg.mean(axis=2)
    tint = sample_tiles("World_Shaded_Relief", 9)
    if tint is not None:
        tint = tint.astype(float)
        bg = np.clip(
            tint * 0.46 + 255 * 0.54 - (255 - shade[:, :, None]) * 1.9, 0, 255
        ).astype("uint8")
    else:
        bg = np.clip(240 - (255 - shade[:, :, None]) * 0.8, 0, 255).astype("uint8")

road_bg = None if offline else sample_tiles("osm", zoom, osm=True)
if road_bg is not None:
    roads_ok = True
    bg = road_bg if bg is None else np.clip(bg.astype(float) * 0.58 + road_bg.astype(float) * 0.42, 0, 255).astype("uint8")
if bg is None:
    bg = np.full((*xx.shape, 3), 237, dtype=np.uint8)


# ---------------------------------------------------------------------------
# Build the map
# ---------------------------------------------------------------------------
fig = plt.figure(figsize=(EXPORT_W / _DPI, EXPORT_H / _DPI), dpi=_DPI, facecolor=SNOW)

# The map uses the full slide; its legend stays inside the mapped area.
ax = fig.add_axes([0.04, 0.10, 0.92, 0.76], facecolor=FALLBACK_BG)
ax.set_aspect("equal", adjustable="box")

# Title
map_title = "Схема прибытия" if local else "Расположение площадки"
fig.text(
    0.50,
    0.96,
    map_title,
    fontsize=px(42),
    fontweight="bold",
    color=INK,
    ha="center",
    va="top",
)

# Background image or fallback grid
if tiles_ok or roads_ok:
    ax.imshow(bg, extent=extent, alpha=0.92, interpolation="bilinear")
else:
    # Deliberate scheme styling — light warm background with faint grid
    ax.imshow(bg, extent=extent, alpha=0.85, interpolation="bilinear")
    # Faint grid lines
    grid_color = "#D8D4C8"
    for gx in np.linspace(extent[0], extent[1], 7)[1:-1]:
        ax.axvline(gx, color=grid_color, lw=0.8, linestyle="--", alpha=0.7)
    for gy in np.linspace(extent[2], extent[3], 7)[1:-1]:
        ax.axhline(gy, color=grid_color, lw=0.8, linestyle="--", alpha=0.7)
    # Fallback notice inside the map frame
    ax.text(
        (extent[0] + extent[1]) / 2,
        (extent[2] + extent[3]) / 2,
        "Подложка недоступна\n— схематичное расположение объектов",
        ha="center",
        va="center",
        fontsize=px(26),
        color=INK,
        alpha=0.35,
        wrap=True,
    )

# Plot sites
for name, lon_site, lat_site in sites:
    a, b = forward.transform(lon_site, lat_site)
    if name.startswith(("Плато", "Аэропорт")):
        marker, color = ("^", SIGNAL)
        edgecolor = SNOW
        size = 160
    else:
        marker, color = ("o", NIGHT)
        edgecolor = SNOW
        size = 120

    ax.scatter(
        a,
        b,
        marker=marker,
        s=size,
        color=color,
        edgecolor=edgecolor,
        linewidths=1.8,
        zorder=5,
    )
    ax.annotate(
        name,
        (a, b),
        xytext=(0, 16),
        textcoords="offset points",
        ha="center",
        va="bottom",
        fontweight="bold",
        fontsize=px(28),
        color=INK,
        bbox=dict(facecolor=SNOW, alpha=0.92, edgecolor="none", pad=3),
        zorder=6,
    )

# Routes follow the saved OSRM geometry; no off-network connector is invented.
route_data = json.loads((ROOT / "data/geo/osrm_routes.geojson").read_text(encoding="utf-8"))
route_ids = {"airport_salekhard"} if local else {"salekhard_harp", "harp_plateau"}
for feature in route_data["features"]:
    properties = feature["properties"]
    if properties["route_id"] not in route_ids:
        continue
    coordinates = feature["geometry"]["coordinates"]
    route_x, route_y = forward.transform(*zip(*coordinates))
    ax.plot(route_x, route_y, color=SNOW, lw=6.0, zorder=3)
    ax.plot(route_x, route_y, color=SIGNAL, lw=3.2, zorder=4)
    if properties["show_gap"]:
        end_x, end_y = route_x[-1], route_y[-1]
        ax.scatter(end_x, end_y, s=70, marker="o", color=SNOW, edgecolor=SIGNAL, linewidths=2.2, zorder=6)
        ax.annotate(
            f"Конец автомаршрута OSM\n{properties['destination_snap_m'] / 1000:.1f} км до точки".replace(".", ","),
            (end_x, end_y),
            xytext=(14, -58),
            textcoords="offset points",
            fontsize=px(20),
            color=INK,
            bbox=dict(facecolor=SNOW, alpha=0.94, edgecolor="none", pad=3),
            zorder=7,
        )

# North arrow — geographic north projected into UTM 41N.
# unit is metres per design unit (original script used 82000 for both maps)
unit = (extent[1] - extent[0]) / 82000
nx_pos = extent[1] - 6000 * unit
ny_pos = extent[3] - 11500 * unit
tn_dx, tn_dy = geographic_north_vector(
    nx_pos,
    ny_pos,
    inverse=inverse,
    forward=forward,
    lat_step=0.045 * unit,
)
arrow_len = 2500 * unit

draw_north_arrow(
    ax,
    nx_pos,
    ny_pos,
    length=arrow_len,
    dx=tn_dx,
    dy=tn_dy,
    color=INK,
    lw=2.2,
)

# Scale bar — lower-left corner
sx = extent[0] + 3000 * unit
sy = extent[2] + 3500 * unit
draw_scale_bar(
    ax,
    sx,
    sy,
    length_m=scale_length_m,
    label=scale_label,
    color=INK,
    lw=3.5,
)

# Compact on-map legend; explanations belong on the slide, not beside the map.
legend = ax.legend(
    handles=[
        Line2D([0], [0], marker="o", color="none", markerfacecolor=NIGHT, markeredgecolor=SNOW, markersize=10, label="Населённый пункт"),
        Line2D([0], [0], marker="^", color="none", markerfacecolor=SIGNAL, markeredgecolor=SNOW, markersize=11, label="Аэропорт" if local else "Точка на плато"),
        Line2D([0], [0], color=SIGNAL, lw=3.2, label="Маршрут OSM"),
    ],
    loc="upper right",
    bbox_to_anchor=(0.98, 0.65),
    title="Условные обозначения",
    fontsize=px(22),
    title_fontsize=px(24),
    facecolor=SNOW,
    edgecolor="none",
    framealpha=0.94,
    borderpad=0.7,
    labelspacing=0.6,
)
legend.set_zorder(8)

# Bottom metadata lines — non-overlapping, two rows
base_source = (
    "Точки: GeoNames, OurAirports. Подложка и дороги: Esri, © OpenStreetMap contributors. Маршрут: OSRM."
    if local
    else "Точки: GeoNames, «Почвоведение». Подложка и дороги: Esri, © OpenStreetMap contributors. Маршруты: OSRM."
)
source_line = base_source if tiles_ok or roads_ok else f"{base_source} Подложка недоступна."
if not roads_ok:
    print("WARNING: OSM road tiles unavailable; saved OSRM routes remain visible.")

# Row 1: source (left) + disclaimer right
fig.text(0.04, 0.035, source_line, fontsize=px(20), color=INK, ha="left", va="bottom")
fig.text(
    0.96,
    0.035,
    "Не кадастр; сезонность дорог не проверена.",
    fontsize=px(20),
    color=INK,
    ha="right",
    va="bottom",
)

# Row 2: CRS note (left) + date (right)
crs_line = "Истинный север. СК: WGS84 / UTM 41N (EPSG:32641). Метрическая линейка."
fig.text(0.04, 0.012, crs_line, fontsize=px(20), color=INK, ha="left", va="bottom")
fig.text(0.96, 0.012, "Срез 01.12.2026.", fontsize=px(20), color=INK, ha="right", va="bottom")

# Map frame
for spine in ax.spines.values():
    spine.set_edgecolor(INK)
    spine.set_linewidth(1.2)

ax.set_xlim(extent[0], extent[1])
ax.set_ylim(extent[2], extent[3])
ax.set_xticks([])
ax.set_yticks([])

out_name = "arrival.png" if local else "access.png"
out_path = ROOT / "outputs/maps" / out_name
out_path.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(out_path, dpi=_DPI, facecolor=SNOW, edgecolor="none", pad_inches=0)
plt.close(fig)
print(f"Saved {out_path}  ({EXPORT_W}×{EXPORT_H})")
