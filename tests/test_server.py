import asyncio
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def test_server_over_stdio(tmp_path):
    """Start the real server and talk to it as an MCP client would."""

    async def talk():
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "energy_mcp.server"],
            env={"ENERGY_DB": str(tmp_path / "energy.db")},
        )
        async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
            await session.initialize()
            tools = {t.name for t in (await session.list_tools()).tools}
            good = await session.call_tool("query_energy_data", {"sql": "SELECT count(*) FROM plant"})
            bad = await session.call_tool("query_energy_data", {"sql": "DROP TABLE plant"})
            return tools, good.content[0].text, bad.content[0].text

    tools, good, bad = asyncio.run(talk())
    assert tools == {"describe_tables", "query_energy_data", "forecast_load"}
    assert "3" in good
    assert "Only SELECT" in bad
