from src.policy_retriever import Policy
from src.ui.policy_filters import filter_policies


def sample():
    return [Policy(policy_id="POL-001", title="Access", category="Access Management", department="IAM", required_information=["Employee ID"], rules=["Manager approval required"]), Policy(policy_id="POL-007", title="Governance", category="All", department="Risk", required_information=[], rules=["Human review required"])]


def test_default_returns_all():
    assert filter_policies(sample()) == sample()


def test_literal_case_insensitive_search():
    assert [p.policy_id for p in filter_policies(sample(), "  MANAGER approval ")] == ["POL-001"]
    assert filter_policies(sample(), ".*") == []


def test_category_and_search_combined():
    assert filter_policies(sample(), "approval", "All") == []
    assert [p.policy_id for p in filter_policies(sample(), "human", "All")] == ["POL-007"]


def test_search_by_reference_and_required_field():
    assert filter_policies(sample(), "pol-001") == filter_policies(sample(), "employee id")
    assert len(filter_policies(sample(), "pol-001")) == 1
