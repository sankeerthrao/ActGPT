"""Tests for actgpt.core.llm — UsageStats and LLMBackbone (mocked API)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from actgpt.core.config import AIModel, Settings
from actgpt.core.llm import LLMBackbone, UsageStats

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# UsageStats
# ---------------------------------------------------------------------------


class TestUsageStats:
    def test_initial_state(self):
        stats = UsageStats()
        assert stats.total_requests == 0
        assert stats.total_prompt_tokens == 0
        assert stats.total_completion_tokens == 0
        assert stats.total_cost_usd == 0.0

    def test_record_updates_totals(self):
        stats = UsageStats()
        cost = stats.record("gpt-4o-mini", prompt_tokens=100, completion_tokens=50)
        assert stats.total_requests == 1
        assert stats.total_prompt_tokens == 100
        assert stats.total_completion_tokens == 50
        assert cost > 0

    def test_record_accumulates(self):
        stats = UsageStats()
        stats.record("gpt-4o-mini", prompt_tokens=100, completion_tokens=50)
        stats.record("gpt-4o-mini", prompt_tokens=200, completion_tokens=100)
        assert stats.total_requests == 2
        assert stats.total_prompt_tokens == 300
        assert stats.total_completion_tokens == 150

    def test_request_history_tracked(self):
        stats = UsageStats()
        stats.record("gpt-4o", prompt_tokens=100, completion_tokens=50)
        assert len(stats.request_history) == 1
        entry = stats.request_history[0]
        assert entry["model"] == "gpt-4o"
        assert entry["prompt_tokens"] == 100
        assert entry["cost_usd"] > 0

    def test_summary_format(self):
        stats = UsageStats()
        stats.record("gpt-4o-mini", prompt_tokens=100, completion_tokens=50)
        summary = stats.summary()
        assert "Requests: 1" in summary
        assert "Tokens:" in summary
        assert "Cost: $" in summary

    def test_unknown_model_uses_default_pricing(self):
        stats = UsageStats()
        cost = stats.record("unknown-model", prompt_tokens=1000, completion_tokens=500)
        assert cost > 0  # uses fallback pricing


# ---------------------------------------------------------------------------
# LLMBackbone (mocked)
# ---------------------------------------------------------------------------


class TestLLMBackbone:
    def _make_settings(self, **kwargs) -> Settings:
        defaults = {"openai_api_key": "sk-test-key-for-tests"}
        defaults.update(kwargs)
        return Settings(**defaults)

    def test_init_creates_client(self):
        settings = self._make_settings()
        llm = LLMBackbone(settings)
        assert llm.client is not None
        assert llm.usage.total_requests == 0

    def test_count_tokens(self):
        settings = self._make_settings()
        llm = LLMBackbone(settings)
        count = llm.count_tokens("Hello world")
        assert count > 0
        assert isinstance(count, int)

    @patch("actgpt.core.llm.OpenAI")
    def test_generate_calls_api(self, mock_openai_cls):
        """Verify generate() calls the chat completions API."""
        # Mock the client and response
        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "print('hello')"
        mock_response.usage.prompt_tokens = 50
        mock_response.usage.completion_tokens = 10
        mock_client.chat.completions.create.return_value = mock_response

        settings = self._make_settings()
        llm = LLMBackbone(settings)
        result = llm.generate("Write hello world")

        assert result == "print('hello')"
        mock_client.chat.completions.create.assert_called_once()
        assert llm.usage.total_requests == 1

    @patch("actgpt.core.llm.OpenAI")
    def test_generate_code_strips_fences(self, mock_openai_cls):
        """generate_code should strip markdown code fences."""
        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client

        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "```python\nprint('hi')\n```"
        mock_response.usage.prompt_tokens = 50
        mock_response.usage.completion_tokens = 10
        mock_client.chat.completions.create.return_value = mock_response

        settings = self._make_settings()
        llm = LLMBackbone(settings)
        result = llm.generate_code("Write hello world")

        assert result == "print('hi')"
        assert "```" not in result

    @patch("actgpt.core.llm.OpenAI")
    def test_cost_limit_enforced(self, mock_openai_cls):
        """Should raise RuntimeError when cost limit is reached."""
        mock_client = MagicMock()
        mock_openai_cls.return_value = mock_client

        settings = self._make_settings(cost_limit_usd=0.0)
        llm = LLMBackbone(settings)

        with pytest.raises(RuntimeError, match="Cost limit exceeded"):
            llm.generate("test")

    @patch("actgpt.core.llm.OpenAI")
    def test_custom_base_url(self, mock_openai_cls):
        """Custom base_url is passed to the OpenAI client."""
        settings = self._make_settings(openai_base_url="https://custom.api.com/v1")
        LLMBackbone(settings)
        call_kwargs = mock_openai_cls.call_args[1]
        assert call_kwargs["base_url"] == "https://custom.api.com/v1"
