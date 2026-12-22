"""Shared paths and helpers."""
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DOCS = ROOT / "docs"
# Gold layer of the data lake project, in a sibling folder
DEFAULT_DAILY = ROOT.parent / "south-asia-air-quality-lake" / "data" / "gold" / "station_daily"

# Winter smog season covered by the lake: November 2025 to February 2026
WINTER_START, WINTER_END = "2025-11-01", "2026-03-01"
MIN_HOURS_PER_DAY = 18      # a station-day counts only if at least 18 of 24 hours reported
MIN_DAYS_PER_STATION = 80   # of the 120 winter days
MIN_SHARED_DAYS = 60        # a pair needs 60 days in common before its correlation counts
EDGE_THRESHOLD = 0.6        # link two stations when their daily anomalies correlate at r >= 0.6

COUNTRY_NAMES = {"PK": "Pakistan", "IN": "India", "NP": "Nepal", "BD": "Bangladesh"}


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance; works on numbers or numpy arrays."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))
