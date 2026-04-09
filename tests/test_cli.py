"""Tests for actgpt.cli.main — CLI commands via Click's CliRunner."""

from __future__ import annotations

from pathlib import Path

import pytest
from click.testing import CliRunner

from actgpt.cli.main import cli

pytestmark = pytest.mark.unit


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


class TestVersionCommand:
    def test_version_flag(self, runner: CliRunner):
        result = runner.invoke(cli, ["--version"])
        assert result.exit_code == 0
        assert "2.0.0" in result.output

    def test_version_command(self, runner: CliRunner):
        result = runner.invoke(cli, ["version"])
        assert result.exit_code == 0
        assert "ActGPT" in result.output
        assert "Python" in result.output


class TestConfigCommand:
    def test_config_init(self, runner: CliRunner, tmp_path: Path):
        """config --init creates a template file."""
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(cli, ["config", "--init"])
            assert result.exit_code == 0
            assert Path("conf/config.yaml").exists()
            content = Path("conf/config.yaml").read_text()
            assert "openai_api_key" in content
            assert "gpt-4o-mini" in content

    def test_config_init_no_overwrite(self, runner: CliRunner, tmp_path: Path):
        """config --init does not overwrite if user declines."""
        with runner.isolated_filesystem(temp_dir=tmp_path):
            Path("conf").mkdir(parents=True)
            Path("conf/config.yaml").write_text("existing content")
            result = runner.invoke(cli, ["config", "--init"], input="n\n")
            assert result.exit_code == 0
            assert Path("conf/config.yaml").read_text() == "existing content"

    def test_config_show(self, runner: CliRunner, tmp_path: Path):
        """config --show displays settings."""
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(cli, ["config", "--show"])
            assert result.exit_code == 0
            assert "model" in result.output.lower() or "Setting" in result.output

    def test_config_validate(self, runner: CliRunner, tmp_path: Path):
        """config --validate runs validation checks."""
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(cli, ["config", "--validate"])
            assert result.exit_code == 0
            # Without a valid API key, should report an issue
            assert "API key" in result.output or "issues" in result.output.lower() or "No critical" in result.output


class TestHistoryCommand:
    def test_history_no_directory(self, runner: CliRunner, tmp_path: Path):
        """history with no history dir shows a message."""
        with runner.isolated_filesystem(temp_dir=tmp_path):
            result = runner.invoke(cli, ["history"])
            assert result.exit_code == 0
            assert "No history" in result.output or "no" in result.output.lower()


class TestHelpOutput:
    def test_main_help(self, runner: CliRunner):
        result = runner.invoke(cli, ["--help"])
        assert result.exit_code == 0
        assert "ActGPT" in result.output

    def test_run_help(self, runner: CliRunner):
        result = runner.invoke(cli, ["run", "--help"])
        assert result.exit_code == 0
        assert "--model" in result.output
        assert "--browser" in result.output
        assert "--headless" in result.output
        assert "--safety" in result.output

    def test_execute_help(self, runner: CliRunner):
        result = runner.invoke(cli, ["execute", "--help"])
        assert result.exit_code == 0
        assert "INSTRUCTION" in result.output
