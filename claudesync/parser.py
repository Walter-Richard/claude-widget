from __future__ import annotations

import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

# Common install locations on macOS — checked in order. Used because launchd
# spawns processes with a minimal PATH and won't find Homebrew/npm-global bins
# unless we hand them an absolute path.
_CCUSAGE_CANDIDATES = [
    "/opt/homebrew/bin/ccusage",
    "/usr/local/bin/ccusage",
    str(Path.home() / ".npm-global" / "bin" / "ccusage"),
    str(Path.home() / ".volta" / "bin" / "ccusage"),
]


def _find_ccusage() -> str | None:
    for p in _CCUSAGE_CANDIDATES:
        if Path(p).is_file() and os.access(p, os.X_OK):
            return p
    return shutil.which("ccusage")


def _parse_ts(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(timezone.utc)


class CcusageError(Exception):
    """Raised when ccusage cannot be invoked or returns invalid output.

    Distinct from "ccusage ran cleanly and reported no active block" — the
    latter returns None and is a real fresh state.
    """


def get_active_block() -> dict | None:
    """Return the active billing block from ccusage.

    Returns:
        - dict if ccusage reports an active 5h block.
        - None if ccusage runs successfully but reports no active block
          (genuine fresh state — no recent activity).
    Raises:
        CcusageError if ccusage is missing, times out, exits non-zero,
        or returns malformed JSON. Callers should treat this as "unknown,
        keep prior state" rather than overwriting good data with fresh.
    """
    bin_path = _find_ccusage()
    if not bin_path:
        raise CcusageError("ccusage binary not found")

    # ccusage is a Node script — its bin is a shim that needs `node` on PATH.
    # launchd spawns us with a stripped PATH, so we extend it with the
    # directories where Homebrew/npm-global typically install node.
    env = os.environ.copy()
    extra_paths = ["/opt/homebrew/bin", "/usr/local/bin"]
    env["PATH"] = ":".join(extra_paths + [env.get("PATH", "")])
    try:
        result = subprocess.run(
            [bin_path, "blocks", "--active", "--json", "--offline"],
            capture_output=True,
            text=True,
            timeout=20,
            env=env,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        raise CcusageError(f"subprocess failed: {e}")
    if result.returncode != 0:
        raise CcusageError(f"exit {result.returncode}: {result.stderr.strip()}")
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError as e:
        raise CcusageError(f"invalid JSON: {e}")
    for block in data.get("blocks", []):
        if block.get("isActive") and not block.get("isGap"):
            return block
    return None


def get_usage_state() -> dict:
    """Return the current 5-hour billing window state, sourced from ccusage.

    Schema is unchanged so the widget's claude-usage.json contract holds.
    """
    block = get_active_block()
    now = datetime.now(timezone.utc)

    if not block:
        return {
            "is_fresh": True,
            "window_started_at": None,
            "window_resets_at": None,
            "minutes_remaining": None,
            "tokens_in_window": 0,
            "last_activity": None,
        }

    end_ts = _parse_ts(block["endTime"])
    minutes_remaining = max(0, int((end_ts - now).total_seconds() / 60))

    counts = block.get("tokenCounts", {})
    # Match Anthropic's rate-limit accounting: input + output, excluding cache.
    input_tokens = counts.get("inputTokens", 0)
    output_tokens = counts.get("outputTokens", 0)
    tokens_in_window = input_tokens + output_tokens

    return {
        "is_fresh": False,
        "window_started_at": block["startTime"],
        "window_resets_at": block["endTime"],
        "minutes_remaining": minutes_remaining,
        "tokens_in_window": tokens_in_window,
        "last_activity": block.get("actualEndTime"),
    }
