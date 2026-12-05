#!/usr/bin/env python3
"""Скачивание SVG-иконок Lucide и рендер в прозрачные RGBA PNG (192x192)."""
from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "outputs" / "defense" / "icons"
SVG_DIR = OUT_DIR / "svg"

ICON_NAMES = [
    "snowflake",
    "sun",
    "compass",
    "sparkles",
    "mountain-snow",
    "triangle-alert",
    "globe",
    "music",
    "mountain",
    "bed-double",
    "waves",
    "briefcase",
    "trees",
    "trending-down",
    "shield-check",
    "percent",
    "landmark",
    "building-2",
    "map-pin",
    "receipt",
    "train-front",
    "ticket",
    "file-check",
    "layers",
    "rocket",
    "calendar-range",
    "octagon-alert",
    "bar-chart-3",
    "check-circle-2",
]

ALIASES = {
    "triangle-alert": ["alert-triangle"],
    "bar-chart-3": ["chart-column"],
    "check-circle-2": ["circle-check"],
    "octagon-alert": ["alert-octagon"],
}

VARIANTS = {
    "night": "#003021",
    "snow": "#F3F0E7",
    "signal_dark": "#B83514",
    "signal_light": "#FF8463",
}

CELL = 192
COLS = 8


def fetch_svg(name: str) -> str:
    SVG_DIR.mkdir(parents=True, exist_ok=True)
    cached = SVG_DIR / f"{name}.svg"
    if cached.exists() and cached.stat().st_size > 50:
        return cached.read_text(encoding="utf-8")

    candidates = [name] + ALIASES.get(name, [])
    for cand in candidates:
        url = f"https://unpkg.com/lucide-static@0.469.0/icons/{cand}.svg"
        req = Request(url, headers={"User-Agent": "rave-iz-business-plan/1.0"})
        try:
            with urlopen(req, timeout=10) as resp:
                if resp.status == 200:
                    data = resp.read().decode("utf-8")
                    cached.write_text(data, encoding="utf-8")
                    return data
        except URLError:
            continue
    raise RuntimeError(f"Cannot download Lucide icon: {name}")


def colorize_svg(svg_text: str, hex_color: str) -> str:
    svg = re.sub(r'width="[^"]*"', f'width="{CELL}"', svg_text)
    svg = re.sub(r'height="[^"]*"', f'height="{CELL}"', svg)
    svg = re.sub(r'stroke="currentColor"', f'stroke="{hex_color}"', svg)
    svg = re.sub(r'stroke-width="[^"]*"', 'stroke-width="1.85"', svg)
    return svg


def render_grid_chrome(items: list[tuple[str, str, str]], bg_hex: str | None) -> Image.Image:
    rows = (len(items) + COLS - 1) // COLS
    w = COLS * CELL
    h = rows * CELL
    bg_css = "transparent" if bg_hex is None else bg_hex

    cells_html = []
    for _name, _var, svg in items:
        cells_html.append(f'<div class="cell">{svg}</div>')

    html = f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
  html, body {{
    margin: 0;
    padding: 0;
    width: {w}px;
    height: {h}px;
    background: {bg_css};
    overflow: hidden;
  }}
  .grid {{
    display: grid;
    grid-template-columns: repeat({COLS}, {CELL}px);
    grid-auto-rows: {CELL}px;
    width: {w}px;
    height: {h}px;
  }}
  .cell {{
    width: {CELL}px;
    height: {CELL}px;
    display: flex;
    align-items: center;
    justify-content: center;
  }}
  svg {{
    width: {CELL - 24}px;
    height: {CELL - 24}px;
    display: block;
  }}
</style>
</head>
<body>
  <div class="grid">{''.join(cells_html)}</div>
</body>
</html>"""

    with tempfile.TemporaryDirectory() as tmp:
        html_path = Path(tmp) / "icons.html"
        png_path = Path(tmp) / "icons.png"
        html_path.write_text(html, encoding="utf-8")
        cmd = [
            "/usr/bin/google-chrome",
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            "--force-device-scale-factor=1",
            f"--window-size={w},{h}",
            f"--screenshot={png_path}",
        ]
        if bg_hex is None:
            cmd.append("--default-background-color=00000000")
        cmd.append(html_path.as_uri())
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return Image.open(png_path).convert("RGBA")


def difference_matting(img_white: Image.Image, img_black: Image.Image, hex_color: str) -> Image.Image:
    """Восстановление точной альфы по рендеру на белом и черном фоне."""
    w_arr = np.asarray(img_white, dtype=np.float32)[:, :, :3]
    b_arr = np.asarray(img_black, dtype=np.float32)[:, :, :3]
    alpha = 1.0 - np.clip((w_arr - b_arr).mean(axis=2) / 255.0, 0.0, 1.0)
    r = int(hex_color[1:3], 16)
    g = int(hex_color[3:5], 16)
    b = int(hex_color[5:7], 16)
    out = np.zeros((*alpha.shape, 4), dtype=np.uint8)
    out[:, :, 0] = r
    out[:, :, 1] = g
    out[:, :, 2] = b
    out[:, :, 3] = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    return Image.fromarray(out, mode="RGBA")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    raw_svgs = {name: fetch_svg(name) for name in ICON_NAMES}

    items: list[tuple[str, str, str]] = []
    for name in ICON_NAMES:
        for var, hex_col in VARIANTS.items():
            items.append((name, var, colorize_svg(raw_svgs[name], hex_col)))

    sheet = render_grid_chrome(items, bg_hex=None)
    use_diff = sheet.getextrema()[3][0] != 0
    if use_diff:
        sheet_w = render_grid_chrome(items, bg_hex="#FFFFFF")
        sheet_b = render_grid_chrome(items, bg_hex="#000000")

    for idx, (name, var, _svg) in enumerate(items):
        r = idx // COLS
        c = idx % COLS
        box = (c * CELL, r * CELL, (c + 1) * CELL, (r + 1) * CELL)
        if use_diff:
            crop = difference_matting(sheet_w.crop(box), sheet_b.crop(box), VARIANTS[var])
        else:
            crop = sheet.crop(box)
        assert crop.mode == "RGBA" and crop.getextrema()[3][0] == 0, f"Icon {name}_{var} not transparent"
        crop.save(OUT_DIR / f"{name}_{var}.png")

    print(f"OK: {len(items)} icons rendered in {OUT_DIR} (diff_matting={use_diff})")


if __name__ == "__main__":
    main()
