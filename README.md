# claude-widget

iPhone home screen widget that shows your Claude Code usage window — time remaining, reset clock, and a pixel art robot that reacts to your usage state.

![Widget states: fresh (happy robot), active (normal robot), warning (tired robot), exhausted (dead robot with red glow)]

## How it works

Claude Code writes a log of every message you send to `~/.claude/projects/` on your Mac. A lightweight background script reads those logs every 5 minutes, calculates your current 5-hour usage window, and writes a tiny JSON file to your Scriptable iCloud folder. The widget on your phone reads that file and displays your usage state.

```
~/.claude/projects/**/*.jsonl  (Claude Code writes here)
         ↓  every 5 min, in background
   claude-sync  →  claude-usage.json  →  iCloud  →  widget
```

No account needed. No server. Data never leaves your devices.

## Widget states

| State | Robot | Trigger |
|-------|-------|---------|
| Fresh | Happy | No usage in last 5h — full window available |
| Active | Normal | Window in use, plenty of time left |
| Warning | Tired | 80%+ of estimated token limit used |
| Exhausted | Dead (red glow) | 95%+ of token limit — likely rate limited |

## Requirements

- Mac (macOS 12+)
- Python 3.9+
- iPhone with iCloud enabled
- [Scriptable](https://apps.apple.com/app/scriptable/id1405459188) (free, App Store)

## Installation

### 1. Install the sync script

```bash
pip install claude-sync
claude-sync install
```

This installs a LaunchAgent that runs `claude-sync` every 5 minutes on login. It also runs an initial sync immediately.

### 2. Copy the widget to Scriptable

```bash
cp -r widget/* ~/Library/Mobile\ Documents/iCloud~dk~simonbs~Scriptable/Documents/
```

This copies `ClaudeWidget.js` and the four robot PNG images into Scriptable's iCloud folder. They'll appear on your iPhone within a minute or two.

### 3. Add the widget to your home screen

On iPhone:
1. Long-press your home screen → tap **+**
2. Search for **Scriptable**
3. Choose the **Small** widget size
4. Tap **Add Widget**
5. Tap the widget → set **Script** to **ClaudeWidget**

That's it.

## Commands

```bash
claude-sync status      # show current window state in terminal
claude-sync sync        # run one sync cycle manually
claude-sync install     # install background sync (LaunchAgent)
claude-sync uninstall   # remove background sync
claude-sync preview     # open browser preview at localhost:7823
```

## Configuration

The token limit used to determine warning/exhausted states is set in `widget/ClaudeWidget.js`:

```js
const TOKEN_LIMIT = 900_000
```

This is a community estimate for Claude Max. Adjust it if your plan has a different limit — lower it if the warning state never triggers, raise it if it triggers too early.

## How the window is calculated

The 5-hour window starts from the **first message** you sent in the last 5 hours. As that message ages past 5 hours, the window resets and usage becomes available again.

```
window_started_at  = timestamp of oldest message in last 5h
window_resets_at   = window_started_at + 5 hours
minutes_remaining  = window_resets_at - now
```

If there are no messages in the last 5 hours, the window is considered fresh.

## Troubleshooting

**Widget shows "No data yet"**
Run `claude-sync sync` on your Mac and wait a minute for iCloud to sync.

**iCloud folder not found**
Open Scriptable on your iPhone and make sure iCloud sync is enabled in Settings. Then re-run the install `cp` command.

**Sync not running automatically**
Check that the LaunchAgent loaded: `launchctl list | grep claudesync`. If missing, run `claude-sync install` again.

**Token warning/exhausted triggers too early or late**
Adjust `TOKEN_LIMIT` in `ClaudeWidget.js` and re-copy the file to your Scriptable folder.

## Uninstall

```bash
claude-sync uninstall
rm ~/Library/Mobile\ Documents/iCloud~dk~simonbs~Scriptable/Documents/claude-usage.json
rm ~/Library/Mobile\ Documents/iCloud~dk~simonbs~Scriptable/Documents/ClaudeWidget.js
rm ~/Library/Mobile\ Documents/iCloud~dk~simonbs~Scriptable/Documents/claude-*.png
```
