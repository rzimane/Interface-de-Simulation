"""Security hardening: author of a simulation, security headers, no inline script in the page."""
import json
import logging
import re
from urllib.parse import urlparse, parse_qs

import pytest

from conftest import FakeMsal, FakeResponse, FakeSimulationTable

JOB_ID = "11111111-2222-3333-4444-555555555555"


@pytest.fixture
def not_busy(app, monkeypatch):
    monkeypatch.setattr(app, "busy_or_unknown", lambda token, action: None)


# --- author of a simulation ---------------------------------------------------------------------
def test_launch_records_the_signed_in_account_not_the_typed_name(client, app, not_busy, valid_params, monkeypatch):
    posted = []

    def fake_post(url, headers=None, json=None, timeout=None):
        posted.append(json)
        return FakeResponse(202, {}, {"Location": f"https://x/jobs/instances/{JOB_ID}"})

    monkeypatch.setattr(app.requests, "post", fake_post)
    monkeypatch.setattr(app, "open_simulation_table", lambda: FakeSimulationTable())
    r = client.post("/api/run-simulation", json={**valid_params, "SIM_USER": "ADMIN"})
    assert r.status_code == 202
    params = {p["name"]: p["value"] for p in posted[0]["parameters"]}
    assert params["SIM_USER"] == "user@example.com"


def test_launch_works_without_sim_user_in_the_body(client, app, not_busy, valid_params, monkeypatch):
    monkeypatch.setattr(app.requests, "post", lambda *a, **k: FakeResponse(
        202, {}, {"Location": f"https://x/jobs/instances/{JOB_ID}"}))
    body = {k: v for k, v in valid_params.items() if k != "SIM_USER"}
    assert client.post("/api/run-simulation", json=body).status_code == 202


def test_me_without_a_name_falls_back_to_the_account(client):
    r = client.get("/api/me")                     # session from before names were kept: no name in it
    assert r.status_code == 200
    assert r.get_json() == {"success": True, "user": "user@example.com", "account": "user@example.com"}


def signed_in_through_microsoft(new_client):
    FakeMsal.signed_in = False
    browser = new_client(False)
    login = browser.get("/auth/login")
    state = parse_qs(urlparse(login.headers["Location"]).query)["state"][0]
    assert browser.get(f"/auth/callback?code=ok&state={state}").status_code == 302
    return browser


def test_me_shows_the_name_given_by_microsoft(new_client):
    r = signed_in_through_microsoft(new_client).get("/api/me")
    assert r.get_json() == {"success": True, "user": "Alice Martin", "account": "user@example.com"}


def test_launch_records_the_name_given_by_microsoft(new_client, app, not_busy, valid_params, monkeypatch):
    posted = []
    monkeypatch.setattr(app.requests, "post", lambda url, headers=None, json=None, timeout=None: posted.append(json)
                        or FakeResponse(202, {}, {"Location": f"https://x/jobs/instances/{JOB_ID}"}))
    browser = signed_in_through_microsoft(new_client)
    assert browser.post("/api/run-simulation", json={**valid_params, "SIM_USER": "ADMIN"}).status_code == 202
    params = {p["name"]: p["value"] for p in posted[0]["parameters"]}
    assert params["SIM_USER"] == "Alice Martin"


def test_name_is_forgotten_at_logout(new_client):
    browser = signed_in_through_microsoft(new_client)
    browser.get("/auth/logout")
    with browser.session_transaction() as s:
        assert "user_name" not in s


def test_me_requires_sign_in(new_client):
    FakeMsal.signed_in = False
    r = new_client(signed_in_session=False).get("/api/me")
    assert r.status_code == 401 and r.get_json()["signin"]


# --- security headers ---------------------------------------------------------------------------
def test_page_has_security_headers(client):
    r = client.get("/")
    csp = r.headers["Content-Security-Policy"]
    assert "frame-ancestors 'none'" in csp and "script-src 'self';" in csp
    assert r.headers["X-Frame-Options"] == "DENY"
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["Referrer-Policy"] == "same-origin"
    assert "Strict-Transport-Security" not in r.headers          # plain http (local): no HSTS


def test_hsts_on_https(client):
    r = client.get("/api/today", base_url="https://localhost")
    assert r.headers["Strict-Transport-Security"] == "max-age=31536000"


def test_api_responses_are_not_cached(client):
    assert client.get("/api/today").headers["Cache-Control"] == "no-store"


def test_headers_also_on_redirects_and_errors(new_client):
    FakeMsal.signed_in = False
    anonymous = new_client(signed_in_session=False)
    assert anonymous.get("/").headers["X-Frame-Options"] == "DENY"                   # redirect to sign-in
    assert anonymous.get("/api/simulations").headers["Cache-Control"] == "no-store"  # 401


def test_page_has_no_inline_script(client):
    """The CSP only allows the site's own script files: an inline <script> would be blocked."""
    html = client.get("/").get_data(as_text=True)
    assert "<script>" not in html
    assert "/static/theme.js" in html and "/static/app.js" in html
    assert client.get("/static/theme.js").status_code == 200


# --- allowed values for the simulation parameters -----------------------------------------------
@pytest.mark.parametrize("name, value", [
    ("CAPACITE_MODE", "Totale"),
    ("MODE_PLANIF", "Plutot'; DROP TABLE x; --"),
    ("VERIF_STOCK", "MAYBE"),
    ("VERIF_ECART_OPS", ""),
    ("VERIF_FENETRE", None),
    ("SIM_DIVISIONS", "DIVA,DIVX"),
    ("SIM_DIVISIONS", "DIVA,DIVA"),
    ("SIM_DIVISIONS", ""),
    ("SIM_DIVISIONS", "DIVA' OR '1'='1"),
    ("SIM_DESC", "x" * 201),
    ("SIM_DESC", "   "),
    ("SIM_DESC", "ligne 1\nligne 2"),
    ("LOG_LEVEL", "detailed; rm"),
    ("LOG_FILTER", ""),
])
def test_unexpected_parameter_values_are_refused_before_fabric(client, app, valid_params, name, value):
    r = client.post("/api/run-simulation", json={**valid_params, name: value})   # requests.post would fail the test
    message = r.get_json()["message"]
    assert r.status_code == 400 and (name in message or "Nom du scénario" in message)


@pytest.mark.parametrize("name, value", [
    ("CAPACITE_MODE", "Matiere"),
    ("SIM_DIVISIONS", "ALL"),
    ("SIM_DIVISIONS", "DIVA,DIVZ,DIVN"),
    ("SIM_DESC", "Plan d'été « S2 » – 2027"),
    ("SIM_DESC", "x" * 200),
    ("VERIF_STOCK", "INACTIVE"),
])
def test_allowed_parameter_values_pass(app, valid_params, name, value):
    parameters, errors = app.build_notebook_parameters({**valid_params, name: value})
    assert errors is None and {p["name"]: p["value"] for p in parameters}[name] == value


def test_page_division_codes_match_the_server(app):
    source = open("static/app.js", encoding="utf-8").read()
    line = next(l for l in source.splitlines() if l.startswith("const DIVISION_CODES"))
    assert set(re.findall(r'"([A-Z]+)"', line)) == app.DIVISION_CODES


# --- requests coming from another site -----------------------------------------------------------
@pytest.fixture
def table(app, monkeypatch):
    t = FakeSimulationTable()
    monkeypatch.setattr(app, "open_simulation_table", lambda: t)
    return t


def test_change_from_another_site_is_refused(client, table):
    r = client.post("/api/simulations/SIM1/status", json={"status": "valide"},
                    headers={"Origin": "https://evil.example"})
    assert r.status_code == 403 and table.updates == []


def test_delete_from_another_site_is_refused_by_referer(client, table):
    r = client.delete("/api/simulations/SIM1", headers={"Referer": "https://evil.example/page"})
    assert r.status_code == 403 and table.deletes == []


def test_null_origin_is_refused(client, table):
    r = client.post("/api/simulations/SIM1/status", json={"status": "valide"}, headers={"Origin": "null"})
    assert r.status_code == 403 and table.updates == []


def test_change_from_the_app_itself_is_accepted(client, table):
    r = client.post("/api/simulations/SIM1/status", json={"status": "valide"},
                    headers={"Origin": "http://localhost", "Referer": "http://localhost/"})
    assert r.status_code == 200 and len(table.updates) == 1


def test_official_address_is_accepted_behind_the_proxy(client, table, monkeypatch):
    monkeypatch.setenv("APP_URL", "https://capasim.example.net")
    r = client.post("/api/simulations/SIM1/status", json={"status": "valide"},
                    headers={"Origin": "https://capasim.example.net"})
    assert r.status_code == 200


def test_reading_is_not_affected_by_the_origin(client, table):
    r = client.get("/api/simulations", headers={"Origin": "https://evil.example"})
    assert r.status_code == 200


# --- log of who did what -------------------------------------------------------------------------
@pytest.fixture
def audit_lines(app):
    lines = []

    class Collect(logging.Handler):
        def emit(self, record):
            lines.append(json.loads(record.getMessage()))

    handler = Collect()
    app.audit_logger.addHandler(handler)
    yield lines
    app.audit_logger.removeHandler(handler)


def test_status_change_is_logged(client, table, audit_lines):
    client.post("/api/simulations/SIM7/status", json={"status": "archive"})
    entry = audit_lines[-1]
    assert entry["action"] == "CHANGEMENT_STATUT" and entry["cible"] == "SIM7" and entry["statut"] == 200
    assert entry["nouveau_statut"] == "archive" and entry["utilisateur"] == "user@example.com"


def test_launch_is_logged_with_job_and_name(new_client, app, not_busy, valid_params, monkeypatch, audit_lines):
    monkeypatch.setattr(app.requests, "post", lambda *a, **k: FakeResponse(
        202, {}, {"Location": f"https://x/jobs/instances/{JOB_ID}"}))
    browser = signed_in_through_microsoft(new_client)
    browser.post("/api/run-simulation", json={**valid_params, "SIM_DESC": "Plan S2"})
    entry = audit_lines[-1]
    assert entry["action"] == "LANCEMENT" and entry["cible"] == f"job {JOB_ID}" and entry["statut"] == 202
    assert entry["utilisateur"] == "Alice Martin" and entry["compte"] == "user@example.com"
    assert entry["scenario"] == "Plan S2"


def test_refused_launch_is_logged_with_the_reason(client, valid_params, audit_lines):
    client.post("/api/run-simulation", json={**valid_params, "CAPACITE_MODE": "Totale"})
    entry = audit_lines[-1]
    assert entry["action"] == "LANCEMENT" and entry["statut"] == 400 and "CAPACITE_MODE" in entry["message"]


def test_sign_in_and_sign_out_are_logged(new_client, audit_lines):
    browser = signed_in_through_microsoft(new_client)
    browser.get("/auth/logout")
    actions = [(e["action"], e["statut"]) for e in audit_lines]
    assert ("CONNEXION", "OK") in actions and ("DECONNEXION", "OK") in actions
    assert audit_lines[-1]["utilisateur"] == "Alice Martin"       # logged before the session is cleared


def test_cross_site_attempt_is_logged(client, table, audit_lines):
    client.delete("/api/simulations/SIM1", headers={"Origin": "https://evil.example"})
    assert audit_lines[-1]["action"] == "REFUSE_AUTRE_SITE" and audit_lines[-1]["origine"] == "https://evil.example"


def test_reading_the_list_is_not_logged(client, table, audit_lines):
    client.get("/api/simulations")
    assert audit_lines == []
