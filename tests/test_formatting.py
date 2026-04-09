"""Tests for actgpt.utils.formatting — output formatting helpers."""

from __future__ import annotations

import pytest

from actgpt.utils.formatting import _truncate, format_cost

pytestmark = pytest.mark.unit


class TestTruncate:
    def test_short_string_unchanged(self):
        assert _truncate("hi", 10) == "hi"

    def test_exact_length_unchanged(self):
        assert _truncate("hello", 5) == "hello"

    def test_long_string_truncated(self):
        result = _truncate("hello world", 8)
        assert len(result) == 8
        assert result.endswith("…")

    def test_truncate_to_one(self):
        result = _truncate("hello", 1)
        assert result == "…"


class TestFormatCost:
    def test_full_stats(self):
        stats = {
            "model": "gpt-4o-mini",
            "actions": 5,
            "prompt_tokens": 1000,
            "completion_tokens": 500,
            "total_tokens": 1500,
            "total_cost_usd": 0.0123,
        }
        result = format_cost(stats)
        assert "gpt-4o-mini" in result
        assert "5" in result
        assert "1,000" in result
        assert "$0.0123" in result

    def test_partial_stats(self):
        stats = {"total_cost_usd": 0.5}
        result = format_cost(stats)
        assert "$0.5" in result

    def test_empty_stats(self):
        result = format_cost({})
        assert "Usage Summary" in result
