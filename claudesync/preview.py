from __future__ import annotations

import base64
import json
import math
import webbrowser
from datetime import datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

PORT = 7823

DOWNLOADS = Path.home() / "Downloads"

ICON_FILES = {
    "happy":  "IconHappy(NewContext).png",
    "normal": "IconNormalState(NoSessionOrLotsOfUsage).png",
    "tired":  "IconTired(ContextRunningOut).png",
    "dead":   "IconDead(ContextWindowDepleted).png",
}

TOKEN_LIMIT = 900_000


def _load_icons() -> dict[str, str | None]:
    icons: dict[str, str | None] = {}
    for key, filename in ICON_FILES.items():
        path = DOWNLOADS / filename
        if path.exists():
            data = path.read_bytes()
            icons[key] = f"data:image/png;base64,{base64.b64encode(data).decode()}"
        else:
            icons[key] = None
    return icons


# ─── Fake states ─────────────────────────────────────────────────────────────

def _fake(kind: str) -> dict:
    now = datetime.now(timezone.utc)
    if kind == "fresh":
        return {"synced_at": now.isoformat(), "is_fresh": True,
                "window_started_at": None, "window_resets_at": None,
                "minutes_remaining": None, "tokens_in_window": 0, "last_activity": None}
    if kind == "active":
        s = now - timedelta(hours=2)
        return {"synced_at": (now - timedelta(minutes=3)).isoformat(), "is_fresh": False,
                "window_started_at": s.isoformat(),
                "window_resets_at": (s + timedelta(hours=5)).isoformat(),
                "minutes_remaining": 178, "tokens_in_window": 310_000,
                "last_activity": (now - timedelta(minutes=4)).isoformat()}
    if kind == "warning":
        s = now - timedelta(hours=3, minutes=30)
        return {"synced_at": (now - timedelta(minutes=1)).isoformat(), "is_fresh": False,
                "window_started_at": s.isoformat(),
                "window_resets_at": (s + timedelta(hours=5)).isoformat(),
                "minutes_remaining": 72, "tokens_in_window": 760_000,
                "last_activity": (now - timedelta(minutes=8)).isoformat()}
    if kind == "exhausted":
        s = now - timedelta(hours=4, minutes=15)
        return {"synced_at": (now - timedelta(minutes=2)).isoformat(), "is_fresh": False,
                "window_started_at": s.isoformat(),
                "window_resets_at": (s + timedelta(hours=5)).isoformat(),
                "minutes_remaining": 45, "tokens_in_window": 895_000,
                "last_activity": (now - timedelta(minutes=45)).isoformat()}
    return _fake("fresh")


# ─── HTML ─────────────────────────────────────────────────────────────────────

def _build_html(icons: dict[str, str | None]) -> str:
    # Inject icon data URLs as a JS object
    icons_js = json.dumps({k: v for k, v in icons.items()})

    # Fallback pixel-art SVG faces (used when image files aren't found)
    FALLBACK_SVG = {
        "happy":  '<svg viewBox="0 0 80 70"><rect x="15" y="5" width="50" height="40" rx="3" fill="#c1694f"/><rect x="5" y="25" width="12" height="12" rx="1" fill="#c1694f"/><rect x="63" y="25" width="12" height="12" rx="1" fill="#c1694f"/><rect x="21" y="50" width="8" height="18" rx="1" fill="#c1694f"/><rect x="32" y="50" width="8" height="18" rx="1" fill="#c1694f"/><rect x="44" y="50" width="8" height="18" rx="1" fill="#c1694f"/><rect x="55" y="50" width="8" height="18" rx="1" fill="#c1694f"/><rect x="24" y="16" width="10" height="6" rx="1" fill="#222"/><rect x="20" y="22" width="4" height="4" rx="0" fill="#222"/><rect x="30" y="22" width="4" height="4" rx="0" fill="#222"/><rect x="46" y="16" width="10" height="6" rx="1" fill="#222"/><rect x="46" y="22" width="4" height="4" rx="0" fill="#222"/><rect x="52" y="22" width="4" height="4" rx="0" fill="#222"/></svg>',
        "normal": '<svg viewBox="0 0 80 70"><rect x="15" y="5" width="50" height="40" rx="3" fill="#c1694f"/><rect x="5" y="25" width="12" height="12" rx="1" fill="#c1694f"/><rect x="63" y="25" width="12" height="12" rx="1" fill="#c1694f"/><rect x="21" y="50" width="8" height="18" rx="1" fill="#c1694f"/><rect x="32" y="50" width="8" height="18" rx="1" fill="#c1694f"/><rect x="44" y="50" width="8" height="18" rx="1" fill="#c1694f"/><rect x="55" y="50" width="8" height="18" rx="1" fill="#c1694f"/><rect x="23" y="22" width="14" height="6" rx="1" fill="#222"/><rect x="43" y="22" width="14" height="6" rx="1" fill="#222"/></svg>',
        "tired":  '<svg viewBox="0 0 80 70"><rect x="15" y="5" width="50" height="40" rx="3" fill="#c1694f"/><rect x="5" y="25" width="12" height="12" rx="1" fill="#c1694f"/><rect x="63" y="25" width="12" height="12" rx="1" fill="#c1694f"/><rect x="21" y="50" width="8" height="18" rx="1" fill="#c1694f"/><rect x="32" y="50" width="8" height="18" rx="1" fill="#c1694f"/><rect x="44" y="50" width="8" height="18" rx="1" fill="#c1694f"/><rect x="55" y="50" width="8" height="18" rx="1" fill="#c1694f"/><rect x="23" y="20" width="14" height="4" rx="1" fill="#222"/><rect x="43" y="20" width="14" height="4" rx="1" fill="#222"/></svg>',
        "dead":   '<svg viewBox="0 0 80 70"><rect x="15" y="5" width="50" height="40" rx="3" fill="#f87171"/><rect x="5" y="25" width="12" height="12" rx="1" fill="#f87171"/><rect x="63" y="25" width="12" height="12" rx="1" fill="#f87171"/><rect x="21" y="50" width="8" height="18" rx="1" fill="#f87171"/><rect x="32" y="50" width="8" height="18" rx="1" fill="#f87171"/><rect x="44" y="50" width="8" height="18" rx="1" fill="#f87171"/><rect x="55" y="50" width="8" height="18" rx="1" fill="#f87171"/><line x1="22" y1="16" x2="32" y2="26" stroke="#333" stroke-width="4" stroke-linecap="round"/><line x1="32" y1="16" x2="22" y2="26" stroke="#333" stroke-width="4" stroke-linecap="round"/><line x1="48" y1="16" x2="58" y2="26" stroke="#333" stroke-width="4" stroke-linecap="round"/><line x1="58" y1="16" x2="48" y2="26" stroke="#333" stroke-width="4" stroke-linecap="round"/></svg>',
    }
    fallback_js = json.dumps(FALLBACK_SVG)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>ClaudeWidget Preview</title>
<style>
*, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  background: #000;
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", sans-serif;
  color: #fff;
  min-height: 100vh;
  padding: 48px 32px 80px;
}}
.section-label {{
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: #3a3a3c;
  margin-bottom: 20px;
}}
section {{ margin-bottom: 56px; }}

/* ── Small widget ── */
.widget {{
  width: 155px;
  height: 155px;
  border-radius: 26px;
  background: #000;
  position: relative;
  overflow: hidden;
  border: 0.5px solid rgba(255,255,255,0.05);
  flex-shrink: 0;
}}
/* Dead state red glow */
.widget.exhausted {{
  box-shadow: 0 0 40px 8px rgba(248,113,113,0.18), inset 0 0 30px rgba(248,113,113,0.06);
}}
.widget.fresh {{
  box-shadow: 0 0 32px 4px rgba(52,211,153,0.08);
}}

/* Arc SVG fills the widget */
.arc-layer {{
  position: absolute;
  top: 0; left: 0;
  width: 100%; height: 100%;
}}

/* Robot image centered in arc */
.robot-wrap {{
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -58%);
  width: 72px;
  height: 60px;
  display: flex;
  align-items: center;
  justify-content: center;
}}
.robot-wrap img {{
  width: 100%;
  height: 100%;
  object-fit: contain;
  image-rendering: pixelated;
}}
.robot-wrap svg {{
  width: 100%;
  height: 100%;
}}

/* Time text below robot */
.time-txt {{
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, 22px);
  font-size: 15px;
  font-weight: 700;
  letter-spacing: -0.02em;
  text-align: center;
  white-space: nowrap;
  line-height: 1;
}}
.reset-txt {{
  position: absolute;
  bottom: 12px;
  left: 0; right: 0;
  text-align: center;
  font-size: 9px;
  color: #3a3a3c;
  letter-spacing: 0.02em;
}}

/* ── Grid ── */
.grid {{
  display: flex;
  flex-wrap: wrap;
  gap: 24px;
  align-items: flex-end;
}}
.w-wrap {{
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}}
.w-label {{
  font-size: 9px;
  color: #48484a;
  text-transform: uppercase;
  letter-spacing: 0.08em;
}}

/* ── Live row ── */
.live-row {{
  display: flex;
  gap: 36px;
  flex-wrap: wrap;
  align-items: flex-start;
}}
.raw-panel {{
  background: #0c0c0c;
  border: 0.5px solid #1c1c1e;
  border-radius: 12px;
  padding: 14px;
  font-family: "SF Mono","Fira Code",monospace;
  font-size: 10.5px;
  color: #636366;
  white-space: pre;
  overflow-x: auto;
  line-height: 1.6;
  max-width: 300px;
}}
.jk {{ color: #6b9edb; }} .js {{ color: #a5d6ff; }}
.jn {{ color: #e5c07b; }} .jb {{ color: #e06c75; }} .jz {{ color: #5c6370; }}

.status-bar {{
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 10px;
  color: #48484a;
  margin-bottom: 20px;
}}
.dot {{
  width: 5px; height: 5px; border-radius: 50%; background: #34d399;
  animation: pulse 2s infinite;
}}
@keyframes pulse {{ 0%,100% {{ opacity:1 }} 50% {{ opacity:.35 }} }}
</style>
</head>
<body>

<section>
  <div class="section-label">Live — your machine</div>
  <div class="status-bar"><div class="dot"></div><span id="status"></span></div>
  <div class="live-row">
    <div class="w-wrap">
      <div class="widget" id="live"></div>
      <div class="w-label" id="live-lbl"></div>
    </div>
    <pre class="raw-panel" id="raw"></pre>
  </div>
</section>

<section>
  <div class="section-label">All states</div>
  <div class="grid" id="grid"></div>
</section>

<script>
const ICONS = {icons_js}
const FALLBACK = {fallback_js}
const TOKEN_LIMIT = 900_000
const C = 2 * Math.PI * 55  // circumference r=55

const COLOR = {{
  fresh:     '#34d399',
  active:    '#a78bfa',
  warning:   '#f59e0b',
  exhausted: '#f87171',
}}

function deriveState(d) {{
  if (!d || d.is_fresh || (d.minutes_remaining ?? 0) <= 0) return 'fresh'
  const r = d.tokens_in_window / TOKEN_LIMIT
  if (r >= .95) return 'exhausted'
  if (r >= .80) return 'warning'
  return 'active'
}}

const STATE_ICON = {{
  fresh: 'happy', active: 'normal', warning: 'tired', exhausted: 'dead'
}}

function fmtMins(m) {{
  if (!m) return 'FRESH'
  const h = Math.floor(m/60), mm = m%60
  return h > 0 ? `${{h}}h ${{mm}}m` : `${{mm}}m`
}}

function fmtReset(iso) {{
  if (!iso) return ''
  return '↻ ' + new Date(iso).toLocaleTimeString([],{{hour:'numeric',minute:'2-digit'}})
}}

function fmtAge(iso) {{
  const m = Math.floor((Date.now() - new Date(iso))/60000)
  if (m < 1) return 'just now'
  if (m < 60) return `${{m}}m ago`
  return `${{Math.floor(m/60)}}h ago`
}}

function robotImg(state) {{
  const key = STATE_ICON[state]
  if (ICONS[key]) return `<img src="${{ICONS[key]}}" />`
  return FALLBACK[key] || ''
}}

function buildWidget(data, state) {{
  const c = COLOR[state]
  const ratio = (state === 'fresh') ? 1.0
              : Math.max(0, Math.min(1, data.minutes_remaining / 300))
  const dash = ratio * C
  const gap  = C

  const timeStr = (state === 'fresh') ? 'FRESH'
                : (state === 'exhausted') ? 'DEAD'
                : fmtMins(data?.minutes_remaining)

  const resetStr = (data?.window_resets_at && state !== 'fresh')
    ? fmtReset(data.window_resets_at) : ''

  const syncStr = data?.synced_at ? fmtAge(data.synced_at) : ''

  return `
    <svg class="arc-layer" viewBox="0 0 155 155">
      <!-- Track -->
      <circle cx="77.5" cy="77.5" r="55"
        fill="none" stroke="rgba(255,255,255,0.06)" stroke-width="7"/>
      <!-- Progress arc -->
      <circle cx="77.5" cy="77.5" r="55"
        fill="none" stroke="${{c}}" stroke-width="7"
        stroke-linecap="round"
        stroke-dasharray="${{dash.toFixed(2)}} ${{gap.toFixed(2)}}"
        transform="rotate(-90 77.5 77.5)"
        style="transition:stroke-dasharray .6s ease"/>
    </svg>
    <div class="robot-wrap">${{robotImg(state)}}</div>
    <div class="time-txt" style="color:${{c}}">${{timeStr}}</div>
    ${{resetStr ? `<div class="reset-txt">${{resetStr}}  ${{syncStr}}</div>` : `<div class="reset-txt">${{syncStr}}</div>`}}
  `
}}

function setWidget(el, data, state) {{
  el.className = 'widget ' + state
  el.innerHTML = buildWidget(data, state)
}}

// ── Live refresh ──────────────────────────────────────────────────────────────
async function refresh() {{
  try {{
    const d = await fetch('/data').then(r => r.json())
    const s = deriveState(d)
    setWidget(document.getElementById('live'), d, s)
    document.getElementById('live-lbl').textContent = s
    document.getElementById('raw').innerHTML = hl(JSON.stringify(d, null, 2))
    document.getElementById('status').textContent = 'Refreshed ' + new Date().toLocaleTimeString()
  }} catch {{
    document.getElementById('status').textContent = 'Error — is server running?'
  }}
}}

// ── All states grid ───────────────────────────────────────────────────────────
const LABELS = {{ fresh:'Fresh · New context', active:'Active · Normal', warning:'Tired · Running out', exhausted:'Dead · Depleted' }}

async function renderGrid() {{
  const grid = document.getElementById('grid')
  for (const s of ['fresh','active','warning','exhausted']) {{
    const d = await fetch('/fake/'+s).then(r => r.json())
    const wrap = document.createElement('div')
    wrap.className = 'w-wrap'
    const card = document.createElement('div')
    setWidget(card, d, s)
    const lbl = document.createElement('div')
    lbl.className = 'w-label'
    lbl.textContent = LABELS[s]
    wrap.append(card, lbl)
    grid.appendChild(wrap)
  }}
}}

// ── JSON highlight ────────────────────────────────────────────────────────────
function hl(j) {{
  return j.replace(/("(\\\\u[a-zA-Z0-9]{{4}}|\\\\[^u]|[^\\\\"])*"(\\s*:)?|\\b(true|false|null)\\b|-?\\d+(?:\\.\\d*)?(?:[eE][+-]?\\d+)?)/g, m => {{
    if (/^"/.test(m)) return /:$/.test(m) ? `<span class="jk">${{m}}</span>` : `<span class="js">${{m}}</span>`
    if (/true|false/.test(m)) return `<span class="jb">${{m}}</span>`
    if (/null/.test(m)) return `<span class="jz">${{m}}</span>`
    return `<span class="jn">${{m}}</span>`
  }})
}}

refresh()
setInterval(refresh, 15_000)
renderGrid()
</script>
</body>
</html>"""


# ─── Server ───────────────────────────────────────────────────────────────────

class _Handler(BaseHTTPRequestHandler):
    _icons: dict | None = None
    _html: str | None = None

    def do_GET(self):
        if self.path == "/data":
            from claudesync.parser import get_usage_state
            from claudesync.writer import get_output_path
            d = get_usage_state()
            p, ic = get_output_path()
            d["_output"] = str(p)
            d["_icloud"] = ic
            self._send_json(d)
        elif self.path.startswith("/fake/"):
            self._send_json(_fake(self.path.split("/fake/")[-1]))
        else:
            if _Handler._html is None:
                _Handler._html = _build_html(_Handler._icons or {})
            body = _Handler._html.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    def _send_json(self, data):
        body = json.dumps(data, default=str).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


def run(port: int = PORT, open_browser: bool = True) -> None:
    icons = _load_icons()
    found = [k for k, v in icons.items() if v]
    missing = [k for k, v in icons.items() if not v]
    if found:
        print(f"  Icons loaded: {', '.join(found)}")
    if missing:
        print(f"  Icons not found (using fallback): {', '.join(missing)}")

    _Handler._icons = icons
    _Handler._html = _build_html(icons)

    server = HTTPServer(("127.0.0.1", port), _Handler)
    print(f"  http://localhost:{port}")
    print("  Ctrl+C to stop\n")
    if open_browser:
        webbrowser.open(f"http://localhost:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
