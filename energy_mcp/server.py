"""MCP server that lets an LLM client explore the energy database."""

import os
from pathlib import Path

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from .data import build_database
from .store import EnergyStore, QueryError

DB_PATH = Path(os.environ.get("ENERGY_DB", Path.home() / ".energy-data-mcp" / "energy.db"))

mcp = MCPServer("energy-data")


def _store():
    if not DB_PATH.exists():
        build_database(DB_PATH)
    return EnergyStore(DB_PATH)


@mcp.tool()
def describe_tables() -> dict:
    """List the tables and their columns. Call this before writing a query.

    Timestamps are text in the form 'YYYY-MM-DD HH:00'. Energy is in MWh, prices in EUR/MWh.
    """
    return _store().schema()


@mcp.tool()
def query_energy_data(sql: str) -> dict:
    """Run one read-only SQLite SELECT. At most 200 rows come back; 'truncated' says if there were more."""
    try:
        return _store().query(sql)
    except QueryError as exc:
        raise ToolError(str(exc)) from exc  # the model sees the message and can fix its query


@mcp.tool()
def forecast_load(hours: int = 24) -> dict:
    """Forecast system load for the next 1 to 168 hours, with the error of the method on the last week."""
    try:
        return _store().load_forecast(hours)
    except QueryError as exc:
        raise ToolError(str(exc)) from exc


def main():
    mcp.run()


if __name__ == "__main__":
    main()
