"""Configuration management with Pydantic validation and .env support.

Supports loading from environment variables, .env files, YAML config files,
and direct instantiation. All settings are validated at startup.
"""

from __future__ import annotations

import os
from enum import Enum
from pathlib import Path
from typing import Optional

import yaml
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class BrowserType(str, Enum):
    """Supported browser backends."""

    CHROME = "chrome"
    FIREFOX = "firefox"
    EDGE = "edge"


class AIModel(str, Enum):
    """Supported OpenAI models."""

    GPT4O = "gpt-4o"
    GPT4O_MINI = "gpt-4o-mini"
    GPT4_TURBO = "gpt-4-turbo"
    GPT4 = "gpt-4"
    GPT35_TURBO = "gpt-3.5-turbo"


class SafetyLevel(str, Enum):
    """Code execution safety levels."""

    STRICT = "strict"  # Only whitelisted operations
    MODERATE = "moderate"  # Block dangerous operations
    PERMISSIVE = "permissive"  # Minimal restrictions (use with caution)


class Settings(BaseSettings):
    """ActGPT configuration — validated, type-safe, multi-source.

    Priority order (highest to lowest):
        1. Direct constructor arguments
        2. Environment variables (ACTGPT_* prefix)
        3. .env file
        4. YAML config file
        5. Defaults
    """

    model_config = SettingsConfigDict(
        env_prefix="ACTGPT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- API ---
    openai_api_key: str = Field(
        default="",
        description="OpenAI API key. Required for AI-powered actions.",
    )
    openai_base_url: Optional[str] = Field(
        default=None,
        description="Custom OpenAI-compatible API base URL.",
    )
    model: AIModel = Field(
        default=AIModel.GPT4O_MINI,
        description="Default AI model for code generation.",
    )
    temperature: float = Field(
        default=0.0,
        ge=0.0,
        le=2.0,
        description="Sampling temperature for AI responses.",
    )
    max_tokens: int = Field(
        default=2048,
        ge=1,
        le=16384,
        description="Maximum tokens in AI response.",
    )

    # --- Browser ---
    browser: BrowserType = Field(
        default=BrowserType.CHROME,
        description="Browser backend to use.",
    )
    headless: bool = Field(
        default=False,
        description="Run browser in headless mode.",
    )
    user_data_dir: str = Field(
        default="user_data",
        description="Browser user data directory for cookies/sessions.",
    )
    page_load_timeout: int = Field(
        default=30,
        ge=5,
        le=120,
        description="Page load timeout in seconds.",
    )
    implicit_wait: float = Field(
        default=3.0,
        ge=0.0,
        le=30.0,
        description="Implicit wait time for element lookups in seconds.",
    )
    window_width: int = Field(default=1920, ge=800, description="Browser window width.")
    window_height: int = Field(default=1080, ge=600, description="Browser window height.")

    # --- Safety ---
    safety_level: SafetyLevel = Field(
        default=SafetyLevel.MODERATE,
        description="Code execution safety level.",
    )
    max_actions_per_session: int = Field(
        default=100,
        ge=1,
        description="Maximum number of actions allowed per session.",
    )
    blocked_domains: list[str] = Field(
        default_factory=list,
        description="List of domains to block navigation to.",
    )
    enable_screenshots: bool = Field(
        default=True,
        description="Capture screenshots after each action.",
    )

    # --- Cost Tracking ---
    cost_limit_usd: float = Field(
        default=10.0,
        ge=0.0,
        description="Maximum API cost per session in USD.",
    )

    # --- Logging ---
    log_level: str = Field(
        default="INFO",
        description="Logging level.",
    )
    log_file: Optional[str] = Field(
        default=None,
        description="Log file path. None = stdout only.",
    )

    # --- History ---
    history_dir: str = Field(
        default=".actgpt_history",
        description="Directory for action history storage.",
    )
    max_history_entries: int = Field(
        default=1000,
        ge=0,
        description="Maximum number of history entries to retain.",
    )

    @field_validator("openai_api_key", mode="before")
    @classmethod
    def validate_api_key(cls, v: str) -> str:
        """Warn if API key looks like a placeholder."""
        placeholders = {"api_key", "sk-...", "your-key-here", "sk-your-key-here", ""}
        if v and (v in placeholders or v.startswith("sk-your")):
            return ""
        return v

    @model_validator(mode="after")
    def validate_settings(self) -> "Settings":
        """Cross-field validation."""
        if self.window_width < self.window_height // 3:
            raise ValueError("Window width seems too narrow for the given height.")
        return self

    @classmethod
    def from_yaml(cls, path: str | Path) -> "Settings":
        """Load settings from a YAML file, merged with env vars and defaults."""
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Config file not found: {path}")

        with open(path) as f:
            data = yaml.safe_load(f) or {}

        # Map legacy config keys to new names
        key_map = {
            "OPENAI_API_KEY": "openai_api_key",
            "executable_path": None,  # Deprecated — ignored
        }
        mapped: dict = {}
        for k, v in data.items():
            new_key = key_map.get(k, k)
            if new_key is not None:
                mapped[new_key] = v

        return cls(**mapped)


def load_settings(config_path: Optional[str] = None) -> Settings:
    """Load settings from the best available source.

    Checks (in order): explicit path, ACTGPT_CONFIG env var, ./conf/config.yaml,
    then falls back to env vars / .env only.
    """
    candidates = [
        config_path,
        os.environ.get("ACTGPT_CONFIG"),
        "conf/config.yaml",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return Settings.from_yaml(candidate)

    # Pure env-var / .env mode
    return Settings()
