import pandas as pd
from src.ui.case_filters import filter_cases


def sample_cases():
    return pd.DataFrame([
        dict(reference="CD-001", subject="Access [read]", employee_name="Alex Morgan", status="Completed", category="Access Management", priority="Medium"),
        dict(reference="CD-002", subject="Printer", employee_name="Sam Lee", status="Pending Review", category="IT Support", priority="Low"),
    ])


def test_default_filters_return_all_cases():
    df = sample_cases()
    assert filter_cases(df).equals(df)


def test_literal_case_insensitive_search():
    df = sample_cases()
    assert filter_cases(df, "[READ]").reference.tolist() == ["CD-001"]
    assert filter_cases(df, "alex").reference.tolist() == ["CD-001"]


def test_search_and_filters_are_combined():
    df = sample_cases()
    assert filter_cases(df, "alex", status="Pending Review").empty
    assert filter_cases(df, "alex", status="Completed", category="Access Management", priority="Medium").reference.tolist() == ["CD-001"]


def test_exact_reference_ignores_filters():
    df = sample_cases()
    assert filter_cases(df, " cd-001 ", "Pending Review", "IT Support", "Low", True).reference.tolist() == ["CD-001"]


def test_exact_reference_requires_full_nonempty_query():
    df = sample_cases()
    assert filter_cases(df, "CD-00", exact_reference=True).empty
    assert filter_cases(df, " ", exact_reference=True).empty
