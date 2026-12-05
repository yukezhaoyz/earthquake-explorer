"""
Every page is drawn under several filter settings, including edge cases (no quakes left,
only small quakes, a single week), and must never show an error.
"""

import datetime as dt
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")
PAGES = range(8)  # intro, world, strength, time, US, your city, what's next, takeaways
FILTERS = {
    "default": None,
    "only great quakes (M8+)": ((dt.date(2022, 1, 1), dt.date(2025, 12, 31)), (8.0, 9.0)),
    "only small quakes (below M4.5)": ((dt.date(2022, 1, 1), dt.date(2025, 12, 31)), (2.5, 3.0)),
    "one month": ((dt.date(2023, 3, 1), dt.date(2023, 3, 31)), (2.5, 9.0)),
    "one week, M6+": ((dt.date(2024, 6, 1), dt.date(2024, 6, 7)), (6.0, 9.0)),
    "nothing left": ((dt.date(2022, 1, 1), dt.date(2022, 1, 2)), (8.95, 9.0)),
}


def run_page(page, filters=None):
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["slide"] = page
    if filters:
        at.session_state["date_range"], at.session_state["mag_range"] = filters
    return at.run()


@pytest.mark.parametrize("name", FILTERS)
@pytest.mark.parametrize("page", PAGES)
def test_every_page_renders_without_errors(page, name):
    at = run_page(page, FILTERS[name])
    assert not at.exception, at.exception[0].value


def test_settings_survive_leaving_a_page():
    at = run_page(5)
    at.selectbox(key="city").set_value("Seattle, WA").run()
    at.slider(key="radius").set_value(200).run()
    at.session_state["slide"] = 1
    at.run()
    at.session_state["slide"] = 5
    at.run()
    assert at.selectbox(key="city").value == "Seattle, WA"
    assert at.slider(key="radius").value == 200


def test_next_and_back_move_one_page():
    at = run_page(0)
    at.button(key="next").click().run()
    assert at.session_state["slide"] == 1
    at.button(key="prev").click().run()
    assert at.session_state["slide"] == 0


def test_log_toggle_switches_the_histogram_axis():
    at = run_page(2)
    assert at.get("plotly_chart")[0].proto.spec  # the chart is drawn
    at.segmented_control(key="hist_scale").set_value("Zoom in on rare big quakes").run()
    assert not at.exception
    assert '"type":"log"' in at.get("plotly_chart")[0].proto.spec.replace(" ", "")


def test_new_simulation_button_draws_a_new_run():
    at = run_page(6)
    seed = at.session_state["sim_seed"] if "sim_seed" in at.session_state else 1
    at.button(key="resim").click().run()
    assert not at.exception
    assert at.session_state["sim_seed"] == seed + 1
