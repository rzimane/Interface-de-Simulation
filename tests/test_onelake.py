"""OneLake folder listing, table path lookup and row deletion, with a fake DeltaTable."""
import types

import pytest

from conftest import REAL_OPEN_TABLE, FakeArrowTable, FakeResponse

URI_PREFIX = "abfss://ws-test@onelake.dfs.fabric.microsoft.com/lh-test/"


class FakeDelta:
    """Fake `deltalake.DeltaTable`: tables live in `FakeDelta.tables` keyed by lakehouse path."""
    tables = {}

    def __init__(self, uri, storage_options=None):
        path = uri[len(URI_PREFIX):]
        if path not in FakeDelta.tables:
            from app import TableNotFoundError
            raise TableNotFoundError(path)
        self.state = FakeDelta.tables[path]
        self.storage_options = storage_options

    def schema(self):
        return types.SimpleNamespace(fields=[types.SimpleNamespace(name=c) for c in self.state["columns"]])

    def delete(self, predicate):
        self.state["predicates"].append(predicate)
        before = len(self.state["rows"])
        if not self.state.get("stuck"):            # "stuck" = the delete silently leaves rows behind
            sim_id = predicate.split("'")[1]
            self.state["rows"] = [r for r in self.state["rows"] if r != sim_id]
        return {"num_deleted_rows": before - len(self.state["rows"])}

    def to_pyarrow_table(self, columns=None, filters=None):
        sim_id = filters[0][2]
        return FakeArrowTable([r for r in self.state["rows"] if r == sim_id])


@pytest.fixture
def delta(monkeypatch):
    import deltalake
    FakeDelta.tables = {}
    monkeypatch.setattr(deltalake, "DeltaTable", FakeDelta)
    return FakeDelta.tables


def add_table(tables, path, rows, columns=("ID_SIM", "QTY"), stuck=False):
    tables[path] = {"rows": list(rows), "columns": columns, "predicates": [], "stuck": stuck}
    return tables[path]


# --- list_onelake_paths / list_onelake_dir --------------------------------------------------------
def test_listing_sends_expected_request(app, monkeypatch):
    seen = []

    def fake_get(url, headers=None, params=None, timeout=None):
        seen.append((url, headers, params))
        return FakeResponse(200, {"paths": []})

    monkeypatch.setattr(app.requests, "get", fake_get)
    assert app.list_onelake_paths("Tables") == []
    url, headers, params = seen[0]
    assert url == "https://onelake.dfs.fabric.microsoft.com/ws-test"
    assert params == {"resource": "filesystem", "recursive": "false", "directory": "lh-test/Tables"}
    assert headers["Authorization"] == "Bearer token-for-storage.azure.com"


def test_listing_follows_continuation(app, monkeypatch):
    pages = {
        None: FakeResponse(200, {"paths": [{"name": "lh-test/Tables/a", "isDirectory": "true"}]},
                           {"x-ms-continuation": "next"}),
        "next": FakeResponse(200, {"paths": [{"name": "lh-test/Tables/b", "isDirectory": "true"},
                                             {"name": "lh-test/Tables/readme.txt"}]}),
    }
    monkeypatch.setattr(app.requests, "get",
                        lambda url, headers=None, params=None, timeout=None: pages[params.get("continuation")])
    assert app.list_onelake_paths("Tables") == [("a", True), ("b", True), ("readme.txt", False)]
    assert app.list_onelake_dir("Tables") == ["a", "b"]


def test_listing_missing_folder(app, monkeypatch):
    monkeypatch.setattr(app.requests, "get", lambda *a, **k: FakeResponse(404, {}))
    assert app.list_onelake_paths("Tables/nothing") == []


def test_listing_error_raises(app, monkeypatch):
    monkeypatch.setattr(app.requests, "get", lambda *a, **k: FakeResponse(403, {}))
    with pytest.raises(RuntimeError):
        app.list_onelake_paths("Tables")


# --- resolve_table_path -------------------------------------------------------------------------------
def test_resolve_ignores_case(app):
    cache = {"Tables": ["s_smoothing", "Simulation"], "Tables/dbo": []}
    assert app.resolve_table_path("S_smoothing", "Tables", cache) == "Tables/s_smoothing"


def test_resolve_searches_dbo_schema(app):
    cache = {"Tables": ["dbo"], "Tables/dbo": ["S_SMOOTHING"]}
    assert app.resolve_table_path("S_smoothing", "Tables", cache) == "Tables/dbo/S_SMOOTHING"


def test_resolve_not_found(app):
    assert app.resolve_table_path("S_smoothing", "Tables", {"Tables": [], "Tables/dbo": []}) is None


def test_resolve_lists_each_folder_once(app, monkeypatch):
    calls = []

    def fake_get(url, headers=None, params=None, timeout=None):
        calls.append(params["directory"])
        return FakeResponse(200, {"paths": []})

    monkeypatch.setattr(app.requests, "get", fake_get)
    cache = {}
    app.resolve_table_path("S_a", "Tables", cache)
    app.resolve_table_path("S_b", "Tables", cache)
    assert calls == ["lh-test/Tables", "lh-test/Tables/dbo"]


def test_resolve_survives_listing_errors(app, monkeypatch):
    monkeypatch.setattr(app.requests, "get", lambda *a, **k: FakeResponse(500, {}))
    assert app.resolve_table_path("S_a", "Tables", {}) is None


# --- delete_simulation_rows ------------------------------------------------------------------------------
EMPTY_DIRS = {"Tables": [], "Tables/dbo": []}


def test_delete_rows_ok(app, delta):
    t = add_table(delta, "Tables/S_smoothing", ["SIM1", "SIM1", "SIM2"])
    result = app.delete_simulation_rows("S_smoothing", "SIM1", {}, "Tables", dict(EMPTY_DIRS))
    assert result == {"status": "ok", "rows": 2}
    assert t["rows"] == ["SIM2"]
    assert t["predicates"] == ["ID_SIM = 'SIM1'"]


def test_delete_rows_uses_real_folder_case_and_column_case(app, delta):
    t = add_table(delta, "Tables/s_smoothing", ["SIM1"], columns=("id_sim", "QTY"))
    result = app.delete_simulation_rows("S_smoothing", "SIM1", {}, "Tables",
                                        {"Tables": ["s_smoothing"], "Tables/dbo": []})
    assert result["status"] == "ok"
    assert t["predicates"] == ["id_sim = 'SIM1'"]


def test_delete_rows_table_absent(app, delta):
    assert app.delete_simulation_rows("S_smoothing", "SIM1", {}, "Tables", dict(EMPTY_DIRS)) == {"status": "absent"}


def test_delete_rows_table_without_id_sim(app, delta):
    add_table(delta, "Tables/S_failure_summary_top", ["x"], columns=("TYPOLOGIE", "NB"))
    result = app.delete_simulation_rows("S_failure_summary_top", "SIM1", {}, "Tables", dict(EMPTY_DIRS))
    assert result == {"status": "no_id_sim"}


def test_delete_rows_verifies_nothing_is_left(app, delta):
    add_table(delta, "Tables/S_smoothing", ["SIM1", "SIM1"], stuck=True)
    with pytest.raises(RuntimeError, match="2 ligne"):
        app.delete_simulation_rows("S_smoothing", "SIM1", {}, "Tables", dict(EMPTY_DIRS))


# --- open_simulation_table (the real one, not the guard installed by conftest) ----------------------------
def test_open_simulation_table_falls_back_to_dbo(app, delta):
    add_table(delta, "Tables/dbo/Simulation", [], columns=("ID_SIM",))
    table = REAL_OPEN_TABLE()
    assert table.storage_options == {"bearer_token": "token-for-storage.azure.com", "use_fabric_endpoint": "true"}
    assert app._simulation_table_path == "Tables/dbo/Simulation"


def test_open_simulation_table_remembers_path(app, delta):
    add_table(delta, "Tables/Simulation", [], columns=("ID_SIM",))
    REAL_OPEN_TABLE()
    delta["Tables/dbo/Simulation"] = delta.pop("Tables/Simulation")   # would be found by a fresh search...
    with pytest.raises(RuntimeError, match="introuvable"):
        REAL_OPEN_TABLE()                                               # ...but the resolved path is reused


def test_open_simulation_table_uses_configured_path(app, delta, monkeypatch):
    monkeypatch.setattr(app, "SIMULATION_TABLE_PATH", "Tables/planning/Simulation")
    add_table(delta, "Tables/planning/Simulation", [], columns=("ID_SIM",))
    add_table(delta, "Tables/Simulation", [], columns=("ID_SIM",))
    REAL_OPEN_TABLE()
    assert app._simulation_table_path == "Tables/planning/Simulation"


def test_open_simulation_table_not_found(app, delta):
    with pytest.raises(RuntimeError, match="Table Simulation introuvable"):
        REAL_OPEN_TABLE()


def test_open_simulation_table_needs_ids(app, delta, monkeypatch):
    monkeypatch.setattr(app, "LAKEHOUSE_ID", None)
    with pytest.raises(RuntimeError, match="FABRIC_LAKEHOUSE_ID"):
        REAL_OPEN_TABLE()
