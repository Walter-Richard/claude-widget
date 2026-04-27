// ClaudeWidget — Claude Code usage window tracker
// Small (2×2) home screen widget.

const DATA_FILE   = "claude-usage.json"
const TOKEN_LIMIT = 900_000
const SIZE        = 165
const ARC_RADIUS  = 70
const ARC_WIDTH   = 8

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

// Live minutes-until-reset derived from the absolute `window_resets_at`
// timestamp in the JSON (immune to sync staleness up to 5 min).
function liveMinutesRemaining(d) {
  if (!d || !d.window_resets_at) return null
  const resetMs = Date.parse(d.window_resets_at)
  if (isNaN(resetMs)) return null
  const diffMin = Math.round((resetMs - Date.now()) / 60000)
  return Math.max(0, diffMin)
}

function deriveState(d) {
  const remaining = liveMinutesRemaining(d)
  if (!d || d.is_fresh || remaining == null || remaining <= 0) return "fresh"
  const r = (d.tokens_in_window ?? 0) / TOKEN_LIMIT
  if (r >= 0.95) return "exhausted"
  if (r >= 0.80) return "warning"
  return "active"
}

function usagePercent(d, state) {
  if (state === "fresh") return 0
  const r = (d?.tokens_in_window ?? 0) / TOKEN_LIMIT
  return Math.max(0, Math.min(100, Math.round(r * 100)))
}

// State → glow / accent color (hex)
const GLOW_HEX = {
  fresh:     "#34d399",
  active:    "#a78bfa",
  warning:   "#f59e0b",
  exhausted: "#f87171",
}

// ─── Color utilities ─────────────────────────────────────────────────────────

function hexToRgb(h) {
  h = h.replace("#", "")
  return [parseInt(h.slice(0,2),16), parseInt(h.slice(2,4),16), parseInt(h.slice(4,6),16)]
}
function rgbToHex(r, g, b) {
  return "#" + [r,g,b].map(v => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2,"0")).join("")
}
function lerpHex(a, b, t) {
  const [ar,ag,ab] = hexToRgb(a), [br,bg,bb] = hexToRgb(b)
  return rgbToHex(ar+(br-ar)*t, ag+(bg-ag)*t, ab+(bb-ab)*t)
}

// Single bar color based on USED level (low = green, high = red)
function levelHex(p) {
  if (p < 50) return "#22c55e"  // green
  if (p < 80) return "#facc15"  // yellow
  if (p < 95) return "#fb923c"  // orange
  return "#ef4444"              // red
}
function percentColor(p) { return new Color(levelHex(p)) }

// ─── Formatting ──────────────────────────────────────────────────────────────

function fmtTime(mins) {
  if (mins == null || mins <= 0) return "--"
  const h = Math.floor(mins / 60), m = mins % 60
  const hh = String(h).padStart(2, "0")
  const mm = String(m).padStart(2, "0")
  return `${hh}h ${mm}m`
}

// ─── Drawing helpers ─────────────────────────────────────────────────────────

function drawCenteredText(ctx, text, y, font, color, height = 22) {
  ctx.setFont(font)
  ctx.setTextColor(color)
  ctx.setTextAlignedCenter()
  ctx.drawTextInRect(text, new Rect(0, y, SIZE, height))
}

// ─── Renderer ────────────────────────────────────────────────────────────────

async function render(data, state) {
  const ctx = new DrawContext()
  ctx.size = new Size(SIZE, SIZE)
  ctx.opaque = true
  ctx.respectScreenScale = true

  // Background
  ctx.setFillColor(new Color("#242424"))
  ctx.fillRect(new Rect(0, 0, SIZE, SIZE))

  const cx = SIZE / 2, cy = SIZE / 2
  const percent = usagePercent(data, state)
  const ratio = percent / 100

  // ── Dim base ring ──
  ctx.setStrokeColor(new Color("#ffffff", 0.05))
  ctx.setLineWidth(ARC_WIDTH)
  const base = new Path()
  base.addEllipse(new Rect(cx - ARC_RADIUS, cy - ARC_RADIUS, ARC_RADIUS * 2, ARC_RADIUS * 2))
  ctx.addPath(base)
  ctx.strokePath()

  // ── Filled arc — single color by usage level, with rounded end caps ──
  if (ratio > 0.005) {
    const barHex = levelHex(percent)
    const barColor = new Color(barHex)
    const startAngle = -Math.PI / 2
    const totalAngle = 2 * Math.PI * ratio
    const endAngle = startAngle + totalAngle
    const segs = Math.max(40, Math.ceil(160 * ratio))

    // Polyline approximation of the arc
    const arc = new Path()
    arc.move(new Point(cx + ARC_RADIUS * Math.cos(startAngle), cy + ARC_RADIUS * Math.sin(startAngle)))
    for (let i = 1; i <= segs; i++) {
      const a = startAngle + totalAngle * (i / segs)
      arc.addLine(new Point(cx + ARC_RADIUS * Math.cos(a), cy + ARC_RADIUS * Math.sin(a)))
    }
    ctx.setStrokeColor(barColor)
    ctx.setLineWidth(ARC_WIDTH)
    ctx.addPath(arc)
    ctx.strokePath()

    // Rounded caps (filled circles at start + leading end)
    const r = ARC_WIDTH / 2
    ctx.setFillColor(barColor)
    const sx = cx + ARC_RADIUS * Math.cos(startAngle)
    const sy = cy + ARC_RADIUS * Math.sin(startAngle)
    ctx.fillEllipse(new Rect(sx - r, sy - r, r * 2, r * 2))
    const ex = cx + ARC_RADIUS * Math.cos(endAngle)
    const ey = cy + ARC_RADIUS * Math.sin(endAngle)
    ctx.fillEllipse(new Rect(ex - r, ey - r, r * 2, r * 2))
  }

  // Robot sits slightly below center so the % number above and reset clock
  // below both stay inside the ring.
  const robotCenterY = cy + 8

  // ── Tight radial glow behind robot (skip for "exhausted" — built-in halo) ──
  if (state !== "exhausted") {
    // Match the progress-bar color so the glow tracks usage level. Kept tight
    // so it reads as a hint of state rather than swallowing the robot.
    const glowHex = levelHex(percent)
    const maxR = 28
    const layers = 22
    for (let i = layers; i >= 1; i--) {
      const t = i / layers          // 1 at outer edge, ~0 at center
      const r = t * maxR
      const alpha = 0.018 * (1 + (1 - t) * 0.5)
      ctx.setFillColor(new Color(glowHex, alpha))
      ctx.fillEllipse(new Rect(cx - r, robotCenterY - r, r * 2, r * 2))
    }
  }

  // ── Robot image (scaled by real aspect ratio) ──
  const img = await loadImage(IMAGE_NAMES[state])
  if (img) {
    // "exhausted" image bbox includes a halo extending below the robot, so
    // its solid body is offset ~11% above the image center. Render it a bit
    // bigger AND shift the rect down so the robot lands at robotCenterY.
    const targetRobotHeight = state === "exhausted" ? 48 : 34
    const aspect = img.size.width / img.size.height
    const imgH = targetRobotHeight
    const imgW = imgH * aspect
    const yShift = state === "exhausted" ? imgH * 0.111 : 0
    ctx.drawImageInRect(img, new Rect(
      cx - imgW / 2,
      robotCenterY - imgH / 2 + yShift,
      imgW, imgH
    ))
  }

  // ── Top stack: AI USAGE / NN% ──
  drawCenteredText(ctx, "AI USAGE", 28,
    Font.semiboldSystemFont(9), new Color("#a1a1aa"), 12)

  drawCenteredText(ctx, `${percent}%`, 38,
    Font.boldSystemFont(24), percentColor(percent), 28)

  // ── Bottom label only — actual timer is overlaid as a live native widget
  // element in buildWidget() so it ticks every second without a script re-run.
  const bottomLabel = state === "fresh" ? "READY" : "RESETS IN"
  drawCenteredText(ctx, bottomLabel, 116,
    Font.semiboldSystemFont(9), new Color("#a1a1aa"), 12)

  return ctx.getImage()
}

// ─── Widget ──────────────────────────────────────────────────────────────────

// ─── Home screen small widget ────────────────────────────────────────────────
// Note: no widget.url is set — tapping the widget runs the script in
// Scriptable, which forces a fresh render with up-to-date data.

async function buildHomeSmall(data, state) {
  const w = new ListWidget()
  w.backgroundColor = new Color("#242424")

  // Hint iOS to re-render every minute. iOS enforces its own widget refresh
  // budget so this is advisory; the live timer below ticks regardless.
  w.refreshAfterDate = new Date(Date.now() + 60 * 1000)

  // Use the canvas as the widget background so we can overlay live native text
  // (the timer) on top of it.
  const rendered = await render(data, state)
  w.backgroundImage = rendered

  // Bottom inset positions the timer over the spot reserved for it in the
  // canvas (matches y≈126 in the 165pt canvas).
  w.setPadding(0, 0, 22, 0)

  // Push the native timer toward the bottom.
  w.addSpacer()

  const row = w.addStack()
  row.addSpacer()

  if (state === "fresh") {
    const t = row.addText("FRESH")
    t.font = Font.boldSystemFont(12)
    t.textColor = new Color("#22c55e")
    t.centerAlignText()
  } else {
    const resetMs = Date.parse(data.window_resets_at)
    const t = row.addDate(new Date(resetMs))
    t.applyTimerStyle()
    t.font = Font.boldSystemFont(12)
    t.textColor = new Color("#ffffff")
    t.centerAlignText()
  }

  row.addSpacer()
  return w
}

async function buildWidget() {
  const data = await loadData()
  const state = deriveState(data)
  return buildHomeSmall(data, state)
}

// ─── Entry point ─────────────────────────────────────────────────────────────

const widget = await buildWidget()

if (config.runsInWidget) {
  Script.setWidget(widget)
} else {
  await widget.presentSmall()
}

Script.complete()
