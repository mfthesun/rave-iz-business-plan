import numpy as np
import pandas as pd
import pytest
from pathlib import Path
from models.first_stage import event, phase

BASE=Path(__file__).resolve().parents[1]/'data/assumptions'


@pytest.fixture
def values():
    return {int(r.assumption_id[1:]):r.value for r in pd.read_csv(BASE/'first_stage.csv').itertuples()}


def test_pilot_mix_and_stress(values):
    assert event(values) == (200,80,2080000,1930000)
    _,_,sales,cost = event(values,.8)
    assert sales-cost == -110000
    values[6] = 0
    assert event(values)[1] == 0
    values[5] = 50
    assert event(values)[:2] == (50,0)


def test_invalid_and_empty(values):
    values[1] = np.nan
    for inputs in [values,{}]:
        with pytest.raises(ValueError):
            event(inputs)


def test_stage_cash_needs_and_construction(values):
    sc=pd.read_csv(BASE/'scenarios.csv').set_index('scenario')
    tax=pd.read_csv(BASE/'tax.csv').set_index('parameter')['value']
    for name in ['base','launch_delay']:
        f,metrics=phase(values,sc.loc[name],tax,.3,.12)
        assert f.capex.sum()==173650000
        assert f.cfads.iloc[-1]==-11696000
        assert f.debt_service.sum()==0
        assert np.isnan(metrics['min_dscr'])
        assert f.loc[f.year==2029,'ebitda'].item()==(-1500000 if name=='launch_delay' else -15936000)
