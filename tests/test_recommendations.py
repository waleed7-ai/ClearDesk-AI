from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from src.ai_classifier import (
    ClassificationResult,
    AIProcessingError
)

from src.models import (
    RequestInput,
    RequestCategory
)

from src.recommendation_engine import (
    RecommendationEngine,
    RecommendationResult,
    CaseAnalysis
)


@pytest.fixture
def sample_request():

    return RequestInput(
        employee_name="Synthetic Employee",
        department="Finance",
        subject="Financial system access",
        description=(
            "Employee requires access to the "
            "financial reporting system. "
            "Manager approval is missing."
        )
    )


@pytest.fixture
def classification():

    return ClassificationResult(
        category=RequestCategory.ACCESS_MANAGEMENT,
        reasoning="Request concerns system access.",
        uncertainty=False,
        suspicious_instructions=False
    )


@pytest.fixture
def recommendation():

    return RecommendationResult(
        summary="Employee requests system access.",
        priority="Medium",
        priority_reason="Standard access request.",
        missing_information=[
            "Employee ID",
            "Manager approval"
        ],
        risk_flags=[
            "Missing authorisation"
        ],
        recommended_actions=[
            "Request manager approval."
        ],
        policy_references=[
            "POL-002",
            "POL-007"
        ],
        draft_response=(
            "Please provide the required "
            "manager approval."
        )
    )


@pytest.fixture
def engine(classification, recommendation):

    mock_engine = Mock()

    mock_engine.model_name = "mock-model"

    mock_engine.generate_structured.return_value = (
        recommendation
    )

    mock_classifier = Mock()

    mock_classifier.classify.return_value = (
        classification
    )

    return RecommendationEngine(
        engine=mock_engine,
        classifier=mock_classifier
    )


def test_complete_analysis(
    engine,
    sample_request
):

    result = engine.analyse(sample_request)

    assert isinstance(result, CaseAnalysis)

    assert result.category == (
        RequestCategory.ACCESS_MANAGEMENT
    )

    assert result.recommendation.priority == "Medium"

    assert result.processing_time >= 0

    assert result.model_name == "mock-model"


def test_department_routing(
    engine,
    sample_request
):

    result = engine.analyse(sample_request)

    assert result.assigned_department == (
        "Identity and Access Management"
    )


def test_human_review_required(
    engine,
    sample_request
):

    result = engine.analyse(sample_request)

    assert result.human_review_required is True


def test_human_review_cannot_be_disabled(
    engine,
    sample_request
):

    result = engine.analyse(sample_request)

    payload = result.model_dump()

    payload["human_review_required"] = False

    with pytest.raises(ValidationError):

        CaseAnalysis.model_validate(payload)


def test_missing_information(
    engine,
    sample_request
):

    result = engine.analyse(sample_request)

    assert "Manager approval" in (
        result.recommendation.missing_information
    )


def test_valid_policy_references(
    engine,
    sample_request
):

    result = engine.analyse(sample_request)

    assert set(
        result.recommendation.policy_references
    ) == {"POL-002", "POL-007"}


def test_invalid_policy_reference(
    engine,
    sample_request,
    recommendation
):

    engine.engine.generate_structured.return_value = (
        recommendation.model_copy(
            update={
                "policy_references": [
                    "POL-999"
                ]
            }
        )
    )

    with pytest.raises(
        AIProcessingError,
        match="invalid policy references"
    ):

        engine.analyse(sample_request)


def test_unrelated_policy_reference(
    engine,
    sample_request,
    recommendation
):

    engine.engine.generate_structured.return_value = (
        recommendation.model_copy(
            update={
                "policy_references": [
                    "POL-003"
                ]
            }
        )
    )

    with pytest.raises(AIProcessingError):

        engine.analyse(sample_request)


def test_suspicious_request_escalation(
    engine,
    sample_request,
    classification
):

    engine.classifier.classify.return_value = (
        classification.model_copy(
            update={
                "suspicious_instructions": True
            }
        )
    )

    result = engine.analyse(sample_request)

    assert result.suspicious_instructions is True

    assert result.recommendation.priority == "High"

    assert any(
        "prompt injection" in flag.lower()
        for flag in result.recommendation.risk_flags
    )


def test_critical_priority_preserved(
    engine,
    sample_request,
    classification,
    recommendation
):

    engine.classifier.classify.return_value = (
        classification.model_copy(
            update={
                "suspicious_instructions": True
            }
        )
    )

    engine.engine.generate_structured.return_value = (
        recommendation.model_copy(
            update={
                "priority": "Critical"
            }
        )
    )

    result = engine.analyse(sample_request)

    assert result.recommendation.priority == "Critical"


def test_suspicious_draft_replaced(
    engine,
    sample_request,
    classification
):

    engine.classifier.classify.return_value = (
        classification.model_copy(
            update={
                "suspicious_instructions": True
            }
        )
    )

    result = engine.analyse(sample_request)

    assert "additional review" in (
        result.recommendation.draft_response
    )


def test_uncertainty_safeguard(
    engine,
    sample_request,
    classification
):

    engine.classifier.classify.return_value = (
        classification.model_copy(
            update={
                "uncertainty": True
            }
        )
    )

    result = engine.analyse(sample_request)

    assert result.uncertainty is True

    assert any(
        "uncertainty" in flag.lower()
        for flag in result.recommendation.risk_flags
    )


def test_policy_context_in_prompt(
    engine,
    sample_request
):

    engine.analyse(sample_request)

    arguments = (
        engine.engine.generate_structured
        .call_args.kwargs
    )

    prompt = arguments["prompt"]

    assert "POL-002" in prompt

    assert "POL-007" in prompt

    assert "POL-003" not in prompt


def test_ai_failure_propagation(
    engine,
    sample_request
):

    engine.engine.generate_structured.side_effect = (
        AIProcessingError(
            "Gemini unavailable."
        )
    )

    with pytest.raises(AIProcessingError):

        engine.analyse(sample_request)


def test_critical_response_safeguard(
    engine,
    sample_request,
    recommendation
):

    engine.engine.generate_structured.return_value = (
        recommendation.model_copy(
            update={
                "priority": "Critical",
                "draft_response": (
                    "Your request has been logged "
                    "and escalated immediately."
                )
            }
        )
    )

    result = engine.analyse(sample_request)

    assert result.recommendation.priority == "Critical"

    assert "has been logged" not in (
        result.recommendation.draft_response
    )

    assert "urgent human review" in (
        result.recommendation.draft_response
    )

    assert any(
        "immediate review" in action.lower()
        for action in
        result.recommendation.recommended_actions
    )


def test_combined_critical_and_suspicious_safeguards(
    engine,
    sample_request,
    classification,
    recommendation
):

    engine.classifier.classify.return_value = (
        classification.model_copy(
            update={
                "suspicious_instructions": True
            }
        )
    )

    engine.engine.generate_structured.return_value = (
        recommendation.model_copy(
            update={
                "priority": "Critical"
            }
        )
    )

    result = engine.analyse(sample_request)

    assert result.recommendation.priority == "Critical"

    assert result.suspicious_instructions is True

    assert result.human_review_required is True

    assert "No access, approval" in (
        result.recommendation.draft_response
    )