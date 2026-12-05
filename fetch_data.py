"""
Pull earthquake data from the USGS API and save ONE small CSV locally.

Run this once, check the output, and only then upload it to S3
(see upload_to_s3.py). The app reads the file from S3, never from this folder.

What gets pulled (2022-01-01 to 2025-12-31):
  * Worldwide, magnitude 4.5+                -> global charts
  * US regions + Pacific Northwest, M2.5+    -> US heatmap and PNW spotlight
"""

import io
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

API = "https://earthquake.usgs.gov/fdsnws/event/1/query"
YEARS = [2022, 2023, 2024, 2025]
OUT_FILE = Path(__file__).parent / "data" / "earthquakes_2022_2025.csv"

# Bounding boxes: (min_lat, max_lat, min_lon, max_lon)
BOXES = {
    "Lower 48": (24, 50, -125, -66),
    "Alaska": (51, 72, -180, -129),
    "Aleutians (west of 180)": (51, 56, 172, 180),
    "Hawaii": (18, 23, -161, -154),
    "Pacific Northwest": (41.5, 52, -132, -116),
}
PNW_BOX = BOXES["Pacific Northwest"]

STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa",
    "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
    "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi",
    "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire",
    "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York", "NC": "North Carolina",
    "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
    "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee",
    "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
    "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}
STATE_NAMES = set(STATES.values())
ALIASES = {"Fiji Islands": "Fiji", "Northern California": "California",
           "Burma (Myanmar)": "Myanmar"}
# Big quakes get event names instead of 'X km NE of Town, State'. Map them by hand.
NAMED_EVENTS = {"Kahramanmaras": "Turkey", "Lake Almanor": "California",
                "Hubbard Glacier": "Alaska", "Tibetan Plateau": "China",
                "Drake Passage": "Drake Passage"}
OFFSHORE_PNW = "Offshore Pacific NW"
KEEP_COLS = ["id", "time", "latitude", "longitude", "depth", "mag", "place"]


def fetch(year, min_mag, box=None):
    """One API request for one calendar year. Returns a DataFrame."""
    params = {
        "format": "csv",
        "starttime": f"{year}-01-01",
        "endtime": f"{year + 1}-01-01",
        "minmagnitude": min_mag,
        "eventtype": "earthquake",  # skip quarry blasts and explosions
        "orderby": "time",
    }
    if box:
        params.update(minlatitude=box[0], maxlatitude=box[1],
                      minlongitude=box[2], maxlongitude=box[3])
    url = API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "ie6600-student-project"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        df = pd.read_csv(io.StringIO(resp.read().decode("utf-8")))
    if len(df) >= 20000:
        raise RuntimeError(f"{year} hit the API's 20,000-row cap; split the request.")
    time.sleep(1)  # be polite to the API
    return df[KEEP_COLS]


def region_from_place(place):
    """'12 km NNE of Ridgecrest, CA' -> 'California'; 'Fiji region' -> 'Fiji'."""
    if not isinstance(place, str):
        return "Unknown"
    for name, region in NAMED_EVENTS.items():
        if name in place:
            return region
    # '2025 Kamchatka Peninsula, Russia Earthquake' -> 'Kamchatka Peninsula, Russia'
    place = re.sub(r"^\d{4} ", "", place)
    place = re.sub(r" Earthquake$", "", place)
    tail = place.split(", ")[-1].strip() if ", " in place else place
    if " of " in tail:  # e.g. 'south of the Fiji Islands'
        tail = tail.split(" of ", 1)[1]
    tail = tail.removeprefix("the ").replace(" region", "").strip()
    if tail in ("B.C., MX", "MX"):
        return "Mexico"
    tail = tail.split("-")[0] if tail.endswith(" border") else tail  # 'Washington-Oregon border'
    tail = ALIASES.get(tail, tail)
    return STATES.get(tail, tail)


def in_box(lat, lon, box):
    return (lat >= box[0]) & (lat <= box[1]) & (lon >= box[2]) & (lon <= box[3])


def us_region(region):
    if region == "Alaska":
        return "Alaska"
    if region == "Hawaii":
        return "Hawaii"
    if region in STATE_NAMES:
        return "Lower 48"
    return None


def pnw_area(row):
    """Group Pacific Northwest quakes into readable areas for the spotlight."""
    if not row["in_pnw"]:
        return None
    if row["region"] == "Canada":
        return "British Columbia"
    if row["longitude"] < -125.5:
        return OFFSHORE_PNW
    return row["region"]


def mag_band(m):
    if m < 4:
        return "Minor (2.5-3.9)"
    if m < 5:
        return "Light (4.0-4.9)"
    if m < 6:
        return "Moderate (5.0-5.9)"
    return "Strong (6.0+)"


def download():
    frames = []
    for year in YEARS:
        print(f"{year}: worldwide M4.5+ ...", flush=True)
        frames.append(fetch(year, 4.5))
        for name, box in BOXES.items():
            print(f"{year}: {name} M2.5+ ...", flush=True)
            frames.append(fetch(year, 2.5, box))

    return pd.concat(frames).drop_duplicates("id")


def main():
    if "--reprocess" in sys.argv:
        # Re-derive the columns from the saved file without calling the API again.
        print(f"Reprocessing {OUT_FILE.name} (no download) ...")
        df = pd.read_csv(OUT_FILE)[KEEP_COLS]
    else:
        df = download()
    df["time"] = pd.to_datetime(df["time"], utc=True)
    df["region"] = df["place"].map(region_from_place)
    df["us_region"] = df["region"].map(us_region)
    df["in_pnw"] = in_box(df["latitude"], df["longitude"], PNW_BOX)
    df["pnw_area"] = df.apply(pnw_area, axis=1)
    df["mag_band"] = df["mag"].map(mag_band)
    # Offshore quakes get named after the nearest town ('W of Bandon, Oregon'),
    # which would inflate Oregon's count. Give them their own row instead.
    df.loc[df["pnw_area"] == OFFSHORE_PNW, "region"] = OFFSHORE_PNW

    # Small quakes are only kept where we pulled them on purpose (US + PNW).
    keep = (df["mag"] >= 4.5) | df["us_region"].notna() | df["in_pnw"]
    df = df[keep].sort_values("time").reset_index(drop=True)
    df[["latitude", "longitude", "depth", "mag"]] = df[
        ["latitude", "longitude", "depth", "mag"]].round(3)

    OUT_FILE.parent.mkdir(exist_ok=True)
    df.to_csv(OUT_FILE, index=False)

    size_mb = OUT_FILE.stat().st_size / 1_000_000
    print("\n=== Summary ===")
    print(f"Saved {len(df):,} rows to {OUT_FILE.name} ({size_mb:.1f} MB)")
    print(f"Global M4.5+ rows: {(df['mag'] >= 4.5).sum():,}")
    print("US rows by region:\n" + df["us_region"].value_counts().to_string())
    print("PNW rows by area:\n" + df["pnw_area"].value_counts().to_string())
    print(f"Largest: M{df['mag'].max()} - {df.loc[df['mag'].idxmax(), 'place']}")


if __name__ == "__main__":
    main()
