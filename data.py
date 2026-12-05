"""
Data: where it lives, how it's loaded, and the places the app looks at.

The CSV is made by fetch_data.py and stored in S3. The app reads it from S3 at runtime and
caches it for a day, so moving a slider never downloads it again. Credentials come from the
environment (Render) or ~/.aws (laptop), never from this code.
"""

import os
import re

import boto3
import numpy as np
import pandas as pd
import streamlit as st

BUCKET_NAME = "ie6600-yukez-2026"
FILE_KEY = "project2/earthquakes_2022_2025.csv"
REGION = os.environ.get("AWS_DEFAULT_REGION", "us-west-2")

BANDS = ["Minor (2.5-3.9)", "Light (4.0-4.9)", "Moderate (5.0-5.9)", "Strong (6.0+)"]

# Map views for the US heatmap page: (center lat, center lon, zoom)
US_VIEWS = {
    "Lower 48": (38.5, -98.5, 2.6),
    "Alaska": (58.0, -158.0, 2.6),
    "Hawaii": (20.0, -156.8, 5.6),
    "Pacific Northwest": (46.3, -124.5, 3.9),
}
PERMIAN_BOX = (30.5, 33.8, -105.5, -101.0)  # (lat min, lat max, lon min, lon max)
# Approximate trace of the Cascadia Subduction Zone deformation front, south to north.
CASCADIA = [(40.4, -124.7), (41.5, -124.8), (43.0, -125.0), (44.5, -125.2), (46.0, -125.3),
            (47.5, -125.8), (48.5, -126.4), (49.3, -127.2), (50.0, -127.9), (50.6, -128.6)]

# Cities for the "Your city" page: (lat, lon). All sit where the data goes down to M2.5,
# so their counts are comparable. Boston is there for contrast (Northeastern's home campus).
CITIES = {
    "Vancouver, BC": (49.2827, -123.1207),
    "Victoria, BC": (48.4284, -123.3656),
    "Seattle, WA": (47.6062, -122.3321),
    "Portland, OR": (45.5152, -122.6784),
    "San Francisco, CA": (37.7749, -122.4194),
    "Los Angeles, CA": (34.0522, -118.2437),
    "San Diego, CA": (32.7157, -117.1611),
    "Reno, NV": (39.5296, -119.8138),
    "Salt Lake City, UT": (40.7608, -111.8910),
    "Midland, TX": (31.9973, -102.0779),
    "Oklahoma City, OK": (35.4676, -97.5164),
    "Anchorage, AK": (61.2181, -149.9003),
    "Honolulu, HI": (21.3069, -157.8583),
    "Boston, MA": (42.3601, -71.0589),
}


@st.cache_data(ttl="1d", show_spinner="Loading earthquake data from S3...")
def load_data():
    """Download the CSV from S3 once; Streamlit reuses it on every interaction."""
    s3 = boto3.client("s3", region_name=REGION)
    obj = s3.get_object(Bucket=BUCKET_NAME, Key=FILE_KEY)
    df = pd.read_csv(obj["Body"])
    df["time"] = pd.to_datetime(df["time"], utc=True, format="ISO8601").dt.tz_convert(None)
    df["date"] = df["time"].dt.date
    df["mag_band"] = pd.Categorical(df["mag_band"], categories=BANDS, ordered=True)
    return df


def short_name(region):
    """Map-label version of a region name: drops USGS suffixes like ' Earthquake'."""
    return re.sub(r"\s+earthquake.*$", "", str(region), flags=re.IGNORECASE)


def distance_km(frame, lat, lon):
    """Great-circle (haversine) distance from one point to every quake, in km."""
    lat1, lon1 = np.radians(lat), np.radians(lon)
    lat2, lon2 = np.radians(frame["latitude"].to_numpy()), np.radians(frame["longitude"].to_numpy())
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 6371 * 2 * np.arcsin(np.sqrt(a))


def circle(lat, lon, radius_km, n=72):
    """Points on a circle of radius_km around (lat, lon), for drawing on the map."""
    bearings = np.radians(np.linspace(0, 360, n))
    d = radius_km / 6371
    lat1, lon1 = np.radians(lat), np.radians(lon)
    lat2 = np.arcsin(np.sin(lat1) * np.cos(d) + np.cos(lat1) * np.sin(d) * np.cos(bearings))
    lon2 = lon1 + np.arctan2(np.sin(bearings) * np.sin(d) * np.cos(lat1),
                             np.cos(d) - np.sin(lat1) * np.sin(lat2))
    return np.degrees(lat2), np.degrees(lon2)


def in_box(frame, box):
    return frame["latitude"].between(box[0], box[1]) & frame["longitude"].between(box[2], box[3])


def count_grid(frame):
    """Rows = places, columns = strength bands, sorted by total, top 15."""
    grid = pd.crosstab(frame["row"], frame["mag_band"]).reindex(columns=BANDS, fill_value=0)
    return grid.loc[grid.sum(axis=1).sort_values(ascending=False).index].head(15)


# ---------------------------------------------------------------- "what could come next"
# Earthquakes can't be predicted one by one, so this is a simulation, not a forecast.
#   When: the wait between quakes follows the average rate in the data (a Poisson process).
#   Where: two heuristics keep new quakes on real fault zones.
#     0. Aftershocks are set aside first (Gardner-Knopoff declustering), so one huge sequence,
#        like the thousands of aftershocks after the M8.8 Kamchatka quake, doesn't make that
#        patch look permanently busier than every other fault.
#     1. Busy places are favored. Each remaining past quake is weighted by the square root of how many
#        quakes happened in its 1-degree patch and the 8 around it (about 100 km each way), so
#        zones that shake again and again (Japan, Indonesia, Chile) are picked more often than
#        one-off quakes in the open ocean. This follows the "smoothed seismicity" idea behind
#        USGS hazard maps.
#     2. New quakes stay on the line. A new quake lands somewhere between the chosen past quake
#        and another past quake from the same patch, so it follows the trend of the fault the
#        epicenters line up along, plus a few km of noise.
#   How big: the magnitude of the chosen past quake, give or take 0.05.
# Real quakes also cluster in aftershock sequences, which this simple model leaves out.
CELL_DEG = 1.0  # patch size for the density and the along-fault partner
MAINSHOCK_MIN = 6.0  # only quakes this big or bigger get an aftershock window


@st.cache_data(show_spinner=False, max_entries=20)
def mainshocks(frame):
    """Heuristic 0: True for quakes that are not aftershocks of a bigger, earlier quake.
    Windows from Gardner & Knopoff (1974): bigger quakes have longer, wider aftershock zones."""
    keep = np.ones(len(frame), dtype=bool)
    mags = frame["mag"].to_numpy()
    days = (frame["time"] - frame["time"].min()).dt.total_seconds().to_numpy() / 86400
    for i in np.argsort(-mags):
        if mags[i] < MAINSHOCK_MIN:
            break
        if not keep[i]:
            continue  # itself an aftershock of something bigger
        km = 10 ** (0.1238 * mags[i] + 0.983)
        window = 10 ** (0.032 * mags[i] + 2.7389) if mags[i] >= 6.5 else 10 ** (0.5409 * mags[i] - 0.547)
        later = (days > days[i]) & (days <= days[i] + window) & (mags < mags[i])
        if later.any():
            near = distance_km(frame[later], frame["latitude"].iat[i], frame["longitude"].iat[i]) <= km
            keep[np.flatnonzero(later)[near]] = False
    return keep


def quakes_per_hour(frame):
    """Average rate of quakes in the frame, per hour."""
    hours = (frame["time"].max() - frame["time"].min()).total_seconds() / 3600
    return len(frame) / max(hours, 1.0)


def _cells(frame):
    """Row and column of each quake's 1-degree patch (columns wrap around the date line)."""
    rows = np.clip(((frame["latitude"].to_numpy() + 90) // CELL_DEG).astype(int), 0,
                   int(180 / CELL_DEG) - 1)
    cols = ((frame["longitude"].to_numpy() + 180) // CELL_DEG).astype(int) % int(360 / CELL_DEG)
    return rows, cols


def place_weights(frame):
    """Heuristic 1: how strongly each past quake pulls new ones (sums to 1)."""
    rows, cols = _cells(frame)
    n_rows, n_cols = int(180 / CELL_DEG), int(360 / CELL_DEG)
    grid = np.zeros((n_rows, n_cols))
    np.add.at(grid, (rows, cols), 1)
    padded = np.pad(grid, ((1, 1), (0, 0)))  # no wrap at the poles
    smooth = sum(np.roll(padded, (dr, dc), axis=(0, 1))
                 for dr in (-1, 0, 1) for dc in (-1, 0, 1))[1:-1]
    weights = np.sqrt(smooth[rows, cols])
    return weights / weights.sum()


def simulate_next(frame, n=100, seed=0):
    """One simulated run of the next n quakes, starting where the data ends."""
    rng = np.random.default_rng(seed)
    hours = np.cumsum(rng.exponential(1 / quakes_per_hour(frame), n))  # rate keeps aftershocks
    frame = frame[mainshocks(frame)]
    lat, lon, mag = (frame[c].to_numpy() for c in ("latitude", "longitude", "mag"))
    picks = rng.choice(len(frame), n, p=place_weights(frame))

    # Heuristic 2: a partner quake from the same patch, then a point between the two.
    rows, cols = _cells(frame)
    cell = rows * 1000 + cols
    order = np.argsort(cell, kind="stable")
    start = np.searchsorted(cell[order], cell[picks], side="left")
    count = np.searchsorted(cell[order], cell[picks], side="right") - start
    partners = order[start + rng.integers(0, count)]
    u = rng.random(n)
    dlon = (lon[partners] - lon[picks] + 180) % 360 - 180  # the short way round
    new_lat = lat[picks] + u * (lat[partners] - lat[picks]) + rng.normal(0, 0.05, n)
    new_lon = lon[picks] + u * dlon + rng.normal(0, 0.05, n)

    return pd.DataFrame({
        "hours": hours,
        "latitude": np.clip(new_lat, -89, 89),
        "longitude": (new_lon + 180) % 360 - 180,
        "mag": np.clip(mag[picks] + rng.normal(0, 0.05, n), mag.min(), 9.5),
        "region": frame["region"].to_numpy()[picks],
    })


def simulate_many(frame, n=100, runs=1000, seed=0):
    """Many runs at once, summarized: how long n quakes take, and how big the biggest is."""
    rng = np.random.default_rng(seed)
    days = rng.exponential(1 / quakes_per_hour(frame), (runs, n)).sum(axis=1) / 24
    frame = frame[mainshocks(frame)]
    picks = rng.choice(len(frame), (runs, n), p=place_weights(frame))
    biggest = frame["mag"].to_numpy()[picks].max(axis=1)
    return pd.DataFrame({"days": days, "biggest": biggest})
