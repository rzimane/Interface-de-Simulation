# CapaSim — Capacity Simulation (MES · Pharma)

Web interface for launching and reviewing capacity-planning simulations that run in **Microsoft Fabric**. A small Flask backend talks to Fabric and OneLake; the front end is a single HTML page with no build step.

## What it does

- Lists simulation scenarios stored in the `Simulation` Delta table of the Planning lakehouse (newest first), grouped by cycle.
- Creates a new simulation by sending its parameters to a Fabric notebook and polling the job until it finishes.
- Tracks scenario status: **Lancé** → **En cours** → **Validé** → **Archivé** (persisted back to the Delta table).
- Downloads each simulation's Excel result file from OneLake.
- Supports three capacity modes: **Finie**, **Infinie**, **Matière**.
- Light and dark themes in the Sothema colors.

## Project structure

```
.
├── app.py                 # Flask backend (Fabric / OneLake access)
├── templates/
│   └── index.html         # Front end page (markup only)
├── static/
│   ├── app.css            # Styles and light/dark theme colors
│   └── app.js             # Front end logic
├── tests/                 # pytest suite + tests/js (node --test), offline, Fabric stubbed
├── requirements-dev.txt   # requirements.txt + pytest, pytest-cov
├── pytest.ini
├── .env                   # Configuration (not committed)
└── README.md
```

## Requirements

- Python 3.10+
- Access to the Microsoft Fabric workspace, notebook and lakehouse
- A browser; the Microsoft sign-in happens in the app's own tab

Python packages:

```bash
pip install -r requirements.txt
```

## Configuration

Create a `.env` file next to `app.py`:

```env
FLASK_SECRET_KEY=change-me
FLASK_PORT=5000

FABRIC_TENANT_ID=<tenant id>
FABRIC_WORKSPACE_ID=<workspace id>
FABRIC_NOTEBOOK_ID=<simulation notebook id>
# Optional: notebook that copies a renamed scenario's name/status into its Excel file in OneLake
FABRIC_SYNC_NOTEBOOK_ID=
FABRIC_LAKEHOUSE_ID=<Planning_Lakehouse id>

# Optional: path of the Simulation table inside the lakehouse.
# If empty, the app tries "Tables/Simulation" then "Tables/dbo/Simulation".
FABRIC_SIMULATION_TABLE_PATH=

# Optional: address of the app, also given to Microsoft as the sign-in return address.
# Default: http://localhost:<FLASK_PORT>. Keep it on "localhost": the sign-in app accepts that address.
APP_URL=

# Optional: Entra ID app used for the sign-in. Default: the Azure CLI public client, the same one
# azure-identity used (local use only). Set your own on Azure: its redirect URI must be <APP_URL>/auth/callback.
AZURE_CLIENT_ID=

# Optional: client secret of your own Entra ID app registered as "Web". With it the app signs in as a
# confidential client (needed on Azure); without it, as a public client.
AZURE_CLIENT_SECRET=

# Optional: how long a user's session lasts, in hours (default 8).
SESSION_LIFETIME_HOURS=8

# Optional: number of trusted proxies in front of the app (ProxyFix). Default: 1 on Azure App Service
# (detected through WEBSITE_SITE_NAME), 0 elsewhere.
PROXY_HOPS=

# Optional: seconds the scenario list is cached (default 45). It is also cleared after
# every status change, delete, launch and finished job made through the app.
SIMULATIONS_CACHE_TTL=45
```

## Run

```bash
python app.py
```

Then open <http://localhost:5000>. If nobody is signed in, the same tab goes to the Microsoft sign-in page and comes back to CapaSim once you are signed in. No other window opens. Opening `http://127.0.0.1:5000` redirects to `localhost`, the address Microsoft returns to.

Each user has their own session: a signed cookie (`capasim_session`: HttpOnly, SameSite=Lax, Secure when `APP_URL` is https) holds a random id, and that user's Microsoft tokens are kept in the server's memory under it. Every call to Fabric and OneLake uses the signed-in user's own token, so Fabric permissions apply per user. `/auth/logout` forgets the session and signs out of Microsoft.

The sign-in is kept in the server's memory and renewed silently, so it lasts until the session expires (`SESSION_LIFETIME_HOURS`) or the server restarts. If it expires while the page is open, the next action reloads the tab through the sign-in. If Microsoft refuses the sign-in, the page shows the reason and a **Réessayer** link.

## Tests

Backend (Python):

```bash
pip install -r requirements-dev.txt
python -m pytest
python -m pytest --cov=app --cov-report=term-missing   # with a coverage report
```

Front end (needs Node.js 18 or later, no npm packages):

```bash
node --test tests/js/
```

Both run offline in about a second. They replace Microsoft sign-in, the Fabric API, OneLake and the Delta tables with fakes, and never read `.env`; a Python test that tries a real network call fails.

- `tests/test_validation.py`: date checks, notebook parameters, conversion of `Simulation` rows for the interface;
- `tests/test_signin.py`: the in-tab Microsoft sign-in (redirects, return from Microsoft, errors, 401 on the API);
- `tests/test_api.py`: every route (list and cache, status, launch, job status, Excel, delete, connection test);
- `tests/test_azure.py`: one session per user (isolation, session id rotation, expiry, per-user list cache), `/auth/callback`, confidential client, logout, cookie flags, ProxyFix;
- `tests/test_errors.py`: Fabric / OneLake failing mid-request (the user sees a short message with a reference, the detail goes to the server log);
- `tests/test_security.py`: author of a simulation taken from the signed-in user's name, `/api/me`, security headers, no inline script, allowed parameter values, requests from other sites, log of actions;
- `tests/test_onelake.py`: OneLake folder listing, case-insensitive table lookup, row deletion and its check, opening the `Simulation` table;
- `tests/js/app.test.mjs`: `static/app.js` loaded in a fake browser (`tests/js/harness.mjs`): start-up, form date checks, parameters sent to Fabric, launch, run tracking and resume after reload, status changes, delete.

Backend coverage is 98%. The lines not run are the fallback for old `deltalake` versions, the `python app.py` entry point, and the "signed out mid-request" line in the routes other than `/api/test-fabric`.

## API

| Method | Route | Purpose |
|---|---|---|
| GET | `/` | Serves the interface (sends the tab to the sign-in first if needed; also receives Microsoft's return) |
| GET | `/auth/login` | Starts the Microsoft sign-in in the current tab |
| GET | `/auth/callback` | Return address of Microsoft (used with your own Entra ID app, i.e. when `AZURE_CLIENT_ID` is set) |
| GET | `/auth/logout` | Forgets this user's session and tokens, then signs out of Microsoft |
| GET | `/api/simulations` | Lists scenarios from the `Simulation` table |
| POST | `/api/simulations/<sim_id>/status` | Updates a scenario's status (`brouillon`, `encours`, `valide`, `archive`) |
| POST | `/api/simulations/<sim_id>/name` | Renames a scenario (`DESC_SIM` column; 1 to 200 characters) |
| DELETE | `/api/simulations/<sim_id>` | Deletes a scenario from every result table, its Excel file, then its `Simulation` row (refused while a job runs) |
| GET | `/api/today` | Today's date from the server clock (`APP_TIMEZONE`, default UTC) |
| GET | `/api/me` | The signed-in user's name from Entra ID, and their account (the name is shown as "Utilisateur" in the form) |
| GET | `/api/simulations/excel-files` | IDs of simulations that have an Excel file |
| GET | `/api/simulations/<sim_id>/excel` | Downloads `simulation_<ID>.xlsx` from OneLake |
| POST | `/api/run-simulation` | Starts the Fabric notebook with the simulation parameters |
| GET | `/api/job-status/<job_id>` | Status of a running notebook job |
| GET | `/api/test-fabric` | Checks the connection to the Fabric workspace |

Simulation IDs must match `SIM<number>`. Excel files are read from `Files/simulation_excel/` in the lakehouse.

## Simulation parameters

`/api/run-simulation` expects all of these keys in the JSON body (except `SIM_USER`), and returns `400` if one is missing:

`CAPACITE_MODE`, `MODE_PLANIF`, `SIM_DESC`, `SIM_USER`, `SIM_DIVISIONS`, `SIM_LAUNCH_DATE`, `SIM_ARRETS_JSON`, `VERIF_STOCK`, `VERIF_ECART_OPS`, `VERIF_FENETRE`, `HORIZON_MP_CRITIQUE_JOURS`, `HORIZON_H_DAYS`, `ADVANCE_RETREAT_DAYS`, `MAX_GAP_BETWEEN_OPS_HOURS`, `HORIZON_DEB`, `HORIZON_FIN`, `LOG_LEVEL`, `LOG_FILTER`

`SIM_USER` is always set by the server to the signed-in user's name as given by Microsoft at sign-in (e.g. "Imane Rizki"; their email if Microsoft gives no name); a value sent by the page is ignored.

Text values are checked before Fabric is called, and anything else returns `400`:

| Parameter | Allowed |
|---|---|
| `CAPACITE_MODE` | `Finie`, `Infinie`, `Matiere` |
| `MODE_PLANIF` | `Plutot`, `Plutard` |
| `VERIF_STOCK`, `VERIF_ECART_OPS`, `VERIF_FENETRE` | `AUTO`, `ACTIVE`, `INACTIVE` |
| `SIM_DIVISIONS` | `ALL`, or known division codes separated by commas (`DIVISION_CODES` in `app.py`, the same list as in `static/app.js`) |
| `SIM_DESC` | 1 to 200 characters, no line breaks or other control characters |
| `LOG_LEVEL`, `LOG_FILTER` | one word: letters, digits, `_` or `-` |

When a division code is added, update it in both `app.py` and `static/app.js` (a test checks they match).

The four `*_DAYS` / `*_HOURS` values must be whole numbers (a number or a text like `"30"`) and are sent to the notebook as numbers; anything else returns `400` naming the parameter. Everything else is sent as text.

## Theming

- The theme toggle (sun/moon button in the header) switches between light and dark. The choice is saved in the browser (`localStorage`, key `capasim-theme`); on first visit it follows the operating system setting.
- All colors are CSS variables at the top of `static/app.css`: `:root` holds the light theme and `:root[data-theme="dark"]` the dark one. To change the palette, edit those two blocks.
- Brand colors: navy `#243C7C`, cyan `#0E9AD7`, red `#E4202B`.
- Badge colors for capacity modes are set in `capMeta()` in `static/app.js`: Finie = red, Infinie = cyan, Matière = green.

## Notes

- The job being followed is saved in the browser tab (`sessionStorage`, key `capasim-run`): reloading the page picks the progress back up. The server keeps no job state: `/api/job-status` asks Fabric directly by job ID, so tracking also survives a server restart.
- A scenario written outside the app (another machine, a manual run in Fabric) shows up in the list once the cache expires (`SIMULATIONS_CACHE_TTL`).
- Sessions and tokens live in the memory of ONE process. On Azure run a single worker with threads, e.g. `gunicorn --workers 1 --threads 8 --bind 0.0.0.0:8000 app:app`; with several workers (or instances) a user would land on a process that does not know their sign-in. Moving the token cache to a shared store (e.g. Redis) is the way to scale out.
- On Azure set `FLASK_SECRET_KEY` (a long random value, the same everywhere), `APP_URL` (the public https address), `AZURE_CLIENT_ID` and `AZURE_CLIENT_SECRET`, and register `<APP_URL>/auth/callback` as a "Web" redirect URI in the Entra ID app.
- The server binds to `127.0.0.1` only and runs with `debug=False`. It is meant for local or internal use, not for direct exposure to the internet.
- The Delta table is opened directly in OneLake; column names are read case-insensitively.
- Every response carries security headers: a Content-Security-Policy (only the site's own scripts, no framing by other sites), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`, `Strict-Transport-Security` over https, and `Cache-Control: no-store` on `/api/`. Keep scripts in `static/` files: an inline `<script>` would be blocked.
- Requests that change data (`POST`, `DELETE`...) are refused (`403`) when the browser says they come from another site (`Origin` or `Referer` header different from the app's own address). Tools that send neither header are not browsers and are let through; sign-in is still required.
- Every sign-in, sign-out, launch, status change, deletion, Excel download and refused cross-site request writes one line to the server log, starting with `AUDIT` and followed by JSON: user name, account, action, target (simulation or job), HTTP status, IP address, and the reason when refused. Read them in App Service → Log stream, or in Log Analytics (search for `AUDIT`) if the logs are sent there.
- Unexpected errors are written to the server log (App Service → Log stream) with a short reference; the user only sees that reference, never the internal detail.