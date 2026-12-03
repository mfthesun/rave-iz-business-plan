#!/usr/bin/env python3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"


def main() -> None:
    capex = pd.read_csv(ROOT / "data" / "assumptions" / "capex.csv")
    base = capex[capex["assumption_id"].isin(["CAPX-001", "CAPX-002"])].copy()
    shares = {2026: 0.20, 2027: 0.45, 2028: 0.35}
    schedule = base.merge(pd.DataFrame({"year": list(shares), "share": list(shares.values())}), how="cross")
    schedule["amount_rub"] = schedule["amount_rub"] * schedule["share"]
    staff = pd.read_csv(ROOT / "data" / "assumptions" / "staffing.csv")
    payroll = (staff["fte"] * staff["monthly_salary_rub"] * staff["months"]).sum()
    opex_inputs = pd.read_csv(ROOT / "data" / "assumptions" / "opex.csv")
    insurance_rate = float(opex_inputs.loc[opex_inputs["assumption_id"] == "OPX-006", "value"].iloc[0])
    revenue = pd.read_csv(OUT / "revenue_by_stream.csv")["amount_rub"].sum()
    rates = opex_inputs.set_index("cost_block")["value"]
    demand = pd.read_csv(ROOT / "data/assumptions/demand.csv").set_index("parameter")["value"]
    opex = pd.DataFrame([
        ("payroll", payroll),
        ("insurance", payroll * insurance_rate),
        ("asset_operations", revenue * rates["asset_operations"]),
        ("management", revenue * rates["management"]),
        ("marketing", revenue * rates["marketing"]),
        ("flagship_event_direct", float(demand["flagship_events"]) * rates["flagship_event_direct"]),
        ("regular_event_direct", float(demand["regular_events"]) * rates["regular_event_direct"]),
    ], columns=["cost_block", "amount_rub"])
    OUT.mkdir(exist_ok=True)
    schedule.to_csv(OUT / "capex_by_phase.csv", index=False)
    opex.to_csv(OUT / "opex_base.csv", index=False)
    print(f"CAPEX: {schedule['amount_rub'].sum():,.0f}; OPEX: {opex['amount_rub'].sum():,.0f}")


if __name__ == "__main__":
    main()
