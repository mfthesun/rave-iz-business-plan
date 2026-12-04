# 14. Приложения

## Источники и аудит

- [Инвентарь 50 файлов и дубли](../audit/document_inventory.md)
- [Реестр источников](../audit/source_register.csv)
- [Реестр допущений](../audit/assumption_log.csv)
- [Числовые противоречия](../audit/numeric_discrepancies.md)
- [Запросы доказательств](../audit/evidence_requests.md)
- [Базовая концепция «Рейв-Из»](../audit/concept_baseline.md)
- [Готовность к предзащите и покрытие 14 разделов](../audit/predefense_readiness.md)
- [Сравнение вариантов и чувствительность весов](../audit/option_scoring.md)
- [PRD партнерского пилота](../product/pilot_prd.md)

## Исследования

- [Контекст реального «Рай-Из»](../research/rai_iz_context.md)
- [Спрос, доступность, аналоги и тарифы](../research/demand_sources.md)
- [Стоимостная база](../research/cost_basis.md)
- [Налоги, взносы и нормативы событий](../research/cost_legal_sources.md)
- [Финансовые допущения](../research/financial_assumptions.md)

## Расчеты и схемы

- [Редактируемая финансовая модель](../../outputs/financial_model.xlsx)
- [Денежные потоки](../../outputs/cashflows_base.csv)
- [Сценарии](../../outputs/scenario_metrics.csv)
- [Чувствительность](../../outputs/sensitivity_metrics.csv)
- [Спрос по месяцам](../../outputs/demand_monthly.csv)
- [CAPEX по годам](../../outputs/capex_by_phase.csv)
- [OPEX](../../outputs/opex_base.csv)
- [Рельефная методика](../terrain/method.md), [результаты](../terrain/results.md), [карта](../../outputs/maps/terrain_screening.png)
- [Календарный план](../implementation/roadmap.csv)
- [Результат сравнения вариантов](../../outputs/defense/option_scoring.csv) и [проверка чувствительности](../../outputs/defense/option_sensitivity.csv)

## Дизайн-система презентации

- [Руководство по стилю и слайдовым компонентам](../design/rave_iz_design_system.md)
- [Картографический стандарт](../design/map_standard.md)
- [Готовый промпт для Kimi Design](../design/kimi_design_prompt.md)
- [Машиночитаемые токены](../design/rave_iz_tokens.json)

Исходные PDF, сторонние изображения и кадастровые/договорные документы не имитируются. Их получение отслеживается через реестр запросов и Issues.

## Комплект к защите

- [Figma Slides, восемь минут и картографическое приложение](https://www.figma.com/slides/4mngBIhkJZzxMmLeURBx3Z)
- [Финансовая модель](../../outputs/financial_model.xlsx), [пилот](../../outputs/defense/pilot.csv), [сценарии первой очереди](../../outputs/defense/phase_metrics.csv), [драйверы](../../data/assumptions/first_stage.csv)
- [Предупреждение об исторической неаудированной книге scaling_financial_model.xlsx](../audit/legacy_scaling_model.md)
- [Карта доступа](../../outputs/maps/access.png), [карта прибытия](../../outputs/maps/arrival.png). Географические источники: GeoNames 1493197 и 1503726, OurAirports SLY и научная публикация о плато. Карты EPSG:32641 содержат русскую легенду, истинный север, метрическую линейку, приглушенную подложку Esri и улично-дорожную сеть © OpenStreetMap contributors. Маршруты рассчитаны OSRM по дорогам OSM: аэропорт—Салехард 12,36 км, Салехард—Харп 56,09 км, Харп—ближайшая к плато дорога 33,94 км. Последний маршрут заканчивается в 1,63 км от условной точки; разрыв не изображается как автомобильная дорога. Класс, покрытие, сезонность и фактическая проходимость дорог `unverified`. Снимок маршрутов: [osrm_routes.geojson](../../data/geo/osrm_routes.geojson). Обновление снимка: `python scripts/fetch_routes.py`; сборка карт: `python scripts/build_access_map.py` и `python scripts/build_access_map.py --arrival`.
- [Карта потенциальной локации пилота и транспортного контекста](../../outputs/maps/pilot_context_map.png), [метаданные](../../outputs/maps/pilot_context_map.json), [источники координат и транспортных связей](../research/pilot_context_sources.md). Лабытнанги — кандидат, не выбранная площадка; Рай-Из показан только как контекст будущего курорта.
- [Автономная версия презентации, PDF](../../outputs/defense/Rave-Iz.pdf). Для показа с кликабельной навигацией и заметками докладчика используйте Figma Slides.


### Обложка и финансовые слайды

Обложка разработана на основе [фотографии «Ландшафты Полярного Урала, река Собь, Рай-Из»](https://commons.wikimedia.org/wiki/File:Ландшафты_Полярного_Урала,_река_Собь,_Рай-Из.jpg). Автор исходного снимка — Александр (Попусик). Исходный снимок и [производная визуализация](../../outputs/defense/polar-night.jpg) распространяются по [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Фотография использована как входной референс генерации; изменены сезон и освещение, добавлены гости и павильон. Рендер иллюстрирует формат мероприятия. На нем не обозначается участок размещения.

В основной части 11 слайдов, в приложении — карта прибытия. Слайды 6–10 показывают экономику полного курорта, порог продаж, бюджет пилота, стресс-тест и условия перехода к собственному залу. Опорные расчеты находятся в листах «Пилот» и «Очередь», а также в outputs/defense/pilot.csv. Тайминг заметок докладчика — 7 минут 40 секунд.
