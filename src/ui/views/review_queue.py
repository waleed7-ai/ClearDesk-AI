"""Human-controlled case lifecycle interface for synthetic requests."""
import logging
import streamlit as st
from pydantic import ValidationError
from src.database import db, WorkflowStateError
from src.models import CaseStatus, ReviewAction, HumanReview, AdditionalInformation, VerificationEvidence, MANAGER_VERIFICATION, RequestCategory
from src.workflow_engine import workflow_engine, WorkflowProcessingError
from src.ui.components import page_header, empty_state, metric_card
from src.ui.views.case_management import render_analysis, render_audit_trail
from src.recommendation_engine import CaseAnalysis

logger = logging.getLogger(__name__)
DEPARTMENTS = ["IT Service Desk", "Identity and Access Management", "Finance Operations", "Human Resources", "Risk and Compliance", "Business Operations", "General Service Desk"]
ACTIVE = {CaseStatus.PENDING_REVIEW.value, CaseStatus.INFORMATION_REQUIRED.value, CaseStatus.SUBMITTED.value, CaseStatus.FAILED.value, CaseStatus.PROCESSING.value, CaseStatus.APPROVED.value}


def execute(operation, message):
    try:
        operation()
    except ValidationError as error:
        for issue in error.errors():
            st.text(f"{issue['loc'][0]}: {issue['msg']}")
    except (WorkflowStateError, WorkflowProcessingError, ValueError) as error:
        st.warning(str(error))
    except Exception:
        logger.exception("Workflow operation failed")
        st.error("Operation could not be completed. Refresh the case before retrying.")
    else:
        st.session_state.review_notice = message
        st.session_state.pop("review_snapshot", None)
        st.rerun()


def decision_form(case, analysis):
    case_id = case['id']
    version = case['updated_at']
    history = db.get_analysis_history(case_id)
    suspicious = analysis.suspicious_instructions or any(CaseAnalysis.model_validate_json(row['analysis_json']).suspicious_instructions for row in history)
    if suspicious:
        st.error("Suspicious instructions detected in current or historical analysis. Ordinary approval is blocked; specialist clearance is not implemented.")
    if analysis.recommendation.missing_information:
        st.warning("Missing information must be resolved before approval. The backend enforces this rule.")
    eligible = (not suspicious and analysis.category == RequestCategory.ACCESS_MANAGEMENT
                and analysis.recommendation.missing_information == [MANAGER_VERIFICATION])
    with st.form(f"decision_{case_id}_{version}"):
        name = st.text_input("Reviewer name (simulated)", max_chars=100)
        action = st.selectbox("Decision", list(ReviewAction), format_func=lambda x: x.value)
        target = st.selectbox("Reassignment destination (used only for Reassign)", [None] + [d for d in DEPARTMENTS if d != case['assigned_department']], format_func=lambda x: x or "Select destination")
        comments = st.text_area("Decision justification", max_chars=2000)
        verified = False
        evidence = justification = ""
        if eligible:
            st.caption("Optional simulated independent manager verification — for approval only.")
            verified = st.checkbox("I independently checked the fictional approval record (simulation only).")
            evidence = st.text_input("Synthetic evidence reference", max_chars=200)
            justification = st.text_area("Verification evidence and justification", max_chars=2000)
        confirmed = st.checkbox("I have reviewed the original request, AI assessment and applicable policies.")
        submitted = st.form_submit_button("Record human decision", type="primary", width="stretch")
    if submitted:
        if not confirmed:
            st.warning("Confirm your review before recording a decision.")
            return
        execute(lambda: workflow_engine.review_case(case_id, HumanReview(reviewer_name=name, action=action, comments=comments, assigned_department=target if action == ReviewAction.REASSIGN else None), expected_version=version, verification=VerificationEvidence(evidence_reference=evidence, justification=justification) if verified else None), "Human decision recorded in the audit trail.")


def other_actions(case):
    cid, status = case['id'], case['status']
    if status == CaseStatus.INFORMATION_REQUIRED.value:
        with st.form(f"information_{cid}"):
            name = st.text_input("Submitted by (fictional name)", max_chars=100)
            information = st.text_area("Additional information", max_chars=5000)
            confirmed = st.checkbox("This information is synthetic.")
            submitted = st.form_submit_button("Submit additional information", type="primary")
        if submitted:
            if confirmed:
                execute(lambda: workflow_engine.submit_additional_information(cid, AdditionalInformation(submitted_by=name, information=information)), "Additional information saved. Case is ready for reanalysis.")
            else:
                st.warning("Confirm that the information is synthetic.")
    elif status in {CaseStatus.SUBMITTED.value, CaseStatus.FAILED.value}:
        if st.button("Run AI analysis", type="primary", key=f"queue_process_{cid}"):
            with st.spinner("Running AI analysis. This may take several minutes..."):
                execute(lambda: workflow_engine.process_case(cid), "AI assessment completed. Human review required.")
    elif status in {CaseStatus.PROCESSING.value, CaseStatus.APPROVED.value}:
        recovery = status == CaseStatus.PROCESSING.value
        st.info("Recovery is permitted only after 15 minutes of interrupted processing." if recovery else "Closure is internal only. No access, payment or external action is executed.")
        with st.form(f"lifecycle_{cid}_{status}"):
            name = st.text_input("Reviewer name (simulated)", max_chars=100)
            confirmed = st.checkbox("Confirm recovery" if recovery else "Confirm internal case closure")
            submitted = st.form_submit_button("Recover interrupted case" if recovery else "Complete case", type="primary")
        if submitted:
            if not confirmed or len(name.strip()) < 2:
                st.warning("Enter a valid reviewer name and confirm the action.")
            else:
                execute(lambda: workflow_engine.recover_case(cid, name) if recovery else workflow_engine.complete_case(cid, name), "Case recovered. Retry is available." if recovery else "Case closed internally. No external action executed.")
    else:
        st.caption("No further workflow actions are available for this status.")


def render():
    page_header("Human Review Centre", "Inspect AI assessments and record accountable human decisions.", "Workspace / Review Queue")
    st.info("Synthetic workspace. Reviewer names are self-reported, not authenticated. AI recommendations are not final decisions.")
    notice = st.session_state.pop("review_notice", None)
    if notice:
        st.success(notice)
    cases = db.list_cases()
    cols = st.columns(3)
    for col, label, status in zip(cols, ["Pending review", "Awaiting information", "Approved"], [CaseStatus.PENDING_REVIEW, CaseStatus.INFORMATION_REQUIRED, CaseStatus.APPROVED]):
        with col:
            metric_card(label, sum(c['status'] == status.value for c in cases), "Current cases")
    if not cases:
        empty_state("No cases", "Submit a request to begin.")
        return
    scope = st.selectbox("Queue scope", ["Active cases", "All cases", "Pending Review", "Information Required", "Approved", "Submitted", "Failed", "Processing"])
    visible = [c for c in cases if scope == "All cases" or (scope == "Active cases" and c['status'] in ACTIVE) or c['status'] == scope]
    if not visible:
        empty_state("Queue is empty", "Choose another queue scope to inspect other cases.")
        return
    ids = [c['id'] for c in visible]
    labels = {c['id']: f"{c['reference']} | {c['subject']} | {c['status']}" for c in visible}
    preferred = st.session_state.get('selected_case_id')
    cid = st.selectbox("Select case", ids, index=ids.index(preferred) if preferred in ids else 0, format_func=lambda x: labels[x])
    st.session_state.selected_case_id = cid
    case = db.get_case(cid)
    if case is None:
        st.error("Case no longer exists.")
        return
    # Keep the exact displayed version across form submissions and reruns.
    snapshot = st.session_state.get('review_snapshot')
    if snapshot is None or snapshot['id'] != cid:
        snapshot = dict(case)
        st.session_state.review_snapshot = snapshot
    if snapshot['updated_at'] != case['updated_at']:
        st.warning("Case changed since you opened it. Refresh before making any decision.")
        if st.button("Refresh case"):
            st.session_state.pop('review_snapshot', None)
            st.rerun()
        return
    case = snapshot
    st.subheader("Selected request")
    st.text(case['subject'])
    st.text(f"{case['reference']} | {case['status']}")
    st.text(f"Assigned department: {case['assigned_department'] or 'Not assigned'}")
    with st.expander("Original request and additional information", expanded=True):
        st.text(case['description'])
        for update in db.get_case_updates(cid):
            st.text(f"{update['submitted_by']} | {update['created_at']}")
            st.text(update['information'])
    analysis = db.get_analysis(cid)
    if analysis:
        with st.expander("AI assessment", expanded=True):
            if case['status'] in {CaseStatus.SUBMITTED.value, CaseStatus.FAILED.value, CaseStatus.PROCESSING.value}:
                st.warning("Historical assessment; not valid for approval.")
            render_analysis(analysis)
    with st.container(border=True):
        st.subheader("Workflow action")
        if case['status'] == CaseStatus.PENDING_REVIEW.value:
            if analysis is None:
                st.error("Analysis missing. Review unavailable.")
            else:
                decision_form(case, analysis)
        else:
            other_actions(case)
    with st.expander("Audit trail"):
        render_audit_trail(cid)
