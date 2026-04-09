"""Tests for actgpt.core.prompts — template rendering."""

from __future__ import annotations

import pytest

from actgpt.core.prompts import (
    SYSTEM_PROMPT,
    render_code_prompt,
    render_qa_prompt,
    render_summary_prompt,
)

pytestmark = pytest.mark.unit


class TestSystemPrompt:
    def test_is_string(self):
        assert isinstance(SYSTEM_PROMPT, str)

    def test_not_empty(self):
        assert len(SYSTEM_PROMPT) > 50

    def test_mentions_browser_automation(self):
        assert "browser" in SYSTEM_PROMPT.lower()

    def test_mentions_safety(self):
        assert "safe" in SYSTEM_PROMPT.lower()


class TestRenderCodePrompt:
    def test_includes_instruction(self):
        result = render_code_prompt("Go to google.com")
        assert "Go to google.com" in result

    def test_includes_env_api(self):
        result = render_code_prompt("search for AI")
        assert "env.get(" in result
        assert "env.click(" in result
        assert "env.send_keys(" in result

    def test_includes_xpath_patterns(self):
        result = render_code_prompt("find a button")
        assert "xpath" in result.lower() or "XPath" in result

    def test_includes_constraints(self):
        result = render_code_prompt("test")
        assert "Constraints" in result or "constraint" in result.lower()

    def test_plugin_context_included(self):
        result = render_code_prompt("test", plugin_context="custom_action(): does stuff")
        assert "custom_action" in result

    def test_plugin_context_omitted_when_empty(self):
        result = render_code_prompt("test", plugin_context="")
        assert "Plugin Actions" not in result

    def test_mentions_keys(self):
        result = render_code_prompt("press enter")
        assert "Keys" in result


class TestRenderSummaryPrompt:
    def test_includes_text(self):
        result = render_summary_prompt("The quick brown fox jumps over the lazy dog.")
        assert "quick brown fox" in result

    def test_includes_max_words(self):
        result = render_summary_prompt("Some text", max_words=50)
        assert "50" in result

    def test_default_max_words(self):
        result = render_summary_prompt("Some text")
        assert "100" in result


class TestRenderQaPrompt:
    def test_includes_question(self):
        result = render_qa_prompt("What is Python?")
        assert "What is Python?" in result

    def test_includes_context(self):
        result = render_qa_prompt("What is this?", context="This is a web page about AI.")
        assert "This is a web page about AI" in result

    def test_no_context_still_works(self):
        result = render_qa_prompt("What is this?")
        assert "What is this?" in result
