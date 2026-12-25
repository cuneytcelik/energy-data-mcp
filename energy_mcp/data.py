"""Create a small synthetic energy database (SQLite)."""

import math
import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

SCHEMA = """
CREATE TABLE plant (
    plant_id    INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    technology  TEXT NOT NULL,
    capacity_mw REAL NOT NULL
);
CREATE TABLE generation_hourly (
    ts       TEXT NOT NULL,
    plant_id INTEGER NOT NULL REFERENCES plant (plant_id),
    mwh      REAL NOT NULL,
    PRIMARY KEY (ts, plant_id)
);
CREATE TABLE market_hourly (
    ts        TEXT PRIMARY KEY,
    load_mwh  REAL NOT NULL,
    price_eur REAL NOT NULL
);
"""

PLANTS = [
    (1, "Solar North", "solar", 50.0),
    (2, "Wind Coast", "wind", 80.0),
    (3, "Gas City", "gas", 120.0),
]


def build_database(path, days=60, seed=7):
    """Write the demo database to ``path`` and return the path."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    rng = random.Random(seed)
    start = datetime(2026, 1, 1)
    generation, market = [], []
    wind = 0.4

    for hour in range(days * 24):
        now = start + timedelta(hours=hour)
        ts = now.strftime("%Y-%m-%d %H:00")
        weekend = now.weekday() >= 5

        load = 130 + 35 * math.sin((now.hour - 7) / 24 * 2 * math.pi)
        load = load * (0.85 if weekend else 1.0) + rng.gauss(0, 4)

        sun = max(0.0, math.sin((now.hour - 6) / 12 * math.pi)) if 6 <= now.hour <= 18 else 0.0
        solar = 50 * sun * rng.uniform(0.4, 1.0)
        wind = min(1.0, max(0.0, wind + rng.gauss(0, 0.06)))
        wind_mwh = 80 * wind
        gas = min(120.0, max(0.0, load - solar - wind_mwh))

        price = 40 + 0.5 * gas + rng.gauss(0, 3)
        market.append((ts, round(load, 2), round(price, 2)))
        for plant_id, mwh in ((1, solar), (2, wind_mwh), (3, gas)):
            generation.append((ts, plant_id, round(mwh, 2)))

    con = sqlite3.connect(path)
    with con:
        con.executescript(SCHEMA)
        con.executemany("INSERT INTO plant VALUES (?, ?, ?, ?)", PLANTS)
        con.executemany("INSERT INTO generation_hourly VALUES (?, ?, ?)", generation)
        con.executemany("INSERT INTO market_hourly VALUES (?, ?, ?)", market)
    con.close()
    return path
