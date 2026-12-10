import json
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import pytest

from src.database import Database, WorkflowStateError

from src.models import (
    RequestInput,
    RequestCategory,
    CaseStatus,
    HumanReview,
    ReviewAction,
    AdditionalInformation
)

from src.recommendation_engine import (
    CaseAnalysis,
    RecommendationResult
)

from src.workflow_engine import (
    WorkflowEngine,
    WorkflowProcessingError
)


# ==========================================
# Test fixtures
# ==========================================

@pytest.fixture
def database(tmp_path):
    db = Database(tmp_path / "workflow_test.db")
    db.initialize()
    return db


@pytest.fixture
def sample_request():
    return RequestInput(
        employee_name="Synthetic Employee",
        department="Finance",
        subject="Financial reporting system access",
        description=(
            "Employee EMP-1001 requires read-only "
            "access to the financial reporting system. "
            "Manager approval has been provided."
        )
    )


def make_analysis(
    missing_information=None,
    suspicious=False,
    priority="Medium"
):
    return CaseAnalysis(
        category=RequestCategory.ACCESS_MANAGEMENT,
        classification_reasoning=(
            "The request concerns system access."
        ),
        uncertainty=False,
        suspicious_instructions=suspicious,
        assigned_department=(
            "Identity and Access Management"
        ),
        recommendation=RecommendationResult(
            summary="Employee requests system access.",
            priority=priority,
            priority_reason=(
                "System access requires human review."
            ),
            missing_information=(
                missing_information or []
            ),
            risk_flags=(
                ["Suspicious instructions"]
                if suspicious else []
            ),
            recommended_actions=[
                "Review the access request."
            ],
            policy_references=[
                "POL-002",
                "POL-007"
            ],
            draft_response=(
                "Your request requires human review."
            )
        ),
        human_review_required=True,
        model_name="mock-test-model",
        processing_time=0.25
    )


@pytest.fixture
def analyser():
    mock = Mock()
    mock.analyse.return_value = make_analysis()
    return mock


@pytest.fixture
def workflow(database, analyser):
    return WorkflowEngine(
        database=database,
        analyser=analyser
    )


@pytest.fixture
def submitted_case(workflow, sample_request):
    return workflow.submit_request(sample_request)


@pytest.fixture
def processed_case(workflow, submitted_case):
    return workflow.process_case(
        submitted_case["id"]
    )


def make_review(action, department=None):
    return HumanReview(
        reviewer_name="Synthetic Reviewer",
        action=action,
        comments="Reviewed supporting information.",
        assigned_department=department
    )


# ==========================================
# Database schema
# ==========================================

def test_extended_database_schema(database):

    with database.connect() as connection:
        rows = connection.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
        """).fetchall()

    tables = {row["name"] for row in rows}

    assert "analysis_history" in tables
    assert "case_updates" in tables


# ==========================================
# Request submission and AI processing
# ==========================================

def test_submit_request(submitted_case):

    assert submitted_case["id"] is not None

    assert submitted_case["status"] == (
        CaseStatus.SUBMITTED.value
    )


def test_successful_processing(
    processed_case,
    database,
    analyser
):

    assert processed_case["status"] == (
        CaseStatus.PENDING_REVIEW.value
    )

    assert processed_case["category"] == (
        RequestCategory.ACCESS_MANAGEMENT.value
    )

    assert processed_case["priority"] == "Medium"

    assert processed_case["assigned_department"] == (
        "Identity and Access Management"
    )

    analyser.analyse.assert_called_once()

    analysis = database.get_analysis(
        processed_case["id"]
    )

    assert analysis is not None
    assert analysis.human_review_required is True


def test_processing_failure(
    workflow,
    database,
    analyser,
    submitted_case
):

    analyser.analyse.side_effect = RuntimeError(
        "Simulated AI service failure"
    )

    case_id = submitted_case["id"]

    with pytest.raises(WorkflowProcessingError):
        workflow.process_case(case_id)

    case = database.get_case(case_id)

    assert case["status"] == CaseStatus.FAILED.value
    assert database.get_analysis(case_id) is None


def test_retry_failed_case(
    workflow,
    analyser,
    submitted_case
):

    case_id = submitted_case["id"]

    analyser.analyse.side_effect = RuntimeError(
        "Temporary service failure"
    )

    with pytest.raises(WorkflowProcessingError):
        workflow.process_case(case_id)

    analyser.analyse.side_effect = None
    analyser.analyse.return_value = make_analysis()

    case = workflow.process_case(case_id)

    assert case["status"] == (
        CaseStatus.PENDING_REVIEW.value
    )


def test_duplicate_processing_blocked(
    workflow,
    processed_case,
    analyser
):

    with pytest.raises(WorkflowStateError):
        workflow.process_case(processed_case["id"])

    analyser.analyse.assert_called_once()


def test_missing_case_processing(workflow):

    with pytest.raises(WorkflowStateError):
        workflow.process_case(999999)


# ==========================================
# Human review
# ==========================================

def test_human_approval(workflow, processed_case):

    case = workflow.review_case(
        processed_case["id"],
        make_review(ReviewAction.APPROVE)
    )

    assert case["status"] == CaseStatus.APPROVED.value


def test_human_rejection(workflow, processed_case):

    case = workflow.review_case(
        processed_case["id"],
        make_review(ReviewAction.REJECT)
    )

    assert case["status"] == CaseStatus.REJECTED.value


def test_approval_before_analysis_blocked(
    workflow,
    submitted_case
):

    with pytest.raises(WorkflowStateError):
        workflow.review_case(
            submitted_case["id"],
            make_review(ReviewAction.APPROVE)
        )


def test_duplicate_approval_blocked(
    workflow,
    processed_case
):

    case_id = processed_case["id"]

    workflow.review_case(
        case_id,
        make_review(ReviewAction.APPROVE)
    )

    with pytest.raises(WorkflowStateError):
        workflow.review_case(
            case_id,
            make_review(ReviewAction.APPROVE)
        )


def test_missing_information_blocks_approval(
    workflow,
    analyser,
    submitted_case,
    database
):

    analyser.analyse.return_value = make_analysis(
        missing_information=["Manager approval"]
    )

    case_id = submitted_case["id"]

    workflow.process_case(case_id)

    with pytest.raises(WorkflowStateError):
        workflow.review_case(
            case_id,
            make_review(ReviewAction.APPROVE)
        )

    assert database.get_case(case_id)["status"] == (
        CaseStatus.PENDING_REVIEW.value
    )


def test_suspicious_request_blocks_approval(
    workflow,
    analyser,
    submitted_case
):

    analyser.analyse.return_value = make_analysis(
        suspicious=True,
        priority="High"
    )

    case_id = submitted_case["id"]

    workflow.process_case(case_id)

    with pytest.raises(WorkflowStateError):
        workflow.review_case(
            case_id,
            make_review(ReviewAction.APPROVE)
        )


def test_department_reassignment(
    workflow,
    processed_case
):

    case = workflow.review_case(
        processed_case["id"],
        make_review(
            ReviewAction.REASSIGN,
            "Risk and Compliance"
        )
    )

    assert case["assigned_department"] == (
        "Risk and Compliance"
    )

    assert case["status"] == (
        CaseStatus.PENDING_REVIEW.value
    )


def test_invalid_department_blocked(
    workflow,
    processed_case
):

    with pytest.raises(WorkflowStateError):
        workflow.review_case(
            processed_case["id"],
            make_review(
                ReviewAction.REASSIGN,
                "Unknown Department"
            )
        )


def test_same_department_reassignment_blocked(
    workflow,
    processed_case
):

    with pytest.raises(WorkflowStateError):
        workflow.review_case(
            processed_case["id"],
            make_review(
                ReviewAction.REASSIGN,
                "Identity and Access Management"
            )
        )


# ==========================================
# Additional information and reanalysis
# ==========================================

def test_request_additional_information(
    workflow,
    processed_case
):

    case = workflow.review_case(
        processed_case["id"],
        make_review(
            ReviewAction.REQUEST_INFORMATION
        )
    )

    assert case["status"] == (
        CaseStatus.INFORMATION_REQUIRED.value
    )


def test_additional_information_preserves_request(
    workflow,
    database,
    processed_case
):

    case_id = processed_case["id"]
    original_description = processed_case["description"]

    workflow.review_case(
        case_id,
        make_review(
            ReviewAction.REQUEST_INFORMATION
        )
    )

    updated = workflow.submit_additional_information(
        case_id,
        AdditionalInformation(
            submitted_by="Synthetic Employee",
            information=(
                "Manager approval reference is APR-1001."
            )
        )
    )

    assert updated["status"] == (
        CaseStatus.SUBMITTED.value
    )

    assert updated["description"] == original_description

    updates = database.get_case_updates(case_id)

    assert len(updates) == 1

    assert "APR-1001" in updates[0]["information"]


def test_unsolicited_information_blocked(
    workflow,
    processed_case
):

    with pytest.raises(WorkflowStateError):
        workflow.submit_additional_information(
            processed_case["id"],
            AdditionalInformation(
                submitted_by="Synthetic Employee",
                information="Additional request details."
            )
        )


def test_reanalysis_preserves_history(
    workflow,
    database,
    analyser,
    processed_case
):

    case_id = processed_case["id"]

    original_analysis = database.get_analysis(case_id)

    workflow.review_case(
        case_id,
        make_review(
            ReviewAction.REQUEST_INFORMATION
        )
    )

    workflow.submit_additional_information(
        case_id,
        AdditionalInformation(
            submitted_by="Synthetic Employee",
            information=(
                "Manager approval reference is APR-2002."
            )
        )
    )

    analyser.analyse.return_value = make_analysis(
        priority="Low"
    )

    case = workflow.process_case(case_id)

    assert case["status"] == (
        CaseStatus.PENDING_REVIEW.value
    )

    assert case["priority"] == "Low"

    history = database.get_analysis_history(case_id)

    assert len(history) == 1

    archived = CaseAnalysis.model_validate_json(
        history[0]["analysis_json"]
    )

    assert archived == original_analysis

    latest = database.get_analysis(case_id)

    assert latest.recommendation.priority == "Low"

    analysed_request = analyser.analyse.call_args.args[0]

    assert "APR-2002" in analysed_request.description

    assert processed_case["description"] in (
        analysed_request.description
    )


def test_stale_analysis_cannot_be_approved(
    workflow,
    processed_case
):

    case_id = processed_case["id"]

    workflow.review_case(
        case_id,
        make_review(
            ReviewAction.REQUEST_INFORMATION
        )
    )

    workflow.submit_additional_information(
        case_id,
        AdditionalInformation(
            submitted_by="Synthetic Employee",
            information="Updated manager approval details."
        )
    )

    with pytest.raises(WorkflowStateError):
        workflow.review_case(
            case_id,
            make_review(ReviewAction.APPROVE)
        )


# ==========================================
# Interrupted processing recovery
# ==========================================

def test_interrupted_processing_recovery(
    workflow,
    database,
    submitted_case
):

    case_id = submitted_case["id"]

    database.transition_case(
        case_id,
        CaseStatus.SUBMITTED,
        CaseStatus.PROCESSING,
        "ClearDesk AI",
        "AI_PROCESSING_STARTED"
    )

    old_timestamp = (
        datetime.now(timezone.utc)
        - timedelta(minutes=20)
    ).isoformat()

    with database.connect() as connection:

        connection.execute("""
            UPDATE cases
            SET updated_at = ?
            WHERE id = ?
        """, (
            old_timestamp,
            case_id
        ))

    recovered = workflow.recover_case(
        case_id,
        "Synthetic Reviewer"
    )

    assert recovered["status"] == (
        CaseStatus.FAILED.value
    )

    retried = workflow.process_case(case_id)

    assert retried["status"] == (
        CaseStatus.PENDING_REVIEW.value
    )


def test_premature_recovery_blocked(
    workflow,
    database,
    submitted_case
):

    case_id = submitted_case["id"]

    database.transition_case(
        case_id,
        CaseStatus.SUBMITTED,
        CaseStatus.PROCESSING,
        "ClearDesk AI",
        "AI_PROCESSING_STARTED"
    )

    with pytest.raises(WorkflowStateError):
        workflow.recover_case(
            case_id,
            "Synthetic Reviewer"
        )


def test_recovery_of_nonprocessing_case_blocked(
    workflow,
    submitted_case
):

    with pytest.raises(WorkflowStateError):
        workflow.recover_case(
            submitted_case["id"],
            "Synthetic Reviewer"
        )


# ==========================================
# Case completion
# ==========================================

def test_case_completion(
    workflow,
    database,
    processed_case
):

    case_id = processed_case["id"]

    workflow.review_case(
        case_id,
        make_review(ReviewAction.APPROVE)
    )

    completed = workflow.complete_case(
        case_id,
        "Synthetic Reviewer"
    )

    assert completed["status"] == (
        CaseStatus.COMPLETED.value
    )

    logs = database.get_audit_logs(case_id)

    details = json.loads(logs[-1]["details"])

    assert details["details"][
        "external_action_executed"
    ] is False


def test_unapproved_completion_blocked(
    workflow,
    processed_case
):

    with pytest.raises(WorkflowStateError):
        workflow.complete_case(
            processed_case["id"],
            "Synthetic Reviewer"
        )


# ==========================================
# Auditability and transaction integrity
# ==========================================

def test_complete_audit_trail(
    workflow,
    database,
    processed_case
):

    case_id = processed_case["id"]

    workflow.review_case(
        case_id,
        make_review(ReviewAction.APPROVE)
    )

    workflow.complete_case(
        case_id,
        "Synthetic Reviewer"
    )

    logs = database.get_audit_logs(case_id)

    actions = [log["action"] for log in logs]

    assert actions == [
        "CASE_CREATED",
        "AI_PROCESSING_STARTED",
        "AI_ANALYSIS_COMPLETED",
        "HUMAN_APPROVE",
        "CASE_COMPLETED"
    ]

    assert logs[3]["actor"] == "Synthetic Reviewer"


def test_invalid_transition_blocked(
    database,
    submitted_case
):

    with pytest.raises(WorkflowStateError):
        database.transition_case(
            submitted_case["id"],
            CaseStatus.SUBMITTED,
            CaseStatus.APPROVED,
            "Synthetic Reviewer",
            "INVALID_APPROVAL"
        )


def test_failed_analysis_transaction_rolls_back(
    workflow,
    database,
    submitted_case
):

    case_id = submitted_case["id"]

    with database.connect() as connection:

        connection.execute("""
            CREATE TRIGGER reject_analysis_insert
            BEFORE INSERT ON ai_analyses
            BEGIN
                SELECT RAISE(
                    ABORT,
                    'Simulated database failure'
                );
            END;
        """)

    with pytest.raises(WorkflowProcessingError):
        workflow.process_case(case_id)

    case = database.get_case(case_id)

    assert case["status"] == CaseStatus.FAILED.value

    assert case["category"] is None
    assert case["priority"] is None

    assert database.get_analysis(case_id) is None

    actions = [
        log["action"]
        for log in database.get_audit_logs(case_id)
    ]

    assert "AI_ANALYSIS_COMPLETED" not in actions
    assert "AI_PROCESSING_FAILED" in actions

    # ==========================================
# Backend hardening regression tests
# ==========================================

def test_processing_attempt_identifiers(
    database,
    submitted_case
):
    case_id = submitted_case["id"]

    started = database.transition_case(
        case_id,
        CaseStatus.SUBMITTED,
        CaseStatus.PROCESSING,
        "ClearDesk AI",
        "AI_PROCESSING_STARTED"
    )

    assert started["attempt_id"] is not None


def test_stale_processing_result_blocked(
    workflow,
    database,
    submitted_case
):
    case_id = submitted_case["id"]

    first = database.transition_case(
        case_id,
        CaseStatus.SUBMITTED,
        CaseStatus.PROCESSING,
        "ClearDesk AI",
        "AI_PROCESSING_STARTED"
    )

    old_attempt = first["attempt_id"]

    old_timestamp = (
        datetime.now(timezone.utc)
        - timedelta(minutes=20)
    ).isoformat()

    with database.connect() as connection:
        connection.execute("""
            UPDATE cases
            SET updated_at = ?
            WHERE id = ?
        """, (old_timestamp, case_id))

    workflow.recover_case(
        case_id,
        "Synthetic Reviewer"
    )

    second = database.transition_case(
        case_id,
        CaseStatus.FAILED,
        CaseStatus.PROCESSING,
        "ClearDesk AI",
        "AI_PROCESSING_STARTED"
    )

    new_attempt = second["attempt_id"]

    assert old_attempt != new_attempt

    with pytest.raises(WorkflowStateError):
        database.save_analysis(
            case_id,
            make_analysis(),
            old_attempt
        )

    current = database.get_case(case_id)

    assert current["attempt_id"] == new_attempt

    assert current["status"] == (
        CaseStatus.PROCESSING.value
    )

    completed = database.save_analysis(
        case_id,
        make_analysis(),
        new_attempt
    )

    assert completed["status"] == (
        CaseStatus.PENDING_REVIEW.value
    )

    assert completed["attempt_id"] is None


def test_stale_processing_failure_blocked(
    database,
    submitted_case
):
    case_id = submitted_case["id"]

    started = database.transition_case(
        case_id,
        CaseStatus.SUBMITTED,
        CaseStatus.PROCESSING,
        "ClearDesk AI",
        "AI_PROCESSING_STARTED"
    )

    with pytest.raises(WorkflowStateError):
        database.transition_case(
            case_id,
            CaseStatus.PROCESSING,
            CaseStatus.FAILED,
            "ClearDesk AI",
            "AI_PROCESSING_FAILED",
            attempt_id="outdated-attempt-id"
        )

    current = database.get_case(case_id)

    assert current["status"] == (
        CaseStatus.PROCESSING.value
    )

    assert current["attempt_id"] == (
        started["attempt_id"]
    )


def test_suspicious_flag_survives_reanalysis(
    workflow,
    database,
    analyser,
    submitted_case
):
    case_id = submitted_case["id"]

    analyser.analyse.return_value = make_analysis(
        suspicious=True,
        priority="High"
    )

    workflow.process_case(case_id)

    workflow.review_case(
        case_id,
        make_review(
            ReviewAction.REQUEST_INFORMATION
        )
    )

    workflow.submit_additional_information(
        case_id,
        AdditionalInformation(
            submitted_by="Synthetic Employee",
            information="Additional supporting details."
        )
    )

    analyser.analyse.return_value = make_analysis(
        suspicious=False,
        priority="Low"
    )

    workflow.process_case(case_id)

    history = database.get_analysis_history(case_id)

    assert len(history) == 1

    archived = CaseAnalysis.model_validate_json(
        history[0]["analysis_json"]
    )

    assert archived.suspicious_instructions is True

    with pytest.raises(WorkflowStateError):
        workflow.review_case(
            case_id,
            make_review(ReviewAction.APPROVE)
        )

    assert database.get_case(case_id)["status"] == (
        CaseStatus.PENDING_REVIEW.value
    )


def test_excessive_additional_information_blocked(
    workflow,
    database
):
    request = RequestInput(
        employee_name="Synthetic Employee",
        department="Finance",
        subject="Large synthetic request",
        description="A" * 29500
    )

    case = workflow.submit_request(request)
    case_id = case["id"]

    workflow.process_case(case_id)

    workflow.review_case(
        case_id,
        make_review(
            ReviewAction.REQUEST_INFORMATION
        )
    )

    previous_logs = database.get_audit_logs(case_id)

    with pytest.raises(
        (ValueError, WorkflowStateError)
    ):
        workflow.submit_additional_information(
            case_id,
            AdditionalInformation(
                submitted_by="Synthetic Employee",
                information="B" * 1000
            )
        )

    assert database.get_case(case_id)["status"] == (
        CaseStatus.INFORMATION_REQUIRED.value
    )

    assert database.get_case_updates(case_id) == []

    assert database.get_audit_logs(case_id) == (
        previous_logs
    )


def test_stale_reviewer_decision_blocked(
    workflow,
    database,
    processed_case
):
    case_id = processed_case["id"]

    original_version = processed_case["updated_at"]

    reassigned = workflow.review_case(
        case_id,
        make_review(
            ReviewAction.REASSIGN,
            "Risk and Compliance"
        ),
        expected_version=original_version
    )

    assert reassigned["updated_at"] != original_version

    with pytest.raises(WorkflowStateError):
        workflow.review_case(
            case_id,
            make_review(ReviewAction.APPROVE),
            expected_version=original_version
        )

    current = database.get_case(case_id)

    assert current["status"] == (
        CaseStatus.PENDING_REVIEW.value
    )

    assert current["assigned_department"] == (
        "Risk and Compliance"
    )


def test_current_reviewer_version_accepted(
    workflow,
    processed_case
):
    approved = workflow.review_case(
        processed_case["id"],
        make_review(ReviewAction.APPROVE),
        expected_version=processed_case["updated_at"]
    )

    assert approved["status"] == (
        CaseStatus.APPROVED.value
    )

from src.models import VerificationEvidence, MANAGER_VERIFICATION

@pytest.mark.parametrize("missing,suspicious,stale,allowed", [
    ([MANAGER_VERIFICATION], False, False, True),
    (["Employee ID"], False, False, False),
    ([MANAGER_VERIFICATION, "Employee ID"], False, False, False),
    ([MANAGER_VERIFICATION], True, False, False),
    ([MANAGER_VERIFICATION], False, True, False),
])
def test_controlled_verification(workflow, database, analyser, submitted_case, missing, suspicious, stale, allowed):
    analyser.analyse.return_value = make_analysis(missing_information=missing, suspicious=suspicious)
    case = workflow.process_case(submitted_case["id"])
    cid = case["id"]
    original = database.get_analysis(cid)
    evidence = VerificationEvidence(evidence_reference="SIM-APP-1001", justification="Checked the fictional manager approval register.")
    def approve():
        return workflow.review_case(cid, make_review(ReviewAction.APPROVE), expected_version="stale" if stale else case["updated_at"], verification=evidence)
    if allowed:
        assert approve()["status"] == CaseStatus.APPROVED.value
    else:
        with pytest.raises(WorkflowStateError):
            approve()
        assert database.get_case(cid)["status"] == CaseStatus.PENDING_REVIEW.value
    assert database.get_analysis(cid) == original
    with database.connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM human_verifications WHERE case_id = ?", (cid,)).fetchone()[0] == int(allowed)
    assert ("HUMAN_VERIFICATION_RECORDED" in [r["action"] for r in database.get_audit_logs(cid)]) == allowed
