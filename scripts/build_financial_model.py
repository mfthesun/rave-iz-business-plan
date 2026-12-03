#!/usr/bin/env python3
import json
import re
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from models.financial_model import build_annual_model, evaluate
from defense_model import add_analysis, link_full_resort

OUT = ROOT / "outputs"


def load_inputs() -> dict:
    financing = pd.read_csv(ROOT / "data" / "assumptions" / "financing.csv").set_index("parameter")["value"]
    tax = pd.read_csv(ROOT / "data" / "assumptions" / "tax.csv").set_index("parameter")["value"]
    assets = pd.read_csv(ROOT / "data/assumptions/capex.csv").set_index("block")["amount_rub"]
    general = pd.Series({
        "start_year": 2026,
        "end_year": 2052,
        "opening_year": 2029,
        "discount_rate": float(financing["discount_rate"]),
        "maintenance_capex": assets["annual_maintenance_capex"],
        "resort_capex": assets["resort_composite"],
    })
    capex = pd.read_csv(OUT / "capex_by_phase.csv").groupby("year", as_index=False)["amount_rub"].sum()
    opex = pd.read_csv(OUT / "opex_base.csv")
    opex["driver_type"] = opex["cost_block"].map({
        "asset_operations": "revenue_share",
        "management": "revenue_share",
        "marketing": "revenue_share",
    }).fillna("fixed")
    return {
        "general": general,
        "scenarios": pd.read_csv(ROOT / "data" / "assumptions" / "scenarios.csv").set_index("scenario"),
        "revenue": pd.read_csv(OUT / "revenue_by_stream.csv"),
        "capex": capex,
        "opex": opex,
        "financing": financing,
        "tax": tax,
    }


def excel_export(inputs: dict, base: pd.DataFrame, metrics: pd.DataFrame) -> None:
    path = OUT / "financial_model.xlsx"
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        writer.book.properties.created = datetime(2026, 12, 1)
        writer.book.properties.modified = datetime(2026, 12, 1)
        metrics.to_excel(writer, sheet_name="scenario_metrics", index=False)
        base.to_excel(writer, sheet_name="base_cashflows", index=False)
        pd.read_csv(OUT / "revenue_by_stream.csv").to_excel(writer, sheet_name="revenue", index=False)
        pd.read_csv(OUT / "capex_by_phase.csv").to_excel(writer, sheet_name="capex", index=False)
        pd.read_csv(OUT / "opex_base.csv").to_excel(writer, sheet_name="opex", index=False)
        for name in ["demand", "tariffs", "capacity", "capex", "opex", "staffing", "financing", "scenarios", "tax"]:
            pd.read_csv(ROOT / "data" / "assumptions" / f"{name}.csv").to_excel(writer, sheet_name=f"a_{name}"[:31], index=False)
        pd.read_csv(ROOT / "docs" / "audit" / "source_register.csv").to_excel(writer, sheet_name="sources", index=False)
        sheet = writer.sheets["base_cashflows"]
        columns = {cell.value: cell.column for cell in sheet[1]}
        for row in range(2, sheet.max_row + 1):
            def ref(name: str) -> str:
                return f"{get_column_letter(columns[name])}{row}"
            sheet.cell(row, columns["ebitda"]).value = f"={ref('revenue')}-{ref('opex')}"
            sheet.cell(row, columns["fcff"]).value = f"={ref('ebitda')}-{ref('profit_tax')}-{ref('capex')}-{ref('maintenance_capex')}-{ref('delta_nwc')}"
            sheet.cell(row, columns["fcfe"]).value = f"={ref('fcff')}+{ref('debt_draw')}+{ref('public_grant')}-{ref('debt_service')}"
        add_analysis(writer, inputs)
        link_full_resort(writer.book)
        for sheet in writer.book.worksheets:
            sheet.freeze_panes = "A2"
            sheet.auto_filter.ref = sheet.dimensions
            for column in sheet.columns:
                letter = get_column_letter(column[0].column)
                sheet.column_dimensions[letter].width = min(max([14] + [len(str(cell.value or "")) for cell in column if cell.data_type != "f"]) + 2, 50)
    temporary = path.with_suffix(".tmp")
    with zipfile.ZipFile(path) as source, zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as target:
        for name in sorted(source.namelist()):
            info = source.getinfo(name)
            info.date_time = (1980, 1, 1, 0, 0, 0)
            data = source.read(name)
            if name == "docProps/core.xml":
                data = re.sub(rb'(<dcterms:modified[^>]*>)[^<]*(</dcterms:modified>)', rb'\g<1>2026-12-01T00:00:00Z\2', data)
            target.writestr(info, data)
    temporary.replace(path)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for script in ["build_demand.py", "build_costs.py"]:
        subprocess.run([sys.executable, str(ROOT / "scripts" / script)], check=True)
    inputs = load_inputs()
    frames = {}
    rows = []
    for scenario in inputs["scenarios"].index:
        frame = build_annual_model(inputs, scenario)
        frames[scenario] = frame
        rows.append({"scenario": scenario, **evaluate(frame, float(inputs["general"]["discount_rate"]))})
    metrics = pd.DataFrame(rows)
    base = frames["base"]
    base.to_csv(OUT / "cashflows_base.csv", index=False)
    metrics.to_csv(OUT / "scenario_metrics.csv", index=False)
    sensitivity = []
    hotel = inputs["revenue"].loc[inputs["revenue"]["stream"] == "hotel", "amount_rub"].iloc[0]
    for kind, factors in [("demand", [0.8, 0.9, 1.0, 1.1, 1.2]), ("hotel_occupancy", [0.85, 0.925, 1.0, 1.075, 1.15])]:
        for factor in factors:
            adjusted = {**inputs, "revenue": inputs["revenue"].copy()}
            if kind == "hotel_occupancy":
                adjusted["revenue"].loc[adjusted["revenue"]["stream"] == "hotel", "amount_rub"] = hotel * factor
                adjusted["scenarios"] = adjusted["scenarios"].copy()
                adjusted["scenarios"].loc["base", "demand_multiplier"] = 1.0
            else:
                adjusted["scenarios"] = adjusted["scenarios"].copy()
                adjusted["scenarios"].loc["base", "demand_multiplier"] = factor
            frame = build_annual_model(adjusted, "base")
            sensitivity.append({"type": kind, "factor": factor, **evaluate(frame, float(inputs["general"]["discount_rate"]))})
    for rate in [0.08, 0.10, 0.12, 0.15, 0.18]:
        sensitivity.append({"type": "discount_rate", "factor": rate, **evaluate(base, rate)})
    pd.DataFrame(sensitivity).to_csv(OUT / "sensitivity_metrics.csv", index=False)
    base_metrics = next(row for row in rows if row["scenario"] == "base")
    demand_metrics = json.loads((OUT / "demand_metrics.json").read_text(encoding="utf-8"))
    summary = {
        **base_metrics,
        "revenue_rub": float(base["revenue"].max()),
        "stabilized_opex_rub": float(base["opex"].max()),
        "stabilized_ebitda_rub": float(base["ebitda"].max()),
        "stabilized_ebitda_margin": float(base["ebitda"].max() / base["revenue"].max()),
        "annual_unique_visitors": demand_metrics["annual_unique_visitors"],
        "hotel_arrivals": demand_metrics["hotel_arrivals"],
        "weighted_check_rub": demand_metrics["weighted_check_rub"],
    }
    clean = {key: (None if isinstance(value, float) and not np.isfinite(value) else value) for key, value in summary.items()}
    (OUT / "key_metrics.json").write_text(json.dumps(clean, ensure_ascii=False, indent=2), encoding="utf-8")
    excel_export(inputs, base, metrics)
    assumption_files = sorted(
        path
        for path in (ROOT / "data" / "assumptions").glob("*.csv")
        if not path.name.startswith("option_")
    )
    # Option-scoring matrices have their own schema and reproducible export.
    log = pd.concat([pd.read_csv(path).assign(source_file=path.name) for path in assumption_files], ignore_index=True, sort=False)
    log.to_csv(ROOT / "docs" / "audit" / "assumption_log.csv", index=False)
    print(json.dumps(clean, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
