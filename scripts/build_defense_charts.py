#!/usr/bin/env python3
"""Генерация 8 графиков, карты зонирования на геоподложке и инфографики для «Рейв-Из»."""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.font_manager as fm
import matplotlib.patches as patches
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.offsetbox import AnnotationBbox, OffsetImage
import numpy as np
import pandas as pd
from PIL import Image
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.map_components import (
    draw_north_arrow,
    draw_scale_bar,
    geographic_north_vector,
    sample_tiles,
)

OUT_CHARTS = ROOT / "outputs" / "defense" / "charts"
ICONS_DIR = ROOT / "outputs" / "defense" / "icons"

NIGHT = "#003021"
FOREST = "#144736"
SNOW = "#F3F0E7"
LIGHT_CARD = "#EAE5DA"
SAND = "#D2B58C"
SAND_LIGHT = "#EDE2CE"
SAND_TEXT = "#E8D4B4"
INK = "#1E2220"
SIGNAL = "#FF6138"
SIGNAL_TEXT = "#B83514"
SIGNAL_DARK = "#A83012"
SIGNAL_ON_DARK = "#FF8463"
MIST = "#D8D4C8"
BORDER = "#CFC8B8"
MUTED = "#545955"


def _rel_lum(hex_col: str) -> float:
    h = hex_col.lstrip("#")
    vals = []
    for i in (0, 2, 4):
        c = int(h[i : i + 2], 16) / 255.0
        vals.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def wcag_contrast(fg_hex: str, bg_hex: str) -> float:
    l1, l2 = _rel_lum(fg_hex), _rel_lum(bg_hex)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def assert_contrast(fg_hex: str, bg_hex: str, ctx: str, minimum: float = 4.5) -> None:
    ratio = wcag_contrast(fg_hex, bg_hex)
    assert ratio >= minimum, f"WCAG contrast fail in {ctx}: {fg_hex} on {bg_hex} = {ratio:.2f} < {minimum}"


def _setup_style() -> None:
    for fp in (
        "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Italic.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-BoldItalic.ttf",
    ):
        if Path(fp).exists():
            fm.fontManager.addfont(fp)

    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Noto Sans", "DejaVu Sans"],
        "axes.facecolor": SNOW,
        "figure.facecolor": SNOW,
        "text.color": INK,
        "axes.labelcolor": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "axes.edgecolor": BORDER,
        "axes.linewidth": 0.9,
    })


def _add_icon(ax, icon_key: str, x: float, y: float, zoom: float = 0.14, zorder: int = 10) -> None:
    path = ICONS_DIR / f"{icon_key}.png"
    assert path.exists(), f"Missing icon: {path}"
    arr = np.asarray(Image.open(path).convert("RGBA"))
    ab = AnnotationBbox(OffsetImage(arr, zoom=zoom), (x, y), frameon=False, pad=0.0, zorder=zorder)
    ax.add_artist(ab)


def chart_revenue_opex_bridge() -> None:
    rev = pd.read_csv(ROOT / "outputs" / "revenue_by_stream.csv")
    opx = pd.read_csv(ROOT / "outputs" / "opex_base.csv")

    rev_labels = {
        "hotel": "Проживание (отели 3* и 4*)",
        "food": "Питание и напитки",
        "ski": "Ски-пасс и прокат",
        "spa": "СПА и термы",
        "other": "Этнопарк, гиды, ретейл",
        "flagship_events": "Флагманские события (4/год)",
        "sponsorship": "Спонсорские пакеты",
        "regular_events": "Регулярные события (12/год)",
        "venue_rent": "Аренда площадок и деловой туризм",
    }
    opx_labels = {
        "payroll": "ФОТ (с северными надбавками)",
        "asset_operations": "Эксплуатация активов (18%)",
        "insurance": "Страховые взносы (30%)",
        "management": "Управление (10%)",
        "marketing": "Маркетинг и продажи (10%)",
        "flagship_event_direct": "Продакшн флагманских событий",
        "regular_event_direct": "Продакшн регулярных событий",
    }

    rev["label"] = rev["stream"].map(rev_labels)
    rev = rev.sort_values("amount_rub", ascending=True)
    opx["label"] = opx["cost_block"].map(opx_labels)
    opx = opx.sort_values("amount_rub", ascending=True)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 6.75), dpi=200)
    fig.patch.set_facecolor(SNOW)

    vals1 = rev["amount_rub"] / 1e6
    colors1 = [SIGNAL if s in {"flagship_events", "regular_events"} else NIGHT for s in rev["stream"]]
    bars1 = ax1.barh(rev["label"], vals1, color=colors1, height=0.62)
    ax1.set_title("Выручка 2 405,6 млн ₽/год", fontsize=13.5, fontweight="bold", color=NIGHT, loc="left", pad=12)
    ax1.set_xlim(0, vals1.max() * 1.25)
    ax1.grid(axis="x", color=BORDER, linestyle="--", linewidth=0.7, alpha=0.7)
    ax1.set_axisbelow(True)
    for spine in ("top", "right"):
        ax1.spines[spine].set_visible(False)
    for bar, v in zip(bars1, vals1):
        ax1.text(v + 18, bar.get_y() + bar.get_height() / 2, f"{v:,.1f}".replace(",", " ").replace(".", ","), va="center", fontsize=10, fontweight="bold", color=INK)

    vals2 = opx["amount_rub"] / 1e6
    colors2 = [SIGNAL if s in {"payroll", "insurance"} else SAND for s in opx["cost_block"]]
    bars2 = ax2.barh(opx["label"], vals2, color=colors2, height=0.58)
    ax2.set_title("OPEX на ОСНО 2 400,1 млн ₽", fontsize=13.5, fontweight="bold", color=NIGHT, loc="left", pad=12)
    ax2.set_xlim(0, vals2.max() * 1.25)
    ax2.grid(axis="x", color=BORDER, linestyle="--", linewidth=0.7, alpha=0.7)
    ax2.set_axisbelow(True)
    for spine in ("top", "right"):
        ax2.spines[spine].set_visible(False)
    for bar, v in zip(bars2, vals2):
        ax2.text(v + 18, bar.get_y() + bar.get_height() / 2, f"{v:,.1f}".replace(",", " ").replace(".", ","), va="center", fontsize=10, fontweight="bold", color=INK)

    fig.suptitle("В стабилизированном 2031 году ФОТ и взносы (55% OPEX) съедают маржу", fontsize=14.2, fontweight="bold", color=NIGHT, x=0.04, y=0.97, ha="left")
    fig.text(0.04, 0.02, "Источник — финансовая модель авторов (базовый сценарий 150 тыс. гостей), ТК РФ ст. 315–317, Закон ЯНАО № 89-ЗАО.", fontsize=9.0, color=MUTED)
    plt.tight_layout(rect=[0.02, 0.05, 0.98, 0.91])
    fig.savefig(OUT_CHARTS / "chart_revenue_opex_bridge.png", dpi=200)
    plt.close(fig)


def chart_azrf_comparison() -> None:
    comp = pd.read_csv(ROOT / "outputs" / "defense" / "tax_regime_comparison.csv")
    labels = {
        "osno": "ОСНО\n(базовый контур)",
        "azrf": "Резидент АЗРФ\n(субсидия 75% взносов)",
        "azrf_no_road": "АЗРФ без автодороги\n(CAPEX 22,5 млрд ₽)",
    }
    comp["label"] = comp["regime"].map(labels)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 6.75), dpi=200)
    fig.patch.set_facecolor(SNOW)

    x = np.arange(len(comp))
    ebitda_m = comp["stabilized_ebitda_rub"] / 1e6
    npv_b = comp["project_npv"] / 1e9

    bars1 = ax1.bar(x, ebitda_m, width=0.52, color=[SAND, NIGHT, SIGNAL])
    ax1.set_xticks(x)
    ax1.set_xticklabels(comp["label"], fontsize=10.2)
    ax1.set_title("EBITDA стабилизированного года, млн ₽", fontsize=13.2, fontweight="bold", color=NIGHT, loc="left", pad=12)
    ax1.set_ylim(0, ebitda_m.max() * 1.25)
    ax1.grid(axis="y", color=BORDER, linestyle="--", linewidth=0.7, alpha=0.7)
    ax1.set_axisbelow(True)
    for spine in ("top", "right"):
        ax1.spines[spine].set_visible(False)
    for bar, v in zip(bars1, ebitda_m):
        ax1.text(bar.get_x() + bar.get_width() / 2, v + 6, f"{v:,.1f} млн ₽".replace(".", ","), ha="center", va="bottom", fontsize=10.8, fontweight="bold", color=INK)

    bars2 = ax2.bar(x, npv_b, width=0.52, color=[SAND, NIGHT, SIGNAL])
    ax2.axhline(0, color=INK, linewidth=1.0)
    ax2.set_xticks(x)
    ax2.set_xticklabels(comp["label"], fontsize=10.2)
    ax2.set_title("NPV проекта при 12% (2026–2052), млрд ₽", fontsize=13.2, fontweight="bold", color=NIGHT, loc="left", pad=12)
    ax2.set_ylim(npv_b.min() * 1.18, 3.0)
    ax2.grid(axis="y", color=BORDER, linestyle="--", linewidth=0.7, alpha=0.7)
    ax2.set_axisbelow(True)
    for spine in ("top", "right"):
        ax2.spines[spine].set_visible(False)
    for bar, v in zip(bars2, npv_b):
        ax2.text(bar.get_x() + bar.get_width() / 2, v - 1.6, f"{v:.2f} млрд ₽".replace(".", ","), ha="center", va="top", fontsize=10.8, fontweight="bold", color=INK)

    fig.suptitle("Льготы АЗРФ поднимают EBITDA до 235 млн ₽/год, но CAPEX не окупается", fontsize=14.2, fontweight="bold", color=NIGHT, x=0.04, y=0.97, ha="left")
    fig.text(0.04, 0.02, "Источники — ФЗ № 193-ФЗ (ст. 14), ПП РФ № 1338, НК РФ ст. 284.4, Законы ЯНАО № 77-ЗАО и № 56-ЗАО.", fontsize=9.0, color=MUTED)
    plt.tight_layout(rect=[0.02, 0.05, 0.98, 0.91])
    fig.savefig(OUT_CHARTS / "chart_azrf_comparison.png", dpi=200)
    plt.close(fig)


def chart_pilot_waterfall() -> None:
    p = pd.read_csv(ROOT / "outputs" / "defense" / "pnl_pilot_and_series.csv")
    row = p[(p["events_count"] == 1) & (p["tax_regime"] == "usn_15")].iloc[0]

    steps = [
        ("Выручка\n(200 бил. + 80 пак.)", row["revenue_rub"] / 1e6, "total"),
        ("Переменные\nрасходы", -row["variable_costs_rub"] / 1e6, "neg"),
        ("Постоянные\nрасходы", -row["fixed_costs_rub"] / 1e6, "neg"),
        ("Прибыль до\nналогов (EBITDA)", row["ebitda_rub"] / 1e6, "sub"),
        ("Налог\nУСН 15%", -row["tax_rub"] / 1e6, "neg"),
        ("Чистая прибыль\nвыпуска", row["net_profit_rub"] / 1e6, "final"),
    ]

    fig, ax = plt.subplots(figsize=(12, 6.75), dpi=200)
    fig.patch.set_facecolor(SNOW)

    running = 0.0
    bottoms, heights, colors = [], [], []
    for _, val, kind in steps:
        if kind in {"total", "sub", "final"}:
            bottoms.append(0.0)
            heights.append(val)
            running = val
            colors.append(NIGHT if kind == "total" else (SAND if kind == "sub" else SIGNAL))
        else:
            bottoms.append(running + val)
            heights.append(-val)
            running += val
            colors.append("#B84A39")

    x = np.arange(len(steps))
    bars = ax.bar(x, heights, bottom=bottoms, width=0.55, color=colors)
    ax.set_xticks(x)
    ax.set_xticklabels([s[0] for s in steps], fontsize=10.2)
    ax.set_ylabel("млн ₽", fontsize=11)
    ax.set_ylim(0, 2.45)
    ax.grid(axis="y", color=BORDER, linestyle="--", linewidth=0.7, alpha=0.7)
    ax.set_axisbelow(True)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)

    for bar, (_, val, kind), b, h in zip(bars, steps, bottoms, heights):
        top_y = b + h
        txt = f"{val:+.3f} млн".replace(".", ",").replace("+", "") if kind in {"total", "sub", "final"} else f"{val:.3f} млн".replace(".", ",")
        if abs(val) < 0.05:
            txt = f"{val*1000:.1f} тыс. ₽".replace(".", ",")
        ax.text(bar.get_x() + bar.get_width() / 2, top_y + 0.05, txt, ha="center", va="bottom", fontsize=10.5, fontweight="bold", color=INK)

    fig.suptitle("Пилотный выпуск в Лабытнанги приносит 127,5 тыс. ₽ чистой прибыли на УСН 15%", fontsize=14.0, fontweight="bold", color=NIGHT, x=0.04, y=0.97, ha="left")
    fig.text(0.04, 0.02, "Источник — финансовая модель пилота, НК РФ гл. 26.2 (УСН 15%). Точка безубыточности при данном миксе 248 гостей.", fontsize=9.0, color=MUTED)
    plt.tight_layout(rect=[0.02, 0.05, 0.98, 0.91])
    fig.savefig(OUT_CHARTS / "chart_pilot_waterfall.png", dpi=200)
    plt.close(fig)


def chart_scaling_scenarios() -> None:
    p = pd.read_csv(ROOT / "outputs" / "defense" / "pnl_pilot_and_series.csv")
    h = pd.read_csv(ROOT / "outputs" / "defense" / "pnl_concert_hall.csv")
    c = pd.read_csv(ROOT / "outputs" / "defense" / "tax_regime_comparison.csv")

    p1 = p[(p["events_count"] == 1) & (p["tax_regime"] == "usn_15")].iloc[0]
    p4 = p[(p["events_count"] == 4) & (p["tax_regime"] == "usn_15")].iloc[0]
    h_azrf = h[h["regime"] == "azrf"].iloc[0]
    c_azrf = c[c["regime"] == "azrf_no_road"].iloc[0]

    items = [
        ("Пилот\n(1 выпуск)", 0.0, p1["ebitda_rub"] / 1e6),
        ("Серия пилотов\n(4 выпуска/год)", 0.0, p4["ebitda_rub"] / 1e6),
        ("Свой зал АЗРФ\n(12 выпусков/год)", h_azrf["capex_rub"] / 1e6, h_azrf["stabilized_ebitda_rub"] / 1e6),
        ("Курорт АЗРФ\n(без дороги)", c_azrf["capex_total_rub"] / 1e6, c_azrf["stabilized_ebitda_rub"] / 1e6),
    ]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 6.75), dpi=200)
    fig.patch.set_facecolor(SNOW)

    labels = [it[0] for it in items]
    capex_m = [it[1] for it in items]
    ebitda_m = [it[2] for it in items]

    y = np.arange(len(items))
    bars1 = ax1.barh(y, capex_m, height=0.52, color=[MIST, MIST, SAND, NIGHT])
    ax1.set_yticks(y)
    ax1.set_yticklabels(labels, fontsize=10.2)
    ax1.invert_yaxis()
    ax1.set_title("Требуемый CAPEX, млн ₽", fontsize=13.2, fontweight="bold", color=NIGHT, loc="left", pad=12)
    ax1.set_xlim(0, 28500)
    ax1.grid(axis="x", color=BORDER, linestyle="--", linewidth=0.7, alpha=0.7)
    ax1.set_axisbelow(True)
    for spine in ("top", "right"):
        ax1.spines[spine].set_visible(False)
    for bar, v in zip(bars1, capex_m):
        lbl = "0 ₽ (аренда)" if v == 0 else f"{v:,.1f} млн ₽".replace(",", " ").replace(".", ",")
        ax1.text(v + 350, bar.get_y() + bar.get_height() / 2, lbl, va="center", fontsize=10, fontweight="bold", color=INK)

    bars2 = ax2.barh(y, ebitda_m, height=0.52, color=[SIGNAL if v > 0 else "#B84A39" for v in ebitda_m])
    ax2.axvline(0, color=INK, linewidth=1.0)
    ax2.set_yticks(y)
    ax2.set_yticklabels(["" for _ in items])
    ax2.invert_yaxis()
    ax2.set_title("Стабилизированная EBITDA в год, млн ₽", fontsize=13.2, fontweight="bold", color=NIGHT, loc="left", pad=12)
    ax2.set_xlim(-65, 315)
    ax2.grid(axis="x", color=BORDER, linestyle="--", linewidth=0.7, alpha=0.7)
    ax2.set_axisbelow(True)
    for spine in ("top", "right"):
        ax2.spines[spine].set_visible(False)
    for bar, v in zip(bars2, ebitda_m):
        offset = 6 if v >= 0 else -6
        ha = "left" if v >= 0 else "right"
        txt = f"{v:,.2f} млн ₽".replace(",", " ").replace(".", ",") if abs(v) < 2 else f"{v:,.1f} млн ₽".replace(",", " ").replace(".", ",")
        ax2.text(v + offset, bar.get_y() + bar.get_height() / 2, txt, va="center", ha=ha, fontsize=10, fontweight="bold", color=INK)

    fig.suptitle("Аренда в серии пилотов прибыльна, ранний CAPEX своего зала убыточен", fontsize=14.2, fontweight="bold", color=NIGHT, x=0.04, y=0.97, ha="left")
    fig.text(0.04, 0.02, "Источник — расчеты финансовой модели по четырем масштабам реализации (цены 2026 года).", fontsize=9.0, color=MUTED)
    plt.tight_layout(rect=[0.02, 0.05, 0.98, 0.91])
    fig.savefig(OUT_CHARTS / "chart_scaling_scenarios.png", dpi=200)
    plt.close(fig)


def map_zoning_comparison() -> None:
    """Двухпанельная карта функционального зонирования «Рай-Из» -> «Рейв-Из» на реальной подложке Esri + OSM."""
    forward = Transformer.from_crs(4326, 32641, always_xy=True)
    inverse = Transformer.from_crs(32641, 4326, always_xy=True)

    # Массив Рай-Из (65.492833, 66.954139) и прилегающая долина реки Собь
    plat_lon, plat_lat = 65.492833, 66.954139
    px0, py0 = forward.transform(plat_lon, plat_lat)

    # Центрируем так, чтобы охватить и склон массива Рай-Из, и долину реки Собь / коридор от Харпа
    cx, cy = px0 + 2200, py0 - 1500
    dx, dy = 6800, 6200
    extent = [cx - dx, cx + dx, cy - dy, cy + dy]

    nx, ny = 900, 820
    xx, yy = np.meshgrid(np.linspace(extent[0], extent[1], nx), np.linspace(extent[3], extent[2], ny))
    lon, lat = inverse.transform(xx, yy)

    zoom = 12
    hill = sample_tiles("Elevation/World_Hillshade", zoom, lon=lon, lat=lat, shape=xx.shape)
    topo = sample_tiles("World_Topo_Map", zoom, lon=lon, lat=lat, shape=xx.shape)
    osm = sample_tiles("osm", zoom, lon=lon, lat=lat, shape=xx.shape, osm=True)

    if hill is not None and (topo is not None or osm is not None):
        overlay = topo if topo is not None else osm
        bg = np.clip(hill.astype(float) * 0.48 + overlay.astype(float) * 0.52, 0, 255).astype("uint8")
    elif osm is not None:
        bg = osm
    elif hill is not None:
        bg = hill
    else:
        raise RuntimeError("Neither Esri nor OSM tiles returned data for zoning map")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 6.4), dpi=200)
    fig.patch.set_facecolor(SNOW)

    # Опорные геометрические объекты в метрах относительно центра (cx, cy)
    def pt(ox: float, oy: float) -> tuple[float, float]:
        return cx + ox, cy + oy

    # Полигон горнолыжного склона и трасс
    slope_poly = np.array([
        pt(-4200, 1200),
        pt(-2800, 4200),
        pt(-200, 4500),
        pt(800, 1500),
        pt(-1200, 500),
    ])
    # Линии подъемников (гондола + кресельные)
    lifts = [
        ([pt(-2200, 950)[0], pt(-3200, 3600)[0]], [pt(-2200, 950)[1], pt(-3200, 3600)[1]]),
        ([pt(-1400, 800)[0], pt(-1600, 3950)[0]], [pt(-1400, 800)[1], pt(-1600, 3950)[1]]),
        ([pt(-600, 900)[0], pt(-100, 3700)[0]], [pt(-600, 900)[1], pt(-100, 3700)[1]]),
    ]
    # Дорога от Харпа (19,5 км) и продолжение к МАС «Снежинка»
    road_x = [pt(5800, -4500)[0], pt(3200, -2500)[0], pt(800, -900)[0], pt(-1400, 350)[0], pt(-4600, -1800)[0]]
    road_y = [pt(5800, -4500)[1], pt(3200, -2500)[1], pt(800, -900)[1], pt(-1400, 350)[1], pt(-4600, -1800)[1]]

    # Базовые функциональные зоны «Рай-Из» (достаточная ширина под текст + разнос без перекрытий)
    base_zones = [
        (pt(-4600, -100), 2700, 1150, FOREST, SNOW, "Сервисный центр\nи прокат"),
        (pt(-1300, -100), 2800, 1150, NIGHT, SNOW, "Гостиницы 3* и 4*\n(320 номеров)"),
        (pt(-2950, 1450), 2700, 1050, SAND_LIGHT, INK, "Нижняя станция\nи СПА-центр"),
    ]

    # Новые всесезонные зоны «Рейв-Из» (достаточный размер и чистый разнос)
    new_zones = [
        ("1", pt(-5800, 1450), 2650, 1150, "Открытая сцена\n(шумовой буфер)"),
        ("2", pt(-4200, 3350), 2750, 1150, "Световые шоу\nполярной ночи"),
        ("3", pt(2100, -100), 2850, 1150, "Крытый зал и\nделовой туризм"),
        ("4", pt(2000, 2250), 2950, 1150, "Экотропы и выход\nв парк Ингилор"),
    ]

    titles = [
        "Текущий проект «Рай-Из» (горнолыжное ядро)",
        "Трансформация «Рейв-Из» (всесезонные слои)",
    ]

    for idx, (ax, ttl) in enumerate(zip((ax1, ax2), titles)):
        ax.imshow(bg, extent=extent, origin="upper", zorder=0)
        # Легкая светлая вуаль для читаемости картографических слоев поверх рельефа
        ax.add_patch(patches.Rectangle((extent[0], extent[2]), extent[1] - extent[0], extent[3] - extent[2], facecolor=SNOW, alpha=0.18, edgecolor="none", zorder=1))

        # Сектор трасс
        ax.add_patch(patches.Polygon(slope_poly, closed=True, facecolor=NIGHT, alpha=0.14, edgecolor=NIGHT, linewidth=1.2, linestyle="--", zorder=2))
        for lx, ly in lifts:
            ax.plot(lx, ly, color=NIGHT, linewidth=2.0, linestyle="-", zorder=3)

        # Коридор подъездной дороги
        ax.plot(road_x, road_y, color="#3A3D3B", linewidth=2.4, linestyle="-", zorder=3)
        ax.text(pt(5500, -4900)[0], pt(5500, -4900)[1], "От п. Харп (19,5 км)", ha="right", va="top", fontsize=7.5, fontweight="bold", color=INK, bbox=dict(boxstyle="square,pad=0.25", facecolor=SNOW, edgecolor=BORDER, alpha=0.94), zorder=7)
        ax.text(pt(-4800, -2100)[0], pt(-4800, -2100)[1], "К МАС «Снежинка»", ha="left", va="top", fontsize=7.5, fontweight="bold", color=INK, bbox=dict(boxstyle="square,pad=0.25", facecolor=SNOW, edgecolor=BORDER, alpha=0.94), zorder=7)

        # Базовые зоны
        for (zx, zy), zw, zh, fc, tc, lbl in base_zones:
            ax.add_patch(patches.Rectangle((zx, zy), zw, zh, facecolor=fc, edgecolor=INK, linewidth=0.9, alpha=0.94, zorder=5))
            ax.text(zx + zw / 2, zy + zh / 2, lbl, ha="center", va="center", fontsize=6.8, fontweight="bold", color=tc, zorder=6)

        if idx == 1:
            for num, (zx, zy), zw, zh, lbl in new_zones:
                ax.add_patch(patches.Rectangle((zx, zy), zw, zh, facecolor=SIGNAL_DARK, edgecolor=NIGHT, linewidth=1.2, alpha=0.94, zorder=7))
                ax.add_patch(patches.Rectangle((zx, zy + zh - 360), 420, 360, facecolor=NIGHT, edgecolor=SNOW, linewidth=0.8, zorder=8))
                ax.text(zx + 210, zy + zh - 180, num, ha="center", va="center", fontsize=6.8, fontweight="bold", color=SNOW, zorder=9)
                ax.text(zx + zw / 2 + 120, zy + zh / 2 - 40, lbl, ha="center", va="center", fontsize=6.7, fontweight="bold", color=SNOW, zorder=8)

        # Стрелка севера и масштабная линейка (из shared map_components)
        ndx, ndy = geographic_north_vector(cx, cy, inverse=inverse, forward=forward)
        draw_north_arrow(
            ax,
            extent[1] - dx * 0.14,
            extent[3] - dy * 0.24,
            length=dy * 0.14,
            dx=ndx,
            dy=ndy,
            fontsize=8.5,
            color=NIGHT,
        )
        draw_scale_bar(
            ax,
            extent[0] + dx * 0.08,
            extent[2] + dy * 0.10,
            2000,
            label="2 км",
            color=NIGHT,
            lw=2.6,
            fontsize=8.0,
        )

        ax.set_xlim(extent[0], extent[1])
        ax.set_ylim(extent[2], extent[3])
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_edgecolor(NIGHT)
            sp.set_linewidth(1.1)
        ax.set_title(ttl, fontsize=11.5, fontweight="bold", color=NIGHT, loc="left", pad=8)

    # Единая нижняя легенда и подпись
    legend_handles = [
        patches.Patch(facecolor=NIGHT, alpha=0.25, edgecolor=NIGHT, label="Горнолыжные трассы и подъемники (20 км, 7 шт.)"),
        patches.Patch(facecolor=FOREST, edgecolor=INK, label="Базовое ядро «Рай-Из» (отели, сервис, СПА)"),
        patches.Patch(facecolor=SIGNAL, edgecolor=SIGNAL_DARK, label="Новые всесезонные слои «Рейв-Из» (1–4)"),
        Line2D([0], [0], color="#3A3D3B", lw=2.2, label="Подъездная дорога 19,5 км и коридор к МАС «Снежинка»"),
    ]
    fig.legend(
        handles=legend_handles,
        loc="lower center",
        bbox_to_anchor=(0.5, 0.055),
        ncol=2,
        frameon=True,
        facecolor=LIGHT_CARD,
        edgecolor=BORDER,
        fontsize=8.4,
    )
    fig.suptitle("Функциональное зонирование на топографической основе массива Рай-Из (WGS84 / UTM 41N)", fontsize=13.5, fontweight="bold", color=NIGHT, x=0.04, y=0.97, ha="left")
    fig.text(0.04, 0.015, "Подложка: Esri World Hillshade / World Topo Map и OpenStreetMap; зонирование по мастер-плану «Рай-Из» и концепции авторов.", fontsize=8.5, color=MUTED)
    plt.tight_layout(rect=[0.02, 0.14, 0.98, 0.92])
    fig.savefig(OUT_CHARTS / "map_zoning_comparison.png", dpi=200)
    plt.close(fig)


def infographic_seasons() -> None:
    """Четырехсезонная инфографика: прямые углы, проверенный контраст WCAG AA и иконки Lucide."""
    fig, ax = plt.subplots(figsize=(12, 4.2), dpi=200)
    fig.patch.set_facecolor(SNOW)
    ax.set_facecolor(SNOW)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 42)
    ax.axis("off")

    seasons = [
        ("Зима (ноя–фев)", "Полярная ночь и снег", "Катание, световые шоу,\nкамерные ивенты и СПА", "Загрузка уикендов\nи новогоднего пика", NIGHT, SNOW, SAND_TEXT, SIGNAL, NIGHT, "snowflake_signal_light"),
        ("Весна (мар–апр)", "Длинный день и солнце", "Главный горнолыжный\nи фестивальный пик", "Максимум продаж\nски-пассов и пакетов", LIGHT_CARD, INK, SIGNAL_TEXT, SIGNAL, SIGNAL_TEXT, "sun_signal_dark"),
        ("Лето (май–авг)", "Полярный день", "Фестивали, треккинг,\nделовой туризм, этнопарк", "Заполнение отелей\nв бесснежный сезон", FOREST, SNOW, SAND_TEXT, SAND, FOREST, "compass_snow"),
        ("Осень (сен–окт)", "Северное сияние", "Аудиовизуальные\nуикенды и ретриты", "Мост к открытию\nлыжного сезона", SAND_LIGHT, INK, NIGHT, NIGHT, NIGHT, "sparkles_night"),
    ]

    for i, (title, factor, prod, eff, bg, fg, sub_fg, top_bar, edge_col, icon_key) in enumerate(seasons):
        assert_contrast(fg, bg, f"season body {title}")
        assert_contrast(sub_fg, bg, f"season sub {title}")
        x0 = 1.5 + i * 24.6
        w_card, y0, h_card = 23.0, 2.0, 38.0
        ax.add_patch(patches.Rectangle((x0, y0), w_card, h_card, facecolor=bg, edgecolor=edge_col, linewidth=1.0))
        ax.add_patch(patches.Rectangle((x0, y0 + h_card - 1.6), w_card, 1.6, facecolor=top_bar, edgecolor="none"))

        _add_icon(ax, icon_key, x0 + w_card - 2.6, 33.8, zoom=0.145)

        ax.text(x0 + 1.3, 34.0, title, fontsize=11.0, fontweight="bold", color=fg, va="center")
        ax.text(x0 + 1.3, 28.8, factor, fontsize=9.2, color=sub_fg, fontweight="bold", va="center")
        ax.plot([x0 + 1.3, x0 + w_card - 1.3], [25.5, 25.5], color=fg, alpha=0.22, lw=0.8)
        ax.text(x0 + 1.3, 18.2, prod, fontsize=9.2, color=fg, va="center", linespacing=1.35)
        ax.text(x0 + 1.3, 7.2, eff, fontsize=8.8, color=fg, va="center", linespacing=1.3, fontweight="bold")

    plt.tight_layout(pad=0.15)
    fig.savefig(OUT_CHARTS / "infographic_seasons.png", dpi=200)
    plt.close(fig)


def chart_audience_funnel() -> None:
    """Кольцевая диаграмма ЦА и прямоугольная воронка рынка с высоким контрастом."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 6.2), dpi=200)
    fig.patch.set_facecolor(SNOW)

    sizes = [40, 25, 25, 10]
    labels = [
        "Горнолыжники 40%\n(ски-пасс 4 000 ₽ + отель)",
        "Фестивальные туристы 25%\n(пакет 16 000 ₽)",
        "Жители ЯНАО 25%\n(билет 2 500–4 000 ₽)",
        "Деловой туризм 10%\n(аренда + проживание)",
    ]
    colors = [NIGHT, SIGNAL, SAND, "#4C7A68"]
    wedges, _ = ax1.pie(sizes, labels=None, startangle=140, colors=colors, wedgeprops=dict(width=0.42, edgecolor=SNOW, linewidth=2.5))
    ax1.text(0, 0, "150 тыс.\nгостей/год", ha="center", va="center", fontsize=13, fontweight="bold", color=NIGHT)
    ax1.set_title("Сегментация целевой аудитории", fontsize=13.2, fontweight="bold", color=NIGHT, loc="left", pad=8)
    ax1.legend(wedges, labels, loc="lower center", bbox_to_anchor=(0.5, -0.18), ncol=2, frameon=False, fontsize=8.8)

    ax2.set_facecolor(SNOW)
    ax2.set_xlim(0, 100)
    ax2.set_ylim(0, 100)
    ax2.axis("off")
    ax2.set_title("Воронка спроса сверху и снизу", fontsize=13.2, fontweight="bold", color=NIGHT, loc="left", pad=8)

    funnel = [
        (92, 76, "302,8 тыс. туристов", "Фактический турпоток ЯНАО (2025) + 90 тыс. жителей агломерации", FOREST, SNOW),
        (80, 56, "150,0 тыс. гостей", "Целевой годовой поток курорта в стабилизированном году", NIGHT, SNOW),
        (68, 36, "39 045 чел. / 110 955", "Проживающие в 320 номерах (65%) и дневные посетители", SAND, NIGHT),
        (56, 16, "42 000 посещений", "Событийный календарь\n(4 флагманских + 12 регулярных)", SIGNAL_DARK, SNOW),
    ]
    for w, y, big, desc, bg, fg in funnel:
        assert_contrast(fg, bg, f"funnel {big}")
        x0 = (100 - w) / 2
        ax2.add_patch(patches.Rectangle((x0, y), w, 15.5, facecolor=bg, edgecolor=NIGHT, lw=0.9))
        ax2.text(50, y + 10.6, big, ha="center", va="center", fontsize=11.0, fontweight="bold", color=fg)
        ax2.text(50, y + 4.3, desc, ha="center", va="center", fontsize=7.6, color=fg, linespacing=1.18)

    ax2.text(50, 5.5, "Событийные посещения не суммируются механически с 150 тыс. гостей\nво избежание двойного счета одного и того же туриста", ha="center", va="center", fontsize=8.3, color=INK, style="italic")

    plt.tight_layout(rect=[0.01, 0.03, 0.99, 0.96])
    fig.savefig(OUT_CHARTS / "chart_audience_funnel.png", dpi=200)
    plt.close(fig)


def chart_stage_gates() -> None:
    """Дорожная карта 4 этапов масштабирования: прямые углы, высокий контраст и иконки Lucide."""
    fig, ax = plt.subplots(figsize=(12, 6.2), dpi=200)
    fig.patch.set_facecolor(SNOW)
    ax.set_facecolor(SNOW)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 62)
    ax.axis("off")

    stages = [
        ("Этап 1", "Пилотный\nвыпуск", "Q1 2027", "Тест билета 4 тыс. ₽\nи пакета 16 тыс. ₽\nв Лабытнанги", "Предпродажа от 85%\nДоля пакетов от 25%\nEBITDA от 0 ₽", NIGHT, SNOW, SIGNAL_ON_DARK, SIGNAL, NIGHT, "rocket_signal_light"),
        ("Этап 2", "Серия\n4 сезонов", "2027–2028", "Проверка спроса\nзимой, весной,\nлетом и осенью", "От 1 100 гостей/год\nПовторные от 20%\nПодтвержден CAC", FOREST, SNOW, SAND_TEXT, SAND, NIGHT, "calendar-range_snow"),
        ("Этап 3", "Интеграция\nв «Рай-Из»", "2028–2029", "Перенос программы\nна отели и склоны\nпосле ввода дороги", "База 320 номеров\nСтатус АЗРФ\nРост в межсезонье", SAND_LIGHT, INK, NIGHT, NIGHT, NIGHT, "building-2_night"),
        ("Этап 4", "Своя крытая\nсцена", "2029+", "Капитальная стройка\nзала 173,7 млн ₽\nтолько при спросе", "От 37 шоу/год\n(в режиме АЗРФ)\nили грант региона", LIGHT_CARD, INK, SIGNAL_TEXT, SIGNAL, SIGNAL_TEXT, "music_signal_dark"),
    ]

    for i, (num, name, term, goal, kpi, bg, fg, lbl_fg, top_bar, edge_col, icon_key) in enumerate(stages):
        assert_contrast(fg, bg, f"stage body {num}")
        assert_contrast(lbl_fg, bg, f"stage label {num}")
        x0 = 1.5 + i * 24.8
        w_card, y0, h_card = 22.4, 15.0, 44.0
        ax.add_patch(patches.Rectangle((x0, y0), w_card, h_card, facecolor=bg, edgecolor=edge_col, lw=1.0))
        ax.add_patch(patches.Rectangle((x0, y0 + h_card - 1.5), w_card, 1.5, facecolor=top_bar, edgecolor="none"))

        _add_icon(ax, icon_key, x0 + w_card - 2.4, 54.0, zoom=0.125)

        ax.text(x0 + 1.2, 54.5, f"{num} ({term})", fontsize=9.0, fontweight="bold", color=lbl_fg)
        ax.text(x0 + 1.2, 48.0, name, fontsize=11.2, fontweight="bold", color=fg, va="center", linespacing=1.15)
        ax.plot([x0 + 1.2, x0 + w_card - 1.2], [42.6, 42.6], color=fg, alpha=0.22, lw=0.8)
        ax.text(x0 + 1.2, 35.5, goal, fontsize=8.8, color=fg, va="center", linespacing=1.32)

        ax.add_patch(patches.Rectangle((x0 + 1.0, 16.5), w_card - 2.0, 13.5, facecolor=SNOW, edgecolor=BORDER, lw=0.7))
        ax.text(x0 + 1.8, 28.0, "Критерии перехода", fontsize=7.8, fontweight="bold", color=NIGHT)
        ax.text(x0 + 1.8, 21.8, kpi, fontsize=8.2, color=INK, va="center", linespacing=1.25, fontweight="bold")
        if i < 3:
            ax.annotate("", xy=(x0 + 24.6, 36.5), xytext=(x0 + 22.6, 36.5), arrowprops=dict(arrowstyle="->", color=SIGNAL_TEXT, lw=2.3))

    ax.add_patch(patches.Rectangle((1.5, 1.5), 96.8, 10.2, facecolor=NIGHT, edgecolor=SIGNAL, lw=1.2))
    _add_icon(ax, "octagon-alert_signal_light", 4.2, 6.6, zoom=0.145)
    ax.text(7.2, 6.6, "Условие остановки — если в двух выпусках подряд предпродажа ниже 75% или маржа отрицательна без спонсоров,\nпроект остается в формате редких заказных событий без капитальных затрат.", fontsize=8.9, color=SNOW, va="center", fontweight="bold", linespacing=1.3)

    fig.subplots_adjust(left=0.01, right=0.99, top=0.98, bottom=0.02)
    fig.savefig(OUT_CHARTS / "chart_stage_gates.png", dpi=200)
    plt.close(fig)


def main() -> None:
    OUT_CHARTS.mkdir(parents=True, exist_ok=True)
    _setup_style()
    chart_revenue_opex_bridge()
    chart_azrf_comparison()
    chart_pilot_waterfall()
    chart_scaling_scenarios()
    map_zoning_comparison()
    infographic_seasons()
    chart_audience_funnel()
    chart_stage_gates()
    print("OK: 8 charts & infographics generated in", OUT_CHARTS)


if __name__ == "__main__":
    main()
