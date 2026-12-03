"""Connect workbook inputs and export the pilot and a separately costed first stage."""
from pathlib import Path
import pandas as pd
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from models.first_stage import CALENDAR, event, phase

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'outputs'
def add_analysis(writer, inputs):
    book=writer.book
    (OUT/"defense").mkdir(exist_ok=True)
    data=pd.read_csv(ROOT/'data/assumptions/first_stage.csv')
    data.to_excel(writer,sheet_name='Параметры',index=False)
    v={int(r.assumption_id[1:]):r.value for r in data.itertuples()}
    p=lambda i: f"'Параметры'!$C${i+1}"
    pilot=book.create_sheet('Пилот')
    pilot.append(['Событие, руб.','План','Спрос −20%'])
    labels=['Местные билеты','Пакеты с ночевкой','Выручка','Переменные расходы','Постоянные расходы','Маржа выпуска','Порог заказов при данном миксе','Ночевки']
    for label in labels:pilot.append([label])
    for col,demand in [('B',1),('C',0.8)]:
        formulas=[f'MIN(INT({p(1)}*{p(2)}*{demand}+1E-9),{p(5)})',f'MIN(INT({p(3)}*{p(4)}*{demand}+1E-9),{p(5)}-{col}2,{p(6)},{p(7)})',f'{col}2*{p(8)}+{col}3*{p(9)}',f'{col}2*{p(10)}+{col}3*{p(11)}',f'SUM({p(12)}:{p(15)})'.replace(':'+p(15),':$C$16'),f'{col}4-{col}5-{col}6',f'IF({col}4>{col}5,ROUNDUP({col}6*({col}2+{col}3)/({col}4-{col}5),0),"—")',f'{col}3']
        for i,formula in enumerate(formulas,2):pilot[f'{col}{i}']='='+formula
    cal=book.create_sheet('Календарь')
    cal.append(['Месяц','Выпуски','Билеты','Пакеты','Госте-ночи','Выручка, руб.'])
    for i,n in enumerate(CALENDAR,2):
        cal.append([i-1,n,f"=B{i}*'Пилот'!B2",f"=B{i}*'Пилот'!B3",f'=D{i}',f"=B{i}*'Пилот'!B4"])
    pilot_rows=[]
    summary=book.create_sheet('Очередь')
    summary.append(['Сценарий','CAPEX, руб.','NPV, руб.','Мин. CFADS после открытия','Кассовый разрыв, руб.','IRR','Окупаемость, год','DSCR','Долговой сервис в год, предел'])
    metrics=[]
    for idx,(key,sc) in enumerate(inputs['scenarios'].iterrows(),2):
        annual,m=phase(v,sc,inputs['tax'],float(book['a_opex']['D7'].value),float(inputs['general']['discount_rate']))
        annual.assign(scenario=key).to_csv(OUT/'defense'/f'{key}.csv',index=False)
        metrics.append(dict(scenario=key,**m))
        l,a,r,c=event(v,sc.demand_multiplier,sc.opex_multiplier)
        pilot_rows.append([key,l,a,r,c,r-c])
        sheet=book.create_sheet('I_'+key)
        sheet.append(['Год','Загрузка от плана','Местные/выпуск','Пакеты/выпуск','Выручка','OPEX','EBITDA','CAPEX','Амортизация','Налог','Оборотный капитал','Замены','CFADS','FCFF = FCFE','Накопленный поток','Год окупаемости','CFADS после открытия'])
        scell=lambda col:f'a_scenarios!${col}${idx}'
        opening=f'(2029+{scell("E")})'
        design=f'{p(24)}*(1+{p(27)})*{scell("C")}'
        build=f'({p(22)}*{p(23)}+{p(25)}+{p(26)})*(1+{p(27)})*{scell("C")}'
        events="SUM('Календарь'!$B$2:$B$13)"
        for i,year in enumerate(range(2026,2053),2):
            age=f'(A{i}-{opening})'
            prior=f'K{i-1}' if i>2 else '0'
            sheet.append([year,f'=IF({age}<0,0,IF({age}=0,0.6,IF({age}=1,0.85,1)))*{scell("B")}',f'=MIN(INT({p(1)}*{p(2)}*B{i}+1E-9),{p(5)})',f'=MIN(INT({p(3)}*{p(4)}*B{i}+1E-9),{p(6)},{p(7)},{p(5)}-C{i})',f'=(C{i}*{p(8)}+D{i}*{p(9)})*{events}',f'=IF({age}>=0,((C{i}*{p(10)}+D{i}*{p(11)}+{p(13)}+{p(14)}+{p(15)})*{events}+{p(16)}*{p(17)}*12*(1+a_opex!$D$7)+{p(18)}*{p(19)}+{p(20)}*{p(21)})*{scell("D")},IF(A{i}>=2029,{p(30)},0))',f'=E{i}-F{i}',f'=IF(A{i}=2027,{design},IF(A{i}=2028,{build},0))',f'=IF(AND({age}>=0,{age}<a_tax!$C$4),({design}+{build})/a_tax!$C$4,0)',f'=MAX(G{i}-I{i},0)*a_tax!$C$2',f'=E{i}*a_tax!$C$3',f'=IF({age}>=0,{p(28)},0)',f'=G{i}-J{i}-L{i}-K{i}+{prior}',f'=M{i}-H{i}',f'=SUM(N$2:N{i})',f'=IF(AND(A{i}>=2028,O{i}>=0),A{i},9999)',f'=IF(A{i}>={opening},M{i},"")'])
        ref="'"+sheet.title+"'!"
        summary.append([key,f'=SUM({ref}H2:H28)',f'={ref}N2+NPV(a_financing!$C$7,{ref}N3:N28)',f'=MIN({ref}Q2:Q28)',f'=MAX(0,-MIN({ref}O2:O28))',f'=IFERROR(IRR({ref}N2:N28),"—")',f'=IF(MIN({ref}P2:P28)=9999,"—",MIN({ref}P2:P28))','Без долга',f'=MAX(0,D{idx}/{p(29)})'])
    pd.DataFrame(metrics).to_csv(OUT/'defense/phase_metrics.csv',index=False)
    pd.DataFrame(pilot_rows,columns=['scenario','local','packages','sales','cost','margin']).to_csv(OUT/'defense/pilot.csv',index=False)
    for sh in [summary,pilot,cal]:
        sh.freeze_panes='B2'
        sh.sheet_properties.pageSetUpPr.fitToPage=True
        for cell in sh[1]:
            cell.font=Font(color='FFFFFF',bold=True)
            cell.fill=PatternFill('solid',fgColor='145D60')
        for col in sh.columns:
            sh.column_dimensions[col[0].column_letter].width=max(21,len(str(col[0].value))+4,42 if col[0].column==1 else 0)
    book.active=book.index(pilot)

def link_full_resort(book):
    """The same physical inputs feed all six full-resort Excel scenarios."""
    demand=book['a_demand']
    for i in [*range(2,13),14]:
        demand[f'C{i}']=float(demand[f'C{i}'].value)
    revenue=book['revenue']
    volumes=['a_demand!C3*365*a_demand!C4','a_demand!C2*a_demand!C7','a_demand!C2*a_demand!C8','a_demand!C2','a_demand!C2','a_demand!C9*a_demand!C10','a_demand!C11*a_demand!C12','1','1']
    for i,vol in enumerate(volumes,2):
        revenue[f'B{i}']=f'={vol}*a_tariffs!C{i}'
    opex=book['opex']
    costs=['SUMPRODUCT(a_staffing!C2:C100,a_staffing!D2:D100,a_staffing!E2:E100)','B2*a_opex!D7',*[f'SUM(revenue!B2:B10)*a_opex!D{i}' for i in (2,3,4)],'a_demand!C9*a_opex!D5','a_demand!C11*a_opex!D6']
    for i,cost in enumerate(costs,2):opex[f'B{i}']='='+cost
    for i in range(2,8):book['capex'][f'C{i}']=f'=a_capex!C{2 if i<5 else 3}*J{i}'
    metrics=book['scenario_metrics']
    for idx in range(2,8):
        name=metrics[f'A{idx}'].value
        s=book['base_cashflows'] if idx==2 else book.copy_worksheet(book['base_cashflows'])
        if idx!=2:s.title='F_'+name
        sc=lambda c:f'a_scenarios!${c}${idx}'
        for j,title in enumerate(['Накопленный FCFF','Дисконтированный накопленный FCFF','Накопленный FCFE','Срок проекта','Дисконтированный срок','Срок капитала','Оператор до финансирования','Публичная инфраструктура'],23):
            s.cell(1,j,title)
        for i in range(2,29):
            age=f'(A{i}-2029-{sc("E")})'
            ramp=f'IF({age}<0,0,IF({age}=0,0.6,IF({age}=1,0.85,1)))'
            prev=lambda c:f'{c}{i-1}' if i>2 else '0'
            items={'B':f'SUMIF(capex!$I$2:$I$7,A{i}-{sc("E")},capex!$C$2:$C$7)*{sc("C")}','C':f'IFERROR(B{i}/(SUM(capex!$C$2:$C$7)*{sc("C")}),0)','D':f'SUM(revenue!$B$2:$B$10)*{ramp}*{sc("B")}','E':f'(IF({age}>=0,SUM(opex!$B$2:$B$3,opex!$B$7:$B$8),0)+SUM(opex!$B$4:$B$6)*{ramp}*{sc("B")})*{sc("D")}','F':f'D{i}-E{i}','G':f'IF({age}>=0,a_capex!$C$2*{sc("C")}/a_tax!$C$4,0)','H':f'MAX(F{i}-G{i},0)*a_tax!$C$2','I':f'D{i}*a_tax!$C$3','J':f'I{i}-{prev("I")}','K':f'IF({age}>=0,a_capex!$C$4,0)','L':f'C{i}*a_financing!$C$2','M':f'({prev("P")}+0.5*L{i})*a_financing!$C$4','N':f'IF(A{i}>=2026+{sc("E")}+a_financing!$C$5,MIN({prev("P")}+L{i},a_financing!$C$2/(a_financing!$C$6-a_financing!$C$5)),0)','O':f'M{i}+N{i}','P':f'MAX(0,{prev("P")}+L{i}-N{i})','Q':f'C{i}*a_financing!$C$3','R':f'T{i}-B{i}','S':f'R{i}+L{i}+Q{i}-O{i}','T':f'F{i}-H{i}-K{i}-J{i}','U':f'IF(O{i}>0,T{i}/O{i},"")','W':f'{prev("W")}+R{i}','X':f'{prev("X")}+R{i}/(1+a_financing!$C$7)^(A{i}-2026)','Y':f'{prev("Y")}+S{i}','AC':f'R{i}-AD{i}','AD':f'-C{i}*a_capex!$C$3*{sc("C")}'}
            for dst,src in zip(['Z','AA','AB'],['W','X','Y']):
                items[dst]=f'IF(AND(A{i}>=2026+{sc("E")},{src}{i}>=0),A{i}-2026,9999)'
            for col,formula in items.items():s[f'{col}{i}']='='+formula
            s[f'V{i}']=name
        ref="'"+s.title+"'!"
        formulas=[f'{ref}R2+NPV(a_financing!$C$7,{ref}R3:R28)',f'IFERROR(IRR({ref}R2:R28),"—")',f'{ref}S2+NPV(a_financing!$C$7,{ref}S3:S28)',f'IFERROR(IRR({ref}S2:S28),"—")',*[f'IF(MIN({ref}{c}2:{c}28)=9999,"—",MIN({ref}{c}2:{c}28))' for c in ('Z','AA','AB')],f'IF(COUNT({ref}U2:U28),MIN({ref}U2:U28),"—")',f'MAX(0,-MIN({ref}Y2:Y28))']
        for j,formula in enumerate(formulas,2):metrics.cell(idx,j,'='+formula)
