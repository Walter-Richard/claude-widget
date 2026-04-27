import subprocess
import sys
import textwrap
from pathlib import Path

PLIST_LABEL = "com.claudesync.sync"
PLIST_PATH = Path.home() / "Library" / "LaunchAgents" / f"{PLIST_LABEL}.plist"
LOG_DIR = Path.home() / ".claude-sync" / "logs"


def _plist_xml() -> str:
    python = sys.executable
    args_xml = "\n                ".join(
        f"<string>{a}</string>"
        for a in [python, "-m", "claudesync.cli", "sync"]
    )
    return textwrap.dedent(f"""\
        <?xml version="1.0" encoding="UTF-8"?>
        <!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
          "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
        <plist version="1.0">
        <dict>
            <key>Label</key>
            <string>{PLIST_LABEL}</string>
            <key>ProgramArguments</key>
            <array>
                {args_xml}
            </array>
            <key>StartInterval</key>
            <integer>300</integer>
            <key>RunAtLoad</key>
            <true/>
            <key>StandardOutPath</key>
            <string>{LOG_DIR}/claudesync.log</string>
            <key>StandardErrorPath</key>
            <string>{LOG_DIR}/claudesync.error.log</string>
        </dict>
        </plist>
    """)


def install() -> None:
    if sys.platform != "darwin":
        raise NotImplementedError(
            f"Auto-install is macOS-only for now. "
            f"See README for manual setup on {sys.platform}."
        )

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    PLIST_PATH.parent.mkdir(parents=True, exist_ok=True)
    PLIST_PATH.write_text(_plist_xml(), encoding="utf-8")

    # Unload silently in case a stale entry exists
    subprocess.run(["launchctl", "unload", str(PLIST_PATH)], capture_output=True)

    result = subprocess.run(
        ["launchctl", "load", str(PLIST_PATH)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"launchctl load failed: {result.stderr.strip()}")


def uninstall() -> None:
    if sys.platform != "darwin":
        raise NotImplementedError(
            f"Auto-uninstall is macOS-only for now. "
            f"See README for manual removal on {sys.platform}."
        )

    if PLIST_PATH.exists():
        subprocess.run(["launchctl", "unload", str(PLIST_PATH)], capture_output=True)
        PLIST_PATH.unlink()


def is_installed() -> bool:
    return sys.platform == "darwin" and PLIST_PATH.exists()
