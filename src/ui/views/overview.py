
import streamlit as st
import plotly.express as px

from src.analytics import analytics_engine

from src.ui.components import (
    page_header,
    metric_card,
    empty_state
)


STATUS_COLORS = {
    "Submitted": "#94A3B8",
    "Processing": "#60A5FA",
    "Pending Review": "#2563EB",
    "Information Required": "#D97706",
    "Approved": "#14B8A6",
    "Rejected": "#DC2626",
    "Completed": "#059669",
    "Failed": "#BE123C"
}


def style_chart(fig):

    fig.update_layout(
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(
            family="Arial",
            color="#475569",
            size=12
        ),
        margin=dict(
            l=20,
            r=20,
            t=20,
            b=20
        ),
        height=300,
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.12,
            xanchor="center",
            x=0.5
        )
    )

    return fig


def render():

    page_header(
        "Operations Overview",
        (
            "Monitor enterprise requests, AI assessments "
            "and human-controlled workflows."
        ),
        "Workspace / Overview"
    )

    df = analytics_engine.get_cases_dataframe()

    metrics = analytics_engine.get_overview_metrics(df)

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        metric_card(
            "Total requests",
            metrics["total_cases"],
            "All submitted cases"
        )

    with col2:
        metric_card(
            "Pending review",
            metrics["pending_review"],
            "Awaiting human decision",
            "#2563EB"
        )

    with col3:
        metric_card(
            "High priority",
            metrics["high_priority"],
            "Open High or Critical cases",
            "#D97706"
        )

    with col4:
        metric_card(
            "Completed",
            metrics["completed"],
            "Internally closed cases",
            "#059669"
        )

    st.write("")

    if metrics["failed"] > 0:
        st.warning(
            f'{metrics["failed"]} case(s) require '
            "processing recovery or retry."
        )

    if metrics["information_required"] > 0:
        st.info(
            f'{metrics["information_required"]} case(s) '
            "are awaiting additional information."
        )

    left, right = st.columns([1.5, 1])

    with left:

        with st.container(border=True):

            st.subheader("Request activity")

            st.caption(
                "Daily request submissions · UTC"
            )

            activity = (
                analytics_engine.get_daily_activity(df)
            )

            if activity.empty:

                empty_state(
                    "No activity yet",
                    "Request activity will appear here "
                    "after the first submission."
                )

            else:

                activity = activity.copy()

                activity["Date"] = activity["Date"].astype(str)

                fig = px.bar(
                    activity,
                    x="Date",
                    y="Requests",
                    color_discrete_sequence=["#2563EB"]
                )

                fig.update_traces(
                    width=0.35,
                    hovertemplate=(
                        "Date: %{x}<br>"
                        "Requests: %{y}<extra></extra>"
                    )
                )

                fig.update_traces(
                    marker_line_width=0
                )

                fig.update_xaxes(
    type="category",
    showgrid=False,
    title=None
)

                fig.update_yaxes(
                 gridcolor="#E2E8F0",
                title=None,
                rangemode="tozero",
                dtick=1
                )

                st.plotly_chart(
                    style_chart(fig),
                    width="stretch",
                    config={"displayModeBar": False}
                )

    with right:

        with st.container(border=True):

            st.subheader("Case distribution")

            st.caption("Current workflow status")

            distribution = (
                analytics_engine
                .get_status_distribution(df)
            )

            if distribution.empty:

                empty_state(
                    "No cases available",
                    "Case status distribution will "
                    "appear once requests are submitted."
                )

            else:

                fig = px.pie(
                    distribution,
                    names="Status",
                    values="Cases",
                    hole=0.68,
                    color="Status",
                    color_discrete_map=STATUS_COLORS
                )

                fig.update_traces(
                    textposition="inside",
                    textinfo="percent"
                )

                fig.add_annotation(
                    text=f"<b>{len(df)}</b>",
                    x=0.5,
                    y=0.5,
                    font_size=26,
                    showarrow=False
                )

                st.plotly_chart(
                    style_chart(fig),
                    width="stretch",
                    config={"displayModeBar": False}
                )

    st.write("")

    with st.container(border=True):

        st.subheader("Recent requests")

        st.caption(
            "Latest requests across all departments"
        )

        recent = analytics_engine.get_recent_cases(
            limit=8,
            df=df
        )

        if recent.empty:

            empty_state(
                "Your workspace is ready",
                "Submitted requests will appear here."
            )

        else:

            display = recent[[
                "reference",
                "subject",
                "department",
                "priority",
                "status"
            ]].copy()

            display.columns = [
                "Reference",
                "Request",
                "Department",
                "Priority",
                "Status"
            ]

            display["Priority"] = (
                display["Priority"]
                .fillna("Not assessed")
            )

            st.dataframe(
                display,
                width="stretch",
                hide_index=True
            )
