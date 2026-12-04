"""Shared cartographic helpers for Rave-Iz map exports.

All exports are 2400×1350 px (16:9) intended for projector readability.
Colors are drawn from docs/design/rave_iz_tokens.json.
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from typing import Sequence
from urllib.error import URLError
from urllib.request import Request, urlopen

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import FancyBboxPatch, Rectangle
from matplotlib.lines import Line2D
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]

# ---------------------------------------------------------------------------
# Load tokens
# ---------------------------------------------------------------------------
_TOKENS_PATH = ROOT / "docs/design/rave_iz_tokens.json"
_TOKENS = json.loads(_TOKENS_PATH.read_text(encoding="utf-8"))
_COLOR = _TOKENS["color"]
_TYPO = _TOKENS["typography"]

# Token colours (hex strings)
NIGHT = _COLOR["night"]
SNOW = _COLOR["snow"]
SIGNAL = _COLOR["signal"]
INK = _COLOR["ink"]
MIST = _COLOR["mist"]
SAND = _COLOR["sand"]

# Geometry
EXPORT_W = _TOKENS["map_export"]["width"]   # 2400
EXPORT_H = _TOKENS["map_export"]["height"]  # 1350
ASPECT = EXPORT_W / EXPORT_H

# Typography sizes (px → pt at 100 dpi: pt = px * 72 / dpi)
# We work at 100 dpi so 1 px ≈ 0.72 pt.  To keep px≈pt we set dpi≈72, but
# matplotlib scales fonts with dpi.  Simpler: pick dpi=100, then font size
# in points = desired px * (72/100) = px * 0.72.
_DPI = 100
_PX2PT = 72.0 / _DPI


def px(pt: float) -> float:
    """Convert desired pixel height to matplotlib points at export dpi."""
    return pt * _PX2PT


def web_mercator_pixels(lon, lat, level: int):
    """Return global pixel coordinates for longitude/latitude arrays."""
    world = 256 * 2**level
    tile_x = ((np.asarray(lon) + 180) / 360 * world).astype(int)
    tile_y = ((1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) * world / 2).astype(int)
    return tile_x, tile_y


def sample_tiles(service: str, level: int, *, lon, lat, shape: tuple[int, int], osm: bool = False) -> np.ndarray | None:
    """Sample an OSM or Esri tile service onto a requested metric grid."""
    tile_px, tile_py = web_mercator_pixels(lon, lat, level)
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

    bg = np.empty((*shape, 3), dtype=np.uint8)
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

    return bg if ok else None


# Common sizes
TITLE_PX = 42
LABEL_PX = 28
SOURCE_PX = 20
SCALE_PX = 26
NORTH_PX = 28


# ---------------------------------------------------------------------------
# Custom restrained colormaps derived from the project palette
# ---------------------------------------------------------------------------
def _hex_to_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))


def _make_cmap(name: str, colors: Sequence[str], alpha_start: float = 1.0, alpha_end: float = 1.0):
    """Build a LinearSegmentedColormap from a list of hex colours."""
    rgbas = []
    n = len(colors)
    for i, c in enumerate(colors):
        r, g, b = _hex_to_rgb(c)
        a = alpha_start + (alpha_end - alpha_start) * (i / max(n - 1, 1))
        rgbas.append((r, g, b, a))
    return LinearSegmentedColormap.from_list(name, rgbas)


# Elevation: deep night → sand → snow (restrained earth tones, low saturation)
ELEVATION_CMAP = _make_cmap("rave_elevation", [NIGHT, SAND, SNOW])

# Slope: snow → sand → signal (restrained heat, avoids garish magenta)
SLOPE_CMAP = _make_cmap("rave_slope", [SNOW, SAND, SIGNAL])

# Muted background for fallback / empty areas
FALLBACK_BG = MIST


# ---------------------------------------------------------------------------
# Figure factory
# ---------------------------------------------------------------------------
def create_figure(title: str | None = None) -> tuple[plt.Figure, plt.Axes]:
    """Create a 2400×1350 px figure with the main map axes.

    The axes occupies the left ~74 % of the canvas; the remaining right band
    is reserved for the legend / annotation panel.
    """
    fig = plt.figure(figsize=(EXPORT_W / _DPI, EXPORT_H / _DPI), dpi=_DPI, facecolor=SNOW)
    # Main map axes: [left, bottom, width, height] in figure coords
    ax = fig.add_axes([0.02, 0.06, 0.72, 0.88], facecolor=FALLBACK_BG)
    ax.set_aspect("equal", adjustable="box")
    if title:
        fig.suptitle(
            title,
            fontsize=px(TITLE_PX),
            fontweight="bold",
            color=INK,
            x=0.37,
            y=0.98,
            ha="center",
            va="top",
        )
    return fig, ax


# ---------------------------------------------------------------------------
# North arrow
# ---------------------------------------------------------------------------
def geographic_north_vector(
    x: float,
    y: float,
    *,
    inverse,
    forward,
    lat_step: float = 0.01,
) -> tuple[float, float]:
    """Return the projected vector toward geographic north at a metric point."""
    if lat_step <= 0:
        raise ValueError("lat_step must be positive")
    lon, lat = inverse.transform(x, y)
    north_x, north_y = forward.transform(lon, lat + lat_step)
    dx, dy = north_x - x, north_y - y
    if not np.isfinite([dx, dy]).all() or np.hypot(dx, dy) == 0:
        raise ValueError("geographic north vector is undefined at this point")
    return float(dx), float(dy)


def draw_north_arrow(
    ax: plt.Axes,
    x: float,
    y: float,
    length: float = 2500,
    dx: float | None = None,
    dy: float | None = None,
    fontsize: float = px(NORTH_PX),
    color: str = INK,
    lw: float = 2.0,
    note: str | None = None,
) -> None:
    """Draw a north arrow at data coordinates (x, y).

    Parameters
    ----------
    dx, dy : float | None
        If given, the arrow follows the vector (dx, dy) scaled to *length*.
        Use this for true-north calculations (convert a lat+epsilon point
        through the same CRS and pass the resulting UTM offset).
        If None the arrow points straight up (+Y), i.e. grid north.
    note : str | None
        Small annotation placed below the arrow (e.g. "сетка UTM 41N").
    """
    if dx is not None and dy is not None:
        # Normalise to requested length
        vec_len = np.hypot(dx, dy)
        if vec_len > 0:
            ux, uy = dx / vec_len, dy / vec_len
        else:
            ux, uy = 0, 1
    else:
        ux, uy = 0, 1

    ax.annotate(
        "",
        xy=(x + ux * length, y + uy * length),
        xytext=(x, y),
        arrowprops=dict(arrowstyle="-|>", color=color, lw=lw),
        annotation_clip=False,
    )
    # Letter "С" (Cyrillic Es = North) slightly beyond the arrow tip
    ax.text(
        x + ux * length + ux * length * 0.15,
        y + uy * length + uy * length * 0.15,
        "С",
        ha="center",
        va="bottom",
        fontsize=fontsize,
        fontweight="bold",
        color=color,
    )
    if note:
        ax.text(
            x - ux * length * 0.15,
            y - uy * length * 0.15,
            note,
            ha="center",
            va="top",
            fontsize=fontsize * 0.65,
            color=color,
            alpha=0.85,
        )


# ---------------------------------------------------------------------------
# Scale bar
# ---------------------------------------------------------------------------
def draw_scale_bar(
    ax: plt.Axes,
    x: float,
    y: float,
    length_m: float,
    label: str | None = None,
    color: str = INK,
    lw: float = 3.5,
    fontsize: float = px(SCALE_PX),
) -> None:
    """Draw a metric scale bar at data coordinates.

    length_m is the real-world length represented by the bar.
    label is auto-generated from length_m when None.
    """
    if label is None:
        if length_m >= 1000:
            label = f"{length_m / 1000:.0f} км"
        else:
            label = f"{length_m:.0f} м"
    # Main bar
    ax.plot([x, x + length_m], [y, y], color=color, lw=lw, solid_capstyle="butt")
    # Ticks at ends
    tick_h = length_m * 0.06
    ax.plot([x, x], [y - tick_h, y + tick_h], color=color, lw=lw * 0.6)
    ax.plot([x + length_m, x + length_m], [y - tick_h, y + tick_h], color=color, lw=lw * 0.6)
    # Label
    ax.text(
        x + length_m / 2,
        y + tick_h * 2.2,
        label,
        ha="center",
        va="bottom",
        fontsize=fontsize,
        color=color,
        fontweight="bold",
    )


# ---------------------------------------------------------------------------
# Legend panel helpers
# ---------------------------------------------------------------------------
def draw_legend_panel(
    fig: plt.Figure,
    items: Sequence[dict],
    x0: float = 0.77,
    y0: float = 0.72,
    title: str = "Условные обозначения",
) -> None:
    """Draw a legend in the right-hand margin of the figure.

    items : list of dicts with keys:
        - 'symbol' : str, e.g. '●', '▲', '■'
        - 'color'  : str, colour for the symbol
        - 'text'   : str, description
    """
    fig.text(x0, y0, title, fontsize=px(32), fontweight="bold", color=INK, va="top")
    y = y0 - 0.06
    for it in items:
        fig.text(x0, y, it["symbol"], fontsize=px(LABEL_PX), color=it.get("color", INK), va="top")
        fig.text(x0 + 0.03, y, it["text"], fontsize=px(LABEL_PX), color=INK, va="top")
        y -= 0.055


def draw_disclaimer_box(
    fig: plt.Figure,
    text: str,
    x0: float = 0.77,
    y0: float = 0.35,
) -> None:
    """Draw a small disclaimer / note block in the legend area."""
    fig.text(x0, y0, text, fontsize=px(22), color=INK, va="top", wrap=True)


# ---------------------------------------------------------------------------
# Source / metadata line
# ---------------------------------------------------------------------------
def draw_source_line(
    fig: plt.Figure,
    text: str,
    x: float = 0.02,
    y: float = 0.018,
    fontsize: float = px(SOURCE_PX),
    color: str = INK,
) -> None:
    """Place source & date line at the bottom-left of the figure."""
    fig.text(x, y, text, fontsize=fontsize, color=color, ha="left", va="bottom")


def draw_crs_note(
    fig: plt.Figure,
    text: str = "СК: UTM 41N (EPSG:32641). Метрическая линейка.",
    x: float = 0.98,
    y: float = 0.018,
    fontsize: float = px(SOURCE_PX),
    color: str = INK,
) -> None:
    """Place CRS note at the bottom-right."""
    fig.text(x, y, text, fontsize=fontsize, color=color, ha="right", va="bottom")
