"""Azure deployment: one session per user, /auth/callback, ProxyFix and session cookie settings.
MSAL is replaced by FakeMsal / FakeConfidentialMsal: nothing here talks to Microsoft."""
from urllib.parse import urlparse, parse_qs

import pytest
from flask import Flask, jsonify, request

from conftest import FakeMsal, FakeSimulationTable


def state_of(response):
    return parse_qs(urlparse(response.headers["Location"]).query)["state"][0]


def sid_of(client):
    with client.session_transaction() as s:
        return s.get("sid")


# --- one session per user -----------------------------------------------------------------------
def test_browser_without_session_is_signed_out_and_gets_no_msal_app(new_client, app):
    FakeMsal.signed_in = False
    anonymous = new_client(signed_in_session=False)
    assert anonymous.get("/api/simulations").status_code == 401
    assert anonymous.get("/").headers["Location"].endswith("/auth/login")
    assert FakeMsal.created == [] and list(app._user_clients) == ["test-sid"]   # only the ambient test session: anonymous pages cost nothing


def test_signing_in_one_user_does_not_sign_in_the_others(new_client, app):
    FakeMsal.signed_in = False
    alice, bob = new_client(False), new_client(False)

    state = state_of(alice.get("/auth/login"))
    assert alice.get(f"/auth/callback?code=ok&state={state}").status_code == 302

    assert alice.get("/").status_code == 200
    assert bob.get("/api/simulations").status_code == 401
    assert bob.get("/").headers["Location"].endswith("/auth/login")


def test_each_user_gets_their_own_msal_app_and_session_id(new_client, app):
    FakeMsal.signed_in = False
    alice, bob = new_client(False), new_client(False)
    alice.get("/auth/login")
    bob.get("/auth/login")
    assert len(FakeMsal.instances) == 2 and FakeMsal.instances[0] is not FakeMsal.instances[1]
    assert sid_of(alice) != sid_of(bob)


def test_same_browser_reuses_its_msal_app(new_client, app):
    FakeMsal.signed_in = False
    alice = new_client(False)
    alice.get("/auth/login")
    alice.get("/auth/login")
    assert len(FakeMsal.instances) == 1


def test_a_user_cannot_finish_a_sign_in_started_by_another_browser(new_client, app):
    FakeMsal.signed_in = False
    alice, mallory = new_client(False), new_client(False)
    state = state_of(alice.get("/auth/login"))
    mallory.get("/auth/login")
    r = mallory.get(f"/auth/callback?code=ok&state={state}")             # stolen state / code
    assert r.status_code == 302 and r.headers["Location"] == "/"
    assert mallory.get("/api/simulations").status_code == 401


def test_session_id_changes_after_sign_in_and_tokens_follow(new_client, app):
    FakeMsal.signed_in = False
    alice = new_client(False)
    state = state_of(alice.get("/auth/login"))
    before = sid_of(alice)
    alice.get(f"/auth/callback?code=ok&state={state}")
    after = sid_of(alice)
    assert before != after and after in app._user_clients and before not in app._user_clients
    assert alice.get("/api/test-fabric").status_code != 401


def test_idle_sessions_are_forgotten(new_client, app):
    FakeMsal.signed_in = False
    alice = new_client(False)
    alice.get("/auth/login")
    sid = sid_of(alice)
    app._user_clients[sid][1] -= app.SESSION_LIFETIME_S + 1
    with app.app.test_request_context("/"):                              # any later lookup by a session prunes it
        app.session["sid"] = "test-sid"
        app.user_client()
    assert sid not in app._user_clients


def test_scenario_list_cache_is_not_shared_between_users(new_client, app, monkeypatch):
    rows = [{"ID_SIM": "SIM1", "DESC_SIM": "A", "CREDATE": None, "Statut": "Lancé"}]
    opened = []

    def open_table():
        opened.append(1)
        app._simulation_table_path = "Tables/Simulation"
        return FakeSimulationTable(rows)

    monkeypatch.setattr(app, "open_simulation_table", open_table)
    alice, bob = new_client(sid="alice"), new_client(sid="bob")
    alice.get("/api/simulations"); alice.get("/api/simulations")
    assert len(opened) == 1                                              # same user: cached
    bob.get("/api/simulations")
    assert len(opened) == 2                                              # other user: read again with their own token


# --- /auth/callback and redirect address ---------------------------------------------------------
def test_callback_without_microsoft_response_goes_home(client):
    r = client.get("/auth/callback")
    assert r.status_code == 302 and r.headers["Location"] == "/"


def test_callback_shows_microsoft_errors_with_a_retry_link(client):
    state = state_of(client.get("/auth/login"))
    page = client.get(f"/auth/callback?error=access_denied&error_description=refus&state={state}").get_data(as_text=True)
    assert "refus" in page and 'href="/auth/login"' in page


def test_callback_with_unknown_state_restarts_cleanly(client):
    r = client.get("/auth/callback?code=ok&state=never-issued")
    assert r.status_code == 302 and r.headers["Location"] == "/"


def test_redirect_uri_is_the_callback_with_an_own_app_registration(app, monkeypatch):
    monkeypatch.setenv("AZURE_CLIENT_ID", "my-app-id")
    monkeypatch.setenv("APP_URL", "https://sothemalgo.azurewebsites.net/")
    assert app.redirect_uri() == "https://sothemalgo.azurewebsites.net/auth/callback"


def test_redirect_uri_stays_on_the_root_with_the_default_public_client(app):
    assert app.redirect_uri() == "http://localhost:5000"                 # what the Azure CLI client accepts


def test_login_sends_the_callback_address_to_microsoft(client, app, monkeypatch):
    monkeypatch.setenv("AZURE_CLIENT_ID", "my-app-id")
    monkeypatch.setenv("APP_URL", "https://sothemalgo.azurewebsites.net")
    client.get("/auth/login")
    assert FakeMsal.flows[-1]["redirect_uri"] == "https://sothemalgo.azurewebsites.net/auth/callback"


# --- confidential client (client secret) ---------------------------------------------------------
def test_client_secret_gives_a_confidential_application(new_client, app, monkeypatch):
    monkeypatch.setenv("AZURE_CLIENT_SECRET", "s3cret")
    new_client(False).get("/auth/login")
    assert FakeMsal.kinds == ["confidential"]
    assert FakeMsal.instances[0].kwargs["client_credential"] == "s3cret"


def test_no_client_secret_gives_a_public_application(new_client):
    new_client(False).get("/auth/login")
    assert FakeMsal.kinds == ["public"]


# --- logout ---------------------------------------------------------------------------------------
def test_logout_forgets_only_this_user(new_client, app):
    alice, bob = new_client(sid="alice"), new_client(sid="bob")
    FakeMsal.signed_in = False
    for c, sid in ((alice, "alice"), (bob, "bob")):                      # both really signed in, on their own app
        app._user_clients[sid][0].own_sign_in = True
    r = alice.get("/auth/logout")
    assert r.status_code == 302 and "oauth2/v2.0/logout" in r.headers["Location"]
    assert "post_logout_redirect_uri=http%3A%2F%2Flocalhost%3A5000%2F" in r.headers["Location"]
    assert "alice" not in app._user_clients and "bob" in app._user_clients
    assert alice.get("/api/simulations").status_code == 401
    assert bob.get("/api/test-fabric").status_code != 401


# --- session cookie -------------------------------------------------------------------------------
def test_session_cookie_flags_in_https(app, monkeypatch):
    monkeypatch.setenv("APP_URL", "https://sothemalgo.azurewebsites.net")
    flask_app = app.configure_session_cookies(Flask("t"))
    assert flask_app.config["SESSION_COOKIE_SECURE"] is True
    assert flask_app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert flask_app.config["SESSION_COOKIE_SAMESITE"] == "Lax"          # Strict would drop it on the return from Microsoft
    assert flask_app.config["SESSION_COOKIE_NAME"] == "capasim_session"
    assert flask_app.config["PERMANENT_SESSION_LIFETIME"].total_seconds() == app.SESSION_LIFETIME_S


def test_session_cookie_is_not_secure_on_local_http(app):
    assert app.configure_session_cookies(Flask("t")).config["SESSION_COOKIE_SECURE"] is False


def test_real_cookie_sent_by_the_app(new_client):
    FakeMsal.signed_in = False
    r = new_client(False).get("/auth/login")
    cookie = next(v for k, v in r.headers.items() if k == "Set-Cookie")
    assert cookie.startswith("capasim_session=") and "HttpOnly" in cookie and "SameSite=Lax" in cookie


# --- ProxyFix -------------------------------------------------------------------------------------
def make_proxied_app(hops):
    flask_app = Flask("proxied")

    @flask_app.route("/seen")
    def seen():
        return jsonify(scheme=request.scheme, host=request.host, ip=request.remote_addr)

    return flask_app, hops


FORWARDED = {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "sothemalgo.azurewebsites.net",
             "X-Forwarded-For": "203.0.113.7"}


def test_proxyfix_reads_the_forwarded_headers(app):
    flask_app, _ = make_proxied_app(1)
    app.apply_proxy_fix(flask_app, 1)
    seen = flask_app.test_client().get("/seen", headers=FORWARDED).get_json()
    assert seen == {"scheme": "https", "host": "sothemalgo.azurewebsites.net", "ip": "203.0.113.7"}


def test_without_proxyfix_the_forwarded_headers_are_ignored(app):
    flask_app, _ = make_proxied_app(0)
    app.apply_proxy_fix(flask_app, 0)
    seen = flask_app.test_client().get("/seen", headers=FORWARDED).get_json()
    assert seen["scheme"] == "http" and seen["host"] == "localhost"


def test_home_does_not_loop_behind_the_azure_proxy(app, monkeypatch, new_client):
    """Azure's own front end talks http to the app; the public address is https. With ProxyFix the host check passes."""
    monkeypatch.setenv("APP_URL", "https://sothemalgo.azurewebsites.net")
    monkeypatch.setattr(app.app, "wsgi_app", app.app.wsgi_app)           # restored after the test
    app.apply_proxy_fix(app.app, 1)
    r = new_client().get("/", headers=FORWARDED)
    assert r.status_code == 200
