"""ОФР (P&L) и сравнение налоговых режимов (ОСНО, резидент АЗРФ в ЯНАО, УСН пилота)."""
from __future__ import annotations

import math
import numpy as np
import pandas as pd

from models.financial_model import evaluate
from models.first_stage import CALENDAR, event


def _validate_azrf_params(azrf_params: pd.Series) -> None:
    if azrf_params.empty:
        raise ValueError("azrf_params must be non-empty")
    for key, val in azrf_params.items():
        if not np.isfinite(float(val)) or float(val) < 0:
            raise ValueError(f"azrf_params[{key}] must be finite and non-negative")


def build_full_resort_pnl(
    base_cashflows: pd.DataFrame,
    opex_breakdown: pd.DataFrame,
    azrf_params: pd.Series,
    capex_resort: float,
    discount_rate: float,
    regime: str = "osno",
) -> tuple[pd.DataFrame, dict[str, float]]:
    """Рассчитывает годовой ОФР (2026–2052) и метрики эффективности для выбранного налогового режима."""
    if base_cashflows.empty or opex_breakdown.empty:
        raise ValueError("base_cashflows and opex_breakdown must be non-empty")
    if regime not in {"osno", "azrf", "azrf_no_road"}:
        raise ValueError(f"unknown regime: {regime}")
    if not np.isfinite(capex_resort) or capex_resort <= 0:
        raise ValueError("capex_resort must be positive and finite")
    if not np.isfinite(discount_rate) or discount_rate < 0:
        raise ValueError("discount_rate must be non-negative and finite")
    _validate_azrf_params(azrf_params)

    opex_map = opex_breakdown.set_index("cost_block")["amount_rub"].to_dict()
    payroll_stab = float(opex_map.get("payroll", 0.0))
    insurance_stab = float(opex_map.get("insurance", 0.0))
    fixed_other_stab = float(opex_map.get("flagship_event_direct", 0.0)) + float(
        opex_map.get("regular_event_direct", 0.0)
    )

    df = base_cashflows.copy().reset_index(drop=True)
    total_base_capex = float(df["capex"].sum())
    if total_base_capex <= 0:
        raise ValueError("base capex sum must be positive")

    if regime == "azrf_no_road":
        capex_factor = capex_resort / total_base_capex
        df["capex"] = df["capex"] * capex_factor
        df["public_grant"] = 0.0

    is_azrf = regime in {"azrf", "azrf_no_road"}
    subsidy_share = float(azrf_params["insurance_subsidy_share"])
    subsidy_years = int(azrf_params["insurance_subsidy_years"])
    prop_rate_osno = float(azrf_params["property_tax_rate_osno"])
    prop_rate_azrf = float(azrf_params["property_tax_rate_azrf_y1_3"])
    reg_rate_y1_5 = float(azrf_params["profit_tax_reg_rate_y1_5"])
    reg_rate_y6_10 = float(azrf_params["profit_tax_reg_rate_y6_plus"])
    fed_rate_azrf = float(azrf_params["profit_tax_fed_rate"])

    op_idx = 0
    profitable_idx = 0
    acc_depr = 0.0
    rows = []

    for row in df.itertuples(index=False):
        rev = float(row.revenue)
        opex_gross = float(row.opex)
        depr = float(row.depreciation)
        interest = float(row.debt_interest)
        in_operation = rev > 0

        if in_operation:
            op_idx += 1
            payroll = payroll_stab
            insurance_gross = insurance_stab
            other_opex = opex_gross - payroll - insurance_gross
            if is_azrf and op_idx <= subsidy_years:
                insurance_subsidy = insurance_gross * subsidy_share
            else:
                insurance_subsidy = 0.0
            # Среднегодовая остаточная стоимость основных средств (без автодороги)
            nbv_start = max(capex_resort - acc_depr, 0.0)
            nbv_end = max(capex_resort - acc_depr - depr, 0.0)
            avg_nbv = 0.5 * (nbv_start + nbv_end)
            acc_depr += depr
            prop_rate = prop_rate_azrf if (is_azrf and op_idx <= 3) else prop_rate_osno
            property_tax = avg_nbv * prop_rate
        else:
            payroll = 0.0
            insurance_gross = 0.0
            other_opex = max(opex_gross, 0.0)
            insurance_subsidy = 0.0
            property_tax = 0.0

        opex_net = opex_gross - insurance_subsidy
        ebitda = rev - opex_net
        ebit = ebitda - depr - property_tax
        ebt = ebit - interest

        taxable_unlevered = max(ebit, 0.0)
        taxable_ebt = max(ebt, 0.0)
        if ebt > 0:
            profitable_idx += 1
        if is_azrf and ebt > 0:
            if profitable_idx <= 5:
                tax_rate = fed_rate_azrf + reg_rate_y1_5
            elif profitable_idx <= 10:
                tax_rate = fed_rate_azrf + reg_rate_y6_10
            else:
                tax_rate = 0.25
        else:
            tax_rate = 0.25

        profit_tax = taxable_ebt * tax_rate
        profit_tax_unlevered = taxable_unlevered * tax_rate
        net_profit = ebt - profit_tax

        cfads = ebitda - property_tax - profit_tax_unlevered - float(row.maintenance_capex) - float(row.delta_nwc)
        fcff = cfads - float(row.capex)
        fcfe = fcff + float(row.debt_draw) + float(row.public_grant) - float(row.debt_service)

        rows.append(
            {
                "year": int(row.year),
                "regime": regime,
                "revenue": rev,
                "payroll": payroll,
                "insurance_gross": insurance_gross,
                "insurance_subsidy": insurance_subsidy,
                "other_opex": other_opex,
                "opex_net": opex_net,
                "ebitda": ebitda,
                "depreciation": depr,
                "property_tax": property_tax,
                "ebit": ebit,
                "interest": interest,
                "ebt": ebt,
                "profit_tax": profit_tax,
                "net_profit": net_profit,
                "capex": float(row.capex),
                "cfads": cfads,
                "debt_service": float(row.debt_service),
                "fcff": fcff,
                "fcfe": fcfe,
            }
        )

    pnl_df = pd.DataFrame(rows)
    eval_metrics = evaluate(pnl_df, discount_rate)
    # Стабилизированный год (первый год с полной загрузкой: 2031)
    stab = pnl_df.loc[pnl_df["year"] == 2031].iloc[0]
    summary = {
        "regime": regime,
        "capex_total_rub": float(pnl_df["capex"].sum()),
        "stabilized_revenue_rub": float(stab["revenue"]),
        "stabilized_opex_net_rub": float(stab["opex_net"]),
        "stabilized_ebitda_rub": float(stab["ebitda"]),
        "stabilized_ebitda_margin": float(stab["ebitda"] / stab["revenue"]) if stab["revenue"] > 0 else 0.0,
        "stabilized_property_tax_rub": float(stab["property_tax"]),
        "stabilized_profit_tax_rub": float(stab["profit_tax"]),
        "stabilized_net_profit_rub": float(stab["net_profit"]),
        "subsidy_10y_total_rub": float(pnl_df["insurance_subsidy"].sum()),
        **eval_metrics,
    }
    return pnl_df, summary


def build_pilot_pnl(
    v: dict[int, float],
    azrf_params: pd.Series,
    events_count: int = 1,
    tax_regime: str = "usn_15",
) -> dict[str, float]:
    """Рассчитывает ОФР пилотного выпуска или серии выпусков на арендованной площадке."""
    if events_count < 1 or not isinstance(events_count, int):
        raise ValueError("events_count must be integer >= 1")
    if tax_regime not in {"usn_15", "usn_6", "osno"}:
        raise ValueError(f"unknown tax_regime: {tax_regime}")
    _validate_azrf_params(azrf_params)

    local, away, sales_one, cost_one = event(v, demand=1.0, costs=1.0, own=False)
    var_one = local * v[10] + away * v[11]
    fixed_one = cost_one - var_one
    ebitda_one = sales_one - cost_one

    revenue = sales_one * events_count
    variable_costs = var_one * events_count
    fixed_costs = fixed_one * events_count
    total_costs = cost_one * events_count
    ebitda = ebitda_one * events_count

    if tax_regime == "usn_15":
        tax = max(ebitda, 0.0) * float(azrf_params["usn_income_minus_expense_rate"])
    elif tax_regime == "usn_6":
        tax = revenue * float(azrf_params["usn_income_rate"])
    else:
        tax = max(ebitda, 0.0) * 0.25

    net_profit = ebitda - tax
    total_guests = local + away
    avg_contrib = (sales_one - var_one) / total_guests if total_guests > 0 else 0.0
    breakeven_guests = float(math.ceil(fixed_one / avg_contrib)) if avg_contrib > 0 else np.inf

    return {
        "events_count": float(events_count),
        "tax_regime": tax_regime,
        "local_tickets_per_event": float(local),
        "packages_per_event": float(away),
        "revenue_rub": float(revenue),
        "variable_costs_rub": float(variable_costs),
        "fixed_costs_rub": float(fixed_costs),
        "total_costs_rub": float(total_costs),
        "ebitda_rub": float(ebitda),
        "tax_rub": float(tax),
        "net_profit_rub": float(net_profit),
        "net_margin_share": float(net_profit / revenue) if revenue > 0 else 0.0,
        "breakeven_guests_per_event": breakeven_guests,
    }


def build_hall_azrf_comparison(
    v: dict[int, float],
    sc_base: pd.Series,
    tax: pd.Series,
    azrf_params: pd.Series,
    discount_rate: float,
) -> pd.DataFrame:
    """Сравнивает собственный концертный зал (12 выпусков/год) в режимах ОСНО и резидент АЗРФ."""
    _validate_azrf_params(azrf_params)
    if not np.isfinite(discount_rate) or discount_rate < 0:
        raise ValueError("discount_rate must be non-negative and finite")

    cap = float(sc_base["capex_multiplier"])
    costs = float(sc_base["opex_multiplier"])
    demand = float(sc_base["demand_multiplier"])

    design = v[24] * (1 + v[27]) * cap
    build = (v[22] * v[23] + v[25] + v[26]) * (1 + v[27]) * cap
    capex_total = design + build

    payroll_annual = v[16] * v[17] * 12
    insurance_annual = payroll_annual * 0.30
    energy_maint_annual = (v[18] * v[19] + v[20] * v[21]) * costs
    fixed_annual_osno = (payroll_annual + insurance_annual) * costs + energy_maint_annual

    _, _, rev_one, exp_one = event(v, demand, costs, own=True)
    contrib_per_event = rev_one - exp_one
    events_per_year = sum(CALENDAR)

    subsidy_share = float(azrf_params["insurance_subsidy_share"])
    subsidy_years = int(azrf_params["insurance_subsidy_years"])
    subsidy_annual = insurance_annual * subsidy_share

    results = []
    for regime in ("osno", "azrf"):
        prev_nwc = 0.0
        rows = []
        for year in range(2026, 2053):
            age = year - 2029 - int(sc_base["delay_years"])
            ramp = 0.0 if age < 0 else [0.6, 0.85, 1.0][int(min(age, 2))]
            _, _, r_one, e_one = event(v, demand * ramp, costs, own=True)
            sales = r_one * events_per_year
            sub = subsidy_annual if (regime == "azrf" and 0 <= age < subsidy_years) else 0.0
            opex = (e_one * events_per_year + fixed_annual_osno - sub) if age >= 0 else 0.0
            ebitda = sales - opex
            nwc = sales * float(tax["nwc_share"])
            depr = capex_total / float(tax["depreciation_years"]) if 0 <= age < float(tax["depreciation_years"]) else 0.0
            ptax = max(ebitda - depr, 0.0) * (0.15 if regime == "azrf" else float(tax["profit_tax_rate"]))
            maint = v[28] if age >= 0 else 0.0
            cfads = ebitda - ptax - maint - (nwc - prev_nwc)
            capex = design if year == 2027 else build if year == 2028 else 0.0
            rows.append((year, sales, opex, ebitda, cfads, cfads - capex, cfads - capex, 0.0))
            prev_nwc = nwc
        frame = pd.DataFrame(rows, columns=["year", "revenue", "opex", "ebitda", "cfads", "fcff", "fcfe", "debt_service"])
        ev = evaluate(frame, discount_rate)
        stab_ebitda = float(frame.loc[frame["year"] == 2031, "ebitda"].iloc[0])
        stab_cfads = float(frame.loc[frame["year"] == 2031, "cfads"].iloc[0])
        fixed_need = fixed_annual_osno - (subsidy_annual if regime == "azrf" else 0.0) + v[28]
        be_events = float(math.ceil(fixed_need / contrib_per_event)) if contrib_per_event > 0 else np.inf
        results.append(
            {
                "regime": regime,
                "capex_rub": capex_total,
                "events_per_year": events_per_year,
                "stabilized_revenue_rub": float(frame.loc[frame["year"] == 2031, "revenue"].iloc[0]),
                "stabilized_ebitda_rub": stab_ebitda,
                "stabilized_cfads_rub": stab_cfads,
                "project_npv_rub": ev["project_npv"],
                "peak_funding_need_rub": ev["peak_funding_need"],
                "breakeven_events_per_year": be_events,
            }
        )
    return pd.DataFrame(results)
