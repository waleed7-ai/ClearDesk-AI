"""Regression tests for application-level Gemini retry delays."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from google.genai import errors
from src.ai_classifier import GeminiEngine, ClassificationResult, AIProcessingError


@pytest.mark.parametrize("code, delays", [(429, [30, 60]), (503, [1, 2])])
def test_api_retry_backoff(monkeypatch, code, delays):
    sleep = Mock()
    monkeypatch.setattr("src.ai_classifier.time.sleep", sleep)
    client = Mock()
    error = errors.ClientError(code, {"error": {"code": code, "message": "Synthetic error", "status": "RESOURCE_EXHAUSTED"}})
    response = SimpleNamespace(text='{"category":"IT Support","reasoning":"Synthetic test","uncertainty":false,"suspicious_instructions":false}')
    client.models.generate_content.side_effect = [error, error, response]
    result = GeminiEngine(client=client).generate_structured("test", "test", ClassificationResult)
    assert result.category.value == "IT Support"
    assert client.models.generate_content.call_count == 3
    assert [call.args[0] for call in sleep.call_args_list] == delays


def test_rate_limit_exhaustion(monkeypatch):
    sleep = Mock()
    monkeypatch.setattr("src.ai_classifier.time.sleep", sleep)
    client = Mock()
    client.models.generate_content.side_effect = errors.ClientError(429, {"error": {"code": 429, "message": "Synthetic quota error", "status": "RESOURCE_EXHAUSTED"}})
    with pytest.raises(AIProcessingError):
        GeminiEngine(client=client).generate_structured("test", "test", ClassificationResult)
    assert client.models.generate_content.call_count == 3
    assert [call.args[0] for call in sleep.call_args_list] == [30, 60]
