# «Рейв-Из» — бизнес-план и проверяемая модель

**Материалы к защите 4 декабря**

[Презентация в Figma Slides](https://www.figma.com/slides/4mngBIhkJZzxMmLeURBx3Z) · [PDF для автономного показа](outputs/defense/Rave-Iz.pdf) · [Редактируемая финансовая модель](outputs/financial_model.xlsx) · [Проверка готовности к предзащите](docs/audit/predefense_readiness.md) · [Дизайн-система](docs/design/rave_iz_design_system.md)

Учебный проект по дисциплине «Бизнес-планирование инфраструктурных проектов». Самостоятельная концепция всесезонного арктического курорта с событиями, горными лыжами, проживанием, СПА и MICE. **«Рейв-Из» — от слова «рейв», не вариант названия «Рай-Из».** Реальный «Рай-Из» используется как площадочный и правовой контекст.

## Главный результат текущей проверки

При сценарных 150 тыс. гостей и 33,5 млрд ₽ CAPEX выручка составляет 2,406 млрд ₽, но полный OPEX — 2,400 млрд ₽. EBITDA 5,5 млн ₽, NPV проекта −31,00 млрд ₽, окупаемость до 2052 года не достигается. Исходные заявления о 723 млн ₽ EBITDA и окупаемости через 17 лет не подтверждены. Текущий вариант требует пересмотра масштаба, затрат и финансирования, а не подгонки модели.

## Структура

- `docs/business_plan/01…14` — все разделы бизнес-плана; [резюме](docs/business_plan/01_summary.md), [приложения](docs/business_plan/14_appendices.md).
- `docs/audit/` — инвентарь, источники, допущения, противоречия и запросы доказательств.
- `docs/research/` — первичные источники по площадке, спросу, тарифам и нормативам.
- `data/assumptions/` — редактируемые входы с ID, единицами и статусами.
- `models/`, `scripts/`, `tests/` — воспроизводимые расчеты и проверки.
- `outputs/` — XLSX, CSV/JSON, презентация и карты, создаются скриптами.
- `docs/implementation/` — дорожная карта, задачи и решения.
- `docs/product/` — PRD и критерии приемки партнерского пилота.
- `docs/design/` — дизайн-система, токены, картографический стандарт и промпт для Kimi Design.
- `verifier/` — версионированные критерии готовности и журналы проверок.

Исходные PDF/изображения не публикуются: URL и SHA-256 находятся в `data/source/manifest.csv`. `data/raw/` и `data/extracted/` игнорируются Git.

## Быстрый запуск

Требуется Python с venv; проверено на Python 3.14. Для повторного извлечения PDF дополнительно нужен системный `pdftotext`.

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/check_sources.py
.venv/bin/python scripts/build_financial_model.py
.venv/bin/python scripts/score_options.py
.venv/bin/python scripts/build_access_map.py
.venv/bin/python scripts/build_access_map.py --arrival
.venv/bin/python scripts/build_pilot_context_map.py --offline
.venv/bin/python scripts/run_terrain_analysis.py --synthetic
.venv/bin/python -m pytest -q
.venv/bin/python scripts/check_numbers.py
```

Реальный рельефный скрининг скачивает открытый тайл Copernicus DEM:

```bash
.venv/bin/python scripts/run_terrain_analysis.py
```

Обновление инвентаря исходной папки (50 файлов, оригиналы остаются локально):

```bash
.venv/bin/python scripts/extract_sources.py --download
```

## Правила работы

Меняйте допущения и источники, не итоговые файлы вручную. Статусы: `confirmed`, `recalculated`, `assumption`, `unverified`. Порядок командной работы — [CONTRIBUTING.md](CONTRIBUTING.md), правила агента — [AGENTS.md](AGENTS.md).

## Ограничения

Нет публичного текста концессий, точной границы застройки, детальной сметы, ТУ, полевых изысканий и предпродаж. Рельефный результат — скрининг условной области, не проект трасс и не лавинная оценка. Событийные тарифы и вместимость — сценарии, не подтвержденный спрос.
