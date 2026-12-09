import json

import pytest

from src.models import RequestCategory
from src.policy_retriever import (
    PolicyRetriever,
    PolicyRetrievalError
)


@pytest.fixture
def retriever():
    return PolicyRetriever()


def test_load_all_policies(retriever):

    policies = retriever.load_policies()

    assert len(policies) == 7

    assert len({
        policy.policy_id
        for policy in policies
    }) == 7


@pytest.mark.parametrize(
    "category, expected_policy",
    [
        (RequestCategory.IT_SUPPORT, "POL-001"),
        (RequestCategory.ACCESS_MANAGEMENT, "POL-002"),
        (RequestCategory.FINANCE, "POL-003"),
        (RequestCategory.HUMAN_RESOURCES, "POL-004"),
        (RequestCategory.COMPLIANCE, "POL-005"),
        (RequestCategory.OPERATIONS, "POL-006"),
    ]
)
def test_category_policy_retrieval(
    retriever,
    category,
    expected_policy
):

    policies = retriever.retrieve(category)

    policy_ids = {
        policy.policy_id
        for policy in policies
    }

    assert policy_ids == {
        expected_policy,
        "POL-007"
    }


def test_other_category(retriever):

    policies = retriever.retrieve(
        RequestCategory.OTHER
    )

    assert len(policies) == 1
    assert policies[0].policy_id == "POL-007"


def test_department_routing(retriever):

    category = RequestCategory.ACCESS_MANAGEMENT

    policies = retriever.retrieve(category)

    department = retriever.get_assigned_department(
        category,
        policies
    )

    assert department == (
        "Identity and Access Management"
    )


def test_general_department_routing(retriever):

    category = RequestCategory.OTHER

    policies = retriever.retrieve(category)

    department = retriever.get_assigned_department(
        category,
        policies
    )

    assert department == "General Service Desk"


def test_missing_policy_directory(tmp_path):

    retriever = PolicyRetriever(
        tmp_path / "missing"
    )

    with pytest.raises(PolicyRetrievalError):
        retriever.load_policies()


def test_empty_policy_directory(tmp_path):

    retriever = PolicyRetriever(tmp_path)

    with pytest.raises(PolicyRetrievalError):
        retriever.load_policies()


def test_invalid_policy_file(tmp_path):

    path = tmp_path / "invalid.json"

    path.write_text(
        "Invalid JSON",
        encoding="utf-8"
    )

    retriever = PolicyRetriever(tmp_path)

    with pytest.raises(PolicyRetrievalError):
        retriever.load_policies()


def test_missing_governance_policy(tmp_path):

    source = PolicyRetriever()

    policy = next(
        p for p in source.load_policies()
        if p.policy_id == "POL-002"
    )

    path = tmp_path / "POL-002.json"

    path.write_text(
        policy.model_dump_json(),
        encoding="utf-8"
    )

    retriever = PolicyRetriever(tmp_path)

    with pytest.raises(
        PolicyRetrievalError,
        match="governance"
    ):
        retriever.retrieve(
            RequestCategory.ACCESS_MANAGEMENT
        )


def test_duplicate_policy_ids(tmp_path):

    source = PolicyRetriever()

    policy = source.load_policies()[0]

    for filename in ["first.json", "second.json"]:

        path = tmp_path / filename

        path.write_text(
            policy.model_dump_json(),
            encoding="utf-8"
        )

    retriever = PolicyRetriever(tmp_path)

    with pytest.raises(
        PolicyRetrievalError,
        match="Duplicate"
    ):
        retriever.load_policies()


def test_prompt_formatting(retriever):

    policies = retriever.retrieve(
        RequestCategory.FINANCE
    )

    formatted = retriever.format_for_prompt(
        policies
    )

    parsed = json.loads(formatted)

    assert len(parsed) == 2

    assert {
        policy["policy_id"]
        for policy in parsed
    } == {"POL-003", "POL-007"}