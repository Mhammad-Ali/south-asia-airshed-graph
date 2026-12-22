"""Find airsheds: groups of stations whose air moves together (Louvain communities).

    python -m graph.airsheds

Reads data/stations.csv and data/edges.csv, writes data/airsheds.csv,
docs/airsheds.csv and docs/airsheds_map.png.
"""
from collections import Counter

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd

from graph.common import COUNTRY_NAMES, DATA, DOCS, haversine_km

MIN_AIRSHED_SIZE = 5   # smaller groups are reported as "unassigned"
SEED = 42

# Reference cities used only to give each airshed a readable name
CITIES = {
    "Lahore": (31.52, 74.36), "Islamabad": (33.68, 73.05), "Karachi": (24.86, 67.00),
    "Peshawar": (34.02, 71.52), "Faisalabad": (31.45, 73.14), "Multan": (30.16, 71.52),
    "Quetta": (30.18, 66.98), "Sialkot": (32.49, 74.53), "Delhi": (28.61, 77.21),
    "Chandigarh": (30.73, 76.78), "Jaipur": (26.91, 75.79), "Lucknow": (26.85, 80.95),
    "Kanpur": (26.45, 80.33), "Patna": (25.59, 85.14), "Kolkata": (22.57, 88.36),
    "Mumbai": (19.08, 72.88), "Pune": (18.52, 73.86), "Ahmedabad": (23.02, 72.57),
    "Hyderabad (India)": (17.39, 78.49), "Bengaluru": (12.97, 77.59), "Chennai": (13.08, 80.27),
    "Bhopal": (23.26, 77.41), "Nagpur": (21.15, 79.09), "Guwahati": (26.14, 91.74),
    "Varanasi": (25.32, 82.97), "Agra": (27.18, 78.01), "Ludhiana": (30.90, 75.86),
    "Kathmandu": (27.72, 85.32), "Biratnagar": (26.45, 87.27), "Dhaka": (23.81, 90.41),
    "Visakhapatnam": (17.69, 83.22), "Bhubaneswar": (20.30, 85.82), "Kochi": (9.93, 76.27),
}


def nearest_city(lat: float, lon: float) -> str:
    return min(CITIES, key=lambda c: haversine_km(lat, lon, *CITIES[c]))


def main() -> None:
    stations = pd.read_csv(DATA / "stations.csv")
    edges = pd.read_csv(DATA / "edges.csv")

    G = nx.Graph()
    for s in stations.itertuples(index=False):
        G.add_node(s.station_id, country=s.country)
    G.add_weighted_edges_from(edges[["a", "b", "r"]].itertuples(index=False, name=None))

    communities = nx.community.louvain_communities(G, weight="weight", seed=SEED)
    modularity = nx.community.modularity(G, communities, weight="weight")
    communities = sorted(communities, key=len, reverse=True)

    assignment, rows, used = {}, [], {}
    k = 0
    for members in communities:
        if len(members) < MIN_AIRSHED_SIZE:
            continue
        k += 1
        aid = f"A{k:02d}"
        sub = stations[stations["station_id"].isin(members)]
        lat, lon = sub["latitude"].median(), sub["longitude"].median()
        countries = Counter(sub["country"])
        internal = G.subgraph(members)
        name = nearest_city(lat, lon)
        used[name] = used.get(name, 0) + 1
        if used[name] > 1:
            name = f"{name} {used[name]}"
        rows.append({
            "airshed": aid, "name": f"{name} airshed",
            "stations": len(members),
            "countries": ", ".join(f"{COUNTRY_NAMES.get(c, c)} {n}" for c, n in countries.most_common()),
            "cross_border": len(countries) > 1,
            "winter_pm25": round(sub["winter_pm25"].mean(), 1),
            "mean_r": round(np.mean([d["weight"] for *_, d in internal.edges(data=True)]), 2) if internal.number_of_edges() else None,
            "span_km": round(float(haversine_km(sub["latitude"].min(), sub["longitude"].min(),
                                                 sub["latitude"].max(), sub["longitude"].max())), 0),
            "lat": round(lat, 2), "lon": round(lon, 2),
        })
        for m in members:
            assignment[m] = aid

    airsheds = pd.DataFrame(rows)
    stations["airshed"] = stations["station_id"].map(assignment).fillna("unassigned")
    stations[["station_id", "airshed"]].to_csv(DATA / "airsheds.csv", index=False)
    airsheds.to_csv(DOCS / "airsheds.csv", index=False)

    unassigned = int((stations["airshed"] == "unassigned").sum())
    print(f"{len(airsheds)} airsheds of {MIN_AIRSHED_SIZE}+ stations (modularity {modularity:.2f}); "
          f"{unassigned} stations unassigned")
    print(airsheds.drop(columns=["lat", "lon"]).head(15).to_string(index=False))

    # Map: top airsheds in colour, the rest grey, cross-border links in black
    top = airsheds["airshed"].head(10).tolist()
    palette = ["#2563eb", "#ea580c", "#16a34a", "#dc2626", "#7c3aed",
               "#92400e", "#db2777", "#0891b2", "#65a30d", "#ca8a04"]
    fig, ax = plt.subplots(figsize=(8, 8))
    rest = stations[~stations["airshed"].isin(top)]
    ax.scatter(rest["longitude"], rest["latitude"], s=6, color="#d1d5db", label="Other stations")
    for n, aid in enumerate(top):
        sub = stations[stations["airshed"] == aid]
        label = airsheds.loc[airsheds["airshed"] == aid, "name"].iloc[0]
        ax.scatter(sub["longitude"], sub["latitude"], s=10, color=palette[n], label=f"{aid} {label}")
    pos = stations.set_index("station_id")[["longitude", "latitude"]]
    for e in edges[edges["cross_border"]].itertuples(index=False):
        (x1, y1), (x2, y2) = pos.loc[e.a], pos.loc[e.b]
        ax.plot([x1, x2], [y1, y2], color="#111827", linewidth=0.6, alpha=0.6)
    ax.plot([], [], color="#111827", linewidth=0.8, label="Cross-border link (r ≥ 0.6)")
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.set_aspect("equal")
    ax.set_title("Airsheds of South Asia, winter 2025–26")
    ax.legend(fontsize=7, frameon=False, loc="lower left")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(DOCS / "airsheds_map.png", dpi=150)


if __name__ == "__main__":
    main()
