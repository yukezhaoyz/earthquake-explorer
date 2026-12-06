"""
Look and feel: the color palette, chart styling and page CSS.

Color is picked by what the data is, then checked:
  Sequential (ordered, no midpoint): counts and magnitudes -> ColorBrewer YlGnBu.
  Diverging (a real midpoint): months above/below a typical month -> ColorBrewer PuOr.
  Qualitative (unordered categories): not needed, since no chart colors by category.
  Highlight: one red for "look here", always paired with a text label. The one exception is
  the What's next time lapse, where a new quake starts red and fades to blue as it ages.
Every pair was checked in a color-blindness simulation and against WCAG contrast
(4.5:1 for text, 3:1 for chart marks). The page itself is graph paper with ink text,
so the data colors stand out.
"""

SURFACE = "#fbfcfc"  # paper
PANEL = "#ffffff"
GRID = "#dbe4e8"  # pale blue-grey graph-paper lines
TEXT = "#151515"  # ink
TEXT_2 = "#55554f"
# ColorBrewer YlGnBu, 7 classes: light = few, dark = many. Colorblind-safe per ColorBrewer.
RAMP = ["#ffffcc", "#c7e9b4", "#7fcdbb", "#41b6c4", "#1d91c0", "#225ea8", "#0c2c84"]
MARK = RAMP[5]  # single-series marks (bars, lines, dots) take a strong step of the same ramp
# ColorBrewer PuOr, reversed so purple = fewer than typical, orange = more, with a neutral midpoint.
DIVERGING = ["#542788", "#998ec3", "#d8daeb", "#f7f7f7", "#fee0b6", "#f1a340", "#b35806"]
ACCENT = "#c62828"  # highlight only: reference lines, selected city, labeled quakes
MUTED = "#8a8a85"  # context bars: quiet, but still 3:1 against the page
# Page scrolling should scroll the page, not zoom a map the cursor happens to cross.
CHART_CONFIG = {"scrollZoom": False, "displaylogo": False}
FONT = "IBM Plex Sans, Helvetica, Arial, sans-serif"
MONO = "IBM Plex Mono, Menlo, monospace"

PAGE_CSS = f"""
<style>
.stApp {{ background-color: {SURFACE};
    background-image: linear-gradient({GRID}66 1px, transparent 1px),
                      linear-gradient(90deg, {GRID}66 1px, transparent 1px);
    background-size: 24px 24px; background-attachment: fixed; }}
[data-testid="stMainBlockContainer"] {{ max-width: 1440px; padding-top: 1.25rem; }}
[data-testid="stSidebarCollapsedControl"] {{ display: none; }}
h1, h2, h3, h4, h5 {{ font-weight: 600 !important; letter-spacing: -0.02em; }}
h1 {{ font-size: 3rem !important; line-height: 1.1 !important; }}
.mono, .size-key {{ font-family: {MONO} !important; }}
p.lede {{ font-size: 1.15rem !important; color: {TEXT_2}; margin: 0 0 0.75rem; }}
.note {{ padding: 0.25rem 0; margin-bottom: 0.75rem; }}
.note h4 {{ font-size: 0.95rem !important; margin: 0 0 0.25rem; padding: 0; }}
.note p, .note li {{ margin: 0.1rem 0; line-height: 1.55; font-size: 0.95rem; }}
.note ol {{ margin: 0; padding-left: 1.2rem; }}
.chapter {{ margin: 0.5rem 0 0.25rem; }}
.chapter h3 {{ margin: 0; padding: 0.1rem 0 0; font-size: 1.5rem !important; }}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{ color: {TEXT_2}; }}
[data-testid="stVerticalBlockBorderWrapper"], .stVerticalBlock[class*="border"] {{
    background: {PANEL}; border-radius: 2px; box-shadow: none; }}
.bar {{ font-family: {MONO}; font-size: 0.85rem; color: {TEXT}; margin: 0; display: flex;
        align-items: baseline; }}
/* The top bar's tip already names the keys, so hide Streamlit's own shortcut badge. */
.st-key-prev kbd, .st-key-next kbd {{ display: none; }}
.bar .t {{ font-weight: 400; }}
.bar span {{ color: {TEXT_2}; margin-left: 0.75rem; }}
.bar .keys {{ margin-left: auto; padding-right: 0.5rem; font-style: normal; font-size: 0.75rem;
             color: {TEXT_2}; }}
.bar kbd {{ font-family: {MONO}; font-size: 0.72rem; padding: 0 0.3rem; border: 1px solid {GRID};
           border-bottom-width: 2px; border-radius: 3px; background: {PANEL}; color: {TEXT}; }}
[data-testid="stLayoutWrapper"]:has(> .st-key-topbar) {{ position: sticky; top: 0; z-index: 99; }}
.st-key-topbar {{ background: {SURFACE}; padding: 0.6rem 0 0.25rem;
                 box-shadow: 0 6px 6px -6px {GRID}; }}
@media (max-width: 900px) {{ .bar .keys {{ display: none; }} }}
/* Phones: keep the top bar on one row (page name + icon-only Filters / Back / Next). */
@media (max-width: 640px) {{
  .st-key-topbar [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap !important; gap: 0.4rem; }}
  .st-key-topbar [data-testid="stColumn"] {{ min-width: 0 !important; width: auto !important;
                                             flex: 0 0 auto !important; }}
  .st-key-topbar [data-testid="stColumn"]:first-child {{ flex: 1 1 auto !important; }}
  .bar .t {{ display: none; }}
  .bar span {{ margin-left: 0; }}
  .st-key-topbar button p {{ display: none; }}
  .st-key-topbar button {{ padding: 0.35rem 0.6rem; min-height: 2.25rem; }}
  h1 {{ font-size: 2.1rem !important; }}
}}
.progress {{ display: flex; gap: 4px; margin: 0.1rem 0 0.5rem; }}
.progress i {{ flex: 1; height: 3px; background: {GRID}; }}
.progress i.on {{ background: {MARK}; }}
.trace {{ border-bottom: 1.5px solid {TEXT}; margin-bottom: 1rem; }}
.trace .meta {{ display: flex; justify-content: space-between; font-family: {MONO};
               font-size: 0.78rem; color: {TEXT_2}; }}
.trace svg {{ display: block; width: 100%; height: 90px; }}
.size-key {{ color: {TEXT_2}; font-size: 0.8rem; margin-top: -0.5rem; }}
/* Style-only and script-only blocks take no space (no empty gap above each page). */
.stElementContainer:has(style):not(:has(p, h1, h2, h3, table, svg)) {{ position: absolute;
    width: 0; height: 0; overflow: hidden; }}
[data-testid="stLayoutWrapper"]:has(> .st-key-scrolltop) {{ position: absolute; width: 0;
    height: 0; overflow: hidden; }}
.method {{ max-width: 960px; font-size: 0.92rem; line-height: 1.6; color: {TEXT_2};
          margin: 0.25rem 0 0.75rem; }}
.method b {{ color: {TEXT}; }}
.method p {{ margin: 0.2rem 0 0.4rem; }}
.method ul {{ margin: 0; padding-left: 1.2rem; }}
.method li {{ margin: 0.1rem 0; }}
.footer {{ color: {TEXT_2}; font-size: 0.85rem; text-align: center; padding: 1.5rem 0; }}
</style>
"""


def style(fig, height=420):
    """Shared chart styling: transparent surface, quiet grid and axes, readable text."""
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=44, b=10),
        font=dict(family=FONT, size=15, color=TEXT),
        title_font=dict(family=FONT, size=17, color=TEXT, weight=600),
        plot_bgcolor=SURFACE,
        paper_bgcolor=SURFACE,
        hoverlabel=dict(bgcolor=PANEL, bordercolor=GRID, font=dict(family=FONT, color=TEXT, size=14)),
    )
    fig.update_xaxes(gridcolor=GRID, zeroline=False, linecolor=GRID, tickfont_color=TEXT_2, tickangle=0,
                     tickfont_size=14)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor=GRID, tickfont_color=TEXT_2,
                     tickfont_size=14)
    return fig
