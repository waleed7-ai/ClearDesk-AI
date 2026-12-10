from datetime import date
from io import BytesIO
import pandas as pd
from openpyxl import load_workbook
from src.analytics import filter_cases, report_metrics, export_csv, export_excel, REPORT_COLUMNS


def sample():
    cases = pd.DataFrame([dict.fromkeys(REPORT_COLUMNS, None),dict.fromkeys(REPORT_COLUMNS,None)])
    cases['id']=[1,2]; cases['reference']=['CD-1','CD-2']; cases['department']=['Finance','IT']; cases['status']=['Completed','Pending Review']; cases['priority']=['High','Critical']; cases['created_at']=['2026-12-09T23:00:00+00:00','2026-12-10T01:00:00+00:00']; cases['employee_name']=['Private name','Other']; cases['description']=['Private text','Other']
    runs=pd.DataFrame({'case_id':[1,1,2],'processing_time':[10,30,90],'model_name':['test']*3,'created_at':['2026-12-10']*3})
    events=pd.DataFrame({'case_id':[1,1,2],'action':['HUMAN_APPROVE','HUMAN_VERIFICATION_RECORDED','HUMAN_REASSIGN'],'created_at':['2026-12-10']*3})
    return cases,runs,events


def test_date_department_filter():
    cases,_,_=sample()
    assert filter_cases(cases,date(2026,12,9),date(2026,12,9),'Finance')['id'].tolist()==[1]


def test_metrics_count_archived_runs_and_filter():
    cases,runs,events=sample(); m=report_metrics(cases.iloc[:1],runs,events)
    assert m['successful_assessments']==2 and m['mean_ai_seconds']==20 and m['completion_rate']==100 and m['verification_events']==1


def test_active_priority_and_decisions():
    cases,runs,events=sample(); m=report_metrics(cases,runs,events)
    assert m['active_high_priority']==1 and m['human_decisions']==2 and m['completion_rate']==50


def test_empty_metrics():
    cases,runs,events=sample(); m=report_metrics(cases.iloc[:0],runs,events)
    assert m['completion_rate'] is None and m['mean_ai_seconds'] is None and m['successful_assessments']==0


def test_csv_minimisation_and_formula_safety():
    cases,_,_=sample(); cases.loc[0,'department']='=1+1'; content=export_csv(cases).decode('utf-8-sig')
    assert 'Private' not in content and "'=1+1" in content


def test_excel_sheets_and_scope():
    cases,runs,events=sample(); cases.loc[0,'department']='=1+1'; book=load_workbook(BytesIO(export_excel(cases.iloc[:1],runs,events)))
    assert book.sheetnames==['Summary','Cases','AI assessments','Audit activity']
    assert book['AI assessments'].max_row==3 and book['Audit activity'].max_row==3
    assert book['Cases']['B2'].data_type!='f' and book['Cases']['B2'].value=="'=1+1"
    assert 'employee_name' not in [c.value for c in book['Cases'][1]]
