#!/usr/bin/env python3
"""Build the deterministic offline pilot context map from reviewed local data."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.map_components import (
    _DPI,
    EXPORT_H,
    EXPORT_W,
    INK,
    NIGHT,
    SAND,
    SIGNAL,
    SNOW,
    draw_north_arrow,
    draw_scale_bar,
    geographic_north_vector,
    px,
)

DATA = ROOT / "data/geo/pilot_context"
FORWARD = Transformer.from_crs(4326, 32641, always_xy=True)
INVERSE = Transformer.from_crs(32641, 4326, always_xy=True)
TITLE = "Пилотное событие: потенциальная локация и транспортный контекст"
SUBTITLE = (
    "Лабытнанги — кандидат для проработки пилота. Харп и Рай-Из показаны как контекст "
    "будущего курорта, а не как подтвержденный маршрут пилотного события"
)
LIMITATION = (
    "Не является кадастром или навигационной схемой. Локация, партнеры, маршрут, сезонность, "
    "время и стоимость трансфера не подтверждены. Рай-Из показан как контекст будущего курорта"
)


def load_inputs():
    with (DATA / "points.csv").open(encoding="utf-8", newline="") as handle:
        points = list(csv.DictReader(handle))
    basemaps = json.loads((DATA / "basemaps.json").read_text(encoding="utf-8"))
    connections = json.loads((DATA / "connections.geojson").read_text(encoding="utf-8"))
    return points, basemaps, connections


def extent(bounds):
    return [bounds["west"], bounds["east"], bounds["south"], bounds["north"]]


def draw_base(ax, name, basemaps):
    map_data = basemaps["maps"][name]
    bounds = extent(map_data["bounds"])
    image = plt.imread(DATA / map_data["file"])
    ax.imshow(image, extent=bounds, interpolation="bilinear", zorder=0)
    ax.set_xlim(bounds[:2])
    ax.set_ylim(bounds[2:])
    ax.set_aspect("equal", adjustable="box")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_edgecolor(INK)
        spine.set_linewidth(1.2)
    return bounds


def add_true_north(ax, bounds):
    width, height = bounds[1] - bounds[0], bounds[3] - bounds[2]
    x, y = bounds[1] - width * 0.055, bounds[3] - height * 0.12
    dx, dy = geographic_north_vector(x, y, inverse=INVERSE, forward=FORWARD, lat_step=0.001)
    draw_north_arrow(ax, x, y, length=height * 0.04, dx=dx, dy=dy, color=INK, lw=2.2)


def add_scale(ax, bounds, length_m, label):
    width, height = bounds[1] - bounds[0], bounds[3] - bounds[2]
    draw_scale_bar(
        ax,
        bounds[0] + width * 0.05,
        bounds[2] + height * 0.055,
        length_m=length_m,
        label=label,
        color=INK,
        lw=3.5,
    )


def point_style(kind):
    return {
        "city": ("o", NIGHT, 120),
        "town": ("o", NIGHT, 120),
        "airport": ("^", SIGNAL, 170),
        "station": ("s", NIGHT, 130),
        "pilot_venue": ("D", SIGNAL, 150),
        "lodging_main": ("s", SIGNAL, 140),
        "lodging_additional": ("s", SIGNAL, 140),
        "future_resort": ("^", SAND, 180),
    }[kind]


def draw_points(ax, points, scope):
    labels = {
        "salekhard_airport": "Аэропорт\nСалехарда",
        "labytnangi_station": "Ж/д вокзал",
        "plateau": "Условная точка\nРай-Из",
        "gdk_30_victory": "ГДК «30 лет Победы»",
        "seven_lbt": "«Семь лиственниц»",
        "priuralye": "«Приуралье»",
    }
    offsets = {
        "salekhard": (12, 18),
        "salekhard_airport": (12, 18),
        "labytnangi": (-14, 18),
        "harp": (0, 18),
        "plateau": (0, 18),
        "labytnangi_station": (-16, 18),
        "gdk_30_victory": (16, -42),
        "seven_lbt": (16, -44),
        "priuralye": (-16, -48),
    }
    for row in points:
        if row["scope"] != scope:
            continue
        object_id = row["object_id"]
        x, y = FORWARD.transform(float(row["lon"]), float(row["lat"]))
        marker, color, size = point_style(row["kind"])
        ax.scatter(x, y, marker=marker, s=size, color=color, edgecolor=SNOW, linewidths=1.8, zorder=6)
        dx, dy = offsets[object_id]
        ax.annotate(
            labels.get(object_id, row["name"]),
            (x, y),
            xytext=(dx, dy),
            textcoords="offset points",
            ha="left" if dx > 0 else "right" if dx < 0 else "center",
            va="bottom" if dy > 0 else "top",
            fontsize=px(24 if scope == "local" else 26),
            fontweight="bold",
            color=INK,
            bbox=dict(facecolor=SNOW, alpha=0.92, edgecolor="none", pad=2.5),
            zorder=7,
        )


def draw_connections(ax, connections):
    labels = {
        "salekhard_labytnangi": ("р. Обь\nсвязь; режим и стоимость\nтребуют подтверждения", (120, 28)),
        "labytnangi_harp": ("ж/д связь; расписание\nтребует подтверждения", (0, -46)),
        "harp_plateau_context": ("контекст будущего курорта,\nне маршрут пилота", (12, 26)),
    }
    for feature in connections["features"]:
        properties = feature["properties"]
        coordinates = feature["geometry"]["coordinates"]
        x, y = FORWARD.transform(*zip(*coordinates))
        style = properties["line_style"]
        color = SAND if style == "context" else SIGNAL
        linestyle = "solid" if style == "confirmed" else (0, (5, 4)) if style == "potential" else (0, (3, 3))
        ax.plot(x, y, color=color, lw=3.0, linestyle=linestyle, zorder=4)
        if properties["connection_id"] in labels:
            text, offset = labels[properties["connection_id"]]
            middle = len(x) // 2
            ax.annotate(
                text,
                (x[middle], y[middle]),
                xytext=offset,
                textcoords="offset points",
                ha="center",
                fontsize=px(18),
                color=INK,
                bbox=dict(facecolor=SNOW, alpha=0.92, edgecolor="none", pad=2.5),
                zorder=5,
            )


def legend_handles():
    return [
        Line2D([0], [0], marker="o", color="none", markerfacecolor=NIGHT, markersize=9, label="Населённый пункт"),
        Line2D([0], [0], marker="^", color="none", markerfacecolor=SIGNAL, markersize=10, label="Аэропорт"),
        Line2D([0], [0], marker="s", color="none", markerfacecolor=NIGHT, markersize=9, label="Железнодорожный вокзал"),
        Line2D([0], [0], marker="D", color="none", markerfacecolor=SIGNAL, markersize=9, label="Потенциальная площадка пилота"),
        Line2D([0], [0], marker="s", color="none", markerfacecolor=SIGNAL, markersize=9, label="Потенциальное размещение"),
        Line2D([0], [0], marker="^", color="none", markerfacecolor=SAND, markersize=10, label="Условная точка будущего курорта"),
        Line2D([0], [0], color=SIGNAL, lw=3, linestyle="solid", label="Подтвержденная геоданными дорожная связь"),
        Line2D([0], [0], color=SIGNAL, lw=3, linestyle=(0, (5, 4)), label="Связь или трансфер, требующие подтверждения"),
        Line2D([0], [0], color=SAND, lw=3, linestyle=(0, (3, 3)), label="Контекст будущего курорта, не маршрут пилота"),
    ]


def build_document(points, basemaps, connections, offline):
    return {
        "title": TITLE,
        "subtitle": SUBTITLE,
        "date": "2026-12-04",
        "input_crs": "EPSG:4326",
        "metric_crs": "EPSG:32641",
        "north": "true geographic north calculated from EPSG:4326",
        "offline": offline,
        "bounds": {name: basemaps["maps"][name]["bounds"] for name in ("regional", "local")},
        "scale_bars": {"regional": "20 km", "local": "200 m"},
        "points": points,
        "connections": [feature["properties"] for feature in connections["features"]],
        "basemaps": basemaps,
        "sources": [
            "GeoNames",
            "OurAirports",
            "© OpenStreetMap contributors",
            "OSRM",
            "official pilot-object sites and cited reference pages in docs/research/pilot_context_sources.md",
        ],
        "limitations": [
            LIMITATION,
            "Приуралье: recalculated address match, not an official hotel geocode",
            "Labytnangi—Harp railway connection is confirmed, but its exact OSM geometry was unavailable; only a schematic dashed connection is shown",
            "Salekhard—Labytnangi is a seasonal crossing, not a permanent road; time, price and current operation are unverified",
            "No walking route or agreed venue/hotel capacity is shown",
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="confirm that only reviewed local inputs are used")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/maps/pilot_context_map.png")
    args = parser.parse_args(argv)
    points, basemaps, connections = load_inputs()

    fig = plt.figure(figsize=(EXPORT_W / _DPI, EXPORT_H / _DPI), dpi=_DPI, facecolor=SNOW)
    fig.text(0.5, 0.975, TITLE, fontsize=px(42), fontweight="bold", color=INK, ha="center", va="top")
    fig.text(0.5, 0.935, SUBTITLE, fontsize=px(22), color=INK, ha="center", va="top")
    fig.text(0.04, 0.875, "Транспортный контекст", fontsize=px(26), fontweight="bold", color=INK, ha="left")
    fig.text(0.69, 0.875, "Центр Лабытнанги", fontsize=px(26), fontweight="bold", color=INK, ha="left")

    regional = fig.add_axes([0.04, 0.27, 0.60, 0.58])
    local = fig.add_axes([0.69, 0.36, 0.27, 0.48])
    regional_bounds = draw_base(regional, "regional", basemaps)
    local_bounds = draw_base(local, "local", basemaps)
    draw_connections(regional, connections)
    draw_points(regional, points, "regional")
    draw_points(local, points, "local")
    add_true_north(regional, regional_bounds)
    add_true_north(local, local_bounds)
    add_scale(regional, regional_bounds, 20000, "20 км")
    add_scale(local, local_bounds, 200, "200 м")

    legend = fig.legend(
        handles=legend_handles(),
        loc="lower left",
        bbox_to_anchor=(0.04, 0.13),
        ncol=3,
        title="Условные обозначения",
        fontsize=px(20),
        title_fontsize=px(22),
        facecolor=SNOW,
        edgecolor="none",
        framealpha=0.94,
        borderpad=0.6,
        labelspacing=0.45,
        columnspacing=1.0,
        handlelength=2.2,
    )
    legend.set_zorder(9)

    fig.text(
        0.04,
        0.055,
        "GeoNames, OurAirports, © OpenStreetMap contributors, OSRM; объекты пилота — официальные сайты и справочные сведения, дата обращения 04.12.2026. Схема команды.",
        fontsize=px(18),
        color=INK,
        ha="left",
    )
    fig.text(0.04, 0.030, LIMITATION, fontsize=px(18), color=INK, ha="left")
    fig.text(
        0.04,
        0.008,
        "Исходные координаты EPSG:4326; метрические расчеты и масштаб EPSG:32641; указатель истинного географического севера.",
        fontsize=px(18),
        color=INK,
        ha="left",
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=_DPI, facecolor=SNOW, edgecolor="none", metadata={"Software": "rave-iz-business-plan"})
    plt.close(fig)
    document = build_document(points, basemaps, connections, args.offline)
    args.output.with_suffix(".json").write_text(json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Saved {args.output} ({EXPORT_W}×{EXPORT_H})")


if __name__ == "__main__":
    main()
