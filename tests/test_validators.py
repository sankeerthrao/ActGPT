"""Tests for actgpt.safety.validators — URL, XPath, input sanitization."""

from __future__ import annotations

import pytest

from actgpt.safety.validators import (
    check_domain_allowed,
    sanitize_url,
    sanitize_user_input,
    validate_xpath,
)

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# sanitize_url
# ---------------------------------------------------------------------------


class TestSanitizeUrl:
    def test_prepends_https(self):
        assert sanitize_url("example.com") == "https://example.com"

    def test_preserves_existing_https(self):
        assert sanitize_url("https://example.com") == "https://example.com"

    def test_preserves_existing_http(self):
        assert sanitize_url("http://example.com") == "http://example.com"

    def test_blocks_javascript_scheme(self):
        with pytest.raises(ValueError, match="javascript"):
            sanitize_url("javascript:alert(1)")

    def test_blocks_data_scheme(self):
        with pytest.raises(ValueError, match="data"):
            sanitize_url("data:text/html,<h1>Hi</h1>")

    def test_blocks_vbscript_scheme(self):
        with pytest.raises(ValueError, match="vbscript"):
            sanitize_url("vbscript:MsgBox")

    def test_blocks_javascript_with_whitespace(self):
        """Collapses whitespace to defeat obfuscation."""
        with pytest.raises(ValueError, match="javascript"):
            sanitize_url("java\tscript:alert(1)")

    def test_strips_whitespace(self):
        assert sanitize_url("  https://example.com  ") == "https://example.com"

    def test_empty_url_raises(self):
        with pytest.raises(ValueError, match="empty"):
            sanitize_url("")

    def test_blank_url_raises(self):
        with pytest.raises(ValueError, match="empty"):
            sanitize_url("   ")


# ---------------------------------------------------------------------------
# validate_xpath
# ---------------------------------------------------------------------------


class TestValidateXpath:
    def test_valid_simple_xpath(self):
        assert validate_xpath("//div[@role='button']") is True

    def test_valid_complex_xpath(self):
        assert validate_xpath("//*[contains(text(), 'hello')]") is True

    def test_empty_string(self):
        assert validate_xpath("") is False

    def test_blank_string(self):
        assert validate_xpath("   ") is False

    def test_unbalanced_brackets(self):
        assert validate_xpath("//div[@role='button'") is False

    def test_unbalanced_parentheses(self):
        assert validate_xpath("//*[contains(text(), 'x')") is False

    def test_unbalanced_single_quotes(self):
        assert validate_xpath("//div[@role='button]") is False

    def test_unbalanced_double_quotes(self):
        assert validate_xpath('//div[@role="button]') is False

    def test_balanced_mixed_quotes(self):
        assert validate_xpath("//div[@role='button' and @class=\"active\"]") is True


# ---------------------------------------------------------------------------
# sanitize_user_input
# ---------------------------------------------------------------------------


class TestSanitizeUserInput:
    def test_normal_text_unchanged(self):
        assert sanitize_user_input("Hello world") == "Hello world"

    def test_preserves_newlines(self):
        assert sanitize_user_input("line1\nline2") == "line1\nline2"

    def test_preserves_tabs(self):
        assert sanitize_user_input("col1\tcol2") == "col1\tcol2"

    def test_strips_null_bytes(self):
        assert sanitize_user_input("hello\x00world") == "helloworld"

    def test_strips_bell_character(self):
        assert sanitize_user_input("hello\x07world") == "helloworld"

    def test_strips_escape(self):
        assert sanitize_user_input("hello\x1bworld") == "helloworld"

    def test_preserves_unicode(self):
        assert sanitize_user_input("cafe\u0301") == "cafe\u0301"

    def test_empty_string(self):
        assert sanitize_user_input("") == ""


# ---------------------------------------------------------------------------
# check_domain_allowed
# ---------------------------------------------------------------------------


class TestCheckDomainAllowed:
    def test_allowed_domain(self):
        assert check_domain_allowed("https://google.com", ["evil.com"]) is True

    def test_blocked_exact_match(self):
        assert check_domain_allowed("https://evil.com/page", ["evil.com"]) is False

    def test_blocked_subdomain(self):
        assert check_domain_allowed("https://sub.evil.com/page", ["evil.com"]) is False

    def test_case_insensitive(self):
        assert check_domain_allowed("https://Evil.Com/page", ["evil.com"]) is False

    def test_empty_blocked_list(self):
        assert check_domain_allowed("https://anything.com", []) is True

    def test_invalid_url(self):
        assert check_domain_allowed("not-a-url", ["evil.com"]) is False

    def test_no_hostname(self):
        assert check_domain_allowed("", ["evil.com"]) is False
