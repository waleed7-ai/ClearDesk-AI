import json
import sqlite3

from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from src.config import settings
from src.models import RequestInput, CaseStatus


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

                CREATE INDEX IF NOT EXISTS idx_cases_status
                    ON cases(status);

                CREATE INDEX IF NOT EXISTS idx_cases_category
                    ON cases(category);

                CREATE INDEX IF NOT EXISTS idx_audit_case
                    ON audit_logs(case_id);
            """)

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


db = Database()