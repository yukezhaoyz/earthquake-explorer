"""
Chart builders that don't depend on the page: the seismogram strip, the map dot sizes,
the US count heatmap and the What's next time lapse.
"""

import json

import numpy as np
import plotly.graph_objects as go

from data import BANDS, short_name
from theme import ACCENT, GRID, MARK, PANEL, RAMP, SURFACE, TEXT, TEXT_2, style


def dot_size(mag):
    """Marker diameter in px for the world map: grows steadily with magnitude (M6 = 6 px)."""
    return 6 + (np.asarray(mag, dtype=float) - 6) * 6


# The intro page opens with a seismogram drawn from the data itself: weekly quake counts as
# one ink trace, with the week of the largest quake marked in red.
def seismogram(frame):
    """SVG trace of weekly counts, 1200 x 90, with the largest quake's week marked."""
    weekly = frame.set_index("time").resample("W")["id"].count()
    if len(weekly) < 2:
        return ""
    xs = np.linspace(0, 1200, len(weekly))
    peak = max(weekly.max(), 1)
    ys = 82 - (weekly.to_numpy() / peak) * 74
    path = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in zip(xs, ys))
    big = frame.loc[frame["mag"].idxmax()]
    i = int(np.clip(weekly.index.searchsorted(big["time"]), 0, len(weekly) - 1))
    return (
        f'<div class="trace"><div class="meta">'
        f'<span>Weekly M4.5+ quakes, {frame["time"].min():%b %Y} to '
        f'{frame["time"].max():%b %Y}</span>'
        f'<span>Largest: <b style="color:{ACCENT}">M{big["mag"]:.1f}</b> '
        f'{short_name(big["region"])}</span></div>'
        f'<svg viewBox="0 0 1200 90" preserveAspectRatio="none" aria-hidden="true">'
        f'<line x1="0" y1="82" x2="1200" y2="82" stroke="{GRID}" stroke-width="1"/>'
        f'<path d="{path}" fill="none" stroke="{MARK}" stroke-width="1.4" '
        f'vector-effect="non-scaling-stroke"/>'
        f'<line x1="{xs[i]:.1f}" y1="0" x2="{xs[i]:.1f}" y2="90" stroke="{ACCENT}" '
        f'stroke-width="1" stroke-dasharray="3 3" vector-effect="non-scaling-stroke"/>'
        f'</svg></div>'
    )


def _luminance(hex_color):
    """WCAG relative luminance of a #rrggbb color."""
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def label_ink(frac):
    """Black or white, whichever has more WCAG contrast on the RAMP ramp at position frac.
    One of the two always clears 4.5:1, so every cell number stays readable."""
    pos = min(max(frac, 0), 1) * (len(RAMP) - 1)
    i = min(int(pos), len(RAMP) - 2)
    a, b = RAMP[i], RAMP[i + 1]
    mix = "#" + "".join(
        f"{round(int(a[k:k + 2], 16) * (1 - (pos - i)) + int(b[k:k + 2], 16) * (pos - i)):02x}"
        for k in (1, 3, 5)
    )
    lum = _luminance(mix)
    return "#ffffff" if 1.05 / (lum + 0.05) >= (lum + 0.05) / 0.05 else "#000000"


def grid_heatmap(grid, title):
    z = np.log10(grid.values + 1)
    fig = go.Figure(go.Heatmap(
        z=z, x=[b.split(" (")[0] for b in BANDS], y=grid.index, customdata=grid.values,
        colorscale=[[i / 6, c] for i, c in enumerate(RAMP)], zmin=0, xgap=2, ygap=2,
        # Color steps by powers of 10 so Alaska's thousands don't wash out everything else,
        # the legend shows real counts, and every cell prints its exact number anyway.
        colorbar=dict(title=dict(text="Quakes", font=dict(size=12)), thickness=10, len=0.6,
                      outlinewidth=0, tickvals=[np.log10(v + 1) for v in (1, 10, 100, 1000, 10000)],
                      ticktext=["1", "10", "100", "1,000", "10,000"]),
        hovertemplate="%{y}, %{x}: %{customdata:,} quakes<extra></extra>",
    ))
    # Write each count in the cell, in whichever ink (black or white) passes WCAG contrast.
    zmax = z.max() or 1
    for i, row in enumerate(grid.index):
        for j, col in enumerate(fig.data[0].x):
            fig.add_annotation(
                x=col, y=row, text=f"{grid.values[i, j]:,}", showarrow=False,
                font=dict(size=13, color=label_ink(z[i, j] / zmax)),
            )
    fig.update_yaxes(autorange="reversed", showgrid=False)
    fig.update_xaxes(side="top", showgrid=False, tickangle=0, tickfont_size=12)
    fig.update_layout(title=title)
    fig = style(fig, 520)
    fig.update_layout(margin=dict(t=84))  # room for the title above the column labels
    return fig


def style_geo(fig):
    """The world-map look shared by every globe: Natural Earth projection, quiet land."""
    fig.update_geos(
        projection_type="natural earth",
        bgcolor=SURFACE, showcountries=True, countrycolor="#d6d6d0",
        landcolor="#ecece6", showocean=True, oceancolor=PANEL,
        coastlinecolor="#adada6", showframe=False,
    )
    return fig


def sim_size(mag):
    """Dot size for the simulation map: M4.5 = 4 px, growing 5 px per magnitude step."""
    return 4 + (np.asarray(mag, dtype=float) - 4.5) * 5


# The time lapse is drawn on a canvas rather than with Plotly: Plotly redraws the whole globe on
# every animation frame (about a second each), which is too slow to grow each quake smoothly.
# The canvas runs at the screen's frame rate and stays one fixed size (960 x 500 px).
TIMELAPSE_W, TIMELAPSE_H = 960, 500
PLAY_SECONDS = 18  # the whole run plays in this many seconds
GROW_SECONDS = 0.6  # each quake grows from a point to its full size in this long
FADE_HOURS = 24  # simulated hours for a quake to turn from red (new) to blue (older)


def timelapse_html(sim):
    """A self-contained page that animates one simulated run on a world map."""
    quakes = [
        {"h": round(float(r.hours), 2), "lat": round(float(r.latitude), 2),
         "lon": round(float(r.longitude), 2), "mag": round(float(r.mag), 1),
         "s": round(float(sim_size(r.mag)), 1), "region": str(r.region)}
        for r in sim.itertuples()
    ]
    data = json.dumps(quakes).replace("</", "<\\/")
    keys = "".join(
        f'<svg width="{sim_size(m) + 2:.0f}" height="{sim_size(m) + 2:.0f}">'
        f'<circle cx="50%" cy="50%" r="{sim_size(m) / 2:.1f}" fill="{MARK}" fill-opacity="0.7"/>'
        f'</svg>M{m}'
        for m in (5, 6, 7)
    )
    return f"""<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;600&family=IBM+Plex+Mono&display=swap" rel="stylesheet">
<style>
body {{ margin: 0; background: {SURFACE}; color: {TEXT};
       font-family: 'IBM Plex Sans', Helvetica, Arial, sans-serif; }}
.wrap {{ width: {TIMELAPSE_W}px; }}
.title {{ font-weight: 600; font-size: 17px; margin: 2px 0 8px; height: 22px; }}
.stage {{ position: relative; width: {TIMELAPSE_W}px; height: {TIMELAPSE_H}px; }}
canvas {{ display: block; width: {TIMELAPSE_W}px; height: {TIMELAPSE_H}px; }}
.row {{ display: flex; align-items: center; gap: 10px; margin-top: 8px;
       font-family: 'IBM Plex Mono', Menlo, monospace; font-size: 12.5px; color: {TEXT_2}; }}
button {{ font: inherit; color: {TEXT}; background: {PANEL}; border: 1px solid {GRID};
         border-radius: 2px; padding: 4px 10px; cursor: pointer; }}
button:hover {{ border-color: {TEXT_2}; }}
input[type=range] {{ flex: 1; accent-color: {MARK}; }}
.key svg {{ vertical-align: middle; margin: 0 5px 0 12px; }}
.fade {{ display: inline-block; width: 70px; height: 8px; vertical-align: middle; margin: 0 6px;
        background: linear-gradient(90deg, {ACCENT}, {MARK}); }}
#tip {{ position: absolute; pointer-events: none; display: none; background: {PANEL};
       border: 1px solid {GRID}; padding: 4px 8px; font-size: 13px; white-space: nowrap; }}
</style></head><body><div class="wrap">
<div class="title" id="title"></div>
<div class="stage"><canvas id="map" width="{TIMELAPSE_W * 2}" height="{TIMELAPSE_H * 2}"
  role="img" aria-label="Animated world map of 100 simulated earthquakes"></canvas><div id="tip"></div></div>
<div class="row"><button id="play">❚❚ Pause</button><button id="restart">↺ Restart</button>
  <input id="scrub" type="range" min="0" max="1000" value="0" aria-label="Simulated time"></div>
<div class="row key">Dot size {keys}<span style="margin-left:18px">just happened</span>
  <span class="fade"></span><span>a day or more ago</span></div>
</div>
<script src="https://cdn.jsdelivr.net/npm/d3@7"></script>
<script src="https://cdn.jsdelivr.net/npm/topojson-client@3"></script>
<script>
const Q = {data};
const W = {TIMELAPSE_W}, H = {TIMELAPSE_H}, END = Q[Q.length - 1].h;
const HOURS_PER_SEC = END / {PLAY_SECONDS}, GROW = {GROW_SECONDS} * HOURS_PER_SEC, FADE = {FADE_HOURS};
const STOP = END + GROW;
const canvas = document.getElementById("map"), ctx = canvas.getContext("2d");
ctx.scale(2, 2);  // draw at 2x for sharp lines; the canvas itself never resizes
const proj = d3.geoNaturalEarth1().fitExtent([[2, 2], [W - 2, H - 2]], {{type: "Sphere"}});
const path = d3.geoPath(proj, ctx);
const age = d3.interpolateLab("{ACCENT}", "{MARK}");
const pts = Q.map(q => {{ const [x, y] = proj([q.lon, q.lat]); return {{...q, x, y, r: q.s / 2}}; }});
let land = null, borders = null, t = 0, playing = true, last = null;
const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
if (reduce) {{ t = STOP; playing = false; }}

function clock(h) {{
  return "Day " + (Math.floor(h / 24) + 1) + ", " + String(Math.floor(h % 24)).padStart(2, "0") + ":00";
}}
function draw() {{
  ctx.clearRect(0, 0, W, H);
  ctx.beginPath(); path({{type: "Sphere"}}); ctx.fillStyle = "{PANEL}"; ctx.fill();
  if (land) {{ ctx.beginPath(); path(land); ctx.fillStyle = "#ecece6"; ctx.fill(); }}
  if (borders) {{ ctx.beginPath(); path(borders); ctx.strokeStyle = "#d6d6d0"; ctx.lineWidth = 0.5; ctx.stroke(); }}
  ctx.beginPath(); path({{type: "Sphere"}}); ctx.strokeStyle = "{GRID}"; ctx.lineWidth = 1; ctx.stroke();
  let shown = 0;
  for (const p of pts) {{
    if (p.h > t) break;
    shown++;
    const a = t - p.h, g = Math.min(1, a / GROW), ease = 1 - Math.pow(1 - g, 3);
    const c = d3.color(age(Math.min(1, a / FADE)));
    if (g < 1) {{  // a ripple spreads out while the quake grows
      ctx.beginPath(); ctx.arc(p.x, p.y, p.r * (1 + 2.5 * ease) + 2, 0, 2 * Math.PI);
      ctx.strokeStyle = "rgba(198,40,40," + (0.6 * (1 - g)) + ")"; ctx.lineWidth = 1.5; ctx.stroke();
    }}
    ctx.beginPath(); ctx.arc(p.x, p.y, Math.max(0.5, p.r * ease), 0, 2 * Math.PI);
    c.opacity = 0.85 - 0.25 * Math.min(1, a / FADE); ctx.fillStyle = c + "";
    ctx.fill(); ctx.strokeStyle = "rgba(255,255,255,0.8)"; ctx.lineWidth = 0.5; ctx.stroke();
    if (p.mag >= 6 && a < FADE) {{  // name the big ones while they're still new
      ctx.font = "600 12px 'IBM Plex Sans', sans-serif"; ctx.fillStyle = "{TEXT}";
      ctx.fillText("M" + p.mag.toFixed(1), p.x + p.r + 4, p.y - p.r - 2);
    }}
  }}
  document.getElementById("title").textContent =
    clock(Math.min(t, END)) + " · " + shown + " of " + pts.length + " quakes so far";
  document.getElementById("scrub").value = Math.round(1000 * t / STOP);
}}
function frame(now) {{
  if (last !== null && playing) t = Math.min(STOP, t + (now - last) / 1000 * HOURS_PER_SEC);
  last = now; draw();
  if (t >= STOP) setPlaying(false);
  if (playing) requestAnimationFrame(frame); else last = null;
}}
function setPlaying(on) {{
  playing = on; document.getElementById("play").textContent = on ? "❚❚ Pause" : "▶ Play";
  if (on) {{ if (t >= STOP) t = 0; requestAnimationFrame(frame); }}
}}
document.getElementById("play").onclick = () => setPlaying(!playing);
document.getElementById("restart").onclick = () => {{ t = 0; if (!playing) setPlaying(true); }};
document.getElementById("scrub").oninput = e => {{ setPlaying(false); t = e.target.value / 1000 * STOP; draw(); }};
const tip = document.getElementById("tip");
canvas.onmousemove = e => {{
  const b = canvas.getBoundingClientRect(), mx = e.clientX - b.left, my = e.clientY - b.top;
  let best = null, bd = 1e9;
  for (const p of pts) {{
    if (p.h > t) break;
    const d = Math.hypot(p.x - mx, p.y - my);
    if (d < Math.max(6, p.r + 3) && d < bd) {{ best = p; bd = d; }}
  }}
  if (!best) {{ tip.style.display = "none"; return; }}
  tip.textContent = "M" + best.mag.toFixed(1) + " near " + best.region + " · " + clock(best.h);
  tip.style.display = "block";
  tip.style.left = Math.min(mx + 12, W - tip.offsetWidth - 4) + "px"; tip.style.top = (my + 12) + "px";
}};
canvas.onmouseleave = () => {{ tip.style.display = "none"; }};
draw();
fetch("https://cdn.jsdelivr.net/npm/world-atlas@2/countries-110m.json").then(r => r.json()).then(w => {{
  land = topojson.feature(w, w.objects.land);
  borders = topojson.mesh(w, w.objects.countries, (a, b) => a !== b);
  draw();
}}).catch(() => {{}});
if (playing) requestAnimationFrame(frame);
</script></body></html>"""
