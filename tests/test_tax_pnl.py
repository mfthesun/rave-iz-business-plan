from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from models.tax_pnl import (
    build_full_resort_pnl,
    build_hall_azrf_comparison,
    build_pilot_pnl,
)

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def azrf_params():
    return pd.read_csv(ROOT / "data/assumptions/azrf_tax.csv").set_index("parameter")["value"]


@pytest.fixture
def first_stage_values():
    df = pd.read_csv(ROOT / "data/assumptions/first_stage.csv")
    return {int(r.assumption_id[1:]): float(r.value) for r in df.itertuples()}


def test_full_resort_pnl_osno_vs_azrf(azrf_params):
    base = pd.read_csv(ROOT / "outputs/cashflows_base.csv")
    opex_breakdown = pd.read_csv(ROOT / "outputs/opex_base.csv")
    capex_resort = 22_500_000_000.0

    pnl_osno, sum_osno = build_full_resort_pnl(base, opex_breakdown, azrf_params, capex_resort, 0.12, regime="osno")
    pnl_azrf, sum_azrf = build_full_resort_pnl(base, opex_breakdown, azrf_params, capex_resort, 0.12, regime="azrf")
    pnl_no_road, sum_no_road = build_full_resort_pnl(
        base, opex_breakdown, azrf_params, capex_resort, 0.12, regime="azrf_no_road"
    )

    assert len(pnl_osno) == len(base)
    assert np.isclose(sum_osno["stabilized_revenue_rub"], 2_405_630_000.0)
    assert np.isclose(sum_osno["stabilized_ebitda_rub"], 5_490_600.0)
    assert np.isclose(sum_azrf["stabilized_ebitda_rub"], 5_490_600.0 + 306_000_000.0 * 0.75)
    assert (pnl_azrf["insurance_subsidy"] > 0).sum() == 10
    assert np.isclose(sum_azrf["subsidy_10y_total_rub"], 306_000_000.0 * 0.75 * 10)
    assert sum_no_road["capex_total_rub"] == pytest.approx(capex_resort)
    assert sum_no_road["project_npv"] > sum_azrf["project_npv"] > sum_osno["project_npv"]


def test_pilot_and_series_pnl(azrf_params, first_stage_values):
    p1 = build_pilot_pnl(first_stage_values, azrf_params, events_count=1, tax_regime="usn_15")
    assert p1["revenue_rub"] == pytest.approx(2_080_000.0)
    assert p1["ebitda_rub"] == pytest.approx(150_000.0)
    assert p1["tax_rub"] == pytest.approx(22_500.0)
    assert p1["net_profit_rub"] == pytest.approx(127_500.0)
    assert p1["breakeven_guests_per_event"] == 248.0

    p1_u6 = build_pilot_pnl(first_stage_values, azrf_params, events_count=1, tax_regime="usn_6")
    assert p1_u6["tax_rub"] == pytest.approx(124_800.0)
    assert p1_u6["net_profit_rub"] == pytest.approx(25_200.0)

    p4 = build_pilot_pnl(first_stage_values, azrf_params, events_count=4, tax_regime="usn_15")
    assert p4["revenue_rub"] == pytest.approx(8_320_000.0)
    assert p4["net_profit_rub"] == pytest.approx(510_000.0)


def test_hall_azrf_comparison(azrf_params, first_stage_values):
    sc = pd.read_csv(ROOT / "data/assumptions/scenarios.csv").set_index("scenario").loc["base"]
    tax = pd.read_csv(ROOT / "data/assumptions/tax.csv").set_index("parameter")["value"]
    df = build_hall_azrf_comparison(first_stage_values, sc, tax, azrf_params, 0.12)
    assert list(df["regime"]) == ["osno", "azrf"]
    osno_row = df.loc[df["regime"] == "osno"].iloc[0]
    azrf_row = df.loc[df["regime"] == "azrf"].iloc[0]
    assert osno_row["breakeven_events_per_year"] == 42.0
    assert azrf_row["breakeven_events_per_year"] == 37.0
    assert azrf_row["project_npv_rub"] > osno_row["project_npv_rub"]


def test_tax_pnl_validation(azrf_params, first_stage_values):
    base = pd.read_csv(ROOT / "outputs/cashflows_base.csv")
    opex_breakdown = pd.read_csv(ROOT / "outputs/opex_base.csv")

    with pytest.raises(ValueError):
        build_full_resort_pnl(pd.DataFrame(), opex_breakdown, azrf_params, 22.5e9, 0.12, regime="osno")
    with pytest.raises(ValueError):
        build_full_resort_pnl(base, opex_breakdown, azrf_params, 22.5e9, 0.12, regime="invalid")
    with pytest.raises(ValueError):
        build_full_resort_pnl(base, opex_breakdown, azrf_params, -1.0, 0.12, regime="osno")
    with pytest.raises(ValueError):
        build_pilot_pnl(first_stage_values, azrf_params, events_count=0, tax_regime="usn_15")
    with pytest.raises(ValueError):
        build_pilot_pnl(first_stage_values, azrf_params, events_count=1, tax_regime="bad")

    bad_azrf = azrf_params.copy()
    bad_azrf.iloc[0] = np.nan
    with pytest.raises(ValueError):
        build_pilot_pnl(first_stage_values, bad_azrf, events_count=1, tax_regime="usn_15")
