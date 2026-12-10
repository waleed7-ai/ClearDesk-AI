import logging

from src.database import (
    Database,
    WorkflowStateError,
    db
)

from src.models import (
    RequestInput,
    CaseStatus,
    HumanReview,
    AdditionalInformation, VerificationEvidence
)

from src.recommendation_engine import (
    RecommendationEngine,
    recommendation_engine
)


logger = logging.getLogger(__name__)


class WorkflowProcessingError(Exception):
    """Raised when case processing fails."""


class WorkflowEngine:

    def __init__(
        self,
        database=None,
        analyser=None
    ):

        self.database = database or Database()

        self.analyser = (
            analyser or RecommendationEngine()
        )

    def submit_request(
        self,
        request: RequestInput
    ):

        return self.database.create_case(request)

    def process_case(self, case_id: int):

        case = self.database.get_case(case_id)

        if case is None:
            raise WorkflowStateError(
                "Case does not exist."
            )

        current_status = CaseStatus(case["status"])

        if current_status not in {
            CaseStatus.SUBMITTED,
            CaseStatus.FAILED
        }:
            raise WorkflowStateError(
                "This case cannot be processed "
                "in its current status."
            )

        started = self.database.transition_case(
            case_id=case_id,
            expected_status=current_status,
            new_status=CaseStatus.PROCESSING,
            actor="ClearDesk AI",
            action="AI_PROCESSING_STARTED"
        )

        attempt_id = started["attempt_id"]

        try:

            updates = self.database.get_case_updates(
                case_id
            )

            description = self.database.combined_description(
                case["description"], updates
            )

            request = RequestInput(
                employee_name=case["employee_name"],
                department=case["department"],
                subject=case["subject"],
                description=description,
                document_name=case["document_name"]
            )

            analysis = self.analyser.analyse(
                request
            )

            return self.database.save_analysis(
                case_id,
                analysis,
                attempt_id
            )

        except Exception as error:

            logger.error(
                "AI processing failed for case %s (%s).",
                case_id,
                type(error).__name__
            )

            try:
                self.database.transition_case(
                    case_id=case_id,
                    expected_status=CaseStatus.PROCESSING,
                    new_status=CaseStatus.FAILED,
                    actor="ClearDesk AI",
                    action="AI_PROCESSING_FAILED",
                    attempt_id=attempt_id,
                    details={
                        "error_type": type(error).__name__
                    }
                )
            except WorkflowStateError as stale:
                raise WorkflowStateError("Processing attempt is no longer active.") from stale

            raise WorkflowProcessingError(
                "AI analysis could not be completed. "
                "The case has been retained and "
                "can be retried."
            ) from error

    def review_case(
        self,
        case_id: int,
        review: HumanReview,
        expected_version: str | None = None,
        verification: VerificationEvidence | None = None
    ):

        return self.database.apply_review(
            case_id,
            review,
            expected_version, verification
        )
    def submit_additional_information(
        self,
        case_id: int,
        update: AdditionalInformation
    ):

        return self.database.add_information(
            case_id,
            update
        )
    def recover_case(
        self,
        case_id: int,
        reviewer_name: str
    ):

        return self.database.recover_interrupted_case(
            case_id,
            reviewer_name
        )

    def complete_case(
        self,
        case_id: int,
        reviewer_name: str
    ):

        reviewer_name = reviewer_name.strip()

        if len(reviewer_name) < 2:
            raise ValueError(
                "A valid reviewer name is required."
            )

        return self.database.transition_case(
            case_id=case_id,
            expected_status=CaseStatus.APPROVED,
            new_status=CaseStatus.COMPLETED,
            actor=reviewer_name,
            action="CASE_COMPLETED",
            details={
                "execution_type": "internal_case_closure",
                "external_action_executed": False
            }
        )


workflow_engine = WorkflowEngine(
    database=db,
    analyser=recommendation_engine
)