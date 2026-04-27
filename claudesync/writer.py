from __future__ import annotations

import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

FILE_NAME = "claude-usage.json"


def _scriptable_icloud_dir() -> Path | None:
    if sys.platform == "darwin":
        p = (
            Path.home()
            / "Library"
            / "Mobile Documents"
            / "iCloud~dk~simonbs~Scriptable"
            / "Documents"
        )
        return p if p.exists() else None

    if sys.platform == "win32":
        # iCloud for Windows mounts under the user profile
        for candidate in [
            Path.home() / "iCloudDrive" / "Scriptable",
            Path(os.environ.get("USERPROFILE", "")) / "iCloudDrive" / "Scriptable",
        ]:
            if candidate.exists():
                return candidate

    return None


def _fallback_dir() -> Path:
    d = Path.home() / ".claude-sync"
    d.mkdir(exist_ok=True)
    return d


def get_output_path() -> tuple[Path, bool]:
    """Return (output_path, is_icloud)."""
    icloud = _scriptable_icloud_dir()
    if icloud:
        return icloud / FILE_NAME, True
    return _fallback_dir() / FILE_NAME, False


def write_usage(state: dict) -> tuple[Path, bool]:
    """Atomically write the usage JSON. Returns (path, is_icloud)."""
    output_path, is_icloud = get_output_path()

    payload = {"synced_at": datetime.now(timezone.utc).isoformat(), **state}

    tmp_fd, tmp_path = tempfile.mkstemp(
        dir=output_path.parent,
        prefix=".claude-usage-",
        suffix=".tmp",
    )
    try:
        with os.fdopen(tmp_fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, default=str)
        os.replace(tmp_path, output_path)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise

    return output_path, is_icloud
