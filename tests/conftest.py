"""Shared test fixtures."""

from __future__ import annotations

import pytest

from actgpt.core.config import Settings, SafetyLevel
from actgpt.plugins.base import PluginRegistry


@pytest.fixture
def default_settings() -> Settings:
    """Settings with a dummy API key — no real API calls."""
    return Settings(
        openai_api_key="sk-test-key-for-unit-tests",
        headless=True,
        safety_level=SafetyLevel.MODERATE,
        user_data_dir="/tmp/actgpt_test_user_data",
        history_dir="/tmp/actgpt_test_history",
    )


@pytest.fixture
def strict_settings() -> Settings:
    """Settings with strict safety level."""
    return Settings(
        openai_api_key="sk-test-key-for-unit-tests",
        headless=True,
        safety_level=SafetyLevel.STRICT,
        user_data_dir="/tmp/actgpt_test_user_data",
        history_dir="/tmp/actgpt_test_history",
    )


@pytest.fixture(autouse=True)
def reset_plugin_registry():
    """Reset the singleton PluginRegistry before each test."""
    registry = PluginRegistry()
    registry.reset()
    yield
    registry.reset()
