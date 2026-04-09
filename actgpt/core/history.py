"""Action history with persistence and replay.

Records every action taken by the agent, persists to JSON files for later
analysis, and supports replaying instruction sequences.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class ActionRecord:
    """A single recorded agent action."""

    timestamp: str  # ISO 8601 format
    instruction: str
    generated_code: str
    success: bool
    error: Optional[str]
    url: str  # Current URL when action was taken
    duration_seconds: float
    cost_usd: float


class ActionHistory:
    """Persistent action history with replay support.

    Stores action records in memory and persists them to a JSON file
    in the configured history directory. Automatically trims old entries
    when saving if the history exceeds ``max_entries``.
    """

    HISTORY_FILENAME = "action_history.json"

    def __init__(self, history_dir: str, max_entries: int = 1000) -> None:
        self._history_dir = Path(history_dir)
        self._max_entries = max_entries
        self._records: list[ActionRecord] = []

        # Auto-create history directory if it doesn't exist
        self._history_dir.mkdir(parents=True, exist_ok=True)

        # Load existing history if present
        self.load()

    @property
    def _filepath(self) -> Path:
        """Path to the JSON history file."""
        return self._history_dir / self.HISTORY_FILENAME

    # --- Core operations ---

    def record(self, action: ActionRecord) -> None:
        """Append an action record to the history.

        Args:
            action: The action record to store.
        """
        self._records.append(action)
        logger.debug(
            "Recorded action: %s (success=%s, cost=$%.6f)",
            action.instruction[:60],
            action.success,
            action.cost_usd,
        )

    def get_recent(self, n: int = 10) -> list[ActionRecord]:
        """Return the last *n* action records.

        Args:
            n: Number of recent records to return.

        Returns:
            List of up to *n* most recent ``ActionRecord`` instances.
        """
        return self._records[-n:]

    def get_all(self) -> list[ActionRecord]:
        """Return all action records."""
        return list(self._records)

    def clear(self) -> None:
        """Remove all records from history (in-memory only — call ``save`` to persist)."""
        self._records.clear()
        logger.info("Action history cleared.")

    # --- Persistence ---

    def save(self) -> None:
        """Persist the history to a JSON file in the history directory.

        Trims to ``max_entries`` before writing.
        """
        # Trim to max entries (keep the most recent)
        if len(self._records) > self._max_entries:
            self._records = self._records[-self._max_entries :]

        data = [asdict(r) for r in self._records]

        try:
            self._filepath.write_text(json.dumps(data, indent=2), encoding="utf-8")
            logger.debug("History saved: %d records -> %s", len(data), self._filepath)
        except OSError as exc:
            logger.error("Failed to save history: %s", exc)

    def load(self) -> None:
        """Load history from the JSON file, if it exists.

        Silently does nothing if the file is missing or corrupt.
        """
        if not self._filepath.exists():
            return

        try:
            raw = json.loads(self._filepath.read_text(encoding="utf-8"))
            self._records = [ActionRecord(**entry) for entry in raw]
            logger.debug("Loaded %d records from %s", len(self._records), self._filepath)
        except (json.JSONDecodeError, TypeError, KeyError) as exc:
            logger.warning("Could not parse history file %s: %s", self._filepath, exc)
            self._records = []

    # --- Replay & analysis ---

    def replay_instructions(self) -> list[str]:
        """Return just the instruction strings for replaying a session.

        Returns:
            Ordered list of instruction strings.
        """
        return [r.instruction for r in self._records]

    def summary(self) -> str:
        """Return a human-readable summary of the history.

        Includes total actions, success rate, and total cost.
        """
        total = len(self._records)
        if total == 0:
            return "No actions recorded."

        successes = sum(1 for r in self._records if r.success)
        failures = total - successes
        success_rate = (successes / total) * 100
        total_cost = sum(r.cost_usd for r in self._records)
        total_duration = sum(r.duration_seconds for r in self._records)

        return (
            f"Actions: {total} | "
            f"Success: {successes} ({success_rate:.1f}%) | "
            f"Failures: {failures} | "
            f"Total cost: ${total_cost:.4f} | "
            f"Total time: {total_duration:.1f}s"
        )
