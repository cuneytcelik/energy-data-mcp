"""Read-only access to the database, with limits that suit an LLM client."""

import sqlite3
import time
from pathlib import Path

MAX_ROWS = 200
TIMEOUT_SECONDS = 5.0

_ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}


class QueryError(ValueError):
    """A query that was refused or failed, with a message the model can act on."""


def _authorize(action, *_):
    return sqlite3.SQLITE_OK if action in _ALLOWED else sqlite3.SQLITE_DENY


class EnergyStore:
    def __init__(self, path, max_rows=MAX_ROWS, timeout=TIMEOUT_SECONDS):
        self.path = Path(path).resolve()
        self.max_rows = max_rows
        self.timeout = timeout

    def _connect(self):
        return sqlite3.connect(f"{self.path.as_uri()}?mode=ro", uri=True)

    def schema(self):
        """Return the CREATE TABLE statement of each table."""
        con = self._connect()
        try:
            rows = con.execute("SELECT name, sql FROM sqlite_master WHERE type = 'table' ORDER BY name")
            return dict(rows.fetchall())
        finally:
            con.close()

    def query(self, sql, params=()):
        """Run one SELECT statement. Anything that writes is refused."""
        con = self._connect()
        deadline = time.monotonic() + self.timeout
        con.set_authorizer(_authorize)
        con.set_progress_handler(lambda: time.monotonic() > deadline, 10_000)
        try:
            cur = con.execute(sql, params)
            if cur.description is None:
                raise QueryError("Only SELECT statements are allowed.")
            rows = cur.fetchmany(self.max_rows + 1)
            return {
                "columns": [c[0] for c in cur.description],
                "rows": [list(r) for r in rows[: self.max_rows]],
                "truncated": len(rows) > self.max_rows,
            }
        except (sqlite3.Error, sqlite3.Warning) as exc:
            message = str(exc)
            if "not authorized" in message:
                message = "Only SELECT statements on the energy tables are allowed."
            elif "interrupted" in message:
                message = f"Query stopped after {self.timeout:g} seconds. Add a filter or aggregate."
            raise QueryError(message) from exc
        finally:
            con.close()

    def load_forecast(self, hours=24):
        """Forecast load with a seasonal naive model and report its backtest error.

        Each hour is predicted with the load of the same hour one week earlier.
        """
        season = 168
        if not 1 <= hours <= season:
            raise QueryError(f"hours must be between 1 and {season}.")
        con = self._connect()
        try:
            load = [r[0] for r in con.execute("SELECT load_mwh FROM market_hourly ORDER BY ts")]
            last_ts = con.execute("SELECT max(ts) FROM market_hourly").fetchone()[0]
        finally:
            con.close()
        if len(load) < 2 * season:
            raise QueryError("At least two weeks of data are needed.")
        actual, predicted = load[-season:], load[-2 * season : -season]
        mape = sum(abs(a - p) / a for a, p in zip(actual, predicted)) / season * 100
        return {
            "method": "seasonal naive (same hour, one week earlier)",
            "last_observation": last_ts,
            "forecast_mwh": load[-season:][:hours],
            "backtest_mape_percent": round(mape, 2),
        }
