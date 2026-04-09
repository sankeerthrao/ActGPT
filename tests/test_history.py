"""Tests for actgpt.core.history — action recording, persistence, replay."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from actgpt.core.history import ActionHistory, ActionRecord

pytestmark = pytest.mark.unit


def _make_record(
    instruction: str = "go to google",
    success: bool = True,
    cost: float = 0.001,
) -> ActionRecord:
    return ActionRecord(
        timestamp="2024-01-01T00:00:00+00:00",
        instruction=instruction,
        generated_code="env.get('https://google.com')",
        success=success,
        error=None if success else "something failed",
        url="https://google.com",
        duration_seconds=1.5,
        cost_usd=cost,
    )


class TestActionRecord:
    def test_fields(self):
        r = _make_record()
        assert r.instruction == "go to google"
        assert r.success is True
        assert r.cost_usd == 0.001

    def test_error_field_on_failure(self):
        r = _make_record(success=False)
        assert r.error == "something failed"


class TestActionHistory:
    def test_record_and_get_recent(self, tmp_path: Path):
        h = ActionHistory(str(tmp_path / "history"), max_entries=100)
        for i in range(5):
            h.record(_make_record(instruction=f"action {i}"))

        recent = h.get_recent(3)
        assert len(recent) == 3
        assert recent[0].instruction == "action 2"
        assert recent[-1].instruction == "action 4"

    def test_get_all(self, tmp_path: Path):
        h = ActionHistory(str(tmp_path / "history"), max_entries=100)
        for i in range(3):
            h.record(_make_record(instruction=f"action {i}"))

        assert len(h.get_all()) == 3

    def test_clear(self, tmp_path: Path):
        h = ActionHistory(str(tmp_path / "history"), max_entries=100)
        h.record(_make_record())
        h.clear()
        assert len(h.get_all()) == 0

    def test_save_and_load(self, tmp_path: Path):
        history_dir = str(tmp_path / "history")
        h = ActionHistory(history_dir, max_entries=100)
        h.record(_make_record(instruction="saved action"))
        h.save()

        # Verify file exists
        history_file = Path(history_dir) / "action_history.json"
        assert history_file.exists()

        # Load into new instance
        h2 = ActionHistory(history_dir, max_entries=100)
        assert len(h2.get_all()) == 1
        assert h2.get_all()[0].instruction == "saved action"

    def test_save_trims_to_max(self, tmp_path: Path):
        h = ActionHistory(str(tmp_path / "history"), max_entries=3)
        for i in range(10):
            h.record(_make_record(instruction=f"action {i}"))

        h.save()

        h2 = ActionHistory(str(tmp_path / "history"), max_entries=3)
        all_records = h2.get_all()
        assert len(all_records) == 3
        # Should keep the most recent 3
        assert all_records[0].instruction == "action 7"
        assert all_records[-1].instruction == "action 9"

    def test_replay_instructions(self, tmp_path: Path):
        h = ActionHistory(str(tmp_path / "history"), max_entries=100)
        h.record(_make_record(instruction="step 1"))
        h.record(_make_record(instruction="step 2"))

        instructions = h.replay_instructions()
        assert instructions == ["step 1", "step 2"]

    def test_summary_no_actions(self, tmp_path: Path):
        h = ActionHistory(str(tmp_path / "history"), max_entries=100)
        assert "No actions" in h.summary()

    def test_summary_with_actions(self, tmp_path: Path):
        h = ActionHistory(str(tmp_path / "history"), max_entries=100)
        h.record(_make_record(success=True, cost=0.01))
        h.record(_make_record(success=False, cost=0.02))

        summary = h.summary()
        assert "Actions: 2" in summary
        assert "50.0%" in summary  # 1 of 2 success
        assert "$0.03" in summary  # total cost

    def test_auto_creates_directory(self, tmp_path: Path):
        nested_dir = str(tmp_path / "a" / "b" / "c")
        h = ActionHistory(nested_dir, max_entries=100)
        assert Path(nested_dir).exists()

    def test_load_handles_corrupt_json(self, tmp_path: Path):
        history_dir = tmp_path / "history"
        history_dir.mkdir()
        (history_dir / "action_history.json").write_text("not valid json{{{")

        # Should not raise — just starts with empty history
        h = ActionHistory(str(history_dir), max_entries=100)
        assert len(h.get_all()) == 0

    def test_load_handles_missing_file(self, tmp_path: Path):
        h = ActionHistory(str(tmp_path / "history"), max_entries=100)
        assert len(h.get_all()) == 0
