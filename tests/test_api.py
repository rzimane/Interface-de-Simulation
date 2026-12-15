"""HTTP routes, with Fabric / OneLake replaced by fakes."""
import threading
import time
from datetime import datetime

import io

import pytest
from openpyxl import Workbook, load_workbook

from conftest import FakeMsal, FakeResponse, FakeSimulationTable

JOB_ID = "11111111-2222-3333-4444-555555555555"
ROWS = [
    {"ID_SIM": "SIM1", "DESC_SIM": "Ancien", "CREDATE": datetime(2026, 1, 1), "Statut": "Lancé"},
    {"ID_SIM": "SIM2", "DESC_SIM": "Récent", "CREDATE": datetime(2026, 2, 1), "Statut": "Validé"},
    {"ID_SIM": "SIM3", "DESC_SIM": "Sans date", "CREDATE": None, "Statut": "En cours"},
]


@pytest.fixture
def table(app, monkeypatch):
    """Fake Simulation table; counts how often it is opened."""
    t = FakeSimulationTable(ROWS)
    t.opened = 0

    def open_table():
        t.opened += 1
        app._simulation_table_path = "Tables/Simulation"
        return t

    monkeypatch.setattr(app, "open_simulation_table", open_table)
    return t


@pytest.fixture
def not_busy(app, monkeypatch):
    calls = []
    monkeypatch.setattr(app, "busy_or_unknown", lambda token, action: calls.append((token, action)))
    return calls


# --- sign-in -----------------------------------------------------------------------------------
def test_msal_app_is_created_once_per_session_under_concurrency(app, monkeypatch):
    original_init = FakeMsal.__init__

    def slow_init(self, client_id, authority=None, **kwargs):
        time.sleep(0.05)                       # widen the race window
        original_init(self, client_id, authority, **kwargs)

    monkeypatch.setattr(FakeMsal, "__init__", slow_init)

    def start_sign_in():
        with app.app.test_request_context("/"):
            app.session["sid"] = "race-sid"    # the same user double-clicking "sign in"
            app.user_client(create=True)

    threads = [threading.Thread(target=start_sign_in) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(FakeMsal.created) == 1


def test_tokens_per_scope(app):
    assert app.get_token(app.FABRIC_SCOPE) == "token-for-api.fabric.microsoft.com"
    assert app.storage_options() == {"bearer_token": "token-for-storage.azure.com", "use_fabric_endpoint": "true"}


# --- pages ---------------------------------------------------------------------------------------
def test_home_page_links_static_files(client):
    html = client.get("/").get_data(as_text=True)
    assert "/static/app.css" in html and "/static/app.js" in html


@pytest.mark.parametrize("path", ["/static/app.css", "/static/app.js"])
def test_static_files_served(client, path):
    r = client.get(path)
    assert r.status_code == 200 and len(r.data) > 1000
    r.close()


def test_today_uses_timezone(client, monkeypatch):
    monkeypatch.setenv("APP_TIMEZONE", "Africa/Casablanca")
    body = client.get("/api/today").get_json()
    assert body["success"] and len(body["today"]) == 10


def test_today_bad_timezone_falls_back_to_utc(client, monkeypatch):
    monkeypatch.setenv("APP_TIMEZONE", "Nowhere/Nothing")
    assert client.get("/api/today").get_json()["success"]


# --- scenario list + cache ----------------------------------------------------------------------
def test_list_newest_first(client, table):
    body = client.get("/api/simulations").get_json()
    assert body["success"]
    assert [s["id"] for s in body["simulations"]] == ["SIM2", "SIM1", "SIM3"]   # no date -> last


def test_list_is_cached(client, table):
    client.get("/api/simulations")
    client.get("/api/simulations")
    assert table.opened == 1


def test_cache_expires(client, table, app):
    client.get("/api/simulations")
    app._sims_cache["at"] -= app.SIMULATIONS_CACHE_TTL_S + 1
    client.get("/api/simulations")
    assert table.opened == 2


def test_read_racing_a_write_is_not_cached(app, table, monkeypatch):
    def open_during_write():
        app.invalidate_simulations_cache()          # a write lands while the table is being read
        return table

    monkeypatch.setattr(app, "open_simulation_table", open_during_write)
    app.read_simulations()
    assert app._sims_cache["data"] is None


def test_list_error_returns_500(client, app, monkeypatch):
    monkeypatch.setattr(app, "open_simulation_table", lambda: (_ for _ in ()).throw(RuntimeError("lakehouse down")))
    r = client.get("/api/simulations")
    message = r.get_json()["message"]
    assert r.status_code == 500 and "réf. " in message and "lakehouse down" not in message


# --- rename ---------------------------------------------------------------------------------------
def test_rename_writes_and_clears_cache(client, table):
    client.get("/api/simulations")
    r = client.post("/api/simulations/SIM1/name", json={"name": "  Plan d'été  "})
    assert r.get_json() == {"success": True, "name": "Plan d'été"}
    assert table.updates == [("ID_SIM = 'SIM1'", {"DESC_SIM": "Plan d'été"})]
    client.get("/api/simulations")
    assert table.opened == 3


@pytest.mark.parametrize("body", [{"name": "   "}, {"name": "x" * 201}, {"name": "a\nb"}, {"name": 5}, {}, None, []])
def test_rename_rejects_bad_name(client, table, body):
    r = client.post("/api/simulations/SIM1/name", json=body)
    assert r.status_code == 400 and table.updates == []


def test_rename_rejects_bad_id(client, table):
    r = client.post("/api/simulations/SIM1'x/name", json={"name": "Plan"})
    assert r.status_code == 400 and table.updates == []


# --- status ---------------------------------------------------------------------------------------
def test_status_update_writes_and_clears_cache(client, table):
    client.get("/api/simulations")
    r = client.post("/api/simulations/SIM1/status", json={"status": "valide"})
    assert r.status_code == 200 and r.get_json() == {"success": True}
    assert table.updates == [("ID_SIM = 'SIM1'", {"Statut": "'Validé'"})]
    client.get("/api/simulations")
    assert table.opened == 3                     # list, update, list again (cache was cleared)


@pytest.mark.parametrize("sim_id", ["SIMx", "SIM1'; DROP", "1", "sim1"])
def test_status_rejects_bad_id(client, table, sim_id):
    r = client.post(f"/api/simulations/{sim_id}/status", json={"status": "valide"})
    assert r.status_code in (400, 404)
    assert table.updates == []


@pytest.mark.parametrize("body", [{"status": "termine"}, {}, None])
def test_status_rejects_bad_status(client, table, body):
    r = client.post("/api/simulations/SIM1/status", json=body)
    assert r.status_code == 400 and table.updates == []


# --- launch -----------------------------------------------------------------------------------------
def test_launch_ok(client, app, table, not_busy, valid_params, monkeypatch):
    posted = []

    def fake_post(url, headers=None, json=None, timeout=None):
        posted.append((url, headers, json))
        return FakeResponse(202, {}, {"Location": f"{app.FABRIC_API}/workspaces/ws/items/nb/jobs/instances/{JOB_ID}",
                                      "Retry-After": "30"})

    monkeypatch.setattr(app.requests, "post", fake_post)
    client.get("/api/simulations")                  # fill the cache
    r = client.post("/api/run-simulation", json=valid_params)
    body = r.get_json()
    assert r.status_code == 202 and body["job_id"] == JOB_ID and body["retry_after"] == "30"
    url, headers, payload = posted[0]
    assert url.endswith("/workspaces/ws-test/notebooks/nb-test/jobs/execute/instances?beta=false")
    assert headers["Authorization"] == "Bearer token-for-api.fabric.microsoft.com"
    assert len(payload["parameters"]) == len(app.PARAMETER_NAMES)
    assert not_busy == [("token-for-api.fabric.microsoft.com", "le lancement")]
    assert app._sims_cache["data"] is None           # launch clears the cache


def test_launch_bad_number_is_400_without_calling_fabric(client, app, not_busy, valid_params):
    valid_params["HORIZON_H_DAYS"] = "abc"
    r = client.post("/api/run-simulation", json=valid_params)
    assert r.status_code == 400
    assert "HORIZON_H_DAYS" in r.get_json()["message"]
    assert not_busy == []


def test_launch_missing_parameter(client, not_busy, valid_params):
    del valid_params["LOG_FILTER"]
    r = client.post("/api/run-simulation", json=valid_params)
    assert r.status_code == 400 and "LOG_FILTER" in r.get_json()["message"]


def test_launch_bad_dates(client, not_busy, valid_params):
    valid_params.update(HORIZON_DEB="2026-03-01", HORIZON_FIN="2026-02-01")
    r = client.post("/api/run-simulation", json=valid_params)
    assert r.status_code == 400 and r.get_json()["message"].startswith("Dates invalides")
    assert not_busy == []


@pytest.mark.parametrize("data", ["not json", "[1, 2]"])
def test_launch_body_not_an_object(client, not_busy, data):
    r = client.post("/api/run-simulation", data=data, content_type="application/json")
    assert r.status_code == 400


def test_launch_refused_while_a_job_runs(client, app, valid_params, monkeypatch):
    monkeypatch.setattr(app.requests, "get", lambda *a, **k: FakeResponse(
        200, {"value": [{"status": "InProgress", "startTimeUtc": "2026-12-03T09:41:00Z"},
                        {"status": "Completed"}]}))
    r = client.post("/api/run-simulation", json=valid_params)
    assert r.status_code == 409 and r.get_json()["busy"] and "09:41" in r.get_json()["message"]


def test_launch_refused_when_fabric_cannot_be_checked(client, app, valid_params, monkeypatch):
    monkeypatch.setattr(app.requests, "get", lambda *a, **k: FakeResponse(500, {}))
    r = client.post("/api/run-simulation", json=valid_params)
    assert r.status_code == 503 and r.get_json()["busy"]


def test_launch_cooldown(client, app, not_busy, valid_params, monkeypatch):
    monkeypatch.setattr(app.requests, "post", lambda *a, **k: FakeResponse(
        202, {}, {"Location": f"https://x/jobs/instances/{JOB_ID}"}))
    assert client.post("/api/run-simulation", json=valid_params).status_code == 202
    r = client.post("/api/run-simulation", json=valid_params)
    assert r.status_code == 409 and r.get_json()["busy"]


def test_failed_launch_does_not_start_cooldown(client, app, not_busy, valid_params, monkeypatch):
    monkeypatch.setattr(app.requests, "post", lambda *a, **k: FakeResponse(403, {"error": "denied"}))
    assert client.post("/api/run-simulation", json=valid_params).status_code == 403
    assert app._last_launch_at == 0.0


# --- job status ----------------------------------------------------------------------------------------
def test_job_status_asks_fabric_by_id(client, app, table, monkeypatch):
    calls = []

    def fake_get(url, headers=None, timeout=None):
        calls.append(url)
        return FakeResponse(200, {"status": "InProgress"})

    monkeypatch.setattr(app.requests, "get", fake_get)
    body = client.get(f"/api/job-status/{JOB_ID}").get_json()
    assert body["success"] and body["status"] == "InProgress"
    assert calls == [f"{app.FABRIC_API}/workspaces/ws-test/items/nb-test/jobs/instances/{JOB_ID}"]


def test_job_completed_clears_cache_and_returns_exit_value(client, app, table, monkeypatch):
    client.get("/api/simulations")
    monkeypatch.setattr(app.requests, "get", lambda *a, **k: FakeResponse(
        200, {"status": "Completed", "properties": {"exitValue": "SIM9"}}))
    body = client.get(f"/api/job-status/{JOB_ID}").get_json()
    assert body["status"] == "Completed" and body["exit_value"] == "SIM9"
    assert app._sims_cache["data"] is None


@pytest.mark.parametrize("job_id", ["abc", "11111111-2222-3333-4444", "../../workspaces"])
def test_job_status_rejects_bad_id(client, job_id):
    assert client.get(f"/api/job-status/{job_id}").status_code == 404


def test_job_status_non_json_error(client, app, monkeypatch):
    monkeypatch.setattr(app.requests, "get", lambda *a, **k: FakeResponse(502, None, text="<html>Bad gateway</html>"))
    r = client.get(f"/api/job-status/{JOB_ID}")
    assert r.status_code == 502 and "Bad gateway" in r.get_json()["message"]["message"]


# --- Excel files ----------------------------------------------------------------------------------------
def test_excel_ids_across_pages(client, app, monkeypatch):
    pages = {
        None: FakeResponse(200, {"paths": [
            {"name": "lh-test/Files/simulation_excel/simulation_SIM1.xlsx"},
            {"name": "lh-test/Files/simulation_excel/simulation_SIM9.xlsx", "isDirectory": "true"},
        ]}, {"x-ms-continuation": "page2"}),
        "page2": FakeResponse(200, {"paths": [
            {"name": "lh-test/Files/simulation_excel/simulation_SIM7.xlsx"},
            {"name": "lh-test/Files/simulation_excel/notes.txt"},
        ]}),
    }
    monkeypatch.setattr(app.requests, "get",
                        lambda url, headers=None, params=None, timeout=None: pages[params.get("continuation")])
    assert client.get("/api/simulations/excel-files").get_json() == {"success": True, "ids": ["SIM1", "SIM7"]}


def test_excel_folder_missing(client, app, monkeypatch):
    monkeypatch.setattr(app.requests, "get", lambda *a, **k: FakeResponse(404, {}))
    assert client.get("/api/simulations/excel-files").get_json() == {"success": True, "ids": []}


def test_excel_download(client, app, monkeypatch):
    book = Workbook()
    sheet = book.active
    sheet.title = "Simulation"
    sheet.append(["ID_SIM", "DESC_SIM", "USER", "Statut"])
    sheet.append(["SIM4", "ancien nom", "u", "Lancé"])
    other = book.create_sheet("res_echecs_matiere")
    other.append(["ID_SIM", "Statut_final"])
    other.append(["SIM4", "ECHOUE"])
    source = io.BytesIO()
    book.save(source)
    table = FakeSimulationTable([{"ID_SIM": "SIM4", "DESC_SIM": "=nouveau", "Statut": "Validé"}])
    monkeypatch.setattr(app, "open_simulation_table", lambda: table)
    seen = []

    def fake_get(url, headers=None, stream=None, timeout=None):
        seen.append(url)
        return FakeResponse(200, content=source.getvalue())

    monkeypatch.setattr(app.requests, "get", fake_get)
    r = client.get("/api/simulations/SIM4/excel")
    assert r.status_code == 200
    result = load_workbook(io.BytesIO(r.data))
    assert result.sheetnames == ["Simulation", "res_echecs_matiere"]
    assert [c.value for c in result["Simulation"][2]] == ["SIM4", "=nouveau", "u", "Validé"]
    assert result["Simulation"]["B2"].data_type == "s"
    assert [c.value for c in result["res_echecs_matiere"][2]] == ["SIM4", "ECHOUE"]
    assert 'filename="simulation_SIM4.xlsx"' in r.headers["Content-Disposition"]
    assert seen[0].endswith("/ws-test/lh-test/Files/simulation_excel/simulation_SIM4.xlsx")


def test_excel_download_missing(client, app, monkeypatch):
    monkeypatch.setattr(app.requests, "get", lambda *a, **k: FakeResponse(404, {}))
    assert client.get("/api/simulations/SIM4/excel").status_code == 404


def test_excel_download_bad_id(client):
    assert client.get("/api/simulations/SIMx/excel").status_code == 400


# --- delete ------------------------------------------------------------------------------------------------
@pytest.fixture
def delete_env(app, table, not_busy, monkeypatch):
    """Every result table deleted OK, Excel file deleted OK."""
    deleted_tables = []

    def fake_delete_rows(name, sim_id, options, base, dir_cache=None):
        deleted_tables.append(name)
        return {"status": "ok", "rows": 2}

    monkeypatch.setattr(app, "delete_simulation_rows", fake_delete_rows)
    monkeypatch.setattr(app.requests, "delete", lambda *a, **k: FakeResponse(204))
    return deleted_tables


def test_delete_ok(client, app, table, delete_env):
    client.get("/api/simulations")
    body = client.delete("/api/simulations/SIM1").get_json()
    assert body["success"] and body["warnings"] == []
    assert delete_env == app.SIM_RELATED_TABLES
    assert table.deletes == ["ID_SIM = 'SIM1'"]                 # Simulation row removed last
    assert body["report"]["excel"] == {"status": "ok"}
    assert app._sims_cache["data"] is None


def test_delete_keeps_simulation_when_a_table_fails(client, app, table, delete_env, monkeypatch):
    def failing(name, *a, **k):
        if name == "S_smoothing":
            raise RuntimeError("3 ligne(s) toujours présentes")
        return {"status": "ok", "rows": 1}

    monkeypatch.setattr(app, "delete_simulation_rows", failing)
    r = client.delete("/api/simulations/SIM1")
    assert r.status_code == 500
    assert "S_smoothing" in r.get_json()["errors"]
    assert table.deletes == []                                  # scenario kept, can be retried


def test_delete_keeps_simulation_when_excel_fails(client, app, table, delete_env, monkeypatch):
    monkeypatch.setattr(app.requests, "delete", lambda *a, **k: FakeResponse(403, text="forbidden"))
    r = client.delete("/api/simulations/SIM1")
    assert r.status_code == 500 and "excel" in r.get_json()["errors"]
    assert table.deletes == []


def test_delete_missing_excel_is_fine(client, app, delete_env, monkeypatch):
    monkeypatch.setattr(app.requests, "delete", lambda *a, **k: FakeResponse(404))
    body = client.delete("/api/simulations/SIM1").get_json()
    assert body["success"] and body["report"]["excel"] == {"status": "absent"}


def test_delete_warns_about_missing_core_tables(client, app, delete_env, monkeypatch):
    def statuses(name, *a, **k):
        if name == "S_smoothing":
            return {"status": "absent"}
        if name == "res_echecs_matiere":                 # optional table: absent is normal
            return {"status": "absent"}
        if name == "S_failure_details":
            return {"status": "no_id_sim"}
        return {"status": "ok", "rows": 1}

    monkeypatch.setattr(app, "delete_simulation_rows", statuses)
    body = client.delete("/api/simulations/SIM1").get_json()
    assert body["success"]
    assert body["warnings"] == ["S_smoothing introuvable dans le lakehouse", "S_failure_details sans colonne ID_SIM"]


def test_delete_blocked_while_a_job_runs(client, app, table, monkeypatch):
    monkeypatch.setattr(app.requests, "get", lambda *a, **k: FakeResponse(200, {"value": [{"status": "InProgress"}]}))
    r = client.delete("/api/simulations/SIM1")
    assert r.status_code == 409 and table.deletes == []


def test_delete_bad_id(client, not_busy):
    assert client.delete("/api/simulations/SIM1x").status_code == 400
    assert not_busy == []


# --- connection test ------------------------------------------------------------------------------------
def test_test_fabric_ok(client, app, monkeypatch):
    monkeypatch.setattr(app.requests, "get", lambda *a, **k: FakeResponse(200, {}))
    assert client.get("/api/test-fabric").get_json()["success"]


def test_test_fabric_error(client, app, monkeypatch):
    monkeypatch.setattr(app.requests, "get", lambda *a, **k: FakeResponse(401, text="unauthorized"))
    r = client.get("/api/test-fabric")
    assert r.status_code == 401 and not r.get_json()["success"]

# --- synchronisation de l'Excel dans OneLake ----------------------------------------------------------
def test_rename_and_status_trigger_excel_sync(client, app, table, monkeypatch):
    calls = []

    class Accepted:
        status_code = 202

    def fake_post(url, **kwargs):
        calls.append((url, kwargs["json"]))
        return Accepted()

    monkeypatch.setattr(app, "SYNC_NOTEBOOK_ID", "SYNC1")
    monkeypatch.setattr(app.requests, "post", fake_post)
    assert client.post("/api/simulations/SIM1/name", json={"name": "Plan"}).status_code == 200
    assert client.post("/api/simulations/SIM1/status", json={"status": "valide"}).status_code == 200
    assert len(calls) == 2
    assert all("/notebooks/SYNC1/jobs/execute/instances" in url for url, _ in calls)
    assert all(body == {"parameters": [{"name": "SIM_ID", "value": "SIM1", "type": "Text"}]} for _, body in calls)


def test_excel_sync_failure_does_not_fail_the_change(client, app, table, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("fabric down")

    monkeypatch.setattr(app, "SYNC_NOTEBOOK_ID", "SYNC1")
    monkeypatch.setattr(app.requests, "post", boom)
    r = client.post("/api/simulations/SIM1/name", json={"name": "Plan"})
    assert r.status_code == 200 and r.get_json()["success"] is True


def test_no_excel_sync_without_notebook_id(client, app, table, monkeypatch):
    monkeypatch.setattr(app, "SYNC_NOTEBOOK_ID", None)
    assert client.post("/api/simulations/SIM1/name", json={"name": "Plan"}).status_code == 200   # requests.post would fail the test
