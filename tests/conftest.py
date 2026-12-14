"""Shared test setup.

The tests never talk to Microsoft Fabric, OneLake or Microsoft sign-in, and never read `.env`:
- `dotenv.load_dotenv` and `msal.PublicClientApplication` are replaced BEFORE `app` is imported
  (by default someone is signed in; `FakeMsal.signed_in = False` simulates a fresh start);
- every `requests` call made by the app fails the test unless the test replaces it on purpose;
- the Delta table is never opened unless the test provides a fake one.
"""
import os
import sys
import types
import json

import pytest

# --- stubs installed before `import app` ----------------------------------------------------
_dotenv = types.ModuleType("dotenv")
_dotenv.load_dotenv = lambda *args, **kwargs: None          # never read the real .env
sys.modules["dotenv"] = _dotenv


class FakeMsal:
    """Stands in for msal.PublicClientApplication: no Microsoft page, predictable tokens.
    Class attributes hold the shared state (reset before each test)."""
    signed_in = True        # default for everybody; an instance also becomes signed in by finishing its own flow
    created = []            # (client_id, authority) of each app created
    kinds = []              # "public" / "confidential" for each app created
    instances = []          # every app created, in order
    silent_calls = []       # scopes asked silently
    flows = []              # flows started by initiate_auth_code_flow

    kind = "public"

    def __init__(self, client_id, authority=None, **kwargs):
        FakeMsal.created.append((client_id, authority))
        FakeMsal.kinds.append(self.kind)
        FakeMsal.instances.append(self)
        self.kwargs = kwargs
        self.own_sign_in = False

    def _is_in(self):
        return FakeMsal.signed_in or self.own_sign_in

    def get_accounts(self):
        return [{"username": "user@example.com"}] if self._is_in() else []

    def acquire_token_silent(self, scopes, account):
        FakeMsal.silent_calls.append(scopes[0])
        return {"access_token": "token-for-" + scopes[0].split("/")[2]} if self._is_in() else None

    def initiate_auth_code_flow(self, scopes, redirect_uri=None, state=None, **kwargs):
        flow = {"state": state, "redirect_uri": redirect_uri, "scope": scopes,
                "auth_uri": f"https://login.microsoftonline.com/fake/authorize?state={state}&redirect_uri={redirect_uri}"}
        FakeMsal.flows.append(flow)
        return flow

    def acquire_token_by_auth_code_flow(self, flow, auth_response, **kwargs):
        if auth_response.get("state") != flow["state"]:
            raise ValueError("state mismatch")
        if auth_response.get("code") == "expired-code":
            return {"error": "invalid_grant", "error_description": "AADSTS70008: the code has expired."}
        self.own_sign_in = True
        return {"access_token": "token-for-api.fabric.microsoft.com",
                "id_token_claims": {"name": "Alice Martin", "preferred_username": "user@example.com"}}

    @classmethod
    def reset(cls):
        cls.signed_in, cls.created, cls.silent_calls, cls.flows = True, [], [], []
        cls.kinds, cls.instances = [], []


class FakeConfidentialMsal(FakeMsal):
    """Stands in for msal.ConfidentialClientApplication (same behaviour, plus the client secret)."""
    kind = "confidential"

    def __init__(self, client_id, client_credential=None, authority=None, **kwargs):
        super().__init__(client_id, authority=authority, client_credential=client_credential, **kwargs)


_msal = types.ModuleType("msal")
_msal.PublicClientApplication = FakeMsal
_msal.ConfidentialClientApplication = FakeConfidentialMsal
sys.modules["msal"] = _msal

os.environ.update(
    FABRIC_TENANT_ID="tenant-test",
    FABRIC_WORKSPACE_ID="ws-test",
    FABRIC_NOTEBOOK_ID="nb-test",
    FABRIC_LAKEHOUSE_ID="lh-test",
    FABRIC_SIMULATION_TABLE_PATH="",
)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as app_module  # noqa: E402

REAL_OPEN_TABLE = app_module.open_simulation_table      # kept for the tests of this function itself


# --- fakes reused by the tests ----------------------------------------------------------------
class FakeResponse:
    """Minimal `requests.Response`."""

    def __init__(self, status_code=200, body=None, headers=None, text=None, content=b""):
        self.status_code = status_code
        self._body = body
        self.headers = headers or {}
        self.text = text if text is not None else (json.dumps(body) if body is not None else "")
        self._content = content
        self.closed = False

    def json(self):
        if self._body is None:
            raise ValueError("no JSON body")
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def iter_content(self, chunk_size=1):
        yield self._content

    def close(self):
        self.closed = True


class FakeArrowTable:
    def __init__(self, rows):
        self._rows = rows

    def to_pylist(self):
        return list(self._rows)

    @property
    def num_rows(self):
        return len(self._rows)


class FakeSimulationTable:
    """Stands in for the Delta table `Simulation`."""

    def __init__(self, rows=(), columns=("ID_SIM", "DESC_SIM", "CREDATE", "Statut")):
        self.rows = list(rows)
        self.columns = columns
        self.updates = []
        self.deletes = []

    def to_pyarrow_table(self, columns=None, filters=None):
        return FakeArrowTable(self.rows)

    def update(self, predicate, updates=None, new_values=None):
        self.updates.append((predicate, updates or new_values))

    def delete(self, predicate):
        self.deletes.append(predicate)
        return {"num_deleted_rows": 1}

    def schema(self):
        return types.SimpleNamespace(fields=[types.SimpleNamespace(name=c) for c in self.columns])


def _no_network(*args, **kwargs):
    raise AssertionError(f"Unexpected network call: {args[:1]}")


@pytest.fixture(autouse=True)
def isolated_app(monkeypatch):
    """Fresh app state for every test, and no real network / Delta access."""
    monkeypatch.setattr(app_module.requests, "get", _no_network)
    monkeypatch.setattr(app_module.requests, "post", _no_network)
    monkeypatch.setattr(app_module.requests, "delete", _no_network)
    monkeypatch.setattr(app_module, "open_simulation_table",
                        lambda: (_ for _ in ()).throw(AssertionError("Unexpected Delta table access")))
    monkeypatch.setattr(app_module, "_user_clients", {})
    monkeypatch.setattr(app_module, "_pending_sign_ins", {})
    monkeypatch.setattr(app_module, "_last_launch_at", 0.0)
    monkeypatch.setattr(app_module, "_simulation_table_path", None)
    monkeypatch.delenv("APP_URL", raising=False)
    monkeypatch.delenv("FLASK_PORT", raising=False)
    monkeypatch.delenv("AZURE_CLIENT_ID", raising=False)
    monkeypatch.delenv("AZURE_CLIENT_SECRET", raising=False)
    app_module.invalidate_simulations_cache()
    FakeMsal.reset()
    yield app_module
    app_module.invalidate_simulations_cache()


@pytest.fixture(autouse=True)
def ambient_request(isolated_app):
    """Code that asks for a token directly (without going through a route) needs a request: this gives it one,
    belonging to a signed-in session. Routes called through `client` get their own request, with their own cookie."""
    with app_module.app.test_request_context("/"):
        app_module.session["sid"] = "test-sid"
        app_module.user_client(create=True)
        FakeMsal.created.clear(); FakeMsal.kinds.clear(); FakeMsal.instances.clear()
        yield


@pytest.fixture
def app():
    return app_module


def make_client(signed_in_session=True, sid="test-sid"):
    """A browser with its own cookie jar. By default it already has a session (its own MSAL app, created
    through the same path as a real sign-in); `signed_in_session=False` is a browser that never visited."""
    app_module.app.config["TESTING"] = True
    c = app_module.app.test_client()
    if signed_in_session:
        with c.session_transaction() as s:
            s["sid"] = sid
        with app_module.app.test_request_context("/"):
            app_module.session["sid"] = sid
            app_module.user_client(create=True)
        FakeMsal.created.clear(); FakeMsal.kinds.clear(); FakeMsal.instances.clear()   # setup is not under test
    return c


@pytest.fixture
def client():
    """Browser on http://localhost (the app's sign-in address), as after a normal start."""
    return make_client()


@pytest.fixture
def new_client():
    """Factory for extra browsers (other users): new_client() -> a fresh browser, with or without a session."""
    return make_client


@pytest.fixture
def valid_params():
    """A complete, valid body for POST /api/run-simulation (as the interface sends it)."""
    return {
        "CAPACITE_MODE": "Finie",
        "MODE_PLANIF": "Plutot",
        "SIM_DESC": "Test",
        "SIM_USER": "ADMIN",
        "SIM_DIVISIONS": "DIVA",
        "SIM_LAUNCH_DATE": "2026-12-03",
        "SIM_ARRETS_JSON": "[]",
        "VERIF_STOCK": "AUTO",
        "VERIF_ECART_OPS": "AUTO",
        "VERIF_FENETRE": "AUTO",
        "HORIZON_MP_CRITIQUE_JOURS": 30,
        "HORIZON_H_DAYS": 28,
        "ADVANCE_RETREAT_DAYS": 21,
        "MAX_GAP_BETWEEN_OPS_HOURS": 336,
        "HORIZON_DEB": "",
        "HORIZON_FIN": "",
        "LOG_LEVEL": "detailed",
        "LOG_FILTER": "all",
    }