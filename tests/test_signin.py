"""Microsoft sign-in in the app's own tab (MSAL auth-code flow), with MSAL replaced by FakeMsal.

The browser never leaves the CapaSim tab: `/` -> `/auth/login` -> Microsoft -> back to `/?code&state`
-> `/` (the page). No second window, no "Authentication complete" page.
"""
from urllib.parse import urlparse, parse_qs

from conftest import FakeMsal


def start_sign_in(client):
    """GET /auth/login and return the state Microsoft would send back."""
    r = client.get("/auth/login")
    assert r.status_code == 302
    return parse_qs(urlparse(r.headers["Location"]).query)["state"][0]


def test_user_client_uses_the_public_client_and_tenant(app):
    with app.app.test_request_context("/"):
        app.session["sid"] = "another-user"
        app.user_client(create=True)
    assert FakeMsal.created == [(app.CLIENT_ID, "https://login.microsoftonline.com/tenant-test")]
    assert FakeMsal.kinds == ["public"]


def test_app_url_default_and_override(app, monkeypatch):
    assert app.app_url() == "http://localhost:5000"
    monkeypatch.setenv("FLASK_PORT", "8080")
    assert app.app_url() == "http://localhost:8080"
    monkeypatch.setenv("APP_URL", "http://localhost:9000/")
    assert app.app_url() == "http://localhost:9000"


def test_home_redirects_to_sign_in_when_nobody_is_signed_in(client):
    FakeMsal.signed_in = False
    r = client.get("/")
    assert r.status_code == 302 and r.headers["Location"].endswith("/auth/login")


def test_home_serves_the_page_when_signed_in(client):
    r = client.get("/")
    assert r.status_code == 200 and b"<html" in r.data.lower()


def test_login_sends_the_tab_to_microsoft_with_the_app_as_return_address(client, app):
    FakeMsal.signed_in = False
    r = client.get("/auth/login")
    assert r.status_code == 302
    assert r.headers["Location"].startswith("https://login.microsoftonline.com/")
    flow = FakeMsal.flows[0]
    assert flow["redirect_uri"] == "http://localhost:5000"
    assert flow["scope"] == [app.FABRIC_SCOPE]
    assert len(flow["state"]) >= 24 and flow["state"] in app._pending_sign_ins


def test_each_login_gets_its_own_state(client):
    assert start_sign_in(client) != start_sign_in(client)


def test_full_sign_in_ends_on_the_page_in_the_same_tab(client, app):
    FakeMsal.signed_in = False
    state = start_sign_in(client)
    r = client.get(f"/?code=ok&state={state}")
    assert r.status_code == 302 and r.headers["Location"] == "/"      # code removed from the address bar
    assert state not in app._pending_sign_ins                            # one use only
    assert client.get("/").status_code == 200


def test_unknown_or_reused_state_restarts_cleanly(client):
    FakeMsal.signed_in = False
    r = client.get("/?code=ok&state=never-issued")
    assert r.status_code == 302 and r.headers["Location"] == "/"
    assert FakeMsal.signed_in is False


def test_microsoft_error_shows_an_escaped_message_and_retry_link(client):
    state = start_sign_in(client)
    r = client.get(f"/?error=access_denied&error_description=<b>refus</b>&state={state}")
    assert r.status_code == 200
    page = r.get_data(as_text=True)
    assert "&lt;b&gt;refus&lt;/b&gt;" in page and "<b>refus" not in page
    assert 'href="/auth/login"' in page


def test_error_without_description_shows_the_error_code(client):
    state = start_sign_in(client)
    assert "access_denied" in client.get(f"/?error=access_denied&state={state}").get_data(as_text=True)


def test_rejected_code_shows_the_reason(client):
    FakeMsal.signed_in = False
    state = start_sign_in(client)
    r = client.get(f"/?code=expired-code&state={state}")
    assert r.status_code == 200 and "AADSTS70008" in r.get_data(as_text=True)
    assert FakeMsal.signed_in is False


def test_mismatched_response_shows_an_error(client, app, monkeypatch):
    state = start_sign_in(client)
    app._pending_sign_ins[state][0]["state"] = "something-else"      # MSAL then raises ValueError
    r = client.get(f"/?code=ok&state={state}")
    assert r.status_code == 200 and "state mismatch" in r.get_data(as_text=True)


def test_result_without_token_or_reason(client, monkeypatch):
    monkeypatch.setattr(FakeMsal, "acquire_token_by_auth_code_flow", lambda self, flow, resp, **kw: {})
    state = start_sign_in(client)
    assert "réponse inattendue" in client.get(f"/?code=ok&state={state}").get_data(as_text=True)


def test_expired_pending_sign_ins_are_dropped(client, app, monkeypatch):
    state = start_sign_in(client)
    flow, at, sid = app._pending_sign_ins[state]
    app._pending_sign_ins[state] = (flow, at - app.SIGN_IN_FLOW_TTL_S - 1, sid)
    r = client.get(f"/?code=ok&state={state}")
    assert r.status_code == 302 and r.headers["Location"] == "/"
    assert app._pending_sign_ins == {}


def test_other_host_is_sent_to_the_sign_in_address(client):
    r = client.get("/?x=1", headers={"Host": "127.0.0.1:5000"})
    assert r.status_code == 302 and r.headers["Location"] == "http://localhost:5000/?x=1"
    r = client.get("/", headers={"Host": "127.0.0.1:5000"})
    assert r.headers["Location"] == "http://localhost:5000/"


def test_api_answers_401_when_nobody_is_signed_in(client):
    FakeMsal.signed_in = False
    r = client.get("/api/simulations")
    assert r.status_code == 401
    body = r.get_json()
    assert body["signin"] is True and body["success"] is False


def test_today_works_without_sign_in(client):
    FakeMsal.signed_in = False
    assert client.get("/api/today").status_code == 200


def test_sign_in_lost_mid_request_is_401_not_500(client, app, monkeypatch):
    monkeypatch.setattr(app, "is_signed_in", lambda: True)          # passes the gate...
    FakeMsal.signed_in = False                                       # ...but the token is gone
    r = client.get("/api/test-fabric")
    assert r.status_code == 401 and r.get_json()["signin"] is True


def test_static_files_need_no_sign_in(client):
    FakeMsal.signed_in = False
    assert client.get("/static/app.js").status_code == 200
