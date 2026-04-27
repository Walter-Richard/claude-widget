# claude-widget

iPhone home screen widget that shows your Claude Code usage window — percent of tokens used, a live countdown to the window reset, and a pixel art robot that reacts to your usage state.

## How it works

[ccusage](https://github.com/ryoppippi/ccusage) reads Claude Code's local logs in `~/.claude/projects/` and reports the current 5-hour billing block. A small Python tool (`claude-sync`) wraps ccusage on a 1-minute cron via launchd, normalizes the output, and writes a tiny JSON file into your Scriptable iCloud folder. The widget on your phone reads that file and displays your usage state.

```
~/.claude/projects/**/*.jsonl       (Claude Code writes here)
        ↓
ccusage blocks --active --json      (computes the active 5h block)
        ↓
claude-sync (every minute)          (Python wrapper → JSON)
        ↓
~/.../Scriptable/claude-usage.json  (iCloud)
        ↓
ClaudeWidget.js                     (iPhone home screen widget)
```

The widget timer ticks down once per second on the phone using iOS's native timer text, so the countdown stays accurate even between widget refreshes. The percent and icon update when iOS re-renders the widget (every 15–30 min, sooner when tapped).

## Widget states

| State | Robot | Trigger |
|-------|-------|---------|
| Fresh | Happy | No active 5h block |
| Active | Normal | Block in use, < 80% of estimated token limit |
| Warning | Tired | 80%+ of estimated token limit used |
| Exhausted | Dead (red glow) | 95%+ of token limit |

## Requirements

- Mac (macOS 12+)
- Python 3.9+ with [pipx](https://pypa.github.io/pipx/) (`brew install pipx`)
- Node.js with npm (`brew install node`)
- iPhone with iCloud enabled
- [Scriptable](https://apps.apple.com/app/scriptable/id1405459188) (free, App Store)

## Installation

### 1. Install Scriptable on your iPhone first

Open Scriptable once on your iPhone with iCloud Drive enabled for it. This creates `~/Library/Mobile Documents/iCloud~dk~simonbs~Scriptable/Documents/` on your Mac, which is where the sync writes data.

### 2. Install ccusage

```bash
npm install -g ccusage
```

Verify it works:

```bash
ccusage blocks --active --json --offline
```

### 3. Install the sync tool from this repo

```bash
git clone https://github.com/Walter-Richard-GL/ClaudeWidget.git
cd ClaudeWidget
pipx install .
claude-sync install
```

`claude-sync install` writes a LaunchAgent that runs `claude-sync sync` every 60 seconds. It also runs an initial sync immediately.

### 4. Copy the widget files into Scriptable's iCloud folder

```bash
cp -r widget/* ~/Library/Mobile\ Documents/iCloud~dk~simonbs~Scriptable/Documents/
```

This copies `ClaudeWidget.js` and the four robot PNGs. iCloud propagates them to your iPhone within a minute or two.

### 5. Add the widget to your home screen

On iPhone:
1. Long-press your home screen → tap **+**
2. Search for **Scriptable**
3. Choose the **Small** widget size
4. Tap **Add Widget**
5. Tap the placeholder widget → set **Script** to **ClaudeWidget**

That's it. Tap the widget any time to force a fresh render.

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

This is a community estimate for Claude Max (input + output tokens, excluding cache). Adjust if your plan has a different limit — lower if the warning state never triggers, raise if it triggers too early.

## How the window is calculated

The window data comes directly from ccusage's `blocks --active --json` output. ccusage detects 5-hour billing blocks separated by 5h+ gaps in your message history and reports the currently active one with absolute `startTime` and `endTime`.

The widget reads `endTime` and uses it as the live countdown target, so the timer always counts down to the exact moment ccusage says the block ends — matching what `ccusage blocks --active` prints in the terminal.

## Troubleshooting

**Widget shows "FRESH" or stale data**
Run `claude-sync sync` on your Mac. Then on iPhone, tap the widget to force a re-render.

**`claude-sync sync` reports `is_fresh: true` but you've been using Claude Code**
Most likely ccusage isn't on the launchd PATH. Confirm with `which ccusage` — it should be at `/opt/homebrew/bin/ccusage` or `/usr/local/bin/ccusage`. The parser hard-codes those locations so launchd can find it.

**Widget timer is stuck**
The timer ticks live via iOS's `applyTimerStyle`. If it stops, the widget hasn't re-rendered since `window_resets_at` passed. Tap the widget — it'll re-read fresh data and re-arm the timer for the next block.

**Sync not running automatically**
Check `launchctl list | grep claudesync`. The status column should be `0` (last run succeeded). If it's `1` or `2`, look at `~/.claude-sync/logs/claudesync.error.log`.

**Token warning/exhausted triggers too early or late**
Adjust `TOKEN_LIMIT` in `widget/ClaudeWidget.js` and re-copy the file into the Scriptable iCloud folder.

## Uninstall

```bash
claude-sync uninstall
pipx uninstall claude-sync
npm uninstall -g ccusage
rm ~/Library/Mobile\ Documents/iCloud~dk~simonbs~Scriptable/Documents/claude-usage.json
rm ~/Library/Mobile\ Documents/iCloud~dk~simonbs~Scriptable/Documents/ClaudeWidget.js
rm ~/Library/Mobile\ Documents/iCloud~dk~simonbs~Scriptable/Documents/claude-*.png
```
