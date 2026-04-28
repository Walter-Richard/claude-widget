import sys
from datetime import datetime, timezone


def cmd_sync() -> None:
    from claudesync.parser import get_usage_state, CcusageError
    from claudesync.writer import write_usage

    try:
        state = get_usage_state()
    except CcusageError as e:
        # Don't overwrite a good data file with a bogus "fresh" snapshot
        # just because ccusage hiccuped. Skip this cycle; next minute we try
        # again. The widget keeps showing the last known-good state.
        print(f"ccusage transient error, keeping last sync: {e}", file=sys.stderr)
        return
    write_usage(state)


def cmd_install() -> None:
    from claudesync.installer import install, is_installed
    from claudesync.parser import get_usage_state
    from claudesync.writer import write_usage, get_output_path

    try:
        install()
        print("✓ Background sync installed — runs every minute on login")
    except NotImplementedError as e:
        print(f"  Note: {e}")

    state = get_usage_state()
    path, is_icloud = write_usage(state)

    if is_icloud:
        print(f"✓ Synced to iCloud Scriptable folder")
    else:
        print(f"✓ Synced to {path}")
        print("  Scriptable iCloud folder not found — open Scriptable on your iPhone,")
        print("  enable iCloud in settings, then run 'claude-sync sync' again.")

    _print_state(state)


def cmd_uninstall() -> None:
    from claudesync.installer import uninstall

    try:
        uninstall()
        print("✓ Background sync removed")
    except NotImplementedError as e:
        print(f"  Note: {e}")


def cmd_preview() -> None:
    from claudesync.preview import run
    no_open = "--no-open" in sys.argv
    run(open_browser=not no_open)


def cmd_status() -> None:
    from claudesync.parser import get_usage_state
    from claudesync.writer import get_output_path

    state = get_usage_state()
    path, is_icloud = get_output_path()
    dest = "iCloud (Scriptable)" if is_icloud else str(path)
    print(f"Output: {dest}")
    _print_state(state)


def _print_state(state: dict) -> None:
    if state["is_fresh"]:
        print("Window: fresh — full 5 hours available")
        return

    mins = state["minutes_remaining"]
    h, m = divmod(mins, 60)
    time_str = f"{h}h {m}m" if h else f"{m}m"

    resets_at = state.get("window_resets_at")
    if resets_at:
        dt = datetime.fromisoformat(resets_at).astimezone()
        reset_str = dt.strftime("%-I:%M %p") if sys.platform != "win32" else dt.strftime("%I:%M %p").lstrip("0")
    else:
        reset_str = "—"

    print(f"Window: {time_str} remaining · resets {reset_str}")
    print(f"Tokens: {state['tokens_in_window']:,} this window")


COMMANDS = {
    "install": cmd_install,
    "uninstall": cmd_uninstall,
    "sync": cmd_sync,
    "status": cmd_status,
    "preview": cmd_preview,
}


def main() -> None:
    args = sys.argv[1:]

    if not args or args[0] not in COMMANDS:
        print("claude-sync — Claude Code usage widget sync")
        print()
        print("Usage:  claude-sync <command>")
        print()
        print("Commands:")
        print("  install    Install background sync (runs every 5 min)")
        print("  uninstall  Remove background sync")
        print("  sync       Run one sync cycle now")
        print("  status     Show current window state")
        print("  preview    Open browser widget preview at localhost:7823")
        sys.exit(0 if not args else 1)

    try:
        COMMANDS[args[0]]()
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
