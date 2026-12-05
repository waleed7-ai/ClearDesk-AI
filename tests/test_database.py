import pytest

from src.database import Database
from src.models import RequestInput, CaseStatus


@pytest.fixture
def database(tmp_path):
    db = Database(tmp_path / "test.db")
    db.initialize()
    return db


@pytest.fixture
def sample_request():
    return RequestInput(
        employee_name="Synthetic Employee",
        department="Finance",
        subject="Financial system access",
        description=(
            "A new employee requires access "
            "to the financial reporting system."
        )
    )


def test_database_initialization(database):
    assert database.db_path.exists()

    with database.connect() as connection:
        rows = connection.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
        """).fetchall()

    tables = {row["name"] for row in rows}

    assert "cases" in tables
    assert "ai_analyses" in tables
    assert "audit_logs" in tables


def test_create_case(database, sample_request):
    case = database.create_case(sample_request)

    assert case["id"] is not None
    assert case["reference"].startswith("CD-")
    assert case["status"] == CaseStatus.SUBMITTED.value
    assert case["department"] == "Finance"


def test_get_case(database, sample_request):
    created = database.create_case(sample_request)
    retrieved = database.get_case(created["id"])

    assert retrieved == created


def test_list_cases(database, sample_request):
    database.create_case(sample_request)
    database.create_case(sample_request)

    cases = database.list_cases()

    assert len(cases) == 2


def test_unique_case_references(
    database,
    sample_request
):
    first = database.create_case(sample_request)
    second = database.create_case(sample_request)

    assert first["reference"] != second["reference"]


def test_filter_cases(database, sample_request):
    database.create_case(sample_request)

    submitted = database.list_cases(
        CaseStatus.SUBMITTED
    )

    approved = database.list_cases(
        CaseStatus.APPROVED
    )

    assert len(submitted) == 1
    assert len(approved) == 0


def test_audit_log_creation(
    database,
    sample_request
):
    case = database.create_case(sample_request)

    logs = database.get_audit_logs(case["id"])

    assert len(logs) == 1
    assert logs[0]["action"] == "CASE_CREATED"
    assert logs[0]["case_id"] == case["id"]


def test_missing_case(database):
    assert database.get_case(99999) is None