"""Neo4j connection. The container listens on 127.0.0.1 only; the password is for local use."""
import os
import time

from neo4j import GraphDatabase

URI = "bolt://127.0.0.1:7687"
PASSWORD = os.environ.get("NEO4J_PASSWORD", "airshed-local")


def connect(retries: int = 24):
    """Neo4j takes 20-40 s to start after `docker compose up`, so retry for up to 2 minutes."""
    for attempt in range(retries):
        try:
            driver = GraphDatabase.driver(URI, auth=("neo4j", PASSWORD))
            driver.verify_connectivity()
            return driver
        except Exception:
            print(f"  waiting for Neo4j... ({attempt + 1})")
            time.sleep(5)
    raise RuntimeError("Neo4j did not start; check `docker compose logs neo4j`")
