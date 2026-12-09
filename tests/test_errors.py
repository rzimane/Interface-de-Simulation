"""Failure paths: Fabric / OneLake errors mid-request must give a clear JSON error, never a crash page."""
import pytest

from conftest import FakeResponse, FakeSimulationTable

JOB_ID = "11111111-2222-3333-4444-555555555555"


def boom(*args, **kwargs):
    raise ConnectionError("network unreachable")


@pytest.fixture
def not_busy(app, monkeypatch):
    monkeypatch.setattr(app, "busy_or_unknown", lambda token, action: None)


def assert_json_error(r, status, text):
    assert r.status_code == status
    body = r.get_json()
    assert body["success"] is False and text in str(body["message"])


def assert_hidden_error(r, status, caplog):
    """Unexpected error: the user gets a short message with a reference, never the internal detail;
    the full detail (with the same reference) goes to the server log."""
    assert r.status_code == status
    body = r.get_json()
    message = str(body["message"])
    assert body["success"] is False and "réf. " in message and "unreachable" not in message
    ref = message.split("réf. ")[1][:8]
    logged = [rec for rec in caplog.records if ref in rec.getMessage()]
    assert logged and "unreachable" in caplog.text


def test_status_write_failure_clears_cache_and_reports(client, app, monkeypatch, caplog):
    table = FakeSimulationTable()
    table.update = boom
    monkeypatch.setattr(app, "open_simulation_table", lambda: table)
    app._sims_cache["data"] = ["old"]
    assert_hidden_error(client.post("/api/simulations/SIM1/status", json={"status": "valide"}), 500, caplog)
    assert app._sims_cache["data"] is None          # we don't know what was written: reread next time


def test_excel_list_failure(client, app, monkeypatch, caplog):
    monkeypatch.setattr(app.requests, "get", boom)
    assert_hidden_error(client.get("/api/simulations/excel-files"), 500, caplog)


def test_excel_download_onelake_error(client, app, monkeypatch):
    upstream = FakeResponse(403, text="AuthorizationPermissionMismatch")
    monkeypatch.setattr(app.requests, "get", lambda *a, **k: upstream)
    assert_json_error(client.get("/api/simulations/SIM1/excel"), 502, "OneLake 403")
    assert upstream.closed


def test_excel_download_network_error(client, app, monkeypatch, caplog):
    monkeypatch.setattr(app.requests, "get", boom)
    assert_hidden_error(client.get("/api/simulations/SIM1/excel"), 500, caplog)


def test_delete_excel_network_error_keeps_simulation(client, app, not_busy, monkeypatch):
    table = FakeSimulationTable()
    monkeypatch.setattr(app, "open_simulation_table",
                        lambda: setattr(app, "_simulation_table_path", "Tables/Simulation") or table)
    monkeypatch.setattr(app, "delete_simulation_rows", lambda *a, **k: {"status": "ok", "rows": 0})
    monkeypatch.setattr(app.requests, "delete", boom)
    r = client.delete("/api/simulations/SIM1")
    excel = r.get_json()["errors"]["excel"]
    assert r.status_code == 500 and "réf. " in excel and "unreachable" not in excel
    assert table.deletes == []


def test_delete_unexpected_failure(client, app, not_busy, monkeypatch, caplog):
    monkeypatch.setattr(app, "open_simulation_table", boom)
    assert_hidden_error(client.delete("/api/simulations/SIM1"), 500, caplog)


def test_test_fabric_network_error(client, app, monkeypatch, caplog):
    monkeypatch.setattr(app.requests, "get", boom)
    assert_hidden_error(client.get("/api/test-fabric"), 500, caplog)


def test_launch_fabric_unreachable(client, app, not_busy, valid_params, monkeypatch, caplog):
    monkeypatch.setattr(app.requests, "post", boom)
    assert_hidden_error(client.post("/api/run-simulation", json=valid_params), 500, caplog)
    assert app._last_launch_at == 0.0              # a failed launch does not block the next one


def test_launch_rejected_while_another_is_being_sent(client, app, valid_params):
    assert app._launch_lock.acquire(blocking=False)
    try:
        r = client.post("/api/run-simulation", json=valid_params)
    finally:
        app._launch_lock.release()
    assert r.status_code == 409 and r.get_json()["busy"]


def test_job_status_network_error(client, app, monkeypatch, caplog):
    monkeypatch.setattr(app.requests, "get", boom)
    assert_hidden_error(client.get(f"/api/job-status/{JOB_ID}"), 500, caplog)


def test_no_running_job_lets_the_action_through(app, monkeypatch):
    monkeypatch.setattr(app.requests, "get", lambda *a, **k: FakeResponse(
        200, {"value": [{"status": "Completed"}, {"status": "Failed"}, {"status": "Cancelled"}]}))
    with app.app.test_request_context():
        assert app.busy_or_unknown("token", "le lancement") is None


def test_running_jobs_query(app, monkeypatch):
    seen = []

    def fake_get(url, headers=None, timeout=None):
        seen.append((url, headers))
        return FakeResponse(200, {"value": [{"status": "NotStarted"}, {"status": "Completed"}]})

    monkeypatch.setattr(app.requests, "get", fake_get)
    assert app.running_notebook_jobs("tok") == [{"status": "NotStarted"}]
    assert seen == [(f"{app.FABRIC_API}/workspaces/ws-test/items/nb-test/jobs/instances",
                     {"Authorization": "Bearer tok"})]


def test_resolve_without_cache_lists_folders(app, monkeypatch):
    monkeypatch.setattr(app.requests, "get", lambda *a, **k: FakeResponse(
        200, {"paths": [{"name": "lh-test/Tables/S_A", "isDirectory": "true"}]}))
    assert app.resolve_table_path("s_a", "Tables") == "Tables/S_A"
