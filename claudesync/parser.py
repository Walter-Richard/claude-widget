from __future__ import annotations

import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

WINDOW_HOURS = 5
CLAUDE_DIR = Path.home() / ".claude" / "projects"


def _parse_ts(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(timezone.utc)


def scan_messages(since: datetime | None = None) -> list[dict]:
    """Return assistant messages with usage data from the last WINDOW_HOURS hours."""
    if since is None:
        since = datetime.now(timezone.utc) - timedelta(hours=WINDOW_HOURS)

    messages = []
    if not CLAUDE_DIR.exists():
        return messages

    for jsonl_file in CLAUDE_DIR.rglob("*.jsonl"):
        try:
            with open(jsonl_file, encoding="utf-8", errors="replace") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        record = json.loads(line)
                    except json.JSONDecodeError:
                        continue

                    if record.get("type") != "assistant":
                        continue

                    usage = record.get("message", {}).get("usage")
                    if not usage:
                        continue

                    ts_str = record.get("timestamp")
                    if not ts_str:
                        continue

                    try:
                        ts = _parse_ts(ts_str)
                    except (ValueError, TypeError):
                        continue

                    if ts < since:
                        continue

                    messages.append(
                        {
                            "timestamp": ts,
                            "input_tokens": usage.get("input_tokens", 0),
                            "output_tokens": usage.get("output_tokens", 0),
                            "cache_read_tokens": usage.get("cache_read_input_tokens", 0),
                            "cache_creation_tokens": usage.get("cache_creation_input_tokens", 0),
                        }
                    )
        except (OSError, PermissionError):
            continue

    return sorted(messages, key=lambda m: m["timestamp"])


def calculate_window(messages: list[dict]) -> dict:
    """Derive current window state from a sorted list of recent messages."""
    now = datetime.now(timezone.utc)

    if not messages:
        return {
            "is_fresh": True,
            "window_started_at": None,
            "window_resets_at": None,
            "minutes_remaining": None,
            "tokens_in_window": 0,
            "last_activity": None,
        }

    window_started_at = messages[0]["timestamp"]
    window_resets_at = window_started_at + timedelta(hours=WINDOW_HOURS)
    minutes_remaining = max(0, int((window_resets_at - now).total_seconds() / 60))

    tokens_in_window = sum(
        m["input_tokens"] + m["output_tokens"] for m in messages
    )

    return {
        "is_fresh": False,
        "window_started_at": window_started_at.isoformat(),
        "window_resets_at": window_resets_at.isoformat(),
        "minutes_remaining": minutes_remaining,
        "tokens_in_window": tokens_in_window,
        "last_activity": messages[-1]["timestamp"].isoformat(),
    }


def get_usage_state() -> dict:
    return calculate_window(scan_messages())
