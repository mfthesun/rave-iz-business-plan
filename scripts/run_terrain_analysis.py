#!/usr/bin/env python3
"""Terrain screening map in UTM 41N.

Exports a 2400×1350 px PNG with two panels (elevation & slope) including:
- restrained palette-derived colour ramps,
- metric scale bar computed from raster cell size,
- UTM grid-north arrow,
- source line and CRS note.

Numerical analysis is preserved unchanged in CSV/JSON.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LightSource

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from models.terrain.analysis import slope_degrees, terrain_summary

OUT = ROOT / "outputs"
DEM_URL = (
    "https://copernicus-dem-30m.s3.amazonaws.com/"
    "Copernicus_DSM_COG_10_N66_00_E065_00_DEM/"
    "Copernicus_DSM_COG_10_N66_00_E065_00_DEM.tif"
)
BOUNDS = (65.40, 66.90, 65.60, 67.02)

# Import shared cartographic helpers
from scripts.map_components import (
    draw_north_arrow,
    draw_scale_bar,
    draw_source_line,
    draw_crs_note,
    ELEVATION_CMAP,
    SLOPE_CMAP,
    SNOW,
    INK,
    NIGHT,
    SAND,
    SIGNAL,
    px,
    EXPORT_W,
    EXPORT_H,
    _DPI,
)


def real_dem() -> tuple[np.ndarray, float, float]:
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.vrt import WarpedVRT
    from rasterio.windows import from_bounds
    from rasterio.warp import transform_bounds

    dem_dir = ROOT / "data" / "raw" / "dem"
    dem_dir.mkdir(parents=True, exist_ok=True)
    path = dem_dir / "Copernicus_DSM_COG_10_N66_00_E065_00_DEM.tif"
    if not path.exists():
        urllib.request.urlretrieve(DEM_URL, path)
    with rasterio.open(path) as src:
        with WarpedVRT(src, crs="EPSG:32641", resampling=Resampling.bilinear) as vrt:
            bounds = transform_bounds("EPSG:4326", vrt.crs, *BOUNDS)
            window = from_bounds(*bounds, transform=vrt.transform)
            dem = vrt.read(1, window=window, masked=True).filled(np.nan)
            return dem, abs(vrt.transform.a), abs(vrt.transform.e)


def synthetic_dem() -> tuple[np.ndarray, float, float]:
    y, x = np.mgrid[0:100, 0:100]
    dem = 500 + 4 * x + 2 * y + 80 * np.sin(x / 12) * np.cos(y / 15)
    return dem, 30.0, 30.0


def save_map(
    dem: np.ndarray,
    slopes: np.ndarray,
    dx: float,
    dy: float,
    is_synthetic: bool,
    out_path: Path,
) -> None:
    """Render elevation + slope panels to a 2400×1350 PNG."""
    map_dir = out_path.parent
    map_dir.mkdir(parents=True, exist_ok=True)

    # Figure at export resolution
    fig = plt.figure(figsize=(EXPORT_W / _DPI, EXPORT_H / _DPI), dpi=_DPI, facecolor=SNOW)

    # Common title
    fig.text(
        0.5,
        0.97,
        "Рельефный скрининг (предварительный)",
        fontsize=px(40),
        fontweight="bold",
        color=INK,
        ha="center",
        va="top",
    )

    # Two panels side-by-side with small margins for colorbars
    # [left, bottom, width, height]
    ax_elev = fig.add_axes([0.04, 0.10, 0.42, 0.72])
    ax_slope = fig.add_axes([0.54, 0.10, 0.42, 0.72])

    # Raster real-world extent in metres
    width_m = dem.shape[1] * dx
    height_m = dem.shape[0] * dy
    extent = [0, width_m, 0, height_m]

    # ---------- Elevation panel ----------
    elev_img = ax_elev.imshow(
        dem,
        cmap=ELEVATION_CMAP,
        extent=extent,
        aspect="equal",
        interpolation="bilinear",
    )
    ax_elev.set_title(
        "Высота, м (условная область скрининга)",
        fontsize=px(28),
        fontweight="bold",
        color=INK,
        pad=10,
    )
    cbar_e = fig.colorbar(
        elev_img,
        ax=ax_elev,
        shrink=0.55,
        pad=0.02,
        aspect=28,
    )
    cbar_e.ax.tick_params(labelsize=px(18))
    cbar_e.set_label("м", fontsize=px(20))

    # ---------- Slope panel ----------
    # Subtle hillshade for texture
    hillshade = LightSource(azdeg=315, altdeg=45).hillshade(dem)
    ax_slope.imshow(
        hillshade,
        cmap="gray",
        extent=extent,
        aspect="equal",
        alpha=0.25,
        interpolation="bilinear",
    )
    slope_img = ax_slope.imshow(
        slopes,
        cmap=SLOPE_CMAP,
        vmin=0,
        vmax=45,
        extent=extent,
        aspect="equal",
        alpha=0.88,
        interpolation="bilinear",
    )
    ax_slope.set_title(
        "Уклон, градусы",
        fontsize=px(28),
        fontweight="bold",
        color=INK,
        pad=10,
    )
    cbar_s = fig.colorbar(
        slope_img,
        ax=ax_slope,
        shrink=0.55,
        pad=0.02,
        aspect=28,
    )
    cbar_s.ax.tick_params(labelsize=px(18))
    cbar_s.set_label("°", fontsize=px(20))

    # ---------- Scale bars ----------
    # Choose a round value from 1-2-5×10ⁿ that is ~15-25 % of panel width
    def nice_scale(w_m: float) -> tuple[float, str]:
        candidates = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000]
        for c in candidates:
            if c >= w_m * 0.12:
                return c, f"{c} м" if c < 1000 else f"{c // 1000} км"
        return candidates[-1], f"{candidates[-1] // 1000} км"

    scale_m, scale_label = nice_scale(width_m)
    for ax in (ax_elev, ax_slope):
        draw_scale_bar(
            ax,
            x=extent[0] + width_m * 0.05,
            y=extent[2] + height_m * 0.04,
            length_m=scale_m,
            label=scale_label,
            color=INK,
            lw=3.0,
        )

    # ---------- North arrows (UTM grid north) ----------
    for ax in (ax_elev, ax_slope):
        draw_north_arrow(
            ax,
            x=extent[1] - width_m * 0.08,
            y=extent[3] - height_m * 0.10,
            length=height_m * 0.08,
            note="сетка UTM 41N",
            color=INK,
        )

    # ---------- Tidy axes ----------
    for ax in (ax_elev, ax_slope):
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_edgecolor(INK)
            spine.set_linewidth(1.0)

    # ---------- Metadata text ----------
    # Row 1: source (left) + disclaimer (right)
    source_base = (
        "Синтетический DEM. Не заменяет инженерные изыскания."
        if is_synthetic
        else "Copernicus DEM 30 m (ESA). Не заменяет инженерные изыскания."
    )
    fig.text(0.04, 0.035, source_base, fontsize=px(20), color=INK, ha="left", va="bottom")
    fig.text(
        0.96,
        0.035,
        "Не является кадастровым документом.",
        fontsize=px(20),
        color=INK,
        ha="right",
        va="bottom",
    )

    # Row 2: CRS note (left) + date (right)
    crs_text = "Север сетки UTM 41N (EPSG:32641). Метрическая линейка."
    fig.text(0.04, 0.012, crs_text, fontsize=px(20), color=INK, ha="left", va="bottom")
    fig.text(0.96, 0.012, "Срез 01.12.2026.", fontsize=px(20), color=INK, ha="right", va="bottom")

    fig.savefig(out_path, dpi=_DPI, facecolor=SNOW, edgecolor="none", pad_inches=0)
    plt.close(fig)
    print(f"Saved {out_path}  ({EXPORT_W}×{EXPORT_H})")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--synthetic", action="store_true")
    args = parser.parse_args()

    dem, dx, dy = synthetic_dem() if args.synthetic else real_dem()
    result = terrain_summary(dem, dx, dy)
    result["status"] = "synthetic" if args.synthetic else "screening_only_not_site_boundary"
    result["crs"] = "EPSG:32641"
    result["source"] = "synthetic" if args.synthetic else DEM_URL

    OUT.mkdir(exist_ok=True)

    # Guard against accidental overwrite of real deliverables by synthetic
    if args.synthetic:
        metrics_csv = OUT / "terrain_metrics_synthetic.csv"
        metrics_json = OUT / "terrain_metrics_synthetic.json"
        map_png = OUT / "maps" / "terrain_screening_synthetic.png"
    else:
        metrics_csv = OUT / "terrain_metrics.csv"
        metrics_json = OUT / "terrain_metrics.json"
        map_png = OUT / "maps" / "terrain_screening.png"

    pd.DataFrame([result]).to_csv(metrics_csv, index=False)
    metrics_json.write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    slopes = slope_degrees(dem, dx, dy)
    save_map(dem, slopes, dx, dy, is_synthetic=args.synthetic, out_path=map_png)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
