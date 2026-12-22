# South Asia Airshed Knowledge Graph

Polluted air does not stop at city limits or national borders. This project builds a **knowledge graph in Neo4j** that links air quality stations whose daily PM2.5 **rises and falls together**, then finds **airsheds**: groups of stations that share the same air. It uses winter 2025–26 data for **627 stations** in Pakistan, India, Nepal and Bangladesh, taken from my [South Asia air quality data lake](https://github.com/Mhammad-Ali/south-asia-air-quality-lake).

**Main findings:**
- **Shared air is local.** Stations less than 25 km apart move together strongly (median r = 0.78), but beyond 200 km almost none do (under 1% of pairs).
- **Pakistan's dirtiest airshed crosses the border.** The **Lahore airshed** joins 81 Pakistani stations with 4 in northern India (Bathinda, Chandigarh, Charkhi Dadri and Moradabad), and its stations averaged **187 µg/m³** of PM2.5 over the winter, 12 times the WHO 24-hour guideline. Among the strongest cross-border links, stations in Bathinda, Patiala and Chandigarh move with Sialkot, Gujranwala and the Lahore area.
- **42 links cross a border** out of 4,602: **32 between Pakistan and India** and **10 between India and Nepal**, where Bihar's stations move with Nepal's Terai.

## Why a graph

A table can say that two stations are similar. A graph can answer questions that follow chains of similarity: which groups exist, which stations connect two regions, and which links cross a border. Those are natural questions in Cypher and awkward in SQL.

```mermaid
flowchart LR
    L[(Data lake<br/>gold: station_daily)] --> B[build_edges.py<br/>daily anomalies,<br/>pairwise correlation]
    B --> E[stations.csv<br/>edges.csv]
    E --> A[airsheds.py<br/>Louvain communities]
    A --> N[(Neo4j)]
    E --> N
    N --> Q[queries.py<br/>Cypher questions]
```

### Graph model

```mermaid
graph LR
    S1((Station)) -- IN_COUNTRY --> C((Country))
    S1 -- PART_OF --> A((Airshed))
    S1 -- "MOVES_WITH {r, km}" --- S2((Station))
```

| Node | Count | Properties |
|---|---|---|
| Station | 627 | name, latitude, longitude, winter mean PM2.5, days of data; also labelled `:Pakistan`, `:India`, `:Nepal` or `:Bangladesh` |
| Country | 4 | code, name |
| Airshed | 19 | name, stations, winter mean PM2.5, span in km, crosses a border |

| Relationship | Count | Meaning |
|---|---|---|
| MOVES_WITH | 4,602 | the two stations' daily PM2.5 swings correlate at r ≥ 0.6 |
| IN_COUNTRY | 627 | station → country |
| PART_OF | 434 | station → airshed (193 stations belong to no group of 5+) |

## How two stations get linked

Raw winter PM2.5 rises everywhere from November to January, so almost any two stations correlate on raw values. To find air that is *really* shared, each station's series is turned into **day-to-day swings**:

1. Keep station-days with at least 18 hours of data, and stations with at least 80 such days in the 120-day winter.
2. Take log PM2.5 and subtract the station's own 7-day centred mean. What is left is the swing caused by weather and pollution episodes, not the season.
3. Correlate those swings for every pair of stations with at least 60 days in common (189,289 pairs).
4. Link the pair if r ≥ 0.6.

Airsheds are then found with the **Louvain** community algorithm (NetworkX), weighted by r. The result has a modularity of 0.67, a clear community structure. Each airshed is named after the nearest major city to its centre.

## Results

### Shared air fades with distance

![Correlation by distance](docs/correlation_by_distance.png)

| Distance | Pairs | Median r | Linked (r ≥ 0.6) |
|---|---|---|---|
| 0–25 km | 3,446 | 0.78 | 74% |
| 25–50 km | 1,348 | 0.52 | 38% |
| 50–100 km | 2,080 | 0.47 | 25% |
| 100–200 km | 6,634 | 0.36 | 13% |
| 200–300 km | 8,073 | 0.23 | 1% |
| 300–500 km | 19,862 | 0.17 | 0.1% |
| 500 km and more | 147,846 | 0.07 or less | under 0.1% |

### The airsheds

<p align="center"><img src="docs/airsheds_map.png" alt="Airshed map" width="600"></p>

The airsheds in Pakistan, by winter PM2.5:

| Airshed | Stations | Winter PM2.5 (µg/m³) | Span |
|---|---|---|---|
| Lahore | 85 (81 Pakistan, 4 India) | 187.4 | 782 km |
| Multan 2 | 8 | 173.2 | 23 km |
| Multan | 14 | 167.6 | 222 km |
| Islamabad | 35 | 119.1 | 260 km |
| Karachi | 12 | 86.0 | 152 km |
| Quetta | 8 | 47.2 | 14 km |

For comparison, the **Delhi airshed** (68 Indian stations) averaged 168.0 µg/m³, so Pakistan's Punjab had the dirtiest shared air in the dataset. The full list of 19 airsheds is in [docs/airsheds.csv](docs/airsheds.csv).

### The cross-border links in Neo4j

<table>
  <tr>
    <td align="center"><img src="docs/neo4j_pakistan_highlighted.png" alt="Pakistani stations highlighted" width="380"><br><b>Pakistan's 24 stations</b> (orange)</td>
    <td align="center"><img src="docs/neo4j_cross_border.png" alt="Indian stations highlighted" width="380"><br><b>India's 8 stations</b> (orange)</td>
  </tr>
</table>

All 32 Pakistan–India links, as Neo4j Browser draws them, shown twice: on the left the Pakistani stations are highlighted, on the right the Indian ones. Every line joins one station in each country, so every line crosses the border. Just **8 Indian stations** link to **24 Pakistani ones**, and two of them act as hubs: **Ganga Nagar, Meerut** links to 11 Pakistani stations, mostly around Lahore, Gujranwala and Sialkot, and **Sector 22, Chandigarh** to 10 in the Sialkot and Gujranwala area, several of them shared. The positions show the network, not geography; the map above shows where the stations are.

### Questions asked in Cypher

[docs/queries.md](docs/queries.md) has six questions, each with its Cypher query and answer: which airsheds cross a border, how many links cross each border, the strongest Pakistan–India pairs, the best-connected stations, whether a chain of co-moving stations links Lahore to Delhi, and Pakistan's dirtiest airsheds.

Two answers worth noting:
- **The five best-connected stations are all in Lahore**, each linked to 66–74 others. Lahore has the densest sensor network in the region, which also makes it the best-measured shared airshed.
- **A 4-hop chain links Lahore to Delhi**, but it runs through a single station in Meerut that correlates with many Pakistani stations about 490 km away. That station may be a statistical coincidence, so the chain should not be read as evidence of pollution travelling from one city to the other.

## Limitations

- **Correlation is not transport.** Two stations can move together because the same weather (fog, calm winds, a cold spell) traps pollution in both places, not because air travels between them. The graph shows shared conditions; proving transport needs wind data or a dispersion model.
- **The threshold is a choice.** At r ≥ 0.5 there are 360 cross-border links, some between stations 2,400 km apart, which are almost certainly chance. At r ≥ 0.7 only 2 remain. I chose 0.6, where the farthest cross-border link is 620 km.
- **One winter.** The results cover November 2025 to February 2026. Summer and monsoon air behaves differently.
- **Uneven coverage.** India and Pakistan have hundreds of stations; Bangladesh has only 2 that pass the data filter, so its airsheds cannot be judged.
- **Low-cost sensors.** Many stations are low-cost sensors, which affects their levels more than their day-to-day swings, so the links are more reliable than the PM2.5 averages.
- **Approximate names.** Airsheds are named after the nearest major city to their centre, so a name like "Multan 2" is a label, not a measured boundary.

## How to run it

Requirements: Docker, Python 3.11+, and the gold layer of the [data lake project](https://github.com/Mhammad-Ali/south-asia-air-quality-lake) in a sibling folder. The derived `data/*.csv` files are committed, so you can skip the first two steps and load the graph directly.

```bash
docker compose up -d
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python -m graph.build_edges        # stations and links from the data lake
python -m graph.airsheds           # communities, airshed table and map
python -m graph.load_neo4j         # load everything into Neo4j
python -m graph.queries            # ask the questions, save docs/queries.md
```

Neo4j Browser runs at http://127.0.0.1:7474 (user `neo4j`, password `airshed-local`; the container accepts connections from this computer only). To see the cross-border links as a graph:

```cypher
MATCH path = (p:Pakistan)-[:MOVES_WITH]-(i:India)
RETURN path
```

## Project structure

```
docker-compose.yml     Neo4j 5 Community
graph/build_edges.py   daily anomalies, pairwise correlation, edges
graph/airsheds.py      Louvain communities, airshed table and map
graph/load_neo4j.py    loads nodes and relationships into Neo4j
graph/queries.py       Cypher questions, answers saved to docs/queries.md
data/                  stations, edges and airshed membership (CSV)
docs/                  charts, airshed table and query answers
```

## Data source

PM2.5 readings from [OpenAQ](https://openaq.org), cleaned in the data lake project.
