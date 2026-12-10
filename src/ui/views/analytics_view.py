import pandas as pd
import plotly.express as px
import streamlit as st
from src.database import db
from src.analytics import (analytics_engine, operational_snapshot, filter_cases,
                           report_metrics, export_csv, export_excel, REPORT_COLUMNS)
from src.ui.components import page_header, metric_card, empty_state


def render():
    page_header('Operations Analytics', 'Monitor operational volumes, workflow outcomes and AI performance.', 'Workspace / Analytics')
    cases, runs, events = operational_snapshot(db)
    if cases.empty:
        empty_state('No operational data', 'Submit a synthetic request to begin collecting metrics.')
        return
    dates = pd.to_datetime(cases['created_at'], utc=True, errors='coerce', format='mixed').dropna().dt.date
    left, right = st.columns(2)
    with left:
        period = st.date_input('Case creation date (UTC)', value=(dates.min(), dates.max())) if not dates.empty else ()
    with right:
        department = st.selectbox('Requesting department', ['All'] + sorted(cases['department'].dropna().unique().tolist()))
    if len(period) == 1:
        st.info('Select an end date.')
        return
    filtered = filter_cases(cases, *(period if len(period)==2 else (None,None)), department=department)
    st.caption(f'{len(filtered)} of {len(cases)} cases. Metrics include all recorded activity for selected cases, not only events within the creation-date range.')
    if filtered.empty:
        empty_state('No matching cases', 'Adjust the filters to view operational data.')
        return
    m = report_metrics(filtered, runs, events)
    def seconds(v):
        return 'N/A' if v is None else f'{v:.2f}s'
    for col, label, value, note in zip(st.columns(4), ['Total requests','Completion rate','Pending review','Active high priority'], [m['total_cases'], f"{m['completion_rate']:.1f}%", m['pending_review'], m['active_high_priority']], ['Selected cases','Completed / all selected cases','Awaiting human decision','High or Critical; excludes closed cases']):
        with col:
            metric_card(label,value,note)
    st.subheader('Operational distribution')
    distributions = [('Category', analytics_engine.get_category_distribution(filtered)), ('Status', analytics_engine.get_status_distribution(filtered)), ('Priority', analytics_engine.get_priority_distribution(filtered)), ('Department', filtered['department'].fillna('Unknown').value_counts().rename_axis('Department').reset_index(name='Cases'))]
    for i in range(0, len(distributions), 2):
        for col, (label, data) in zip(st.columns(2), distributions[i:i+2]):
            with col:
                with st.container(border=True):
                    fig = px.bar(data, x='Cases', y=label, orientation='h', title=f'Requests by {label.lower()}', color_discrete_sequence=['#2563EB'])
                    fig.update_layout(height=320, margin=dict(l=10,r=10,t=50,b=10))
                    fig.update_xaxes(dtick=1 if len(filtered)<20 else None)
                    st.plotly_chart(fig, width='stretch', key=f'analytics_{label}')
    daily = analytics_engine.get_daily_activity(filtered)
    daily['Date'] = daily['Date'].astype(str)
    fig = px.bar(daily,x='Date',y='Requests',title='Daily request submissions (UTC)',color_discrete_sequence=['#2563EB'])
    fig.update_xaxes(type='category')
    fig.update_yaxes(dtick=1 if len(filtered)<20 else None)
    st.plotly_chart(fig,width='stretch',key='analytics_daily')
    st.subheader('AI and human oversight')
    for col,label,value,note in zip(st.columns(3), ['Successful assessments','Mean AI duration','Median AI duration'], [m['successful_assessments'],seconds(m['mean_ai_seconds']),seconds(m['median_ai_seconds'])], ['Current and archived assessments','Successful AI runs only','Successful AI runs only']):
        with col:
            metric_card(label,value,note)
    for col,label,value,note in zip(st.columns(2), ['Human decisions','Verification events'], [m['human_decisions'],m['verification_events']], ['Recorded approval, rejection, reassignment and information requests','Simulated evidence verification']):
        with col:
            metric_card(label,value,note)
    st.caption('AI duration is not end-to-end resolution time. No productivity savings are inferred. Reviewer identities are simulated.')
    st.subheader('Operational reporting')
    st.dataframe(filtered[REPORT_COLUMNS],hide_index=True,width='stretch')
    st.caption('Exports omit employee names, request text, reviewer identities and evidence details. Synthetic data only.')
    a,b=st.columns(2)
    with a:
        st.download_button('Download CSV',export_csv(filtered),'cleardesk_cases.csv','text/csv',width='stretch')
    with b:
        st.download_button('Download Excel',export_excel(filtered,runs,events),'cleardesk_operations.xlsx','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',width='stretch')
