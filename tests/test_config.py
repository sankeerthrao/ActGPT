"""Tests for actgpt.core.config — settings validation and loading."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest
import yaml

from actgpt.core.config import (
    AIModel,
    BrowserType,
    SafetyLevel,
    Settings,
    load_settings,
)


# ---------------------------------------------------------------------------
# Marker
# ---------------------------------------------------------------------------

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Settings construction
# ---------------------------------------------------------------------------


class TestSettingsDefaults:
    """Default values are sensible and valid."""

    def test_default_model(self):
        s = Settings()
        assert s.model == AIModel.GPT4O_MINI

    def test_default_browser(self):
        s = Settings()
        assert s.browser == BrowserType.CHROME

    def test_default_safety(self):
        s = Settings()
        assert s.safety_level == SafetyLevel.MODERATE

    def test_default_headless_is_false(self):
        s = Settings()
        assert s.headless is False

    def test_default_temperature(self):
        s = Settings()
        assert s.temperature == 0.0

    def test_default_cost_limit(self):
        s = Settings()
        assert s.cost_limit_usd == 10.0

    def test_default_max_actions(self):
        s = Settings()
        assert s.max_actions_per_session == 100


class TestSettingsOverride:
    """Settings can be overridden via constructor."""

    def test_override_model(self):
        s = Settings(model=AIModel.GPT4O)
        assert s.model == AIModel.GPT4O

    def test_override_browser(self):
        s = Settings(browser=BrowserType.FIREFOX)
        assert s.browser == BrowserType.FIREFOX

    def test_override_headless(self):
        s = Settings(headless=True)
        assert s.headless is True

    def test_override_safety_level(self):
        s = Settings(safety_level=SafetyLevel.STRICT)
        assert s.safety_level == SafetyLevel.STRICT

    def test_override_cost_limit(self):
        s = Settings(cost_limit_usd=50.0)
        assert s.cost_limit_usd == 50.0

    def test_blocked_domains(self):
        s = Settings(blocked_domains=["evil.com", "bad.org"])
        assert "evil.com" in s.blocked_domains


class TestSettingsValidation:
    """Validation catches invalid values."""

    def test_placeholder_api_key_becomes_empty(self):
        s = Settings(openai_api_key="api_key")
        assert s.openai_api_key == ""

    def test_another_placeholder_api_key(self):
        s = Settings(openai_api_key="sk-...")
        assert s.openai_api_key == ""

    def test_real_api_key_preserved(self):
        s = Settings(openai_api_key="sk-abc123realkey")
        assert s.openai_api_key == "sk-abc123realkey"

    def test_temperature_bounds_low(self):
        with pytest.raises(Exception):
            Settings(temperature=-0.1)

    def test_temperature_bounds_high(self):
        with pytest.raises(Exception):
            Settings(temperature=2.1)

    def test_max_tokens_must_be_positive(self):
        with pytest.raises(Exception):
            Settings(max_tokens=0)

    def test_page_load_timeout_minimum(self):
        with pytest.raises(Exception):
            Settings(page_load_timeout=1)


# ---------------------------------------------------------------------------
# YAML loading
# ---------------------------------------------------------------------------


class TestSettingsFromYaml:
    """Loading settings from a YAML file."""

    def test_from_yaml_basic(self, tmp_path: Path):
        cfg = {
            "openai_api_key": "sk-yaml-key",
            "model": "gpt-4o",
            "headless": True,
        }
        path = tmp_path / "config.yaml"
        path.write_text(yaml.dump(cfg))

        s = Settings.from_yaml(path)
        assert s.openai_api_key == "sk-yaml-key"
        assert s.model == AIModel.GPT4O
        assert s.headless is True

    def test_from_yaml_legacy_keys(self, tmp_path: Path):
        """Legacy OPENAI_API_KEY and executable_path are handled."""
        cfg = {
            "OPENAI_API_KEY": "sk-legacy-key",
            "executable_path": "/usr/bin/chromedriver",
            "user_data_dir": "my_data",
        }
        path = tmp_path / "config.yaml"
        path.write_text(yaml.dump(cfg))

        s = Settings.from_yaml(path)
        assert s.openai_api_key == "sk-legacy-key"
        assert s.user_data_dir == "my_data"

    def test_from_yaml_missing_file(self):
        with pytest.raises(FileNotFoundError):
            Settings.from_yaml("/nonexistent/path.yaml")

    def test_from_yaml_empty_file(self, tmp_path: Path):
        path = tmp_path / "empty.yaml"
        path.write_text("")
        s = Settings.from_yaml(path)
        assert s.openai_api_key == ""  # defaults


class TestLoadSettings:
    """The load_settings() function picks the right source."""

    def test_explicit_path(self, tmp_path: Path):
        cfg = {"openai_api_key": "sk-explicit"}
        path = tmp_path / "c.yaml"
        path.write_text(yaml.dump(cfg))

        s = load_settings(str(path))
        assert s.openai_api_key == "sk-explicit"

    def test_fallback_to_env_only(self, monkeypatch: pytest.MonkeyPatch, tmp_path):
        # Point away from any real config file
        monkeypatch.chdir(tmp_path)
        monkeypatch.delenv("ACTGPT_CONFIG", raising=False)
        monkeypatch.setenv("ACTGPT_OPENAI_API_KEY", "sk-env-key")
        s = load_settings("/nonexistent/config.yaml")
        assert s.openai_api_key == "sk-env-key"


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class TestEnums:
    def test_browser_type_values(self):
        assert BrowserType.CHROME.value == "chrome"
        assert BrowserType.FIREFOX.value == "firefox"
        assert BrowserType.EDGE.value == "edge"

    def test_safety_level_values(self):
        assert SafetyLevel.STRICT.value == "strict"
        assert SafetyLevel.MODERATE.value == "moderate"
        assert SafetyLevel.PERMISSIVE.value == "permissive"

    def test_ai_model_values(self):
        assert AIModel.GPT4O.value == "gpt-4o"
        assert AIModel.GPT4O_MINI.value == "gpt-4o-mini"
        assert AIModel.GPT35_TURBO.value == "gpt-3.5-turbo"
