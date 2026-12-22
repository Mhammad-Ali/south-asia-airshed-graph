"""Link stations whose winter PM2.5 rises and falls together.

Reads daily PM2.5 per station from the data lake's gold layer and, for winter 2025-26:
  1. keeps station-days with at least 18 hours of data, and stations with at least 80 such days
  2. removes each station's slow seasonal trend (log PM2.5 minus its 7-day centred mean),
     so what remains is the day-to-day swing caused by weather and episodes
  3. correlates those swings for every pair of stations with 60+ shared days
  4. keeps pairs with r >= 0.6 as edges

    python -m graph.build_edges
    python -m graph.build_edges --daily path/to/station_daily

Writes data/stations.csv, data/edges.csv and docs/correlation_by_distance.{csv,png}.
"""
import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from graph.common import (DATA, DEFAULT_DAILY, DOCS, EDGE_THRESHOLD, MIN_DAYS_PER_STATION,
                          MIN_HOURS_PER_DAY, MIN_SHARED_DAYS, WINTER_END, WINTER_START, haversine_km)

DISTANCE_BINS = [0, 25, 50, 100, 200, 300, 500, 700, 1000, 3500]


def load_winter(path: Path) -> pd.DataFrame:
    df = pd.read_parquet(path)
    df["date"] = pd.to_datetime(df["date"])
    df["country"] = df["country"].astype(str)
    winter = df[(df["date"] >= WINTER_START) & (df["date"] < WINTER_END) & (df["hours"] >= MIN_HOURS_PER_DAY)]
    return winter


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--daily", type=Path, default=DEFAULT_DAILY, help="gold station_daily (folder or file)")
    args = parser.parse_args()

    winter = load_winter(args.daily)
    daily = winter.pivot_table(index="date", columns="location_id", values="pm25")
    keep = daily.columns[daily.notna().sum() >= MIN_DAYS_PER_STATION]
    daily = daily[keep]

    stations = (winter[winter["location_id"].isin(keep)]
                .groupby("location_id")
                .agg(name=("name", "first"), country=("country", "first"),
                     latitude=("latitude", "first"), longitude=("longitude", "first"),
                     winter_pm25=("pm25", "mean"), days=("pm25", "size"))
                .reindex(keep))
    stations["winter_pm25"] = stations["winter_pm25"].round(1)
    print(f"{len(stations)} stations with at least {MIN_DAYS_PER_STATION} complete winter days:")
    print(stations["country"].value_counts().to_string())

    # Day-to-day anomalies: log PM2.5 minus its own 7-day centred mean
    logged = np.log(daily.clip(lower=1))
    anomaly = logged - logged.rolling(7, center=True, min_periods=4).mean()
    corr = anomaly.corr(min_periods=MIN_SHARED_DAYS).to_numpy()

    lat, lon = stations["latitude"].to_numpy(), stations["longitude"].to_numpy()
    km = haversine_km(lat[:, None], lon[:, None], lat[None, :], lon[None, :])
    i, j = np.triu_indices(len(stations), k=1)
    pairs = pd.DataFrame({"a": keep[i], "b": keep[j], "r": corr[i, j], "km": km[i, j]}).dropna()
    print(f"{len(pairs):,} station pairs with {MIN_SHARED_DAYS}+ shared days")

    # How fast does co-variation fade with distance?
    pairs["band"] = pd.cut(pairs["km"], DISTANCE_BINS, right=False)
    by_distance = (pairs.groupby("band", observed=True)["r"]
                   .agg(pairs="size", median_r="median",
                        share_linked=lambda r: (r >= EDGE_THRESHOLD).mean() * 100)
                   .round(2).reset_index())
    by_distance["band"] = by_distance["band"].astype(str)
    print(by_distance.to_string(index=False))

    edges = pairs[pairs["r"] >= EDGE_THRESHOLD].drop(columns="band").copy()
    edges["r"] = edges["r"].round(3)
    edges["km"] = edges["km"].round(1)
    country = stations["country"]
    edges["cross_border"] = country.loc[edges["a"]].to_numpy() != country.loc[edges["b"]].to_numpy()
    print(f"{len(edges):,} edges at r >= {EDGE_THRESHOLD}, {int(edges['cross_border'].sum())} of them cross a border")

    DATA.mkdir(exist_ok=True)
    DOCS.mkdir(exist_ok=True)
    stations.reset_index().rename(columns={"location_id": "station_id"}).to_csv(DATA / "stations.csv", index=False)
    edges.to_csv(DATA / "edges.csv", index=False)
    by_distance.to_csv(DOCS / "correlation_by_distance.csv", index=False)

    fig, ax = plt.subplots(figsize=(8, 4))
    labels = [b.replace("[", "").replace(")", "").replace(", ", "–") for b in by_distance["band"]]
    ax.plot(labels, by_distance["median_r"], marker="o", color="#b45309", linewidth=2)
    ax.axhline(0, color="#9ca3af", linewidth=0.8)
    ax.set_xlabel("Distance between two stations (km)")
    ax.set_ylabel("Median correlation of daily swings")
    ax.set_title("Stations share day-to-day swings up close; beyond 200 km almost none do")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(DOCS / "correlation_by_distance.png", dpi=150)


if __name__ == "__main__":
    main()
