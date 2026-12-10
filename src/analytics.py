import pandas as pd

from src.database import Database, db
from src.models import CaseStatus


CASE_COLUMNS = [
    "id",
    "reference",
    "employee_name",
    "department",
    "subject",
    "description",
    "document_name",
    "category",
    "priority",
    "status",
    "assigned_department",
    "created_at",
    "updated_at"
]


class AnalyticsEngine:

    def __init__(self, database: Database = None):
        self.database = (
            database if database is not None else db
        )

    def get_cases_dataframe(self):

        cases = self.database.list_cases()

        if not cases:
            return pd.DataFrame(columns=CASE_COLUMNS)

        return pd.DataFrame(cases)

    def get_overview_metrics(self, df=None):

        if df is None:
            df = self.get_cases_dataframe()

        return {
            "total_cases": len(df),

            "pending_review": int(
                (
                    df["status"]
                    == CaseStatus.PENDING_REVIEW.value
                ).sum()
            ),

            "high_priority": int(
                (
                    df["priority"].isin(
                        ["High", "Critical"]
                    )
                    & ~df["status"].isin([
                        CaseStatus.COMPLETED.value,
                        CaseStatus.REJECTED.value
                    ])
                ).sum()
            ),

            "completed": int(
                (
                    df["status"]
                    == CaseStatus.COMPLETED.value
                ).sum()
            ),

            "failed": int(
                (
                    df["status"]
                    == CaseStatus.FAILED.value
                ).sum()
            ),

            "information_required": int(
                (
                    df["status"]
                    == CaseStatus.INFORMATION_REQUIRED.value
                ).sum()
            )
        }

    def get_status_distribution(self, df=None):

        if df is None:
            df = self.get_cases_dataframe()

        return (
            df["status"]
            .value_counts()
            .rename_axis("Status")
            .reset_index(name="Cases")
        )

    def get_category_distribution(self, df=None):

        if df is None:
            df = self.get_cases_dataframe()

        return (
            df["category"]
            .fillna("Not classified")
            .value_counts()
            .rename_axis("Category")
            .reset_index(name="Cases")
        )

    def get_priority_distribution(self, df=None):

        if df is None:
            df = self.get_cases_dataframe()

        return (
            df["priority"]
            .fillna("Not assessed")
            .value_counts()
            .rename_axis("Priority")
            .reset_index(name="Cases")
        )

    def get_daily_activity(self, df=None):

        if df is None:
            df = self.get_cases_dataframe()

        if df.empty:
            return pd.DataFrame(
                columns=["Date", "Requests"]
            )

        dates = pd.to_datetime(
            df["created_at"],
            errors="coerce",
            utc=True
        ).dt.date

        return (
            dates.dropna()
            .value_counts()
            .sort_index()
            .rename_axis("Date")
            .reset_index(name="Requests")
        )

    def get_recent_cases(self, limit=10, df=None):

        if df is None:
            df = self.get_cases_dataframe()

        return df.head(limit).copy()


analytics_engine = AnalyticsEngine()

# Operational reports deliberately exclude request content and identities.
REPORT_COLUMNS = ['reference', 'department', 'category', 'priority', 'status',
                  'assigned_department', 'created_at', 'updated_at']


def filter_cases(df, start=None, end=None, department='All'):
    result = df.copy()
    dates = pd.to_datetime(result['created_at'], utc=True, errors='coerce', format='mixed').dt.date
    if start is not None:
        result = result[dates >= start]
    if end is not None:
        result = result[dates.loc[result.index] <= end]
    if department != 'All':
        result = result[result['department'] == department]
    return result


def operational_snapshot(database):
    # One read transaction keeps case and event records consistent.
    with database.connect() as conn:
        conn.execute('BEGIN')
        cases = pd.read_sql_query('SELECT * FROM cases ORDER BY id DESC', conn)
        runs = pd.read_sql_query('''SELECT case_id, model_name, processing_time, created_at FROM ai_analyses
            UNION ALL SELECT case_id, model_name, processing_time, created_at FROM analysis_history''', conn)
        events = pd.read_sql_query('SELECT case_id, action, created_at FROM audit_logs', conn)
    return cases, runs, events


def report_metrics(cases, runs, events):
    runs = runs[runs['case_id'].isin(cases['id'])]
    events = events[events['case_id'].isin(cases['id'])]
    times = pd.to_numeric(runs['processing_time'], errors='coerce').dropna()
    times = times[(times >= 0) & (times < float('inf'))]
    total = len(cases)
    completed = int(cases['status'].eq('Completed').sum())
    return {'total_cases': total, 'completed': completed,
            'completion_rate': completed / total * 100 if total else None,
            'pending_review': int(cases['status'].eq('Pending Review').sum()),
            'active_high_priority': int((cases['priority'].isin(['High','Critical']) & ~cases['status'].isin(['Completed','Rejected'])).sum()),
            'successful_assessments': len(runs),
            'mean_ai_seconds': float(times.mean()) if len(times) else None,
            'median_ai_seconds': float(times.median()) if len(times) else None,
            'verification_events': int(events['action'].eq('HUMAN_VERIFICATION_RECORDED').sum()),
            'human_decisions': int(events['action'].isin(['HUMAN_APPROVE','HUMAN_REJECT','HUMAN_REQUEST_INFORMATION','HUMAN_REASSIGN']).sum()),
            'failed_processing_events': int(events['action'].eq('AI_PROCESSING_FAILED').sum())}


def safe_report_frame(df):
    result = df.copy()
    # Prevent spreadsheet formula injection in exported text cells.
    def clean(value):
        if isinstance(value, str) and (value.lstrip().startswith(('=', '+', '-', '@')) or value.startswith(('\t','\r','\n'))):
            return "'" + value
        return value
    for column in result.columns:
        result[column] = result[column].map(clean)
    return result


def export_csv(cases):
    return safe_report_frame(cases[REPORT_COLUMNS]).to_csv(index=False).encode('utf-8-sig')


def export_excel(cases, runs, events):
    from io import BytesIO
    runs = runs[runs['case_id'].isin(cases['id'])].copy()
    events = events[events['case_id'].isin(cases['id'])].copy()
    summary = pd.DataFrame(list(report_metrics(cases, runs, events).items()), columns=['Metric','Value'])
    references = cases.set_index('id')['reference']
    for frame in (runs, events):
        frame['reference'] = frame['case_id'].map(references)
    frame = frame.drop(columns='case_id')
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        for name, frame in [('Summary', summary), ('Cases', cases[REPORT_COLUMNS]), ('AI assessments', runs), ('Audit activity', events)]:
            safe_report_frame(frame).to_excel(writer, sheet_name=name, index=False)
            sheet = writer.sheets[name]
            sheet.freeze_panes = 'A2'
            sheet.auto_filter.ref = sheet.dimensions
            for col in sheet.columns:
                sheet.column_dimensions[col[0].column_letter].width = min(55, max(14, max(len(str(cell.value or '')) for cell in col)+2))
    return output.getvalue()
