"""Unit tests for the small pieces the charts depend on."""

import numpy as np
import pandas as pd

import json
import re

from charts import label_ink, seismogram, timelapse_html
from data import (count_grid, distance_km, in_box, mainshocks, place_weights, short_name,
                  simulate_many, simulate_next)
from theme import RAMP


def test_distance_seattle_to_vancouver_is_about_190_km():
    vancouver = pd.DataFrame({"latitude": [49.2827], "longitude": [-123.1207]})
    assert 185 < distance_km(vancouver, 47.6062, -122.3321)[0] < 200


def test_in_box_keeps_only_points_inside():
    pts = pd.DataFrame({"latitude": [32.0, 40.0], "longitude": [-103.0, -103.0]})
    assert in_box(pts, (30.5, 33.8, -105.5, -101.0)).tolist() == [True, False]


def test_short_name_drops_usgs_suffix():
    assert short_name("Russia Earthquake") == "Russia"
    assert short_name("Kahramanmaras earthquake sequence") == "Kahramanmaras"


def test_heatmap_numbers_use_readable_ink():
    # Light end of the ramp gets black text, dark end gets white.
    assert label_ink(0.0) == "#000000"
    assert label_ink(1.0) == "#ffffff"
    assert len(RAMP) == 7


def test_count_grid_sorts_places_by_total(fake_data):
    grid = count_grid(fake_data.assign(row=fake_data["region"]))
    totals = grid.sum(axis=1).to_numpy()
    assert (np.diff(totals) <= 0).all()


def test_seismogram_needs_at_least_two_weeks(fake_data):
    assert seismogram(fake_data.head(1)) == ""
    assert "<svg" in seismogram(fake_data[fake_data["mag"] >= 4.5])


def test_simulation_makes_n_quakes_in_time_order(fake_data):
    world = fake_data[fake_data["mag"] >= 4.5]
    sim = simulate_next(world, n=100, seed=3)
    assert len(sim) == 100
    assert (sim["hours"].diff().dropna() > 0).all()
    assert sim["mag"].between(4.5, 9.5).all()


def test_simulation_rate_matches_the_data(fake_data):
    # 100 quakes should take about 100 / (quakes per day) days on average.
    world = fake_data[fake_data["mag"] >= 4.5]
    per_day = len(world) / ((world["time"].max() - world["time"].min()).days)
    mean_days = simulate_many(world, runs=2000)["days"].mean()
    assert abs(mean_days - 100 / per_day) / (100 / per_day) < 0.05


def test_timelapse_page_carries_every_simulated_quake(fake_data):
    sim = simulate_next(fake_data[fake_data["mag"] >= 4.5], n=100, seed=1)
    html = timelapse_html(sim)
    quakes = json.loads(re.search(r"const Q = (\[.*?\]);", html).group(1))
    assert len(quakes) == 100
    assert 'width="1920" height="1000"' in html  # one fixed resolution, drawn at 2x


def test_simulated_quakes_land_near_past_quakes(fake_data):
    world = fake_data[fake_data["mag"] >= 4.5]
    sim = simulate_next(world, n=200, seed=5)
    nearest = [distance_km(world, la, lo).min() for la, lo in zip(sim["latitude"], sim["longitude"])]
    assert max(nearest) < 60  # on a known fault zone, not the middle of nowhere


def test_busy_places_pull_harder_than_lonely_ones():
    lonely = {"latitude": [0.0], "longitude": [-30.0]}
    busy = {"latitude": [35.0 + i * 0.01 for i in range(50)], "longitude": [140.0] * 50}
    frame = pd.DataFrame({k: lonely[k] + busy[k] for k in lonely})
    w = place_weights(frame)
    assert w[0] < w[1:].mean()


def test_aftershocks_are_set_aside():
    t0 = pd.Timestamp("2024-01-01")
    frame = pd.DataFrame({
        "time": [t0, t0 + pd.Timedelta(days=2), t0 + pd.Timedelta(days=3)],
        "latitude": [38.0, 38.2, -20.0],    # second is next to the first; third is far away
        "longitude": [142.0, 142.1, -70.0],
        "mag": [7.5, 5.0, 5.0],
    })
    assert mainshocks(frame).tolist() == [True, False, True]
