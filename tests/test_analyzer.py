"""Unit tests for analyzer.py and Flask routes (all AWS calls mocked)."""

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from botocore.exceptions import ClientError, ReadTimeoutError

# Make project root importable when running pytest from any directory
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import analyzer
from app import app


@pytest.fixture(autouse=True)
def aws_env(monkeypatch):
    """Set required environment variables for tests."""
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.setenv("BEDROCK_MODEL_ID", "test-model-id")


def _bedrock_response(text: str, input_tokens: int = 120, output_tokens: int = 40):
    return {
        "output": {"message": {"content": [{"text": text}]}},
        "usage": {"inputTokens": input_tokens, "outputTokens": output_tokens},
    }


def test_analyze_log_valid_json():
    mock_client = MagicMock()
    mock_client.converse.return_value = _bedrock_response(
        json.dumps(
            {
                "cause": "Missing pytest package",
                "fix": "Run pip install pytest",
                "confidence": "high",
            }
        )
    )

    with patch("analyzer.boto3.client", return_value=mock_client) as mock_factory:
        result = analyzer.analyze_log("ModuleNotFoundError: No module named 'pytest'")

    assert result == {
        "cause": "Missing pytest package",
        "fix": "Run pip install pytest",
        "confidence": "high",
    }
    mock_factory.assert_called_once()
    kwargs = mock_client.converse.call_args.kwargs
    assert kwargs["modelId"] == "test-model-id"
    assert kwargs["inferenceConfig"] == {"maxTokens": 400, "temperature": 0.2}
    assert kwargs["system"][0]["text"]
    assert kwargs["messages"][0]["role"] == "user"


def test_analyze_log_invalid_json_fallback():
    mock_client = MagicMock()
    mock_client.converse.return_value = _bedrock_response("Not JSON at all.")

    with patch("analyzer.boto3.client", return_value=mock_client):
        result = analyzer.analyze_log("ERROR: build failed")

    assert result["cause"] == "Not JSON at all."
    assert result["confidence"] == "low"
    assert "fix" in result


def test_analyze_log_trims_lines_and_chars():
    mock_client = MagicMock()
    mock_client.converse.return_value = _bedrock_response(
        json.dumps({"cause": "Err", "fix": "Fix", "confidence": "medium"})
    )
    long_log = "\n".join(f"line-{i}: " + ("x" * 60) for i in range(300))

    with patch("analyzer.boto3.client", return_value=mock_client):
        analyzer.analyze_log(long_log)

    sent_text = mock_client.converse.call_args.kwargs["messages"][0]["content"][0]["text"]
    assert len(sent_text.splitlines()) <= analyzer.MAX_LINES
    assert len(sent_text) <= analyzer.MAX_PROMPT_CHARS


def test_analyze_log_empty_input():
    with pytest.raises(analyzer.AnalyzerError) as exc_info:
        analyzer.analyze_log("   \n  ")
    assert exc_info.value.status_code == 400


def test_analyze_log_oversized_input():
    huge_log = "a" * (analyzer.MAX_RAW_LOG_CHARS + 1)
    with pytest.raises(analyzer.AnalyzerError) as exc_info:
        analyzer.analyze_log(huge_log)
    assert exc_info.value.status_code == 400


@pytest.mark.parametrize(
    "error_code,expected_status",
    [
        ("AccessDeniedException", 502),
        ("ThrottlingException", 429),
        ("ValidationException", 400),
    ],
)
def test_analyze_log_aws_client_errors(error_code, expected_status):
    mock_client = MagicMock()
    mock_client.converse.side_effect = ClientError(
        error_response={"Error": {"Code": error_code, "Message": "secret details"}},
        operation_name="Converse",
    )

    with patch("analyzer.boto3.client", return_value=mock_client):
        with pytest.raises(analyzer.AnalyzerError) as exc_info:
            analyzer.analyze_log("ERROR: something broke")

    assert exc_info.value.status_code == expected_status
    assert "secret details" not in exc_info.value.message


def test_analyze_log_timeout():
    mock_client = MagicMock()
    mock_client.converse.side_effect = ReadTimeoutError(endpoint_url="https://bedrock")

    with patch("analyzer.boto3.client", return_value=mock_client):
        with pytest.raises(analyzer.AnalyzerError) as exc_info:
            analyzer.analyze_log("ERROR: timeout test")

    assert exc_info.value.status_code == 502


def test_analyze_log_missing_env_vars(monkeypatch):
    monkeypatch.delenv("AWS_REGION", raising=False)
    monkeypatch.delenv("BEDROCK_MODEL_ID", raising=False)

    with pytest.raises(analyzer.AnalyzerError) as exc_info:
        analyzer.analyze_log("ERROR: fail")
    assert exc_info.value.status_code == 500
    assert "AWS_REGION" in exc_info.value.message
    assert "BEDROCK_MODEL_ID" in exc_info.value.message


def test_health_and_index_routes():
    client = app.test_client()
    assert client.get("/health").status_code == 200
    assert client.get("/health").get_json() == {"status": "ok"}
    assert client.get("/").status_code == 200


def test_api_analyze_rejects_empty_and_invalid_json():
    client = app.test_client()
    assert client.post("/api/analyze", json={"log": ""}).status_code == 400
    assert client.post("/api/analyze", data="not json", content_type="application/json").status_code == 400
