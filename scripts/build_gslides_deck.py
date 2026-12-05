#!/usr/bin/env python3
"""Сборка презентации «Рейв-Из» (18 слайдов) в Google Slides через gslides CLI."""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ICONS_DIR = ROOT / "outputs" / "defense" / "icons"

NIGHT = "#003021"
DARK_CARD = "#0A4230"
SNOW = "#F3F0E7"
LIGHT_CARD = "#EAE5DA"
MIST = "#EAE5DA"
BORDER = "#CFC8B8"
DARK_BORDER = "#3A6454"
SAND = "#D2B58C"
SAND_TEXT = "#EAD5B7"
INK = "#1E2220"
MUTED = "#545955"
SIGNAL = "#FF6138"
SIGNAL_TEXT = "#B83514"
SIGNAL_ON_DARK = "#FF8463"
HI_ROW = "#FDE8E1"
FONT_FAMILY = "Noto Sans"

LOGO_BLACK = "/home/mfthesun/.gemini/antigravity/brain/9a584a49-0e24-4547-bb57-d615e0588cad/.user_uploaded/media_1796462406296_47a894d1.png"
LOGO_WHITE = "/home/mfthesun/.gemini/antigravity/brain/9a584a49-0e24-4547-bb57-d615e0588cad/.user_uploaded/media_1796462406296_0df99941.png"

SECTIONS = [
    "1. Контекст",
    "2. Рынок",
    "3. Финмодель",
    "4. Пилот и риски",
    "5. Решение",
]

FORBIDDEN_TOKENS = [
    "confirmed",
    "recalculated",
    "assumption",
    "unverified",
    "outputs/",
    "data/",
    "docs/",
    "financial_model.xlsx",
    "pytest",
    "Vitality",
    "vitality",
    "Rave",
    "Stage-Gate",
    "Stop-Gate",
    "90 дней",
    "GitHub",
]


class DeckBuilder:
    def __init__(self, presentation_id: str) -> None:
        self.pres_id = presentation_id
        self.ops: list[dict] = []
        self.uid = 0
        self.images: list[tuple[str, str, float, float, float, float]] = []
        self.titles: list[str] = []
        self.overlay_ops: dict[str, list[dict]] = {"p": [], "s18": []}

    def _id(self, prefix: str = "el") -> str:
        self.uid += 1
        return f"{prefix}_{self.uid}"

    def add_slide(self, slide_id: str, bg_color: str) -> None:
        self.ops.append({"op": "add-slide", "layout": "BLANK", "id": slide_id})
        self.set_bg(slide_id, bg_color)

    def set_bg(self, slide_id: str, bg_color: str) -> None:
        self.ops.append({"op": "set-background", "slide": slide_id, "color": bg_color})

    def rect(
        self,
        slide_id: str,
        x: float,
        y: float,
        w: float,
        h: float,
        fill_color: str,
        border_color: str | None = None,
        alpha: float | None = None,
        target_list: list[dict] | None = None,
    ) -> str:
        oid = self._id("rect")
        op = {
            "op": "add-shape",
            "id": oid,
            "slide": slide_id,
            "shape_type": "RECTANGLE",
            "x": x,
            "y": y,
            "width": w,
            "height": h,
            "background_color": fill_color,
        }
        if alpha is not None:
            op["alpha"] = alpha
        dest = self.ops if target_list is None else target_list
        dest.append(op)
        if border_color is not None:
            dest.append({
                "op": "style-shape",
                "element": oid,
                "outline_color": border_color,
                "outline_weight": 0.75,
            })
        else:
            dest.append({
                "op": "style-shape",
                "element": oid,
                "outline_color": fill_color,
                "outline_weight": 0.1,
            })
        return oid

    def textbox(
        self,
        slide_id: str,
        x: float,
        y: float,
        w: float,
        h: float,
        text: str,
        font_size: float = 10.5,
        color: str = INK,
        bold: bool = False,
        align: str = "LEFT",
        valign: str = "TOP",
        font_family: str = FONT_FAMILY,
        line_spacing: float = 115,
        bg_color: str | None = None,
        alpha: float | None = None,
        target_list: list[dict] | None = None,
    ) -> str:
        op = {
            "op": "add-textbox",
            "slide": slide_id,
            "text": text,
            "x": x,
            "y": y,
            "width": w,
            "height": h,
            "font_size": font_size,
            "bold": bold,
            "color": color,
            "font_family": font_family,
            "alignment": align,
            "content_alignment": valign,
            "line_spacing": line_spacing,
        }
        if bg_color is not None:
            op["background_color"] = bg_color
        if alpha is not None:
            op["alpha"] = alpha
        dest = self.ops if target_list is None else target_list
        dest.append(op)
        return ""

    def callout(
        self,
        slide_id: str,
        x: float,
        y: float,
        w: float,
        h: float,
        text: str,
        icon_key: str | None = None,
        dark: bool = False,
        font_size: float = 8.9,
        line_spacing: float = 118,
    ) -> None:
        bg = NIGHT if dark else LIGHT_CARD
        bdr = SIGNAL if dark else BORDER
        fg = SNOW if dark else INK
        self.rect(slide_id, x, y, w, h, bg, border_color=bdr)
        tx = x + 10
        tw = w - 20
        if icon_key:
            self.add_icon(slide_id, icon_key, x + 10, y + (h - 16) / 2, 16)
            tx = x + 32
            tw = w - 42
        self.textbox(slide_id, tx, y + 4, tw, h - 8, text, font_size=font_size, color=fg, valign="MIDDLE", line_spacing=line_spacing)

    def table(
        self,
        slide_id: str,
        x: float,
        y: float,
        w: float,
        h: float,
        rows_data: list[list[str]],
        col_widths: list[float] | None = None,
        font_size: float = 8.2,
        header_bg: str = NIGHT,
        header_fg: str = SNOW,
        right_align_cols: set[int] | None = None,
        highlight_row: int | None = None,
    ) -> str:
        tid = self._id("tbl")
        n_rows = len(rows_data)
        n_cols = len(rows_data[0])
        right_cols = right_align_cols or set()
        self.ops.append({
            "op": "add-table",
            "id": tid,
            "slide": slide_id,
            "rows": n_rows,
            "cols": n_cols,
            "x": x,
            "y": y,
            "width": w,
            "height": h,
        })
        if col_widths:
            for c_idx, cw in enumerate(col_widths):
                self.ops.append({
                    "op": "updateTableColumnProperties",
                    "updateTableColumnProperties": {
                        "objectId": tid,
                        "columnIndices": [c_idx],
                        "tableColumnProperties": {
                            "columnWidth": {"magnitude": cw * 12700, "unit": "EMU"}
                        },
                        "fields": "columnWidth",
                    },
                })
        for r_idx, row in enumerate(rows_data):
            is_hdr = r_idx == 0
            is_hi = highlight_row is not None and r_idx == highlight_row
            bg = header_bg if is_hdr else (LIGHT_CARD if r_idx % 2 == 1 else SNOW)
            fg = header_fg if is_hdr else INK
            if is_hi:
                bg = HI_ROW
            for c_idx, val in enumerate(row):
                self.ops.append({
                    "op": "set-table-cell",
                    "table": tid,
                    "row": r_idx,
                    "col": c_idx,
                    "text": val,
                    "color": fg,
                    "bold": is_hdr or is_hi,
                    "font_size": font_size,
                    "font_family": FONT_FAMILY,
                    "background_color": bg,
                })
                if c_idx in right_cols:
                    self.ops.append({
                        "op": "style-table-cell",
                        "table": tid,
                        "row": r_idx,
                        "col": c_idx,
                        "alignment": "END",
                    })
        return tid

    def nav_header_footer(
        self,
        slide_id: str,
        active_sec: int,
        title: str,
        source: str,
        num: int,
        total: int = 18,
        dark: bool = False,
    ) -> None:
        assert ":" not in title, f"Colon forbidden in title: {title}"
        assert len(title) <= 62, f"Title too long (risk of hanging word): {title}"
        self.titles.append(title)

        title_color = SNOW if dark else NIGHT
        line_color = DARK_BORDER if dark else NIGHT
        foot_color = SAND_TEXT if dark else MUTED
        sep_color = DARK_BORDER if dark else BORDER

        # Заголовок вверху в 1 строку + логотип ИТМО справа (слайды 2-17)
        self.textbox(slide_id, 36, 16, 590, 34, title, font_size=15.0, color=title_color, bold=True, valign="MIDDLE", line_spacing=105)
        logo_path = LOGO_WHITE if dark else LOGO_BLACK
        self.add_image(slide_id, logo_path, 638, 18, 46, 18.1, is_abs=True)
        self.rect(slide_id, 36, 56, 648, 1.0, line_color)

        # Источники и разделитель футера
        self.textbox(slide_id, 36, 362, 648, 14, source, font_size=7.0, color=foot_color, valign="MIDDLE")
        self.rect(slide_id, 36, 378, 648, 0.75, sep_color)

        # Отцентрованная навигация по 5 разделам внизу (центр = 360.0pt; без прогресс-бара)
        widths = [68.0, 58.0, 78.0, 94.0, 66.0]
        gap = 14.0
        total_w = sum(widths) + gap * (len(widths) - 1)  # 420.0pt
        nav_x = (720.0 - total_w) / 2.0  # 150.0pt
        act_col = SIGNAL_ON_DARK if dark else SIGNAL_TEXT
        inact_col = SAND_TEXT if dark else MUTED

        for idx, (sec, w_sec) in enumerate(zip(SECTIONS, widths)):
            is_act = idx == active_sec
            self.textbox(slide_id, nav_x, 382, w_sec, 14, sec, font_size=7.6, color=(act_col if is_act else inact_col), bold=is_act, align="CENTER", valign="MIDDLE")
            if is_act:
                self.rect(slide_id, nav_x + 4, 397, w_sec - 8, 1.5, act_col)
            nav_x += w_sec + gap

        # Номер слайда справа внизу
        self.textbox(slide_id, 634, 382, 50, 14, f"{num} / {total}", font_size=7.8, color=title_color, bold=True, align="RIGHT", valign="MIDDLE")

    def add_image(self, slide_id: str, path_str: str, x: float, y: float, w: float, h: float, is_abs: bool = False) -> None:
        full_path = path_str if is_abs else str(ROOT / path_str)
        self.images.append((slide_id, full_path, x, y, w, h))

    def add_icon(self, slide_id: str, icon_key: str, x: float, y: float, size: float = 15.0) -> None:
        path = ICONS_DIR / f"{icon_key}.png"
        assert path.exists(), f"Missing icon file: {path}"
        self.images.append((slide_id, str(path), x, y, size, size))

    def set_notes(self, slide_id: str, text: str) -> None:
        self.ops.append({"op": "set-notes", "slide": slide_id, "text": text})

    def build_all(self) -> None:
        # Слайд 1 — Титульный (БЕЗ логотипа ИТМО, БЕЗ состава команды)
        s1 = "p"
        self.set_bg(s1, NIGHT)
        self.add_image(s1, "outputs/defense/polar-night.jpg", 0, 0, 720, 405)
        self.rect(s1, 0, 0, 444, 405, NIGHT, alpha=0.84, target_list=self.overlay_ops["p"])
        self.rect(s1, 36, 86, 64, 4, SIGNAL, target_list=self.overlay_ops["p"])
        self.textbox(s1, 36, 102, 388, 30, "Бизнес-планирование инфраструктурных проектов", font_size=11.5, color=SAND_TEXT, bold=True, line_spacing=120, target_list=self.overlay_ops["p"])
        self.textbox(s1, 36, 144, 388, 60, "Рейв-Из", font_size=46, color=SNOW, bold=True, target_list=self.overlay_ops["p"])
        self.textbox(
            s1, 36, 218, 388, 92,
            "Всесезонная событийная трансформация\nарктического курорта «Рай-Из»\nна Полярном Урале",
            font_size=15.0, color=SNOW, line_spacing=128, target_list=self.overlay_ops["p"],
        )
        self.set_notes(s1, "Титульный слайд: дисциплина «Бизнес-планирование инфраструктурных проектов», тема «Рейв-Из».")

        # Слайд 2 — Базовый проект «Рай-Из» и ТЭП
        s2 = "s02"
        self.add_slide(s2, SNOW)
        self.nav_header_footer(
            s2, 0,
            "Строящийся курорт «Рай-Из» задает базовую инфраструктуру",
            "Источники — Минэкономразвития РФ (2024), Главгосэкспертиза России (2023–2026), Распоряжение Правительства РФ № 3014-р.", 2,
        )
        self.table(
            s2, 36, 70, 300, 214,
            [
                ["Технико-экономический параметр", "Значение в базовом проекте"],
                ["Оператор и срок концессии", "ООО «ИФР-Харп», до 2052 года"],
                ["Горнолыжные трассы и подъемники", "20 км (11,5 км 1-я очередь), 7 шт."],
                ["Гостиничный фонд", "320 номеров (150 3* и 170 4*)"],
                ["Подъездная автодорога", "19,5 км Харп – ГЛК – Снежинка"],
                ["Бюджет дороги и сетей ИТО", "9,57 млрд ₽ и 5,73 млрд ₽"],
                ["Полный контур инвестиций", "33,5 млрд ₽ (22,5 + 11,0 млрд ₽)"],
                ["Плановый ввод в эксплуатацию", "2028–2029 годы"],
            ],
            col_widths=[148, 152], font_size=7.7,
        )
        self.callout(
            s2, 36, 296, 300, 56,
            "Транспортное плечо включает перелет в Салехард (~3 ч из Москвы), переправу через Обь в Лабытнанги и дорогу до поселка Харп.",
            icon_key="mountain-snow_night", font_size=8.4,
        )
        self.add_image(s2, "outputs/maps/access.png", 348, 70, 336, 189)
        self.callout(
            s2, 348, 268, 336, 84,
            "Транспортный узел Салехард – Лабытнанги – Харп связывает аэропорт и железную дорогу с массивом Рай-Из.",
            icon_key="map-pin_night", font_size=8.8,
        )
        self.set_notes(s2, "Показываем реальный строящийся курорт «Рай-Из», его ТЭПы и логистику от Салехарда.")

        # Слайд 3 — Функциональное зонирование «Рай-Из» -> «Рейв-Из»
        s3 = "s03"
        self.add_slide(s3, SNOW)
        self.nav_header_footer(
            s3, 0,
            "Зонирование дополняет курорт четырьмя всесезонными слоями",
            "Подложка — Esri World Hillshade / World Topo Map и OpenStreetMap; зонирование по мастер-плану «Рай-Из» и концепции авторов.", 3,
        )
        self.add_image(s3, "outputs/defense/charts/map_zoning_comparison.png", 78, 64, 564, 294)
        self.set_notes(s3, "Сравниваем текущее функциональное зонирование «Рай-Из» и новые всесезонные зоны «Рейв-Из» на топографической основе.")

        # Слайд 4 — Сезонная драматургия и решение проблемы простоя
        s4 = "s04"
        self.add_slide(s4, SNOW)
        self.nav_header_footer(
            s4, 0,
            "Событийная программа выравнивает загрузку во все 4 сезона",
            "Источники — статистика круглогодичных курортов Whistler (47% зима / 53% лето) и Levi (227 дней катания).", 4,
        )
        self.rect(s4, 36, 68, 314, 98, LIGHT_CARD, border_color=BORDER)
        self.add_icon(s4, "triangle-alert_night", 48, 76, 15)
        self.textbox(s4, 69, 76, 270, 16, "Ограничение обычного горнолыжного курорта", font_size=10.0, color=NIGHT, bold=True, valign="MIDDLE")
        self.textbox(
            s4, 48, 98, 290, 62,
            "Короткий пик спроса и провал с мая по октябрь при круглогодичных расходах на штат и отели. Дорогой перелет в Салехард требует сильного повода для поездки.",
            font_size=8.8, color=INK, line_spacing=120,
        )
        self.rect(s4, 370, 68, 314, 98, NIGHT, border_color=NIGHT)
        self.add_icon(s4, "sparkles_signal_light", 382, 76, 15)
        self.textbox(s4, 403, 76, 270, 16, "Механизм трансформации «Рейв-Из»", font_size=10.0, color=SIGNAL_ON_DARK, bold=True, valign="MIDDLE")
        self.textbox(
            s4, 382, 98, 290, 62,
            "Открытая и крытая сцены, световые инсталляции, пакетные туры и деловые форумы превращают события в инструмент загрузки номерного фонда.",
            font_size=8.8, color=SNOW, line_spacing=120,
        )
        self.add_image(s4, "outputs/defense/charts/infographic_seasons.png", 36, 174, 648, 184)
        self.set_notes(s4, "Объясняем, как 4 сезона полярного круга работают на загрузку отелей и подъемников.")

        # Слайд 5 — Целевая аудитория и воронка рынка
        s5 = "s05"
        self.add_slide(s5, SNOW)
        self.nav_header_footer(
            s5, 1,
            "Воронка спроса обосновывает поток 150 тыс. гостей в год",
            "Источники — официальный турпортал ЯНАО yamal.travel (302,8 тыс. туристов в 2025 г.) и расчет снизу от 320 номеров.", 5,
        )
        self.add_image(s5, "outputs/defense/charts/chart_audience_funnel.png", 72, 62, 576, 296)
        self.set_notes(s5, "Показываем 4 сегмента целевой аудитории, привязку к реальному турпотоку ЯНАО и расчет снизу без двойного счета.")

        # Слайд 6 — Аналоги и подтверждение спроса
        s6 = "s06"
        self.add_slide(s6, SNOW)
        self.nav_header_footer(
            s6, 1,
            "Российские и мировые аналоги подтверждают спрос в Арктике",
            "Источники — официальные сайты курортов «Большой Вудъявр», «Териберка», GrelkaFest, New Star Camp, Tomorrowland Winter (2024–2025).", 6,
        )
        self.table(
            s6, 36, 70, 648, 222,
            [
                ["Аналог", "Локация и формат", "Посещаемость", "Цены 2024–2025", "Что переносим в «Рейв-Из»"],
                ["Большой Вудъявр", "Кировск, арктический ГЛК", "Рекорд 2024/25, сотни тыс.", "Ски-пасс 2 100–3 900 ₽", "Длинный сезон и вилку цен ски-пасса"],
                ["Териберка", "Мурманская обл., Арктика", "10–15 тыс. чел. за уикенд", "Вход бесплатный (пропуск)", "Готовность туристов лететь в Арктику"],
                ["GrelkaFest", "Шерегеш, музыка и лыжи", "Десятки тыс. (4 800 у сцены)", "Спецтуры 15,5–16,5 тыс. ₽", "Пакет 16 000 ₽ (билет + отель + трансфер)"],
                ["New Star Camp", "Роза Хутор, спорт и музыка", "Более 10 000 чел. в год", "Браслеты 10 000–69 000+ ₽", "Многоуровневые пакеты и VIP-доступ"],
                ["Tomorrowland Winter", "Альп-д’Юэз, электроника", "~30 000 участников", "Дневной 130–190 €, 4 дн. 831 €", "Единый пакет с жильем и ски-пассом"],
            ],
            col_widths=[108, 128, 125, 132, 155], font_size=8.0,
        )
        self.callout(
            s6, 36, 304, 648, 50,
            "Бесплатный вход на арктический фестиваль (Териберка) работает при бюджетной поддержке, а коммерческая модель опирается на платные пакетные туры по образцу GrelkaFest и New Star Camp.",
            icon_key="globe_night", font_size=9.0,
        )
        self.set_notes(s6, "Пять проверенных аналогов закрывают вопрос готовности аудитории платить за арктические и музыкально-лыжные пакеты.")

        # Слайд 7 — Шесть продуктовых слоев и концепция курорта
        s7 = "s07"
        self.add_slide(s7, SNOW)
        self.nav_header_footer(
            s7, 1,
            "Шесть продуктовых слоев формируют выручку и себестоимость",
            "Источник — концепция функционального наполнения курорта на базе мастер-плана «Рай-Из».", 7,
        )
        layer_icons = ["music_night", "mountain_night", "bed-double_night", "waves_night", "briefcase_night", "trees_night"]
        for r_idx, ik in enumerate(layer_icons):
            self.add_icon(s7, ik, 36, 108 + r_idx * 32.5, 13.5)
        self.table(
            s7, 56, 70, 282, 232,
            [
                ["Продуктовый слой", "Источник выручки и ограничения"],
                ["1. Музыка и световые шоу", "4 флагмана + 12 регулярных, спонсорство; нормы шума и эвакуации"],
                ["2. Горнолыжная база", "Ски-пасс, прокат и школа на 20 км трасс"],
                ["3. Гостиничный комплекс", "320 номеров; при загрузке 65% принимают 39 045 гостей в год"],
                ["4. СПА и термальный комплекс", "Круглогодичное восстановление и семейный досуг (охват 25%)"],
                ["5. Деловой туризм (MICE)", "Конференции, ретриты и аренда площадок в будни"],
                ["6. Этнопарк и природные туры", "Гиды, экотропы и наблюдение сияния с местным сообществом"],
            ],
            col_widths=[108, 174], font_size=7.7,
        )
        self.add_image(s7, "outputs/defense/art_rave_iz_resort.png", 350, 70, 334, 188)
        self.callout(
            s7, 350, 266, 334, 86,
            "Архитектурный образ курорта в долине реки Собь объединяет шале 3* и 4*, термальный павильон, подъемники и камерную открытую сцену под северным сиянием.",
            icon_key="sparkles_night", font_size=8.6,
        )
        self.textbox(
            s7, 36, 314, 302, 42,
            "Выручка каждого события балансируется прямой сметой продакшна, артистов, логистики и охраны.",
            font_size=8.4, color=INK,
        )
        self.set_notes(s7, "Показываем 6 слоев продукта и визуальную концепцию будущего курорта.")

        # Слайд 8 — Допущения доходов, расходов и северных надбавок
        s8 = "s08"
        self.add_slide(s8, SNOW)
        self.nav_header_footer(
            s8, 2,
            "Допущения доходов и расходов опираются на нормы ЯНАО",
            "Источники — ТК РФ ст. 315–317, Закон ЯНАО № 89-ЗАО, Приказ Минтруда РСФСР № 2, НК РФ ст. 427, прайсы курортов 2025–2026.", 8,
        )
        self.table(
            s8, 36, 70, 316, 282,
            [
                ["Допущение доходов", "Значение", "База и ориентир"],
                ["Средняя цена номера (ADR)", "14 000 ₽/ночь", "Арктические отели 3*–4*, загрузка 65%"],
                ["Ски-пасс (средний чек)", "4 000 ₽/гостя", "Диапазон между Манжероком и Шерегешем"],
                ["СПА и питание", "4 500 и 2 500 ₽", "На участника и на уникального гостя"],
                ["Флагманский билет", "6 000 ₽", "Ориентир российских фестивалей 2025 г."],
                ["Пилотный билет и пакет", "4 000 / 16 000 ₽", "Спецтуры GrelkaFest (15,5–16,5 тыс. ₽)"],
                ["Спонсорство и деловой туризм", "60 + 40 млн ₽/год", "Партнерские контракты и аренда залов"],
            ],
            col_widths=[118, 80, 118], font_size=7.8, right_align_cols={1},
        )
        self.table(
            s8, 364, 70, 320, 282,
            [
                ["Допущение расходов", "Значение", "Нормативная и рыночная база"],
                ["Северные коэффициенты ФОТ", "2,3–2,6x к окладу", "РК 1,5–1,8 + СН 80% (89-ЗАО, ТК РФ 315–317)"],
                ["ФОТ и взносы курорта", "1 020 + 306 млн ₽", "Штат курорта и тариф взносов 30% (ст. 427 НК)"],
                ["Эксплуатация / упр. / марк.", "18% / 10% / 10%", "Доля от выручки в стабилизированный год"],
                ["Продакшн событий (курорт)", "25 и 5 млн ₽/шт.", "Флагманские и регулярные программы"],
                ["Пилот, переменные", "500 / 8 500 ₽", "Билет / пакет (отель 6 тыс. + трансфер 2 тыс.)"],
                ["Пилот, постоянные", "1 150 тыс. ₽/вып.", "Зал 250 + арт 650 + охрана 150 + реклама 100"],
            ],
            col_widths=[122, 80, 118], font_size=7.7, right_align_cols={1},
        )
        self.set_notes(s8, "Раскрываем все ключевые допущения с прямыми ссылками на ТК РФ и Закон ЯНАО № 89-ЗАО по северным коэффициентам.")

        # Слайд 9 — Выручка и OPEX полного курорта
        s9 = "s09"
        self.add_slide(s9, SNOW)
        self.nav_header_footer(
            s9, 2,
            "На общем режиме расходы съедают почти всю выручку курорта",
            "Источники — финансовая модель авторов (150 тыс. гостей, цены 2026 г.), ТК РФ ст. 315–317, Закон ЯНАО № 89-ЗАО.", 9,
        )
        self.add_image(s9, "outputs/defense/charts/chart_revenue_opex_bridge.png", 36, 70, 432, 243)
        self.rect(s9, 480, 70, 204, 243, NIGHT, border_color=NIGHT)
        self.add_icon(s9, "trending-down_signal_light", 654, 80, 18)
        self.textbox(s9, 494, 82, 152, 16, "СТАБИЛИЗИРОВАННЫЙ 2031 ГОД", font_size=8.2, color=SAND_TEXT, bold=True)
        self.textbox(s9, 494, 104, 176, 30, "5,5 млн ₽", font_size=24, color=SIGNAL_ON_DARK, bold=True)
        self.textbox(s9, 494, 136, 176, 18, "EBITDA на ОСНО (маржа 0,23%)", font_size=9.0, color=SNOW)
        self.textbox(
            s9, 494, 164, 176, 140,
            "Выручка — 2 405,6 млн ₽\n  Отели 44,2%\n  Питание и ски-пасс 30,6%\n  События и аренда 12,0%\n\nOPEX — 2 400,1 млн ₽\n  ФОТ и взносы 55,2%\n  Эксплуатация и марк. 38,1%\n  Продакшн событий 6,7%",
            font_size=8.6, color=SNOW, line_spacing=122,
        )
        self.callout(
            s9, 36, 320, 648, 36,
            "Из-за северных надбавок и взносов 30% расходы на персонал достигают 1 326 млн ₽ в год. При такой марже проект на ОСНО не обслуживает долг (DSCR −2,85).",
            icon_key="triangle-alert_night", font_size=8.8,
        )
        self.set_notes(s9, "Показываем, как структура выручки и расходов приводит к околонулевой EBITDA на общем налоговом режиме.")

        # Слайд 10 — Налоговый режим и льготы АЗРФ в ЯНАО
        s10 = "s10"
        self.add_slide(s10, SNOW)
        self.nav_header_footer(
            s10, 2,
            "Резидент АЗРФ возвращает 75% взносов и снижает налоги",
            "Источники — ФЗ № 193-ФЗ (ст. 14), ПП РФ № 1338, НК РФ (ст. 284.4, 427, гл. 26.2), Законы ЯНАО № 77-ЗАО и № 56-ЗАО, ЗК РФ ст. 39.6.", 10,
        )
        tax_icons = ["percent_night", "landmark_night", "building-2_night", "map-pin_night", "receipt_night"]
        for r_idx, ik in enumerate(tax_icons):
            self.add_icon(s10, ik, 36, 108 + r_idx * 34.5, 13.5)
        self.table(
            s10, 56, 70, 628, 206,
            [
                ["Налог и сбор", "Общий режим (ОСНО)", "Резидент АЗРФ (ЯНАО)", "Эффект и правовая база"],
                ["Страховые взносы", "30% (льготы в ст. 427 НК нет)", "30% начислено, 75% возврат через КРДВ", "+229,5 млн ₽/год (ФЗ-193, ПП РФ № 1338)"],
                ["Налог на прибыль", "25% (8% фед. + 17% рег.)", "0% фед. (10 лет) + 15% рег. (5 лет)", "Ставка 15% (ст. 284.4 НК, Закон ЯНАО № 77-ЗАО)"],
                ["Налог на имущество", "2,2% от остаточной стоимости", "1,1% первые 3 года, затем 2,2%", "−216,6 млн ₽/год (Закон ЯНАО № 56-ЗАО)"],
                ["Земельный участок", "Аукцион на право аренды", "Аренда без торгов", "Ускорение стройки (ЗК РФ ст. 39.6)"],
                ["Налоговый режим пилота", "ОСНО 25% с прибыли", "УСН «доходы минус расходы» 15%", "Налог 22,5 тыс. ₽ за выпуск (гл. 26.2 НК РФ)"],
            ],
            col_widths=[112, 144, 180, 192], font_size=7.9,
        )
        self.callout(
            s10, 36, 290, 648, 64,
            "Пониженного тарифа взносов 7,5% в ст. 427 НК РФ нет, поэтому компания платит полные 30%, но по ст. 14 ФЗ № 193-ФЗ и ПП РФ от 02.09.2020 № 1338 получает субсидию от КРДВ в размере 75% взносов на новые рабочие места сроком на 10 лет.",
            icon_key="shield-check_signal_light", dark=True, font_size=9.1,
        )
        self.set_notes(s10, "Все льготы АЗРФ и ЯНАО привязаны к точным номерам федеральных и окружных законов.")

        # Слайд 11 — ОФР (P&L) и эффективность полного курорта
        s11 = "s11"
        self.add_slide(s11, SNOW)
        self.nav_header_footer(
            s11, 2,
            "Отчет о финансовых результатах не покрывает полный CAPEX",
            "Источники — финансовая модель авторов (горизонт 2026–2052, ставка 12%), ФЗ № 193-ФЗ, ПП РФ № 1338, Законы ЯНАО № 77-ЗАО и № 56-ЗАО.", 11,
        )
        self.table(
            s11, 36, 70, 344, 224,
            [
                ["Строка ОФР, млн ₽", "ОСНО 2031", "АЗРФ 2031", "АЗРФ 2039+"],
                ["Выручка", "2 405,6", "2 405,6", "2 405,6"],
                ["ФОТ и взносы (брутто)", "−1 326,0", "−1 326,0", "−1 326,0"],
                ["Субсидия КРДВ (75%)", "0,0", "+229,5", "0,0"],
                ["Прочий OPEX", "−1 074,1", "−1 074,1", "−1 074,1"],
                ["EBITDA", "5,5", "235,0", "5,5"],
                ["Амортизация", "−1 125,0", "−1 125,0", "−1 125,0"],
                ["Налог на имущество", "−433,1", "−216,6", "−309,4"],
                ["Проценты по долгу", "−245,5", "−245,5", "−49,1"],
                ["Налог на прибыль", "0,0", "0,0", "0,0"],
                ["Чистая прибыль", "−1 798,1", "−1 352,0", "−1 478,0"],
            ],
            col_widths=[140, 68, 68, 68], font_size=7.2, right_align_cols={1, 2, 3}, highlight_row=5,
        )
        self.add_image(s11, "outputs/defense/charts/chart_azrf_comparison.png", 390, 70, 294, 165)
        self.callout(
            s11, 390, 242, 294, 114,
            "• ОСНО дает NPV −32,99 млрд ₽ (без налога на имущество −31,00 млрд ₽).\n• Резидент АЗРФ поднимает EBITDA в 43 раза до 235 млн ₽, NPV −31,52 млрд ₽.\n• АЗРФ без дороги 11 млрд ₽ снижает CAPEX до 22,5 млрд ₽, NPV −21,83 млрд ₽.\nЧастный капитал не окупает проект без гранта от 75%.",
            font_size=8.1, line_spacing=114,
        )
        self.textbox(
            s11, 36, 322, 344, 34,
            "После амортизации 1,125 млрд ₽/год и налога на имущество прибыль до налога отрицательна, поэтому налог на прибыль равен 0 ₽.",
            font_size=8.0, color=INK,
        )
        self.set_notes(s11, "Показываем полный ОФР с амортизацией, налогом на имущество, процентами и чистой прибылью.")

        # Слайд 12 — Связка Лабытнанги и Рай-Из
        s12 = "s12"
        self.add_slide(s12, SNOW)
        self.nav_header_footer(
            s12, 3,
            "Лабытнанги служит транспортным хабом и базой для пилота",
            "Источники — OpenStreetMap, геоданные маршрутов OSRM, официальные сведения площадок Лабытнанги.", 12,
        )
        self.add_image(s12, "outputs/maps/pilot_context_map.png", 36, 70, 356, 200)
        self.add_image(s12, "outputs/defense/art_labytnangi_pilot.png", 404, 70, 280, 158)
        self.textbox(
            s12, 404, 234, 280, 36,
            "Концепция вечернего выпуска в арендованном зале Лабытнанги (~250 гостей, без капитального строительства).",
            font_size=8.3, color=INK,
        )
        self.callout(
            s12, 36, 280, 648, 76,
            "До 2028–2029 годов автодороги на массив Рай-Из еще нет, а Лабытнанги (31 км до Харпа) уже принимает поезда и трансферы из Салехарда. Аренда ГДК «30 лет Победы» и квот в местных гостиницах позволяет проверить платежеспособный спрос, отладить логистику и перенести готовую базу гостей на курорт после окончания стройки.",
            icon_key="train-front_signal_light", dark=True, font_size=8.9, line_spacing=120,
        )
        self.set_notes(s12, "Объясняем географическую и операционную связку Лабытнанги с курортом «Рай-Из».")

        # Слайд 13 — ОФР пилотного выпуска
        s13 = "s13"
        self.add_slide(s13, SNOW)
        self.nav_header_footer(
            s13, 3,
            "Один пилотный выпуск в арендованном зале дает 127,5 тыс. ₽",
            "Источники — смета пилотного выпуска и НК РФ гл. 26.2 (режим УСН «доходы минус расходы» 15%).", 13,
        )
        self.add_image(s13, "outputs/defense/charts/chart_pilot_waterfall.png", 36, 70, 376, 212)
        self.table(
            s13, 420, 70, 264, 205,
            [
                ["Статья ОФР (1 выпуск)", "Сумма, ₽"],
                ["Местные билеты (200 × 4 000)", "800 000"],
                ["Пакеты (80 × 16 000)", "1 280 000"],
                ["Выручка итого", "2 080 000"],
                ["Переменные расходы", "−780 000"],
                ["Постоянные (зал 250, арт 650, охр 150, рек 100)", "−1 150 000"],
                ["Прибыль до налогов (EBITDA)", "150 000"],
                ["Налог УСН 15% (доходы − расходы)", "−22 500"],
                ["Чистая прибыль", "127 500"],
            ],
            col_widths=[184, 80], font_size=7.3, right_align_cols={1}, highlight_row=8,
        )
        self.callout(
            s13, 36, 306, 648, 48,
            "Точка безубыточности пилота равна 248 гостям (177 билетов и 71 пакет дают 1 152 000 ₽ маржи вклада против 1 150 000 ₽ постоянных расходов). На УСН 6% налог составил бы 124 800 ₽, поэтому выбран режим УСН 15%.",
            icon_key="ticket_night", font_size=8.6,
        )
        self.set_notes(s13, "Детальный ОФР пилота, расчет налога УСН 15% и порог безубыточности 248 гостей.")

        # Слайд 14 — Мост масштабирования
        s14 = "s14"
        self.add_slide(s14, SNOW)
        self.nav_header_footer(
            s14, 3,
            "Серия пилотов прибыльна, а свой зал требует 37 шоу в год",
            "Источник — сравнительные расчеты финансовой модели по четырем масштабам реализации (цены 2026 г.).", 14,
        )
        self.add_image(s14, "outputs/defense/charts/chart_scaling_scenarios.png", 36, 70, 372, 209)
        self.table(
            s14, 416, 70, 268, 190,
            [
                ["Масштаб", "CAPEX", "Выр./г", "EBITDA/г", "Порог"],
                ["1. Пилот (1 вып.)", "0 ₽", "2,08 млн", "+0,15 млн", "248 гостей"],
                ["2. Серия (4 вып.)", "0 ₽", "8,32 млн", "+0,60 млн", "+510 тыс."],
                ["3а. Зал ОСНО", "173,7 млн", "24,96 млн", "−9,70 млн", "42 вып./г"],
                ["3б. Зал АЗРФ", "173,7 млн", "24,96 млн", "−7,91 млн", "37 вып./г"],
                ["4. Курорт АЗРФ*", "22,5 млрд", "2 405,6 млн", "+235,0 млн", "NPV −21,8"],
            ],
            col_widths=[76, 48, 48, 48, 48], font_size=7.1, right_align_cols={1, 2, 3, 4}, highlight_row=1,
        )
        self.callout(
            s14, 36, 300, 648, 54,
            "При 12 выпусках в год содержание собственного штата из 6 человек, энергии и замен оборудования съедает маржу. Даже со льготой АЗРФ зал выходит в ноль только с 37 выпусков в год, поэтому до ввода дороги работа идет через аренду. *Без автодороги 11 млрд ₽.",
            icon_key="bar-chart-3_night", font_size=8.6,
        )
        self.set_notes(s14, "Показываем финансовый мост от пилота к серии из 4 выпусков и обосновываем отказ от стройки собственного зала.")

        # Слайд 15 — Стресс-тесты и управление рисками
        s15 = "s15"
        self.add_slide(s15, SNOW)
        self.nav_header_footer(
            s15, 3,
            "Предпродажи защищают серию пилотов от кассовых разрывов",
            "Источник — сценарный анализ и стресс-тесты финансовой модели проекта.", 15,
        )
        self.table(
            s15, 36, 70, 344, 198,
            [
                ["Сценарий стресс-теста", "Пилот (1 вып.)", "Свой зал (NPV)", "Курорт ОСНО (NPV)"],
                ["Базовый", "+150,0 тыс. ₽", "−218,2 млн ₽", "−31,00 млрд ₽"],
                ["Спрос −20%", "−110,0 тыс. ₽", "−236,3 млн ₽", "−33,54 млрд ₽"],
                ["OPEX +15%", "−139,5 тыс. ₽", "−249,9 млн ₽", "−33,57 млрд ₽"],
                ["CAPEX +20%", "+150,0 тыс. ₽", "−246,0 млн ₽", "−36,32 млрд ₽"],
                ["Задержка ввода 1 год", "+150,0 тыс. ₽", "−210,2 млн ₽", "−28,23 млрд ₽"],
                ["Комбинированный шок", "−376,1 тыс. ₽", "−280,8 млн ₽", "−40,56 млрд ₽"],
            ],
            col_widths=[118, 72, 76, 78], font_size=7.9, right_align_cols={1, 2, 3},
        )
        self.rect(s15, 392, 70, 292, 198, NIGHT, border_color=NIGHT)
        self.textbox(s15, 404, 80, 268, 18, "Механизмы защиты в серии пилотов", font_size=10.8, color=SIGNAL_ON_DARK, bold=True)
        protections = [
            ("shield-check_signal_light", "1. Порог предпродажи за 30 дней — при продажах ниже 85% от точки безубыточности выпуск отменяется с возвратом билетов.", 104, 44),
            ("bed-double_signal_light", "2. Опционные квоты в отелях Лабытнанги вместо предоплаты всего блока.", 152, 32),
            ("file-check_signal_light", "3. Фиксация тарифов подрядчиков до старта продаж.", 188, 28),
            ("layers_signal_light", "4. Нулевой CAPEX до прохождения серии из 4 сезонных выпусков.", 220, 32),
        ]
        for ik, txt, py, ph in protections:
            self.add_icon(s15, ik, 404, py + 2, 13)
            self.textbox(s15, 424, py, 248, ph, txt, font_size=8.2, color=SNOW, line_spacing=114)

        self.callout(
            s15, 36, 280, 648, 74,
            "Кассовый план пилота ограничивает максимальную потребность в оборотном капитале до 1,93 млн ₽ при полном авансировании подрядчиков. При поэтапной оплате после открытия предпродаж потребность падает ниже 0,8 млн ₽.",
            icon_key="shield-check_night", font_size=8.9,
        )
        self.set_notes(s15, "Разбираем стресс-тесты и контрактные инструменты защиты от кассового разрыва.")

        # Слайд 16 — Критерии перехода между этапами (дорожная карта)
        s16 = "s16"
        self.add_slide(s16, SNOW)
        self.nav_header_footer(
            s16, 4,
            "Переход к интеграции в «Рай-Из» открывается по факту KPI",
            "Источник — поэтапная система критериев принятия решений по проекту «Рейв-Из».", 16,
        )
        self.add_image(s16, "outputs/defense/charts/chart_stage_gates.png", 72, 64, 576, 294)
        self.set_notes(s16, "Визуальная дорожная карта из 4 этапов с измеримыми критериями перехода и условием остановки.")

        # Слайд 17 — Итоговое решение (темный фон, белый логотип ИТМО, без 90 дней, высокий контраст)
        s17 = "s17"
        self.add_slide(s17, NIGHT)
        self.nav_header_footer(
            s17, 4,
            "Запускаем серию пилотов в Лабытнанги без крупного CAPEX",
            "Итоговое заключение по результатам финансового и рыночного анализа.", 17, dark=True,
        )
        self.rect(s17, 36, 72, 648, 282, DARK_CARD, border_color=DARK_BORDER)
        self.rect(s17, 50, 86, 300, 198, NIGHT, border_color=DARK_BORDER)
        self.add_icon(s17, "bar-chart-3_signal_light", 62, 95, 16)
        self.textbox(s17, 84, 95, 254, 18, "Вердикт по финансовой модели", font_size=11.0, color=SIGNAL_ON_DARK, bold=True, valign="MIDDLE")
        self.textbox(
            s17, 62, 120, 276, 154,
            "• Полный курорт (33,5 млрд ₽) на ОСНО дает NPV −31,00 млрд ₽ и не окупается.\n• Статус резидента АЗРФ поднимает EBITDA в 43 раза до 235 млн ₽ в год, но даже без автодороги (CAPEX 22,5 млрд ₽) NPV равен −21,83 млрд ₽.\n• Стройка своего зала (173,7 млн ₽) при 12 шоу в год убыточна (порог 37 шоу в АЗРФ).",
            font_size=8.6, color=SNOW, line_spacing=122,
        )
        self.rect(s17, 370, 86, 300, 198, NIGHT, border_color=SIGNAL)
        self.add_icon(s17, "check-circle-2_signal_light", 382, 95, 16)
        self.textbox(s17, 404, 95, 254, 18, "Рекомендации для инициатора проекта", font_size=11.0, color=SIGNAL_ON_DARK, bold=True, valign="MIDDLE")
        self.textbox(
            s17, 382, 120, 276, 154,
            "1. Закрепить опционный договор с ГДК «30 лет Победы» и отелями Лабытнанги на первый выпуск.\n2. Проверить платежеспособный спрос через предпродажу 200 билетов и 80 пакетов с порогом отмены 85%.\n3. Оформить статус резидента АЗРФ в ЯНАО перед интеграцией событийной программы в контур «Рай-Из».",
            font_size=8.6, color=SNOW, line_spacing=122,
        )
        self.textbox(
            s17, 50, 296, 620, 46,
            "Концепция «Рейв-Из» работает как управляемый драйвер загрузки строящегося курорта «Рай-Из» при условии поэтапного входа через аренду площадок и обязательного применения льгот резидента АЗРФ.",
            font_size=9.3, color=SNOW, valign="MIDDLE",
        )
        self.set_notes(s17, "Итоговый вердикт и рекомендации по запуску для инициатора проекта.")

        # Слайд 18 — Завершающий слайд (БЕЗ логотипа ИТМО)
        s18 = "s18"
        self.add_slide(s18, NIGHT)
        self.add_image(s18, "outputs/defense/art_rave_iz_resort.png", 0, 0, 720, 405)
        self.rect(s18, 0, 0, 500, 405, NIGHT, alpha=0.86, target_list=self.overlay_ops["s18"])
        self.rect(s18, 500, 0, 220, 405, NIGHT, alpha=0.35, target_list=self.overlay_ops["s18"])
        self.rect(s18, 36, 118, 64, 4, SIGNAL, target_list=self.overlay_ops["s18"])
        self.textbox(s18, 36, 134, 450, 56, "Спасибо за внимание", font_size=34, color=SNOW, bold=True, target_list=self.overlay_ops["s18"])
        self.textbox(s18, 36, 198, 450, 34, "Рейв-Из  |  Бизнес-планирование инфраструктурных проектов", font_size=13.5, color=SAND_TEXT, bold=True, target_list=self.overlay_ops["s18"])
        self.textbox(s18, 36, 240, 450, 28, "Защита учебного проекта, 18 декабря 2026 года", font_size=11.5, color=SNOW, target_list=self.overlay_ops["s18"])
        self.set_notes(s18, "Завершающий слайд для ответов на вопросы комиссии.")

    def validate_content(self) -> None:
        all_texts = []
        for op in self.ops + self.overlay_ops["p"] + self.overlay_ops["s18"]:
            if "text" in op and isinstance(op["text"], str):
                all_texts.append(op["text"])
        blob = "\n".join(all_texts)
        for tok in FORBIDDEN_TOKENS:
            assert tok not in blob, f"Forbidden token found in slides: {tok}"
        print(f"Validation OK: {len(self.titles)} titles checked (no colons, max len ok), no forbidden tokens.")

    def reset_existing_slides(self) -> None:
        res = subprocess.run(
            ["gslides", "readonly", "list-slides", self.pres_id, "--json"],
            check=True, capture_output=True, text=True,
        )
        slides = json.loads(res.stdout)
        clean_ops: list[dict] = []
        for el in slides[0].get("pageElements", []):
            clean_ops.append({"op": "delete-element", "element": el["objectId"]})
        for s in slides[1:]:
            clean_ops.append({"op": "delete-element", "element": s["objectId"]})
        if clean_ops:
            clean_path = ROOT / "outputs" / "defense" / "gslides_clean.json"
            clean_path.parent.mkdir(parents=True, exist_ok=True)
            clean_path.write_text(json.dumps(clean_ops, ensure_ascii=False, indent=2), encoding="utf-8")
            subprocess.run(
                ["gslides", "mutate", "batch", self.pres_id, "--file", str(clean_path), "--json"],
                check=True, capture_output=True, text=True,
            )
            print(f"Cleaned existing presentation: {len(clean_ops)} elements/slides removed.")

    def push(self) -> None:
        self.validate_content()
        self.reset_existing_slides()

        batch_path = ROOT / "outputs" / "defense" / "gslides_batch.json"
        batch_path.parent.mkdir(parents=True, exist_ok=True)
        batch_path.write_text(json.dumps(self.ops, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Applying batch ({len(self.ops)} ops)...")
        res = subprocess.run(
            ["gslides", "mutate", "batch", self.pres_id, "--file", str(batch_path), "--json"],
            check=True, capture_output=True, text=True,
        )
        data = json.loads(res.stdout)
        resolved = data.get("resolved_ids", {})
        print(f"Batch OK: {data.get('operations')} ops, {data.get('api_requests')} api_requests.")

        for idx, (slide_placeholder, img_path, x, y, w, h) in enumerate(self.images, 1):
            real_slide = resolved.get(slide_placeholder, slide_placeholder)
            for attempt in range(6):
                r = subprocess.run([
                    "gslides", "mutate", "insert-image-from-file", self.pres_id,
                    "--slide", real_slide,
                    "--file", img_path,
                    "--x", str(x),
                    "--y", str(y),
                    "--width", str(w),
                    "--height", str(h),
                ], capture_output=True, text=True)
                if r.returncode == 0:
                    print(f"[{idx}/{len(self.images)}] OK {Path(img_path).name} -> {slide_placeholder}")
                    break
                wait = 8 * (attempt + 1)
                print(f"[{idx}/{len(self.images)}] Rate limit / retry {attempt+1} in {wait}s...")
                time.sleep(wait)
            else:
                raise RuntimeError(f"Failed to insert {img_path} on {slide_placeholder}: {r.stderr}")
            time.sleep(1.5)

        # Поверх фоновых фото на слайдах 1 и 18 накладываем плашки и текст (верный z-order)
        overlay_all: list[dict] = []
        for s_key in ("p", "s18"):
            real_s = resolved.get(s_key, s_key)
            for op in self.overlay_ops[s_key]:
                new_op = dict(op)
                if "slide" in new_op:
                    new_op["slide"] = real_s
                overlay_all.append(new_op)

        if overlay_all:
            ov_path = ROOT / "outputs" / "defense" / "gslides_overlays.json"
            ov_path.write_text(json.dumps(overlay_all, ensure_ascii=False, indent=2), encoding="utf-8")
            subprocess.run(
                ["gslides", "mutate", "batch", self.pres_id, "--file", str(ov_path), "--json"],
                check=True, capture_output=True, text=True,
            )
            print(f"Overlays OK: {len(overlay_all)} ops applied on slides 1 & 18.")

        print("DONE! Presentation URL: https://docs.google.com/presentation/d/" + self.pres_id + "/edit")


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("Usage: build_gslides_deck.py <PRESENTATION_ID>")
    builder = DeckBuilder(sys.argv[1])
    builder.build_all()
    builder.push()


if __name__ == "__main__":
    main()
