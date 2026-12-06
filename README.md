# Where Does the Ground Shake?

An interactive look at four years of earthquakes (2022-2025), showing where they happen, how strong they
usually are, which parts of the US get hit most, and what's going on under the Pacific Northwest.

**Live app:** https://earthquake-explorer.onrender.com/

[![tests](https://github.com/yukezhaoyz/earthquake-explorer/actions/workflows/tests.yml/badge.svg)](https://github.com/yukezhaoyz/earthquake-explorer/actions/workflows/tests.yml)

> It runs on Render's free tier, which sleeps when nobody has visited for a while. If the page
> is blank at first, give it about 30 seconds to wake up. After that it's fast.

<!-- Add a screenshot: save one as docs/app.png and uncomment the next line. -->
<!-- ![The app's world view](docs/app.png) -->

## Why I made this

Having spent the past several years in the Pacific Northwest, what I love most about it is the nature,
from the volcanoes and rainforests to the wild coast. The volcanoes and coastal mountains were shaped
by one fault, Cascadia, so I wanted to know how much the ground under it really moves.

## What it found

- **Location matters more than timing.** A dozen regions, almost all on the Pacific Ring of Fire,
  hold most of the world's M4.5+ quakes, and big quakes are rare.
- **People can make the ground shake.** The Permian Basin in west Texas, which has no plate boundary,
  rivals California for small quakes. Its yearly count fell from 737 in 2022 to 488 in 2025, the same
  years Texas began limiting deep wastewater injection.
- **Quiet isn't safe.** Almost no quakes sit on the Cascadia Subduction Zone, because it's locked
  and storing strain, not releasing it.

## How it works

```
USGS Earthquake Catalog API
        │  fetch_data.py: one request per year, cleans and labels regions
        ▼
earthquakes_2022_2025.csv  (64,150 rows, 8.7 MB)
        │  upload_to_s3.py: uploads once, skips if the same file is already there
        ▼
AWS S3 (us-west-2)
        │  data.py: boto3 read wrapped in @st.cache_data(ttl="1d")
        ▼
Streamlit app on Render
```

- **The data lives in S3, not in this repo.** The app downloads it once and caches it, so moving a
  slider never re-downloads the file.
- **There are no credentials in the code.** Locally, boto3 reads `~/.aws/credentials`. On Render,
  it reads the `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` and `AWS_DEFAULT_REGION` environment
  variables.

## Design decisions

| Decision | Why |
|---|---|
| M4.5+ worldwide, M2.5+ in the US | Small quakes are only recorded reliably where sensor networks are dense, so mixing the two would make the US look far shakier than it is. |
| A normal axis first, a log view on request | The magnitude histogram opens on a normal (linear) axis anyone can read. The biggest quakes are then too small to see, so a "Zoom in on rare big quakes" switch flips to a log axis, labeled "each gridline = 10x more". |
| Heatmap colors step by powers of 10 | Counts range from 1 to tens of thousands, so color steps at 1, 10, 100 and 1,000. The legend shows those real numbers, and every cell prints its exact count. |
| Palette type follows the data | Counts and magnitudes are ordered with no midpoint, so they use the **sequential** ColorBrewer YlGnBu. Months above or below a typical month have a real midpoint (zero), so that chart uses the **diverging** ColorBrewer PuOr. No chart colors by category, so there's no qualitative palette. |
| One red for "look here" | A single pre-attentive highlight marks the Permian box, the Cascadia line, the biggest quakes and the selected city, always with a text label. Blue data and red stay distinct for all three kinds of color blindness. The one exception is the What's next time lapse, where a new quake starts red and fades to blue as it ages, and its legend says so. |
| Contrast checked against WCAG | Text is 4.5:1 or more (heatmap numbers switch between black and white per cell). Chart marks are 3:1 or more. |
| Never color alone | Heatmap cells print their counts, map dots use both size and color, and the selected city is bold as well as highlighted. |
| One page at a time: intro, then world → strength → time → US → one city → what's next → takeaways, with Back/Next and arrow keys | "Overview first, zoom and filter, details on demand": one Filters menu drives every page, hover shows exact values, and each page remembers its own settings. |
| Scroll-to-zoom turned off on maps | Scrolling the page shouldn't zoom a map the cursor happens to cross. |
| Exact values, not only maps | The world and city maps each have a closed "View as table" listing the quakes they show. The US density map is paired with the count heatmap, which prints every number. This helps screen readers and anyone who wants exact values. |
| Works on a phone | On narrow screens the top bar collapses to one row of icon buttons. |

## Charts

| Page | Chart | Category |
|---|---|---|
| Intro | Seismogram strip of weekly worldwide counts | Trend |
| World | Top regions bar chart, world map of M6+ quakes | Amounts, geographic |
| Strength | Magnitude histogram, depth vs. magnitude scatter | Distribution, relationship |
| Time | Weekly counts line chart with the biggest spikes labeled, and monthly bars above or below a typical month | Trend, deviation |
| US heatmap | Density map, place-by-strength heatmap, Permian yearly bars | Geographic, amounts |
| Your city | Map of nearby quakes, city comparison bar chart | Geographic, amounts |
| What's next | Time-lapse map of 100 simulated quakes, with ranges from many simulated runs | Geographic, uncertainty |

## Limits

- Small quakes aren't recorded evenly, since dense sensor networks (California, Alaska) catch
  more, so the worldwide charts stop at M4.5.
- Counts show how often the ground shook, not how much harm it did.
- Four years is too short to call a long-term trend, and the Permian decline lines up with
  Texas's injection limits in time but can't prove cause.
- The Permian box and the Cascadia line are rough outlines, and the US and city maps stretch the
  far north, so compare places by the heatmap's counts.
- "What's next" shows one possible future, not a forecast. New quakes arrive at the average
  rate in the data. Each is based on a past quake, with areas of repeated activity chosen more
  often and aftershocks of large quakes removed first. Each new quake is placed between its source
  quake and a nearby past quake, so it follows the fault, and has about the same magnitude. Real
  earthquakes cluster in bursts, so actual activity is less even than this.

## Run it locally

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
aws configure                      # once, with your own key, and never commit it
python fetch_data.py               # writes data/earthquakes_2022_2025.csv
python upload_to_s3.py             # uploads it to your bucket
streamlit run app.py
```

Change `BUCKET_NAME` and `FILE_KEY` in `data.py` and `upload_to_s3.py` to point to your own bucket.

## Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

The tests draw every page under six filter settings (including "no quakes left" and "only one
week") plus checks for navigation, saved settings, the log switch and the simulation (its rate, and that new quakes land near past ones). They use a made-up catalog,
so they need no AWS access, and GitHub Actions runs them on every push.

## Files

| File | What it does |
|---|---|
| `app.py` | The pages and navigation |
| `data.py` | Loads the catalog from S3 (cached), plus the places, cities and fault line the app uses and the "What's next" simulation |
| `charts.py` | The seismogram strip, the US count heatmap and the What's next time lapse |
| `theme.py` | Color palette, chart styling and page CSS |
| `tests/` | Page and helper tests on made-up data |
| `fetch_data.py` | Pulls and cleans the USGS data (`--reprocess` re-labels the saved CSV without downloading) |
| `upload_to_s3.py` | Uploads the CSV to S3 |
| `.streamlit/config.toml` | Theme: graph-paper colors, IBM Plex fonts, hidden developer menu |
| `requirements.txt` | Pinned package versions (`requirements-dev.txt` adds pytest) |

Data: [USGS Earthquake Catalog](https://earthquake.usgs.gov/fdsnws/event/1/). Built for IE6600
(Computation and Visualization for Analytics), Northeastern University, Fall 2026.
