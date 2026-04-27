// ClaudeWidget — Claude Code usage window tracker
// Small (2×2) home screen widget.
//
// SETUP:
// 1. Copy these 4 images into iCloud Drive/Scriptable/:
//    - claude-happy.png   (fresh window)
//    - claude-normal.png  (active, normal usage)
//    - claude-tired.png   (warning, running out)
//    - claude-dead.png    (depleted)
// 2. Drop this file in iCloud Drive/Scriptable/
// 3. Add a Scriptable small widget → select "ClaudeWidget"

const DATA_FILE   = "claude-usage.json"
const TOKEN_LIMIT = 900_000
const ARC_RADIUS  = 58
const ARC_WIDTH   = 7
const SIZE        = 155  // small widget logical size

// ─── Images ──────────────────────────────────────────────────────────────────

const IMAGE_NAMES = {
  fresh:     "claude-happy.png",
  active:    "claude-normal.png",
  warning:   "claude-tired.png",
  exhausted: "claude-dead.png",
}

async function loadImage(name) {
  const fm = FileManager.iCloud()
  const path = fm.joinPath(fm.documentsDirectory(), name)
  if (!fm.fileExists(path)) return null
  try {
    if (!fm.isFileDownloaded(path)) await fm.downloadFileFromiCloud(path)
    return fm.readImage(path)
  } catch (_) {
    return null
  }
}

// ─── Data ─────────────────────────────────────────────────────────────────────

async function loadData() {
  const fm = FileManager.iCloud()
  const path = fm.joinPath(fm.documentsDirectory(), DATA_FILE)
  if (!fm.fileExists(path)) return null
  try {
    if (!fm.isFileDownloaded(path)) await fm.downloadFileFromiCloud(path)
    return JSON.parse(fm.readString(path))
  } catch (_) {
    return null
  }
}

// ─── State ───────────────────────────────────────────────────────────────────

function deriveState(d) {
  if (!d || d.is_fresh || (d.minutes_remaining ?? 0) <= 0) return "fresh"
  const r = d.tokens_in_window / TOKEN_LIMIT
  if (r >= 0.95) return "exhausted"
  if (r >= 0.80) return "warning"
  return "active"
}

const ACCENT = {
  fresh:     new Color("#34d399"),
  active:    new Color("#a78bfa"),
  warning:   new Color("#f59e0b"),
  exhausted: new Color("#f87171"),
}

// ─── Formatting ──────────────────────────────────────────────────────────────

function fmtTime(mins) {
  if (!mins || mins <= 0) return null
  const h = Math.floor(mins / 60), m = mins % 60
  return h > 0 ? `${h}h ${m}m` : `${m}m`
}

function fmtReset(iso) {
  if (!iso) return null
  return new Date(iso).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })
}

// ─── Canvas renderer ─────────────────────────────────────────────────────────

async function render(data, state) {
  const accent = ACCENT[state]
  const ratio = state === "fresh" ? 1.0
              : Math.max(0, Math.min(1, (data?.minutes_remaining ?? 0) / 300))

  const ctx = new DrawContext()
  ctx.size = new Size(SIZE, SIZE)
  ctx.opaque = true
  ctx.respectScreenScale = true

  // ── Background ──
  ctx.setFillColor(new Color("#000000"))
  ctx.fillRect(new Rect(0, 0, SIZE, SIZE))

  // Dead state red ambient glow
  if (state === "exhausted") {
    ctx.setFillColor(new Color("#f87171", 0.06))
    ctx.fillEllipse(new Rect(SIZE/2 - 60, SIZE/2 - 50, 120, 100))
  }

  const cx = SIZE / 2
  const cy = SIZE / 2

  // ── Arc track ──
  ctx.setStrokeColor(new Color("#ffffff", 0.06))
  ctx.setLineWidth(ARC_WIDTH)
  const track = new Path()
  track.addArc(new Point(cx, cy), ARC_RADIUS, 0, 2 * Math.PI, true)
  ctx.addPath(track)
  ctx.strokePath()

  // ── Arc fill ──
  if (ratio > 0.01) {
    ctx.setStrokeColor(accent)
    ctx.setLineWidth(ARC_WIDTH)
    const startAngle = -Math.PI / 2
    const endAngle = startAngle + 2 * Math.PI * ratio
    const arc = new Path()
    arc.addArc(new Point(cx, cy), ARC_RADIUS, startAngle, endAngle, false)
    ctx.addPath(arc)
    ctx.strokePath()
  }

  // ── Robot image ──
  const imgName = IMAGE_NAMES[state]
  const img = await loadImage(imgName)
  if (img) {
    // Center robot slightly above center to leave room for time text below
    const imgW = 68, imgH = 56
    const imgX = cx - imgW / 2
    const imgY = cy - imgH / 2 - 10
    ctx.drawImageInRect(img, new Rect(imgX, imgY, imgW, imgH))
  }

  // ── Time text ──
  const timeStr = state === "fresh"    ? "FRESH"
                : state === "exhausted" ? "DEAD"
                : (fmtTime(data?.minutes_remaining) ?? "—")

  ctx.setFont(Font.boldSystemFont(14))
  ctx.setTextColor(accent)
  ctx.drawTextInRect(timeStr, new Rect(0, cy + 18, SIZE, 20))

  // ── Reset time (small, bottom) ──
  const resetStr = data?.window_resets_at ? `↻ ${fmtReset(data.window_resets_at)}` : ""
  if (resetStr) {
    ctx.setFont(Font.systemFont(9))
    ctx.setTextColor(new Color("#3a3a3c"))
    ctx.drawTextInRect(resetStr, new Rect(0, SIZE - 20, SIZE, 14))
  }

  return ctx.getImage()
}

// ─── Widget ──────────────────────────────────────────────────────────────────

async function buildWidget() {
  const data = await loadData()
  const state = deriveState(data)

  const w = new ListWidget()
  w.backgroundColor = new Color("#000000")
  w.setPadding(0, 0, 0, 0)

  const rendered = await render(data, state)
  const img = w.addImage(rendered)
  img.imageSize = new Size(SIZE, SIZE)
  img.centerAlignImage()
  img.applyFillingContentMode()

  return w
}

// ─── Entry point ─────────────────────────────────────────────────────────────

const widget = await buildWidget()

if (config.runsInWidget) {
  Script.setWidget(widget)
} else {
  await widget.presentSmall()
}

Script.complete()
