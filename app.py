"""
Where Does the Ground Shake? An earthquake explorer, 2022-2025.

Run with:  streamlit run app.py

  data.py    loads the USGS catalog from S3 (cached) and defines the places it looks at
  theme.py   palette, chart styling and page CSS
  charts.py  the seismogram strip and the US count heatmap
  app.py     the pages and navigation (this file)
"""

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from charts import (TIMELAPSE_W, dot_size, grid_heatmap, seismogram, style_geo,
                    timelapse_html)
from data import (CASCADIA, CITIES, PERMIAN_BOX, US_VIEWS, circle, count_grid, distance_km,
                  in_box, load_data, quakes_per_hour, short_name, simulate_many, simulate_next)
from theme import (ACCENT, CHART_CONFIG, DIVERGING, MARK, MUTED, PAGE_CSS, PANEL, RAMP,
                   SURFACE, TEXT, TEXT_2, style)

st.set_page_config(page_title="Where Does the Ground Shake?", page_icon=":material/earthquake:",
                   layout="wide", initial_sidebar_state="collapsed")
st.markdown(PAGE_CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------- text helpers
def chapter(headline):
    """Page header: the finding as the headline (the top bar already names the page)."""
    st.markdown(
        f'<div class="chapter"><h3>{headline}</h3></div>',
        unsafe_allow_html=True,
    )


def points(*items):
    """Key takeaways under a chart, as a bullet list."""
    st.markdown("\n".join(f"- {item}" for item in items))


def notes(*items):
    """Small print: how to read the chart, caveats."""
    st.caption("\n".join(f"- {item}" for item in items))


def quake_table(frame, with_distance=False):
    """Text alternative for a map: the quakes it shows, as a plain table."""
    table = pd.DataFrame({
        "Date": frame["time"].dt.strftime("%b %d, %Y"),
        "Magnitude": frame["mag"].round(1),
        "Depth (km)": frame["depth"].round(0).astype(int),
        "Where": frame["place"],
    })
    if with_distance:
        table.insert(2, "Distance (km)", frame["dist"].round(0).astype(int))
    st.dataframe(table, hide_index=True, width="stretch")


try:
    df = load_data()
except Exception as err:  # keep the page readable if S3 is unreachable
    st.error(
        "Couldn't load the data from S3. If you're running this yourself, check that "
        "AWS credentials are set as environment variables."
    )
    st.caption(f"Details: {type(err).__name__}")
    st.stop()


# ---------------------------------------------------------------- navigation
# The page works like a slide deck: one title slide, five chart slides, one closing slide.
# Back / Next (or the arrow keys) move between them; the filters sit in a popover in the top
# bar so they apply to every slide without taking up room.
SLIDES = ["Intro", "World", "Strength", "Time", "US heatmap", "Your city", "What's next",
          "What I learned"]
LAST = len(SLIDES) - 1
if "slide" not in st.session_state:
    st.session_state.slide = 0

# In-page settings (a slider on one page, the chosen city on another). Streamlit forgets a
# widget's value once the widget isn't drawn, so the defaults live in session state and every
# value is saved again on each run; that way a page looks the same when you come back to it.
PAGE_SETTINGS = {"top_n": 12, "hist_scale": "Normal scale", "series": "Worldwide (M4.5+)",
                 "area": "Lower 48", "city": "Vancouver, BC", "radius": 100}
for _key, _default in PAGE_SETTINGS.items():
    st.session_state[_key] = st.session_state.get(_key, _default)


def step_slide(step):
    st.session_state.slide = min(max(st.session_state.slide + step, 0), LAST)


def jump(i):
    st.session_state.slide = i


slide = st.session_state.slide

# The top bar (title, filters, Back/Next, progress) stays pinned while the page scrolls,
# so navigation and the keyboard tip are always in view.
with st.container(key="topbar"):
    bar_title, bar_filters, bar_prev, bar_next = st.columns(
        [6, 1.2, 1, 1], vertical_alignment="center")
    bar_title.markdown(
        f'<p class="bar"><b class="t">Where Does the Ground Shake?</b> <span>{slide:02d} / {LAST:02d} · '
        f'{SLIDES[slide]}</span><em class="keys">Use <kbd>←</kbd> <kbd>→</kbd> keys to move</em></p>', unsafe_allow_html=True)

    with bar_filters.popover("Filters", icon=":material/tune:", width="stretch"):
        min_date, max_date = df["date"].min(), df["date"].max()
        date_range = st.slider(
            "Date range", min_value=min_date, max_value=max_date,
            value=(min_date, max_date), format="MMM YYYY", key="date_range",
        )
        mag_range = st.slider(
            "Magnitude range", min_value=2.5, max_value=9.0, value=(2.5, 9.0), step=0.1,
            help="Magnitude is logarithmic: each whole step is about 32x more energy.",
            key="mag_range",
        )
        st.caption("These filters apply to every page.")

    bar_prev.button("Back", icon=":material/arrow_back:", key="prev", on_click=step_slide, args=(-1,),
                    disabled=slide == 0, width="stretch", shortcut="Left")
    bar_next.button("Next", icon=":material/arrow_forward:", icon_position="right", key="next",
                    on_click=step_slide, args=(1,), disabled=slide == LAST, type="primary",
                    width="stretch", shortcut="Right")

    # Progress: one segment per slide, filled up to the current one.
    st.markdown(
        '<div class="progress">' + "".join(
            f'<i class="{"on" if i <= slide else ""}"></i>' for i in range(len(SLIDES))
        ) + "</div>",
        unsafe_allow_html=True,
    )

# Page change: everything below the top bar fades in and rises slightly. The keyframe
# name changes with the page, which makes the browser replay the animation on every switch.
st.markdown(
    f"<style>@keyframes enter{slide} {{ from {{ opacity: 0; transform: translateY(12px); }}"
    f" to {{ opacity: 1; transform: none; }} }}"
    f"[data-testid=\"stLayoutWrapper\"]:has(> .st-key-topbar) ~ * {{ animation: enter{slide} 0.35s ease-out both; }}"
    f"@media (prefers-reduced-motion: reduce) {{ [data-testid=\"stLayoutWrapper\"]:has(> .st-key-topbar) ~ * "
    f"{{ animation: none; }} }}</style>",
    unsafe_allow_html=True,
)
# Start each page at the top, even when it was opened from the bottom buttons.
with st.container(key="scrolltop"):
    st.iframe(
        f"<script>/* page {slide} */ window.parent.document.querySelector("
        f"'[data-testid=\"stMain\"]')?.scrollTo({{top: 0}});</script>",
        height=1,
    )

view = df[df["date"].between(*date_range) & df["mag"].between(*mag_range)]
world = view[view["mag"] >= 4.5]
us = view[view["us_region"].notna()]

if view.empty:
    st.warning("No earthquakes match these filters. Try widening the date or magnitude range.")
    st.stop()


# ---------------------------------------------------------------- page: intro
def page_intro():
    if len(world):
        st.markdown(seismogram(world), unsafe_allow_html=True)
    story, side = st.columns([1.3, 1], gap="large")
    with story:
        st.title("Where Does the Ground Shake?")
        st.markdown(f'<p class="lede">Four years, {len(df):,} earthquakes, three questions.</p>',
                    unsafe_allow_html=True)
        st.markdown(
            '<div class="note"><h4>Why I made this</h4><p>Having spent the past several years '
            "in the Pacific Northwest, what I love most about it is the nature: the volcanoes, "
            "the rainforests, the wild coast. Much of it was built by one fault, "
            "<b>Cascadia</b>, so I wanted to know how much the ground under it really "
            "moves.</p></div>",
            unsafe_allow_html=True,
        )
        st.button("Start with the world map", icon=":material/arrow_forward:",
                  icon_position="right", type="primary", key="start", on_click=jump,
                  args=(1,))
    with side:
        st.markdown(
            '<div class="note"><h4>The questions</h4><ol>'
            "<li>Where do earthquakes happen?</li>"
            "<li>How strong are they usually?</li>"
            "<li>Which US regions get hit the most, at each strength?</li></ol></div>",
            unsafe_allow_html=True,
        )


# ---------------------------------------------------------------- page: amounts
def page_world():
    chapter("A handful of places get most of the world's earthquakes")
    left, right = st.columns([2, 3])

    with left:
        top_n = st.slider("Regions to show", 5, 20, key="top_n")
        counts = world["region"].value_counts().head(top_n).sort_values()
        share = counts.sum() / max(len(world), 1)
        fig = px.bar(
            x=counts.values, y=counts.index, orientation="h",
            labels={"x": "Earthquakes (M4.5+)", "y": ""},
            title=f"Top {top_n} regions by count",
        )
        fig.update_traces(marker_color=MARK, hovertemplate="%{y}: %{x:,} quakes<extra></extra>")
        st.plotly_chart(style(fig, 460), width="stretch", config=CHART_CONFIG)
        points(f"These {top_n} regions hold **{share:.0%}** of all M4.5+ quakes.")

    with right:
        strong = world[world["mag"] >= 6].sort_values("mag")
        fig = go.Figure(go.Scattergeo(
            lat=strong["latitude"], lon=strong["longitude"], mode="markers",
            marker=dict(size=dot_size(strong["mag"]), color=MARK, opacity=0.7,
                        line=dict(width=0.5, color=PANEL)),
            customdata=np.stack([strong["place"], strong["mag"], strong["depth"],
                                 strong["time"].dt.strftime("%b %d, %Y")], axis=-1),
            hovertemplate="<b>%{customdata[0]}</b><br>M%{customdata[1]:.1f} · "
                          "%{customdata[2]:.0f} km deep · %{customdata[3]}<extra></extra>",
            showlegend=False,
        ))
        # Name the three biggest quakes (one per region), the way news maps do.
        # Skip any quake within 1,500 km of one already labeled, so labels never pile up.
        picks = []
        for idx, row in strong.sort_values("mag", ascending=False).iterrows():
            if all(distance_km(strong.loc[[p]], row["latitude"], row["longitude"])[0] > 1500
                   for p in picks):
                picks.append(idx)
            if len(picks) == 3:
                break
        top = strong.loc[picks]
        fig.add_trace(go.Scattergeo(
            lat=top["latitude"], lon=top["longitude"], mode="markers+text",
            text=[f"<b>M{r.mag:.1f} {short_name(r.region)}</b><br>{r.time:%b %Y}"
                  for r in top.itertuples()],
            textposition=["top center" if la >= 0 else "bottom center" for la in top["latitude"]],
            textfont=dict(color=TEXT, size=12),
            marker=dict(size=dot_size(top["mag"]), color="rgba(0,0,0,0)",
                        line=dict(width=2, color=ACCENT)),
            hoverinfo="skip", showlegend=False,
        ))
        style_geo(fig)
        fig.update_layout(
            title=f"The {len(strong):,} strong quakes (M6+), sized by magnitude",
        )
        st.plotly_chart(style(fig, 460), width="stretch", config=CHART_CONFIG)
        # Size legend, drawn at the same pixel sizes as the map dots.
        dots = "".join(
            f'<svg width="{dot_size(m) + 2:.0f}" height="{dot_size(m) + 2:.0f}" '
            f'style="vertical-align:middle;margin:0 6px 0 14px">'
            f'<circle cx="50%" cy="50%" r="{dot_size(m) / 2:.1f}" fill="{MARK}" '
            f'fill-opacity="0.7"/></svg>M{m}'
            for m in (6, 7, 8)
        )
        st.markdown(f'<p class="size-key">Dot size {dots}</p>', unsafe_allow_html=True)
        with st.expander("View as table: the 10 strongest quakes"):
            quake_table(strong.nlargest(10, "mag"))


# ---------------------------------------------------------------- page: distributions
def page_strength():
    chapter("Big quakes are rare, and most happen close to the surface")
    left, right = st.columns(2)

    with left:
        # A normal (linear) axis by default, because anyone can read it. The big quakes are
        # then too small to see, so readers can switch to a log axis to zoom in on them.
        zoom = st.segmented_control(
            "Scale", ["Normal scale", "Zoom in on rare big quakes"], key="hist_scale", label_visibility="collapsed",
        ) == "Zoom in on rare big quakes"
        fig = px.histogram(
            world, x="mag", log_y=zoom,
            labels={"mag": "Magnitude", "count": "Earthquakes"},
            title="Quakes at each magnitude",
        )
        # One bar per 0.1 magnitude, matching how magnitudes are reported.
        fig.update_traces(xbins=dict(start=4.45, end=9.05, size=0.1),
                          marker_color=MARK, marker_line=dict(color=SURFACE, width=1),
                          hovertemplate="M%{x}: %{y:,} quakes<extra></extra>")
        if zoom:
            fig.update_yaxes(title="Earthquakes (each gridline = 10x more)", dtick=1)
        else:
            fig.update_yaxes(title="Earthquakes", rangemode="tozero")
        st.plotly_chart(style(fig), width="stretch", config=CHART_CONFIG)
        big = (world["mag"] >= 7).sum()
        points(f"The typical quake (median) is **M{world['mag'].median():.1f}**. Each step up in "
               f"magnitude is about **10x rarer**: only **{big:,}** reached M7+"
               + ("." if zoom else ", too few to see at this scale."))

    with right:
        fig = px.scatter(
            world, x="mag", y="depth", render_mode="webgl",
            labels={"mag": "Magnitude", "depth": "Depth (km)"},
            title="Depth vs magnitude, one dot per quake",
            hover_name="place",
        )
        fig.update_traces(marker=dict(color=MARK, size=5, opacity=0.2))
        fig.update_yaxes(autorange="reversed")  # deeper = lower, like the real Earth
        st.plotly_chart(style(fig), width="stretch", config=CHART_CONFIG)
        deep_share = (world["depth"] > 300).mean()
        points(f"Only **{deep_share:.0%}** start deeper than 300 km; darker areas are "
               "overlapping dots.")


# ---------------------------------------------------------------- page: trend
def page_time():
    chapter("Activity comes in spikes, not a steady drift")
    series = st.segmented_control(
        "Show", ["Worldwide (M4.5+)", "United States (M2.5+)"],
        key="series",
    ) or "Worldwide (M4.5+)"
    subset = world if series.startswith("Worldwide") else us
    weekly = (
        subset.set_index("time").resample("W")["id"].count().rename("quakes").reset_index()
    )
    fig = px.line(
        weekly, x="time", y="quakes",
        labels={"time": "", "quakes": "Quakes"},
        title=f"Earthquakes per week, {date_range[0]:%b %Y} to {date_range[1]:%b %Y}",
    )
    fig.update_traces(line=dict(color=MARK, width=2),
                      hovertemplate="Week of %{x|%b %d, %Y}: %{y:,} quakes<extra></extra>")
    fig.update_yaxes(rangemode="tozero")

    # Label the three largest quakes in the selection; their aftershocks cause the spikes.
    for _, q in subset.nlargest(3, "mag").iterrows():
        week = q["time"].to_period("W").end_time.normalize()
        y = weekly.loc[weekly["time"].dt.normalize() == week, "quakes"]
        fig.add_annotation(
            x=week, y=y.iloc[0] if len(y) else weekly["quakes"].max(),
            text=f"M{q['mag']:.1f} {short_name(q['region'])}", showarrow=True, arrowhead=0,
            arrowcolor=TEXT_2, ax=0, ay=-30, font=dict(size=12, color=TEXT),
            bgcolor=PANEL,
        )
    st.plotly_chart(style(fig, 440), width="stretch", config=CHART_CONFIG)
    points("Each spike is **one large quake plus its aftershocks**; between spikes the count "
           "barely moves.")

    # Diverging data: each month compared with a typical month. Zero is a meaningful midpoint,
    # so this is the one chart that uses a diverging palette, centered on zero.
    monthly = subset.set_index("time").resample("MS")["id"].count()
    if len(monthly) >= 3:
        typical = monthly.median()
        diff = monthly - typical
        # Each side is scaled to its own extreme (a two-slope scale): zero stays the neutral
        # middle, the busiest month gets the darkest orange and the quietest the darkest
        # purple. A symmetric scale would leave every dip pale, since the dips are much
        # smaller than the aftershock spikes.
        lo, hi = min(diff.min(), -1), max(diff.max(), 1)
        mid = float(-lo / (hi - lo))
        scale = ([[mid * k / 3, DIVERGING[k]] for k in range(4)]
                 + [[mid + (1 - mid) * k / 3, DIVERGING[3 + k]] for k in range(1, 3)]
                 + [[1.0, DIVERGING[6]]])
        fig = go.Figure(go.Bar(
            x=monthly.index, y=diff,
            marker=dict(color=diff, colorscale=scale, cmin=lo, cmax=hi, line=dict(width=0),
                        colorbar=dict(title=dict(text="vs<br>typical", font=dict(size=12)),
                                      thickness=10, len=0.8, outlinewidth=0)),
            customdata=monthly.values,
            hovertemplate="%{x|%b %Y}: %{customdata:,} quakes (%{y:+,.0f} vs typical)"
                          "<extra></extra>",
        ))
        fig.add_hline(y=0, line=dict(color=TEXT, width=1))
        fig.update_layout(
            title=f"Months above and below a typical month ({typical:,.0f} quakes)",
            bargap=0.15,
        )
        fig.update_yaxes(title="Quakes vs typical month", zeroline=False)
        st.plotly_chart(style(fig, 340), width="stretch", config=CHART_CONFIG)
        busiest, quietest = diff.idxmax(), diff.idxmin()
        points(f"Busiest: **{busiest:%b %Y}** ({diff.max():+,.0f}). Quietest: "
               f"**{quietest:%b %Y}** ({diff.min():+,.0f}). Typical = the median month.")


# ---------------------------------------------------------------- page: US heatmaps
def page_us():
    chapter("Which parts of the US get hit most, at each strength?")
    area = st.segmented_control(
        "Region", list(US_VIEWS), key="area"
    ) or "Lower 48"

    if area == "Pacific Northwest":
        region_df = view[view["in_pnw"]].copy()
        region_df["row"] = region_df["pnw_area"]
    else:
        region_df = us[us["us_region"] == area].copy()
        region_df["row"] = region_df["region"]

    left, right = st.columns([1, 1], gap="large")

    with left:
        lat, lon, zoom = US_VIEWS[area]
        if region_df.empty:
            st.info("No earthquakes in this region for the current filters.")
        else:
            fig = px.density_map(
                region_df, lat="latitude", lon="longitude", radius=4, opacity=0.75,
                center=dict(lat=lat, lon=lon), zoom=zoom, map_style="carto-positron",
                color_continuous_scale=["rgba(214,214,208,0)"] + RAMP[2:],
                title=f"Where quakes cluster: {area} ({len(region_df):,} quakes)",
            )
            fig.update_layout(coloraxis_colorbar=dict(
                title=dict(text="More<br>quakes", font=dict(size=12, color=TEXT_2)),
                showticklabels=False, thickness=10, len=0.5, y=0.75, outlinewidth=0))
            fig.update_traces(hoverinfo="skip", hovertemplate=None)

            if area == "Lower 48":
                b = PERMIAN_BOX
                fig.add_trace(go.Scattermap(
                    lat=[b[0], b[0], b[1], b[1], b[0]], lon=[b[2], b[3], b[3], b[2], b[2]],
                    mode="lines", line=dict(color=ACCENT, width=2), hoverinfo="skip",
                    showlegend=False,
                ))
                fig.add_trace(go.Scattermap(
                    lat=[b[0] - 0.9], lon=[(b[2] + b[3]) / 2], mode="text",
                    text=["Permian Basin"], textfont=dict(color=ACCENT, size=13),
                    hoverinfo="skip", showlegend=False,
                ))
            if area == "Pacific Northwest":
                fig.add_trace(go.Scattermap(
                    lat=[p[0] for p in CASCADIA], lon=[p[1] for p in CASCADIA],
                    mode="lines", line=dict(color=ACCENT, width=2), hoverinfo="skip",
                    showlegend=False,
                ))
                fig.add_trace(go.Scattermap(
                    lat=[47.6], lon=[-127.9], mode="text",
                    text=["Cascadia fault<br>(approx.)"], textfont=dict(color=ACCENT, size=12),
                    hoverinfo="skip", showlegend=False,
                ))
            st.plotly_chart(style(fig, 520), width="stretch", config=CHART_CONFIG)
            notes("Exact counts for each place are in the table beside this map.")

    with right:
        # Pacific NW compares its own areas; otherwise every US state/region is compared,
        # so Alaska vs California stays visible whichever map is shown.
        grid_src = region_df if area == "Pacific Northwest" else us.assign(row=us["region"])
        if grid_src.empty:
            st.info("Nothing to compare for the current filters.")
        else:
            title = "Pacific Northwest areas" if area == "Pacific Northwest" else "All US regions"
            st.plotly_chart(grid_heatmap(count_grid(grid_src), f"{title}: count by strength"),
                            width="stretch", config=CHART_CONFIG)
            notes("Each color step is 10x more quakes. Minor 2.5-3.9 · Light 4-4.9 · "
                  "Moderate 5-5.9 · Strong 6+.")

    if area == "Lower 48":
        lower48 = us[us["us_region"] == "Lower 48"]
        permian = lower48[in_box(lower48, PERMIAN_BOX)]
        ca = (lower48["region"] == "California").sum()
        with st.container(border=True):
            st.markdown("##### :material/oil_barrel: Spotlight: the Permian Basin")
            text_col, chart_col = st.columns([3, 2], gap="large")
            yearly = permian.groupby(permian["time"].dt.year).size()
            with text_col:
                points(
                    f"**{len(permian):,}** quakes in the red box vs **{ca:,}** in all of "
                    "California, with no plate boundary nearby. The likely cause is oil and gas "
                    "wastewater pumped deep underground.",
                )
                if len(yearly) >= 2 and yearly.iloc[-1] < yearly.iloc[0]:
                    points(
                        f"**Trend:** down from **{yearly.iloc[0]:,}** in {yearly.index[0]} to "
                        f"**{yearly.iloc[-1]:,}** in {yearly.index[-1]}. Over the same years, "
                        "[Texas limited deep injection]"
                        "(https://rrc.texas.gov/oil-and-gas/applications-and-permits/"
                        "injection-storage-permits/oil-and-gas-waste-disposal/"
                        "injection-disposal-permit-procedures/seismicity-review/"
                        "seismicity-response) in its quake-prone areas.",
                    )
            with chart_col:
                if len(yearly):
                    fig = px.bar(x=yearly.index.astype(str), y=yearly.values,
                                 labels={"x": "", "y": "Quakes (M2.5+)"},
                                 title="Permian quakes per year")
                    fig.update_traces(marker_color=MARK, texttemplate="%{y:,}",
                                      textposition="outside", cliponaxis=False,
                                      textfont=dict(color=TEXT),
                                      hovertemplate="%{x}: %{y:,} quakes<extra></extra>")
                    fig.update_yaxes(range=[0, yearly.max() * 1.18])  # room for the labels
                    st.plotly_chart(style(fig, 280), width="stretch", config=CHART_CONFIG)
    if area == "Pacific Northwest":
        with st.container(border=True):
            st.markdown("##### :material/volume_off: Spotlight: the quiet fault")
            points(
                "**The red line** is the Cascadia Subduction Zone, which caused an estimated "
                "magnitude-9 quake in January 1700. Very few quakes sit on it.",
                "**Why so quiet:** it's **locked**, storing strain instead of releasing it in "
                "small quakes ([Pacific Northwest Seismic Network]"
                "(https://pnsn.org/outreach/earthquakesources/csz)).",
            )


# ---------------------------------------------------------------- page: check a city
def page_city():
    chapter("How much does the ground move near a city?")
    c_pick, c_rad = st.columns([3, 2], gap="large")
    city = c_pick.selectbox("City", list(CITIES), key="city")
    radius = c_rad.slider("Radius (km)", 25, 300, step=25, key="radius")
    lat, lon = CITIES[city]

    near = view.assign(dist=distance_km(view, lat, lon))
    near = near[near["dist"] <= radius].sort_values("mag")
    months = max(1.0, (date_range[1] - date_range[0]).days / 30.44)

    m1, m3, m4 = st.columns(3)
    m1.metric(f"Quakes within {radius} km", f"{len(near):,}",
              help=f"About {len(near) / months:.1f} a month")
    m3.metric("Felt-size quakes (M4+)", f"{(near['mag'] >= 4).sum():,}")
    if len(near):
        top = near.loc[near["mag"].idxmax()]
        m4.metric("Strongest nearby", f"M{top['mag']:.1f}",
                  help=f"{top['place']}, {top['time']:%b %d, %Y}")
        m4.caption(f"{top['dist']:.0f} km away, {top['time']:%b %Y}")
    else:
        m4.metric("Strongest nearby", "-")

    left, right = st.columns([3, 2], gap="large")
    with left:
        fig = go.Figure()
        ring_lat, ring_lon = circle(lat, lon, radius)
        fig.add_trace(go.Scattermap(
            lat=ring_lat, lon=ring_lon, mode="lines", line=dict(color=ACCENT, width=2),
            hoverinfo="skip", showlegend=False,
        ))
        if len(near):
            fig.add_trace(go.Scattermap(
                lat=near["latitude"], lon=near["longitude"], mode="markers",
                marker=dict(size=4 + (near["mag"] - 2.5) * 4, color=near["mag"],
                            colorscale=RAMP[4:], cmin=2.5, cmax=max(6.0, near["mag"].max()),
                            opacity=0.85, colorbar=dict(title="Mag", thickness=10)),
                customdata=np.stack([near["place"], near["time"].dt.strftime("%b %d, %Y"),
                                     near["dist"].round(0)], axis=-1),
                hovertemplate="M%{marker.color:.1f} · %{customdata[0]}<br>%{customdata[1]} · "
                              "%{customdata[2]} km away<extra></extra>",
                showlegend=False,
            ))
        fig.add_trace(go.Scattermap(
            lat=[lat], lon=[lon], mode="markers+text", text=[city.split(",")[0]],
            textposition="top center", textfont=dict(color=TEXT, size=13),
            marker=dict(size=11, color=ACCENT), hoverinfo="skip", showlegend=False,
        ))
        fig.update_layout(
            map=dict(style="carto-positron", center=dict(lat=lat, lon=lon),
                     zoom=9.6 - np.log2(radius / 10)),
            title="Sized and colored by magnitude",
        )
        st.plotly_chart(style(fig, 480), width="stretch", config=CHART_CONFIG)

    with right:
        counts = pd.Series({
            name: int((distance_km(view, *xy) <= radius).sum()) for name, xy in CITIES.items()
        }).sort_values()
        fig = px.bar(x=counts.values, y=counts.index, orientation="h",
                     labels={"x": f"Quakes within {radius} km", "y": ""},
                     title="How it compares")
        fig.update_traces(
            marker_color=[ACCENT if name == city else MUTED for name in counts.index],
            hovertemplate="%{y}: %{x:,} quakes<extra></extra>",
            texttemplate="%{x:,}", textposition="outside", cliponaxis=False,
            textfont=dict(color=TEXT, size=12),
        )
        # Color is not the only cue: the chosen city's label is also bold.
        fig.update_yaxes(tickmode="array", tickvals=list(counts.index),
                         ticktext=[f"<b>{n}</b>" if n == city else n for n in counts.index])
        # Room on the right so the longest bar's count isn't cut off at the edge.
        fig.update_xaxes(range=[0, max(counts.max(), 1) * 1.15])
        st.plotly_chart(style(fig, 480), width="stretch", config=CHART_CONFIG)

    rank = int((counts > counts[city]).sum()) + 1
    points(f"**{city.split(',')[0]}** ranks **#{rank} of {len(counts)}** cities for quakes "
           f"within {radius} km.")
    if len(near):
        with st.expander(f"View as table: the 5 strongest quakes near {city.split(',')[0]}"):
            quake_table(near.nlargest(5, "mag"), with_distance=True)
    if city.endswith("BC"):
        notes("BC is under-counted below M4; the USGS catalog only partly covers Canada.")


# ---------------------------------------------------------------- page: what's next
def new_simulation():
    st.session_state.sim_seed = st.session_state.get("sim_seed", 1) + 1


def page_next():
    chapter("What might the next 100 earthquakes look like?")
    seed = st.session_state.get("sim_seed", 1)
    sim = simulate_next(world, n=100, seed=seed)
    runs = simulate_many(world, n=100, runs=1000)
    # Fixed size on purpose: the map is drawn at one resolution and never rescales.
    st.iframe(timelapse_html(sim), width=TIMELAPSE_W + 4, height=600)
    rate = quakes_per_hour(world) * 24
    st.markdown(
        f'<p class="method"><b>How these simulations work.</b> Earthquakes can\'t be predicted '
        f"one by one, so this page simulates instead of forecasting. Arrival times follow the "
        f"average rate in the filtered data, about {rate:.0f} M4.5+ quakes a day, as a random "
        f"(Poisson) process. To choose places, aftershocks are first set aside using "
        f"Gardner-Knopoff windows, so one long sequence, like the thousands of aftershocks "
        f"after the 2025 M8.8 Kamchatka quake, doesn't count as a permanently busy fault. Each "
        f"remaining past quake is then weighted by how many others struck within about "
        f"100 km, the smoothed-seismicity idea behind USGS hazard maps, so faults that shake "
        f"again and again are picked more often than one-off quakes in the open ocean. A new "
        f"quake lands between two nearby past quakes, so it follows the line of the fault, and "
        f"takes the magnitude of the past quake it was drawn from. The ranges below come from "
        f"1,000 runs. The model leaves out aftershock bursts, so real quakes arrive in "
        f"clumpier groups.</p>",
        unsafe_allow_html=True,
    )
    left, right = st.columns([3, 2], gap="large", vertical_alignment="center")
    with left:
        lo, hi = runs["days"].quantile([0.05, 0.95])
        points(
            f"At about **{rate:.0f} M4.5+ quakes a day**, the next 100 "
            f"usually arrive within **{lo:.1f} to {hi:.1f} days**.",
            f"In **{(runs['biggest'] >= 7).mean():.0%}** of 1,000 simulated runs, at least one "
            "of the 100 reached **M7+**.",
        )
    with right:
        st.button("Run a new simulation", icon=":material/casino:", key="resim",
                  on_click=new_simulation)


# ---------------------------------------------------------------- page: takeaways
def page_takeaways():
    chapter("What I learned")

    # Each card says what a finding means, not what a chart already showed.
    takeaways = [
        (":material/my_location:", "Location matters more than timing",
         "Shaking concentrates in a few places and big quakes are rare, so where you live "
         "decides your risk far more than what year it is."),
        (":material/oil_barrel:", "People can make the ground shake",
         "With no plate boundary nearby, the Permian Basin rivals California for small quakes, "
         "and its count has fallen since Texas began limiting wastewater injection."),
        (":material/volume_off:", "Quiet isn't safe",
         "Cascadia is silent because it's locked. The fault with the fewest quakes may hold the "
         "biggest one."),
    ]
    for col, (icon, head, body) in zip(st.columns(3), takeaways):
        with col.container(border=True, height="stretch"):
            st.markdown(f"**{icon} {head}**")
            st.markdown(body)

    with st.expander("About the data and its limits"):
        st.markdown(
            """
    - **Scope:** every M4.5+ earthquake worldwide and every M2.5+ earthquake in the US and the
      Pacific Northwest, 2022 to 2025. Smaller quakes aren't recorded evenly around the world, so
      the worldwide charts stop at M4.5.
    - **Pipeline:** USGS ComCat API → `fetch_data.py` → AWS S3 (about 9 MB) → this app, which
      reads it at runtime. Quarry blasts and explosions are excluded.
    - **Counts aren't damage.** They show how often the ground shook, not how much harm it did.
    - **Detection isn't even.** Dense sensor networks (California, Alaska) catch more small quakes.
    - **Shapes are approximate:** the Permian Basin box and the Cascadia fault line.
    - **Depth:** many shallow quakes sit at exactly 10 km, a USGS default used when depth can't
      be pinned down.
    - **Short window:** four years is too short to call a long-term trend, and the Permian
      decline lines up with Texas's injection limits in time but can't prove cause.
    - **Street-style maps stretch the north.** The US and city maps use Web Mercator tiles, which
      enlarge Alaska, so compare places with the heatmap's counts, not the map's shading. The
      world map uses the Natural Earth projection instead.
    """
        )

    with st.expander("How the colors work"):
        st.markdown(
            """
    - **Blue, light to dark** means more: more quakes, or stronger ones.
    - **Orange vs. purple** means above or below a typical month; pale means about normal.
    - **Red** marks the one thing to look at, and always comes with a label.
    - **On the What's next map**, a new quake starts red and fades to blue as it ages.

    Every color pair is checked for color blindness, and numbers are printed wherever color carries a value.
    """
        )


# ---------------------------------------------------------------- show the current page
PAGES = [page_intro, page_world, page_strength, page_time, page_us, page_city, page_next,
         page_takeaways]
if slide in (1, 2, 6) and world.empty:
    st.info("These pages show M4.5+ quakes worldwide. Open Filters and let the magnitude "
            "range reach 4.5 or higher to see them.", icon=":material/tune:")
else:
    PAGES[slide]()

st.markdown(
    '<p class="footer">Data: <a href="https://earthquake.usgs.gov/fdsnws/event/1/">USGS '
    "Earthquake Catalog</a> · built with Streamlit, hosted on Render</p>",
    unsafe_allow_html=True,
)
