"""Incremental operator cash flows in real 2026 RUB. Partner rooms, no debt or subsidy."""
import math
import numpy as np
import pandas as pd
from models.financial_model import evaluate

# Event dates per month; omit shoulder-season slots until demand is demonstrated.
CALENDAR = [2, 1, 1, 1, 0, 1, 1, 1, 0, 1, 1, 2]


def event(v, demand=1, costs=1, own=False):
    if not v or not all(math.isfinite(x) and x >= 0 for x in [*v.values(), demand, costs]):
        raise ValueError("finite nonnegative assumptions required")
    local = min(math.floor(v[1]*v[2]*demand+1e-9), v[5])
    away = min(math.floor(v[3]*v[4]*demand+1e-9), v[5]-local, v[6], v[7])
    sales = local*v[8] + away*v[9]
    expense = (local*v[10] + away*v[11] + sum(v[i] for i in range(13,16)) + (0 if own else v[12]))*costs
    return local, away, sales, expense


def phase(v, sc, tax, contributions, discount):
    demand, cap, costs, delay = (sc[k] for k in ('demand_multiplier','capex_multiplier','opex_multiplier','delay_years'))
    design = v[24]*(1+v[27])*cap
    build = (v[22]*v[23]+v[25]+v[26])*(1+v[27])*cap
    fixed = (v[16]*v[17]*12*(1+contributions)+v[18]*v[19]+v[20]*v[21])*costs
    rows, prev = [], 0
    for year in range(2026,2053):
        age = year-2029-delay
        ramp = 0 if age<0 else [0.6,0.85,1][int(min(age,2))]
        _, _, revenue, expense = event(v, demand*ramp, costs, own=True)
        sales = revenue*sum(CALENDAR)
        ebitda = sales-(expense*sum(CALENDAR)+fixed if age>=0 else 0)
        if 2029 <= year < 2029+delay:
            ebitda -= v[30]
        nwc = sales*tax['nwc_share']
        depreciation = (design+build)/tax['depreciation_years'] if 0<=age<tax['depreciation_years'] else 0
        cfads = ebitda-max(ebitda-depreciation,0)*tax['profit_tax_rate']-(v[28] if age>=0 else 0)-(nwc-prev)
        capex = design if year==2027 else build if year==2028 else 0
        rows.append((year,sales,ebitda,capex,cfads,cfads-capex,cfads-capex,0))
        prev = nwc
    annual=pd.DataFrame(rows,columns=['year','revenue','ebitda','capex','cfads','fcff','fcfe','debt_service'])
    metrics=evaluate(annual,discount)
    metrics['min_dscr']=np.nan
    return annual,metrics
