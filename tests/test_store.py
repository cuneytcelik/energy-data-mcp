import pytest

from energy_mcp.data import build_database
from energy_mcp.store import EnergyStore, QueryError


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    return EnergyStore(build_database(tmp_path_factory.mktemp("db") / "energy.db", days=30))


def test_schema_lists_all_tables(store):
    assert set(store.schema()) == {"plant", "generation_hourly", "market_hourly"}


def test_join_and_aggregate(store):
    result = store.query(
        "SELECT p.technology, sum(g.mwh) FROM generation_hourly g "
        "JOIN plant p USING (plant_id) GROUP BY p.technology ORDER BY 1"
    )
    assert [r[0] for r in result["rows"]] == ["gas", "solar", "wind"]
    assert all(r[1] > 0 for r in result["rows"])


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM plant",
        "DROP TABLE plant",
        "INSERT INTO plant VALUES (9, 'x', 'x', 1)",
        "ATTACH DATABASE '/tmp/other.db' AS other",
        "PRAGMA writable_schema = 1",
        "SELECT 1; DELETE FROM plant",
    ],
)
def test_everything_but_select_is_refused(store, sql):
    with pytest.raises(QueryError):
        store.query(sql)
    assert store.query("SELECT count(*) FROM plant")["rows"] == [[3]]


def test_large_results_are_cut(store):
    result = store.query("SELECT * FROM market_hourly")
    assert len(result["rows"]) == store.max_rows
    assert result["truncated"]


def test_slow_query_is_stopped(store):
    fast = EnergyStore(store.path, timeout=0.2)
    endless = "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT count(*) FROM n"
    with pytest.raises(QueryError, match="stopped"):
        fast.query(endless)


def test_forecast(store):
    result = store.load_forecast(48)
    assert len(result["forecast_mwh"]) == 48
    assert 0 < result["backtest_mape_percent"] < 15


@pytest.mark.parametrize("hours", [0, 169])
def test_forecast_rejects_bad_horizon(store, hours):
    with pytest.raises(QueryError):
        store.load_forecast(hours)
