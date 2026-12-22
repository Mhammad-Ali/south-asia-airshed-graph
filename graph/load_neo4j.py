"""Load stations, countries, airsheds and co-variation links into Neo4j.

    python -m graph.load_neo4j

Graph model:
  (:Station)-[:IN_COUNTRY]->(:Country)
  (:Station)-[:PART_OF]->(:Airshed)
  (:Station)-[:MOVES_WITH {r, km}]->(:Station)   stored once per pair; query it undirected
"""
import json

import pandas as pd

from graph.common import COUNTRY_NAMES, DATA, DOCS
from graph.db import connect

BATCH = 2000


def records(df: pd.DataFrame) -> list[dict]:
    """Plain Python values (not numpy types) for the Neo4j driver."""
    return json.loads(df.to_json(orient="records"))


def batches(records: list[dict]):
    for i in range(0, len(records), BATCH):
        yield records[i:i + BATCH]


def main() -> None:
    stations = pd.read_csv(DATA / "stations.csv").merge(pd.read_csv(DATA / "airsheds.csv"), on="station_id")
    edges = pd.read_csv(DATA / "edges.csv")
    airsheds = pd.read_csv(DOCS / "airsheds.csv")

    driver = connect()
    with driver.session() as s:
        s.run("MATCH (n) DETACH DELETE n")
        for label, key in [("Station", "id"), ("Country", "code"), ("Airshed", "id")]:
            s.run(f"CREATE CONSTRAINT {label.lower()}_{key} IF NOT EXISTS "
                  f"FOR (n:{label}) REQUIRE n.{key} IS UNIQUE")

        countries = [{"code": str(c), "name": COUNTRY_NAMES.get(c, c)} for c in sorted(stations["country"].unique())]
        s.run("UNWIND $rows AS r MERGE (c:Country {code: r.code}) SET c.name = r.name", rows=countries)

        rows = records(airsheds[["airshed", "name", "stations", "winter_pm25", "cross_border", "span_km"]])
        s.run("""UNWIND $rows AS r
                 MERGE (a:Airshed {id: r.airshed})
                 SET a.name = r.name, a.stations = r.stations, a.winter_pm25 = r.winter_pm25,
                     a.cross_border = r.cross_border, a.span_km = r.span_km""", rows=rows)

        rows = records(stations.rename(columns={"station_id": "id"}))
        for chunk in batches(rows):
            s.run("""UNWIND $rows AS r
                     MERGE (st:Station {id: r.id})
                     SET st.name = r.name, st.lat = r.latitude, st.lon = r.longitude,
                         st.winter_pm25 = r.winter_pm25, st.days = r.days
                     WITH st, r
                     MATCH (c:Country {code: r.country})
                     MERGE (st)-[:IN_COUNTRY]->(c)
                     WITH st, r
                     MATCH (a:Airshed {id: r.airshed})
                     MERGE (st)-[:PART_OF]->(a)""", rows=chunk)

        rows = records(edges[["a", "b", "r", "km"]])
        for chunk in batches(rows):
            s.run("""UNWIND $rows AS r
                     MATCH (x:Station {id: r.a}), (y:Station {id: r.b})
                     MERGE (x)-[m:MOVES_WITH]->(y)
                     SET m.r = r.r, m.km = r.km""", rows=chunk)

        # A second label per country, so Neo4j Browser colours stations by country
        for code, label in [("PK", "Pakistan"), ("IN", "India"), ("NP", "Nepal"), ("BD", "Bangladesh")]:
            s.run(f"MATCH (st:Station)-[:IN_COUNTRY]->(:Country {{code: '{code}'}}) SET st:{label}")

        counts = [{"label": label, "n": s.run(f"MATCH (n:{label}) RETURN count(n) AS n").single()["n"]}
                  for label in ["Airshed", "Country", "Station", "Pakistan", "India"]]
        rels = s.run("MATCH ()-[m]->() RETURN type(m) AS type, count(*) AS n ORDER BY type").data()
    driver.close()

    print("Nodes:", ", ".join(f"{c['label']} {c['n']:,}" for c in counts))
    print("Relationships:", ", ".join(f"{r['type']} {r['n']:,}" for r in rels))


if __name__ == "__main__":
    main()
