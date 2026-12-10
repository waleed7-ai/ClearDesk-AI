import json
import logging

import pandas as pd
import streamlit as st

from src.ui.case_filters import filter_cases

from src.database import db, WorkflowStateError
from src.models import CaseStatus, RequestCategory
from src.recommendation_engine import CaseAnalysis
from src.workflow_engine import (
    workflow_engine,
    WorkflowProcessingError
)

from src.ui.components import (
    page_header,
    empty_state,
    metric_card
)


logger = logging.getLogger(__name__)


def render_items(items, empty_message):

    if not items:
        st.caption(empty_message)
        return

    for index, item in enumerate(items, start=1):
        st.text(f"{index}. {item}")


def render_analysis(analysis):

    recommendation = analysis.recommendation

    col1, col2, col3 = st.columns(3)

    with col1:
        metric_card(
            "AI category",
            analysis.category.value,
            "Predicted classification"
        )

    with col2:
        metric_card(
            "Priority",
            recommendation.priority,
            "AI-assessed priority",
            {
                "Low": "#059669",
                "Medium": "#2563EB",
                "High": "#D97706",
                "Critical": "#DC2626"
            }.get(
                recommendation.priority,
                "#142238"
            )
        )

    with col3:
        metric_card(
            "Processing time",
            f"{analysis.processing_time:.2f}s",
            "Recorded AI processing duration"
        )

    if analysis.suspicious_instructions:
        st.error(
            "Potential prompt injection detected. "
            "Ordinary approval is blocked by the "
            "workflow safeguards."
        )

    if analysis.uncertainty:
        st.warning(
            "The AI reported uncertainty. "
            "Review its assessment carefully."
        )

    if recommendation.priority == "Critical":
        st.error(
            "Critical AI assessment. "
            "Urgent human review is recommended."
        )

    with st.container(border=True):

        st.subheader("Executive summary")

        st.text(recommendation.summary)

        st.caption("Suggested department")

        st.text(analysis.assigned_department)

        with st.expander("Classification reasoning"):
            st.text(
                analysis.classification_reasoning
            )

        with st.expander("Priority reasoning"):
            st.text(
                recommendation.priority_reason
            )

    left, right = st.columns(2)

    with left:

        with st.container(border=True):

            st.subheader("Missing information")

            render_items(
                recommendation.missing_information,
                "No missing information reported by AI."
            )

    with right:

        with st.container(border=True):

            st.subheader("Risk indicators")

            render_items(
                recommendation.risk_flags,
                "No risk indicators reported by AI."
            )

    with st.container(border=True):

        st.subheader("Recommended actions")

        render_items(
            recommendation.recommended_actions,
            "No recommendations available."
        )

    with st.container(border=True):

        st.subheader("Policy references")

        render_items(
            recommendation.policy_references,
            "No policy references available."
        )

        st.caption(
            "References correspond to fictional "
            "enterprise policies. Reviewers must "
            "verify their interpretation."
        )

    with st.container(border=True):

        st.subheader("Suggested response")

        st.warning(
            "AI-generated draft. Not sent to any recipient. "
            "Human verification is required."
        )

        st.text(recommendation.draft_response)

    st.caption(
        f"Model: {analysis.model_name} | "
        "Human review required"
    )


def render_original_request(case):

    left, right = st.columns(2)

    with left:

        st.caption("Employee")
        st.text(case["employee_name"])

        st.caption("Requesting department")
        st.text(case["department"])

    with right:

        st.caption("Created at (UTC)")
        st.text(case["created_at"])

        st.caption("Supporting document")
        st.text(
            case["document_name"]
            or "No document attached"
        )

    st.divider()

    st.subheader("Original description")

    st.text_area(
        "Original request",
        value=case["description"],
        height=260,
        disabled=True,
        key=f'original_{case["id"]}'
    )

    updates = db.get_case_updates(case["id"])

    st.subheader("Additional information")

    if not updates:

        st.caption(
            "No additional information submitted."
        )

    for update in updates:

        with st.container(border=True):

            st.caption(
                f'{update["submitted_by"]} · '
                f'{update["created_at"]}'
            )

            st.text(update["information"])


def render_audit_trail(case_id):

    logs = db.get_audit_logs(case_id)

    if not logs:

        empty_state(
            "No audit events",
            "Audit records will appear here."
        )

        return

    for log in reversed(logs):

        with st.container(border=True):

            st.text(
                log["action"]
                .replace("_", " ")
                .title()
            )

            st.caption(
                f'{log["actor"]} · '
                f'{log["created_at"]}'
            )

            details = log.get("details")

            if details:

                with st.expander("Event details"):

                    try:
                        st.json(json.loads(details))

                    except (
                        TypeError,
                        json.JSONDecodeError
                    ):
                        st.text(str(details))


def render_history(case_id):

    history = db.get_analysis_history(case_id)

    if not history:

        empty_state(
            "No previous analyses",
            "Earlier AI assessments will appear "
            "here after successful reanalysis."
        )

        return

    for index, record in enumerate(
        reversed(history),
        start=1
    ):

        with st.expander(
            f'Archived analysis {index} · '
            f'{record["created_at"]}'
        ):

            st.warning(
                "Historical assessment. "
                "Not valid for a new approval decision."
            )

            st.caption(
                f'Archived at: {record["archived_at"]}'
            )

            try:

                analysis = (
                    CaseAnalysis.model_validate_json(
                        record["analysis_json"]
                    )
                )

                render_analysis(analysis)

            except Exception as error:

                logger.warning(
                    "Archived analysis could not be read: %s",
                    type(error).__name__
                )

                st.error(
                    "This archived analysis could not "
                    "be displayed."
                )


def render_processing_actions(case):

    status = case["status"]

    if status in {
        CaseStatus.SUBMITTED.value,
        CaseStatus.FAILED.value
    }:

        st.info(
            "This case requires AI processing. "
            "Any previous analysis is historical."
        )

        if st.button(
            "Run AI analysis",
            icon=":material/psychology:",
            type="primary",
            key=f'process_{case["id"]}'
        ):

            try:

                with st.spinner(
                    "Running AI analysis. "
                    "This may take several minutes..."
                ):

                    workflow_engine.process_case(
                        case["id"]
                    )

            except (
                WorkflowProcessingError,
                WorkflowStateError
            ) as error:

                st.warning(str(error))
                return

            st.rerun()

    elif status == CaseStatus.PROCESSING.value:

        st.warning(
            "AI processing is currently in progress. "
            "Interrupted processing can be recovered "
            "after the backend recovery interval."
        )

    elif status == CaseStatus.PENDING_REVIEW.value:

        if st.button(
            "Open human review queue",
            icon=":material/fact_check:",
            type="primary",
            key=f'review_{case["id"]}'
        ):

            st.session_state.selected_case_id = (
                case["id"]
            )

            st.session_state.active_page = (
                "Review Queue"
            )

            st.rerun()


def render_case_details(case):

    st.divider()

    st.caption("SELECTED CASE")

    st.text(case["subject"])

    st.caption(case["reference"])

    col1, col2 = st.columns(2)

    with col1:

        st.caption("Current workflow status")
        st.text(case["status"])

    with col2:

        st.caption("Currently assigned department")
        st.text(
            case["assigned_department"]
            or "Not assigned"
        )

    render_processing_actions(case)

    analysis = db.get_analysis(case["id"])

    tabs = st.tabs([
        "AI Analysis",
        "Original Request",
        "Audit Trail",
        "Analysis History"
    ])

    with tabs[0]:

        if analysis is None:

            empty_state(
                "No AI assessment available",
                "Run AI analysis to generate "
                "recommendations for this request."
            )

        else:

            if case["status"] in {
                CaseStatus.SUBMITTED.value,
                CaseStatus.PROCESSING.value,
                CaseStatus.FAILED.value
            }:

                st.warning(
                    "Previous AI assessment. "
                    "It does not represent a current "
                    "completed analysis."
                )

            render_analysis(analysis)

    with tabs[1]:

        render_original_request(case)

    with tabs[2]:

        render_audit_trail(case["id"])

    with tabs[3]:

        render_history(case["id"])

def reset_filters():

    st.session_state.case_search = ""
    st.session_state.case_status = "All"
    st.session_state.case_category = "All"
    st.session_state.case_priority = "All"
    st.session_state.case_exact_reference = False

def render():

    page_header(
        "Case Management",
        (
            "Search, monitor and inspect enterprise "
            "requests throughout their workflow."
        ),
        "Workspace / Case Management"
    )

    cases = db.list_cases()

    if not cases:

        empty_state(
            "No cases available",
            "Submit your first request to begin."
        )

        if st.button(
            "Create new request",
            type="primary"
        ):

            st.session_state.active_page = (
                "Submit Request"
            )

            st.rerun()

        return

    df = pd.DataFrame(cases)

    col1, col2, col3, col4 = st.columns(
        [2, 1, 1, 1]
    )

    with col1:

        search = st.text_input(
            "Search cases",
            placeholder="Reference, subject or employee",
            key="case_search"
        )

    with col2:

        status = st.selectbox(
            "Status",
            ["All"] + [
                item.value for item in CaseStatus
            ],
            key="case_status"
        )

    with col3:

        category = st.selectbox(
            "Category",
            ["All"] + [
                item.value for item in RequestCategory
            ],
            key="case_category"
        )

    with col4:

        priority = st.selectbox(
            "Priority",
            ["All", "Low", "Medium", "High", "Critical"],
            key="case_priority"
        )

    left, right = st.columns([3, 1])

    with left:

        exact_reference = st.checkbox(
            "Find exact case reference (ignore filters)",
            key="case_exact_reference"
        )

    with right:

        st.button(
            "Clear filters",
            icon=":material/filter_alt_off:",
            on_click=reset_filters,
            width="stretch"
        )

    st.caption(
        "Search results respect all selected filters "
        "unless exact reference mode is enabled."
    )

    if exact_reference and not search.strip():
        st.info("Enter the complete case reference to locate a specific request.")
        return

    filtered = filter_cases(df, search, status, category, priority, exact_reference)

    st.caption(
        f"Showing {len(filtered)} of {len(df)} cases"
    )

    if filtered.empty:

        empty_state(
            "No matching cases",
            "Try changing your search or filters."
        )

        return

    display = filtered[[
        "reference",
        "subject",
        "category",
        "priority",
        "status",
        "assigned_department"
    ]].copy()

    display.columns = [
        "Reference",
        "Request",
        "Category",
        "Priority",
        "Status",
        "Assigned department"
    ]

    display = display.fillna("Not assessed")

    st.dataframe(
        display,
        hide_index=True,
        width="stretch"
    )

    st.subheader("Inspect a case")

    case_ids = [
        int(value)
        for value in filtered["id"].tolist()
    ]

    labels = {
        int(row["id"]): (
            f'{row["reference"]} — '
            f'{row["subject"]}'
        )
        for _, row in filtered.iterrows()
    }

    preferred = st.session_state.get(
        "selected_case_id"
    )

    default_index = (
        case_ids.index(preferred)
        if preferred in case_ids
        else 0
    )

    selected_id = st.selectbox(
        "Select request",
        options=case_ids,
        index=default_index,
        format_func=lambda value: labels[value]
    )

    st.session_state.selected_case_id = selected_id

    case = db.get_case(selected_id)

    if case is None:

        st.error("The selected case no longer exists.")
        return

    render_case_details(case)