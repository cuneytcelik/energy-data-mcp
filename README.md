# energy-data-mcp

An MCP server that lets an LLM client (Claude Desktop, Claude Code or any other MCP client) answer questions about energy data. The model can read the data but cannot change it.

It ships with a small synthetic dataset: hourly load, market prices and generation for three made-up plants over 60 days. The database is created on first start.

## Tools

| Tool | What it does |
| --- | --- |
| `describe_tables` | Returns the tables and columns, so the model knows what it can query |
| `query_energy_data` | Runs one read-only `SELECT` and returns at most 200 rows |
| `forecast_load` | Forecasts load for 1 to 168 hours and reports the method's error on the last week |

Questions you can try:

- Which technology produced the most energy in January?
- How does the price change with the share of gas generation?
- What load do you expect tomorrow, and how far off is that forecast usually?

## Run it

Needs Python 3.10 or newer.

```bash
git clone https://github.com/cuneytcelik/energy-data-mcp
cd energy-data-mcp
pip install -e ".[dev]"
pytest
```

Then add the server to your MCP client's configuration:

```json
{
  "mcpServers": {
    "energy-data": { "command": "energy-data-mcp" }
  }
}
```

If the client does not find the command, use its full path. Set `ENERGY_DB` to keep the database somewhere else.

## How access is limited

Letting a model write SQL is useful but needs limits. A text check for words like `DROP` is easy to get around, so the limits sit in SQLite itself:

- The database file is opened in read-only mode.
- An authorizer callback allows reads and functions, and refuses writes, `ATTACH` and `PRAGMA`.
- One call runs one statement, stops after 5 seconds and returns at most 200 rows.
- A refused query returns a short reason, so the model can correct itself.

## The forecast

`forecast_load` uses a seasonal naive model: each hour is predicted with the same hour one week earlier. It is a baseline, not a good forecast. It returns its own backtest error (MAPE) so that the answer comes with a sense of how reliable it is. A trained model such as LightGBM would be the next step.

## Limits

- The data is synthetic, so the results say nothing about a real market.
- There is no user management. The server is meant to run locally, over stdio.

## About this repository

A small demo project on synthetic data, written with the help of an AI assistant. It contains no code or data from an employer or client.

## License

MIT
