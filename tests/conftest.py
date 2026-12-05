"""
Shared test setup: a made-up earthquake catalog with the same columns as the real one.

The tests never touch S3 or AWS. They swap data.load_data for a function that returns this
fake catalog, so they run anywhere (a laptop, GitHub Actions) in a few seconds.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import data  # noqa: E402  (needs the path above)

# (region, us_region, lat range, lon range, how many quakes)
PLACES = [
    ("Indonesia", None, (-8, 2), (95, 130), 900),
    ("Japan", None, (31, 44), (130, 145), 700),
    ("Russia", None, (45, 55), (150, 165), 500),
    ("Chile", None, (-40, -18), (-74, -70), 300),
    ("Alaska", "Alaska", (52, 64), (-170, -145), 1200),
    ("California", "Lower 48", (33, 41), (-123, -115), 800),
    ("Texas", "Lower 48", (31, 33.5), (-104.5, -101.5), 600),  # inside the Permian box
    ("Washington", "Lower 48", (46, 49), (-124, -120), 200),
    ("Hawaii", "Hawaii", (19, 20.5), (-156, -155), 300),
]


def make_catalog(seed=0):
    rng = np.random.default_rng(seed)
    start, end = pd.Timestamp("2022-01-01"), pd.Timestamp("2025-12-31")
    frames = []
    for region, us_region, (la0, la1), (lo0, lo1), n in PLACES:
        floor = 2.5 if us_region else 4.5  # the real catalog's cutoffs
        frames.append(pd.DataFrame({
            "time": start + (end - start) * rng.random(n),
            "latitude": rng.uniform(la0, la1, n),
            "longitude": rng.uniform(lo0, lo1, n),
            "depth": rng.choice([10.0, 35.0, 120.0, 450.0], n, p=[0.5, 0.3, 0.15, 0.05]),
            # Big quakes are rare: about 10x fewer for each step up in magnitude.
            "mag": np.round(np.minimum(floor + rng.exponential(0.43, n), 9.0), 1),
            "place": [f"{k} km N of somewhere, {region}" for k in rng.integers(1, 99, n)],
            "region": region,
            "us_region": us_region,
        }))
    df = pd.concat(frames, ignore_index=True)
    df.loc[df["mag"].idxmax(), "mag"] = 8.8  # one great quake, like the real data
    df.loc[0, "time"], df.loc[1, "time"] = start, end + pd.Timedelta(hours=12)  # span all 4 years
    df["id"] = [f"fake{i}" for i in range(len(df))]
    df["in_pnw"] = df["region"].eq("Washington")
    df["pnw_area"] = np.where(df["in_pnw"], "Washington", None)
    df["mag_band"] = pd.Categorical(
        pd.cut(df["mag"], [0, 3.95, 4.95, 5.95, 10], labels=data.BANDS, right=False),
        categories=data.BANDS, ordered=True)
    df["date"] = df["time"].dt.date
    return df.sort_values("time", ignore_index=True)


CATALOG = make_catalog()


@pytest.fixture(autouse=True)
def fake_data(monkeypatch):
    """Every test uses the fake catalog instead of downloading from S3."""
    monkeypatch.setattr(data, "load_data", lambda: CATALOG.copy())
    return CATALOG
