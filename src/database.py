import json
import sqlite3

from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from pathlib import Path
from uuid import uuid4

from src.config import settings

from src.models import (
    RequestInput,
    CaseStatus,
    HumanReview,
    ReviewAction,
    AdditionalInformation, VerificationEvidence, MANAGER_VERIFICATION, RequestCategory
)

from src.recommendation_engine import CaseAnalysis
class WorkflowStateError(Exception):
    """Raised when an invalid case transition is attempted."""
class Database:

    def __init__(self, db_path=None):
        self.db_path = Path(
            db_path or settings.database_path
        )

        self.db_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

    @staticmethod
    def timestamp():
        return datetime.now(timezone.utc).isoformat()

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(
            self.db_path,
            timeout=10
        )

        connection.row_factory = sqlite3.Row

        try:
            connection.execute(
                "PRAGMA foreign_keys = ON"
            )

            yield connection
            connection.commit()

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

    def initialize(self):
        with self.connect() as connection:

            connection.executescript("""
                CREATE TABLE IF NOT EXISTS cases (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    reference TEXT NOT NULL UNIQUE,
                    employee_name TEXT NOT NULL,
                    department TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    description TEXT NOT NULL,
                    document_name TEXT,
                    category TEXT,
                    priority TEXT,
                    status TEXT NOT NULL,
                    assigned_department TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS ai_analyses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    case_id INTEGER NOT NULL UNIQUE,
                    analysis_json TEXT NOT NULL,
                    model_name TEXT NOT NULL,
                    processing_time REAL NOT NULL,
                    created_at TEXT NOT NULL,

                    FOREIGN KEY (case_id)
                        REFERENCES cases(id)
                );

                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    case_id INTEGER NOT NULL,
                    action TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    details TEXT,
                    created_at TEXT NOT NULL,

                    FOREIGN KEY (case_id)
                        REFERENCES cases(id)
                );
                                CREATE TABLE IF NOT EXISTS analysis_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    case_id INTEGER NOT NULL,
                    analysis_json TEXT NOT NULL,
                    model_name TEXT NOT NULL,
                    processing_time REAL NOT NULL,
                    created_at TEXT NOT NULL,
                    archived_at TEXT NOT NULL,

                    FOREIGN KEY (case_id)
                        REFERENCES cases(id)
                );

                CREATE TABLE IF NOT EXISTS case_updates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    case_id INTEGER NOT NULL,
                    submitted_by TEXT NOT NULL,
                    information TEXT NOT NULL,
                    created_at TEXT NOT NULL,

                    FOREIGN KEY (case_id)
                        REFERENCES cases(id)
                );

                CREATE TABLE IF NOT EXISTS human_verifications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    case_id INTEGER NOT NULL REFERENCES cases(id),
                    analysis_created_at TEXT NOT NULL,
                    requirement TEXT NOT NULL,
                    reviewer_name TEXT NOT NULL,
                    evidence_reference TEXT NOT NULL,
                    justification TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_verifications_case ON human_verifications(case_id);
                CREATE INDEX IF NOT EXISTS idx_history_case
                    ON analysis_history(case_id);

                CREATE INDEX IF NOT EXISTS idx_updates_case
                    ON case_updates(case_id);

                CREATE INDEX IF NOT EXISTS idx_cases_status
                    ON cases(status);

                CREATE INDEX IF NOT EXISTS idx_cases_category
                    ON cases(category);

                CREATE INDEX IF NOT EXISTS idx_audit_case
                    ON audit_logs(case_id);
            """)

            connection.execute("BEGIN IMMEDIATE")
            columns = {r["name"] for r in connection.execute("PRAGMA table_info(cases)")}
            if "attempt_id" not in columns:
                connection.execute("ALTER TABLE cases ADD COLUMN attempt_id TEXT")

    def create_case(self, request: RequestInput):
        reference = (
            f"CD-{datetime.now(timezone.utc):%Y%m%d}-"
            f"{uuid4().hex[:12].upper()}"
        )

        timestamp = self.timestamp()

        with self.connect() as connection:

            cursor = connection.execute("""
                INSERT INTO cases (
                    reference,
                    employee_name,
                    department,
                    subject,
                    description,
                    document_name,
                    status,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                reference,
                request.employee_name,
                request.department,
                request.subject,
                request.description,
                request.document_name,
                CaseStatus.SUBMITTED.value,
                timestamp,
                timestamp
            ))

            case_id = cursor.lastrowid

            connection.execute("""
                INSERT INTO audit_logs (
                    case_id,
                    action,
                    actor,
                    details,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                case_id,
                "CASE_CREATED",
                request.employee_name,
                json.dumps({
                    "reference": reference,
                    "status": CaseStatus.SUBMITTED.value
                }),
                timestamp
            ))

        return self.get_case(case_id)

    def get_case(self, case_id: int):
        with self.connect() as connection:

            row = connection.execute("""
                SELECT *
                FROM cases
                WHERE id = ?
            """, (case_id,)).fetchone()

        return dict(row) if row else None

    def list_cases(self, status=None):
        query = "SELECT * FROM cases"
        parameters = []

        if status is not None:
            query += " WHERE status = ?"

            parameters.append(
                CaseStatus(status).value
            )

        query += " ORDER BY created_at DESC, id DESC"

        with self.connect() as connection:

            rows = connection.execute(
                query,
                parameters
            ).fetchall()

        return [dict(row) for row in rows]

    def get_audit_logs(self, case_id: int):
        with self.connect() as connection:

            rows = connection.execute("""
                SELECT *
                FROM audit_logs
                WHERE case_id = ?
                ORDER BY id ASC
            """, (case_id,)).fetchall()

        return [dict(row) for row in rows]

    def transition_case(
        self,
        case_id: int,
        expected_status: CaseStatus,
        new_status: CaseStatus,
        actor: str,
        action: str,
        details=None,
        attempt_id=None
    ):

        allowed_transitions = {
            CaseStatus.SUBMITTED: {
                CaseStatus.PROCESSING
            },
            CaseStatus.FAILED: {
                CaseStatus.PROCESSING
            },
            CaseStatus.PROCESSING: {
                CaseStatus.FAILED
            },
            CaseStatus.APPROVED: {
                CaseStatus.COMPLETED
            }
        }

        expected_status = CaseStatus(expected_status)
        new_status = CaseStatus(new_status)

        if new_status not in allowed_transitions.get(
            expected_status, set()
        ):
            raise WorkflowStateError(
                "Invalid workflow transition."
            )

        timestamp = self.timestamp()

        with self.connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
            if expected_status == CaseStatus.PROCESSING and (
                current is None or not attempt_id or current["attempt_id"] != attempt_id
            ):
                raise WorkflowStateError("Processing attempt is no longer active.")
            next_attempt = uuid4().hex if new_status == CaseStatus.PROCESSING else None

            cursor = connection.execute("""
                UPDATE cases
                SET status = ?,
                    attempt_id = ?,
                    updated_at = ?
                WHERE id = ?
                  AND status = ?
            """, (
                new_status.value,
                next_attempt,
                timestamp,
                case_id,
                expected_status.value
            ))

            if cursor.rowcount != 1:
                raise WorkflowStateError(
                    "Case does not exist or its "
                    "status has changed."
                )

            connection.execute("""
                INSERT INTO audit_logs (
                    case_id,
                    action,
                    actor,
                    details,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                case_id,
                action,
                actor,
                json.dumps({
                    "previous_status": expected_status.value,
                    "new_status": new_status.value,
                    "details": details or {}
                }),
                timestamp
            ))

            return dict(connection.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone())

    def save_analysis(
        self,
        case_id: int,
        analysis: CaseAnalysis,
        attempt_id: str
    ):

        timestamp = self.timestamp()

        with self.connect() as connection:

            cursor = connection.execute("""
                UPDATE cases
                SET category = ?,
                    priority = ?,
                    assigned_department = ?,
                    attempt_id = NULL,
                    status = ?,
                    updated_at = ?
                WHERE id = ?
                  AND status = ? AND attempt_id = ?
            """, (
                analysis.category.value,
                analysis.recommendation.priority,
                analysis.assigned_department,
                CaseStatus.PENDING_REVIEW.value,
                timestamp,
                case_id,
                CaseStatus.PROCESSING.value,
                attempt_id
            ))

            if cursor.rowcount != 1:
                raise WorkflowStateError(
                    "Only processing cases can "
                    "receive AI analysis."
                )

            connection.execute("""
                INSERT INTO analysis_history (
                    case_id,
                    analysis_json,
                    model_name,
                    processing_time,
                    created_at,
                    archived_at
                )
                SELECT
                    case_id,
                    analysis_json,
                    model_name,
                    processing_time,
                    created_at,
                    ?
                FROM ai_analyses
                WHERE case_id = ?
            """, (
                timestamp,
                case_id
            ))

            connection.execute("""
                DELETE FROM ai_analyses
                WHERE case_id = ?
            """, (case_id,))

            connection.execute("""
                INSERT INTO ai_analyses (
                    case_id,
                    analysis_json,
                    model_name,
                    processing_time,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                case_id,
                analysis.model_dump_json(),
                analysis.model_name,
                analysis.processing_time,
                timestamp
            ))

            connection.execute("""
                INSERT INTO audit_logs (
                    case_id,
                    action,
                    actor,
                    details,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                case_id,
                "AI_ANALYSIS_COMPLETED",
                "ClearDesk AI",
                json.dumps({
                    "category": analysis.category.value,
                    "priority": analysis.recommendation.priority,
                    "assigned_department": analysis.assigned_department,
                    "human_review_required": True,
                    "model": analysis.model_name,
                    "processing_time": analysis.processing_time
                }),
                timestamp
            ))

        return self.get_case(case_id)

    def get_analysis(self, case_id: int):

        with self.connect() as connection:

            row = connection.execute("""
                SELECT analysis_json
                FROM ai_analyses
                WHERE case_id = ?
            """, (case_id,)).fetchone()

        if row is None:
            return None

        return CaseAnalysis.model_validate_json(
            row["analysis_json"]
        )

    def apply_review(
        self,
        case_id: int,
        review: HumanReview,
        expected_version: str | None = None,
        verification: VerificationEvidence | None = None
    ):

        status_mapping = {
            ReviewAction.APPROVE:
                CaseStatus.APPROVED,

            ReviewAction.REJECT:
                CaseStatus.REJECTED,

            ReviewAction.REQUEST_INFORMATION:
                CaseStatus.INFORMATION_REQUIRED,

            ReviewAction.REASSIGN:
                CaseStatus.PENDING_REVIEW
        }

        new_status = status_mapping[review.action]

        timestamp = self.timestamp()

        with self.connect() as connection:

            connection.execute("BEGIN IMMEDIATE")

            case = connection.execute("""
                SELECT *
                FROM cases
                WHERE id = ?
            """, (case_id,)).fetchone()

            if case is None:
                raise WorkflowStateError(
                    "Case does not exist."
                )

            if case["status"] != CaseStatus.PENDING_REVIEW.value:
                raise WorkflowStateError(
                    "Only pending review cases "
                    "can receive a review decision."
                )

            if expected_version is not None and case["updated_at"] != expected_version:
                raise WorkflowStateError("Case changed. Refresh before reviewing.")

            analysis_row = connection.execute("""
                SELECT analysis_json, created_at
                FROM ai_analyses
                WHERE case_id = ?
            """, (case_id,)).fetchone()

            if analysis_row is None:
                raise WorkflowStateError(
                    "Case analysis is missing."
                )

            analysis = CaseAnalysis.model_validate_json(
                analysis_row["analysis_json"]
            )

            assigned_department = case["assigned_department"]

            if verification is not None:
                if (review.action != ReviewAction.APPROVE or expected_version is None
                    or not verification.simulated
                    or analysis.category != RequestCategory.ACCESS_MANAGEMENT
                    or analysis.recommendation.missing_information != [MANAGER_VERIFICATION]):
                    raise WorkflowStateError("Verification is not applicable to this decision.")

            if review.action == ReviewAction.APPROVE:

                if analysis.recommendation.missing_information and verification is None:
                    raise WorkflowStateError(
                        "Resolve missing information "
                        "before approving this case."
                    )

                previous = connection.execute(
                    "SELECT analysis_json FROM analysis_history WHERE case_id = ?",
                    (case_id,)
                ).fetchall()
                if analysis.suspicious_instructions or any(
                    CaseAnalysis.model_validate_json(row["analysis_json"]).suspicious_instructions
                    for row in previous
                ):
                    raise WorkflowStateError(
                        "Suspicious requests require "
                        "specialist investigation."
                    )

            if verification is not None:
                connection.execute("""
                    INSERT INTO human_verifications
                    (case_id, analysis_created_at, requirement, reviewer_name,
                     evidence_reference, justification, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (case_id, analysis_row["created_at"], MANAGER_VERIFICATION,
                      review.reviewer_name, verification.evidence_reference,
                      verification.justification, timestamp))
                connection.execute("""
                    INSERT INTO audit_logs (case_id, action, actor, details, created_at)
                    VALUES (?, ?, ?, ?, ?)
                """, (case_id, "HUMAN_VERIFICATION_RECORDED", review.reviewer_name,
                      json.dumps({"requirement": MANAGER_VERIFICATION,
                                  "analysis_created_at": analysis_row["created_at"],
                                  "evidence_reference": verification.evidence_reference,
                                  "justification": verification.justification,
                                  "simulated": True}), timestamp))

            if review.action == ReviewAction.REASSIGN:

                valid_departments = {
                    "IT Service Desk",
                    "Identity and Access Management",
                    "Finance Operations",
                    "Human Resources",
                    "Risk and Compliance",
                    "Business Operations",
                    "General Service Desk"
                }

                target = (
                    review.assigned_department or ""
                ).strip()

                if target not in valid_departments:
                    raise WorkflowStateError(
                        "Select a valid department."
                    )

                if target == assigned_department:
                    raise WorkflowStateError(
                        "Case is already assigned "
                        "to this department."
                    )

                assigned_department = target

            connection.execute("""
                UPDATE cases
                SET status = ?,
                    assigned_department = ?,
                    updated_at = ?
                WHERE id = ?
            """, (
                new_status.value,
                assigned_department,
                timestamp,
                case_id
            ))

            connection.execute("""
                INSERT INTO audit_logs (
                    case_id,
                    action,
                    actor,
                    details,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                case_id,
                "HUMAN_" + review.action.name,
                review.reviewer_name,
                json.dumps({
                    "comments": review.comments,
                    "previous_status": case["status"],
                    "new_status": new_status.value,
                    "previous_department": case["assigned_department"],
                    "assigned_department": assigned_department
                }),
                timestamp
            ))

        return self.get_case(case_id)

    def add_information(
        self,
        case_id: int,
        update: AdditionalInformation
    ):

        timestamp = self.timestamp()

        with self.connect() as connection:

            connection.execute("BEGIN IMMEDIATE")

            case = connection.execute("""
                SELECT *
                FROM cases
                WHERE id = ?
            """, (case_id,)).fetchone()

            if case is None:
                raise WorkflowStateError(
                    "Case does not exist."
                )

            if case["status"] != (
                CaseStatus.INFORMATION_REQUIRED.value
            ):
                raise WorkflowStateError(
                    "Additional information can only "
                    "be submitted when requested."
                )

            updates = [dict(row) for row in connection.execute(
                "SELECT * FROM case_updates WHERE case_id = ? ORDER BY id", (case_id,)
            )]
            updates.append({"submitted_by": update.submitted_by,
                            "created_at": timestamp, "information": update.information})
            self.combined_description(case["description"], updates)

            cursor = connection.execute("""
                INSERT INTO case_updates (
                    case_id,
                    submitted_by,
                    information,
                    created_at
                )
                VALUES (?, ?, ?, ?)
            """, (
                case_id,
                update.submitted_by,
                update.information,
                timestamp
            ))

            update_id = cursor.lastrowid

            connection.execute("""
                UPDATE cases
                SET status = ?,
                    updated_at = ?
                WHERE id = ?
            """, (
                CaseStatus.SUBMITTED.value,
                timestamp,
                case_id
            ))

            connection.execute("""
                INSERT INTO audit_logs (
                    case_id,
                    action,
                    actor,
                    details,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                case_id,
                "ADDITIONAL_INFORMATION_SUBMITTED",
                update.submitted_by,
                json.dumps({
                    "update_id": update_id,
                    "previous_status": case["status"],
                    "new_status": (
                        CaseStatus.SUBMITTED.value
                    )
                }),
                timestamp
            ))

        return self.get_case(case_id)

    @staticmethod
    def combined_description(description, updates):
        sections = [description]
        if updates:
            sections.append("\n--- Additional information ---")
            for update in updates:
                sections.append(
                    f"Submitted by: {update['submitted_by']}\n"
                    f"Submitted at: {update['created_at']}\n"
                    f"Information: {update['information']}"
                )
        result = "\n\n".join(sections)
        if len(result) > 30000:
            raise WorkflowStateError("Combined request exceeds 30,000 characters.")
        return result

    def get_case_updates(self, case_id: int):

        with self.connect() as connection:

            rows = connection.execute("""
                SELECT *
                FROM case_updates
                WHERE case_id = ?
                ORDER BY id ASC
            """, (case_id,)).fetchall()

        return [dict(row) for row in rows]

    def get_analysis_history(self, case_id: int):

        with self.connect() as connection:

            rows = connection.execute("""
                SELECT *
                FROM analysis_history
                WHERE case_id = ?
                ORDER BY id ASC
            """, (case_id,)).fetchall()

        return [dict(row) for row in rows]

    def recover_interrupted_case(
        self,
        case_id: int,
        reviewer_name: str
    ):

        reviewer_name = reviewer_name.strip()

        if not 2 <= len(reviewer_name) <= 100:
            raise ValueError(
                "A valid reviewer name is required."
            )

        now = datetime.now(timezone.utc)

        cutoff = (
            now - timedelta(minutes=15)
        ).isoformat()

        timestamp = now.isoformat()

        with self.connect() as connection:

            cursor = connection.execute("""
                UPDATE cases
                SET status = ?,
                    attempt_id = NULL,
                    updated_at = ?
                WHERE id = ?
                  AND status = ?
                  AND updated_at <= ?
            """, (
                CaseStatus.FAILED.value,
                timestamp,
                case_id,
                CaseStatus.PROCESSING.value,
                cutoff
            ))

            if cursor.rowcount != 1:
                raise WorkflowStateError(
                    "Case is not eligible for recovery. "
                    "Only cases stuck in processing "
                    "for at least 15 minutes can "
                    "be recovered."
                )

            connection.execute("""
                INSERT INTO audit_logs (
                    case_id,
                    action,
                    actor,
                    details,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                case_id,
                "INTERRUPTED_PROCESSING_RECOVERED",
                reviewer_name,
                json.dumps({
                    "previous_status": (
                        CaseStatus.PROCESSING.value
                    ),
                    "new_status": (
                        CaseStatus.FAILED.value
                    ),
                    "reason": (
                        "Potentially interrupted "
                        "processing recovered manually."
                    )
                }),
                timestamp
            ))

        return self.get_case(case_id)
db = Database()