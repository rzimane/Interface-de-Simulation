"""Security hardening: author of a simulation, security headers, no inline script in the page."""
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


def test_me_returns_the_signed_in_account(client):
    r = client.get("/api/me")
    assert r.status_code == 200 and r.get_json() == {"success": True, "user": "user@example.com"}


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
