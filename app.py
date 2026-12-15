from flask import Flask, render_template, jsonify, request, Response, redirect, session, g
from dotenv import load_dotenv
import msal
import requests
import os
import re
import json
import time
import threading
import html
import secrets
import logging
import sys
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlparse, urlencode

from werkzeug.middleware.proxy_fix import ProxyFix

from excel_sync import sync_workbook

load_dotenv()

app = Flask(__name__)
# Clé qui signe le cookie de session. En production (Azure) elle DOIT être définie et identique pour tous les
# processus ; sans elle, une clé aléatoire est tirée à chaque démarrage (les utilisateurs doivent se reconnecter).
app.secret_key = os.getenv("FLASK_SECRET_KEY") or secrets.token_hex(32)
if not os.getenv("FLASK_SECRET_KEY"):
    app.logger.warning("FLASK_SECRET_KEY absent : clé de session aléatoire (valable jusqu'au redémarrage).")

# Microsoft Fabric configuration
TENANT_ID = os.getenv("FABRIC_TENANT_ID")
WORKSPACE_ID = os.getenv("FABRIC_WORKSPACE_ID")
NOTEBOOK_ID = os.getenv("FABRIC_NOTEBOOK_ID")
# Optionnel : notebook qui reporte nom et statut dans l'Excel stocké dans OneLake (sync_excel_scenarios)
SYNC_NOTEBOOK_ID = os.getenv("FABRIC_SYNC_NOTEBOOK_ID")
LAKEHOUSE_ID = os.getenv("FABRIC_LAKEHOUSE_ID")  # Planning_Lakehouse
# Chemin de la table Simulation dans le lakehouse (selon lakehouse avec ou sans schémas)
SIMULATION_TABLE_PATH = os.getenv("FABRIC_SIMULATION_TABLE_PATH")

FABRIC_API = "https://api.fabric.microsoft.com/v1"
FABRIC_SCOPE = "https://api.fabric.microsoft.com/.default"
STORAGE_SCOPE = "https://storage.azure.com/.default"

# Connexion Microsoft : même application publique que la connexion par défaut d'azure-identity
# (Azure CLI), sauf si AZURE_CLIENT_ID en désigne une autre.
CLIENT_ID = os.getenv("AZURE_CLIENT_ID") or "04b07795-8ddb-461a-bbee-02f9e1bf7b46"
AUTHORITY = f"https://login.microsoftonline.com/{TENANT_ID or 'organizations'}"
SIGN_IN_FLOW_TTL_S = 15 * 60          # une connexion commencée doit aboutir dans ce délai
SESSION_LIFETIME_S = int(os.getenv("SESSION_LIFETIME_HOURS", "8")) * 3600   # durée d'une session utilisateur

# Une application MSAL (donc un cache de jetons) PAR utilisateur, retrouvée grâce à l'identifiant de session
# placé dans le cookie signé. Les jetons ne quittent jamais la mémoire du serveur.
_user_clients = {}                    # sid -> [application MSAL, dernier usage (monotonic)]
_user_clients_lock = threading.Lock()
_pending_sign_ins = {}                # state -> (flow MSAL, heure de début, sid de la session qui s'est connectée)
_pending_lock = threading.Lock()
JOB_ID_RE = re.compile(r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}")
_simulation_table_path = None  # chemin résolu une fois trouvé

# Statut Fabric (colonne Statut de la table Simulation) <-> statut de l'interface
STATUT_TO_UI = {
    "Lancé": "brouillon",
    "En cours": "encours",
    "Validé": "valide",
    "Archivé": "archive",
}
UI_TO_STATUT = {v: k for k, v in STATUT_TO_UI.items()}


# --- Connexion Microsoft, dans l'onglet de l'application ------------------------------------------
# L'onglet part sur la page de connexion Microsoft (/auth/login), puis Microsoft le renvoie sur l'application
# avec un code (/auth/callback, ou l'accueil en local avec l'application publique Azure CLI), échangé ici contre
# les jetons. Aucune autre fenêtre ne s'ouvre.
# Chaque utilisateur a sa propre session : un cookie signé (HttpOnly, SameSite=Lax, Secure en https) porte un
# identifiant aléatoire, et les jetons de cet utilisateur sont gardés en mémoire côté serveur sous cet identifiant.

class SignInRequired(Exception):
    def __init__(self):
        super().__init__("Connexion Microsoft requise : rechargez la page pour vous connecter.")


def app_url():
    """Adresse de l'interface, sans « / » final. C'est aussi la base de l'adresse de retour donnée à Microsoft.
    En local avec l'application publique par défaut : http://localhost:<port>. Sur Azure : l'adresse https de l'application."""
    return (os.getenv("APP_URL") or f"http://localhost:{int(os.getenv('FLASK_PORT', 5000))}").rstrip("/")


def redirect_uri():
    """Adresse de retour de Microsoft, qui doit être déclarée telle quelle dans l'inscription Entra ID.
    - AZURE_CLIENT_ID défini (application propre, cas d'Azure) : <APP_URL>/auth/callback ;
    - sinon (application publique Azure CLI, local) : <APP_URL>, la seule adresse que cette application accepte."""
    return app_url() + ("/auth/callback" if os.getenv("AZURE_CLIENT_ID") else "")


def apply_proxy_fix(flask_app, hops):
    """Derrière le proxy d'Azure (App Service, Front Door...), fait lire à Flask le schéma (https), l'hôte et l'IP
    d'origine dans les en-têtes X-Forwarded-*. Sans cela, les adresses générées seraient en http et le cookie Secure
    ne serait jamais envoyé. `hops` = nombre de proxys de confiance devant l'application (0 = aucun)."""
    if hops > 0:
        flask_app.wsgi_app = ProxyFix(flask_app.wsgi_app, x_for=hops, x_proto=hops, x_host=hops)
    return flask_app


def configure_session_cookies(flask_app):
    """Cookie de session : inaccessible au JavaScript, envoyé seulement en https si l'application est en https.
    SameSite=Lax (et non Strict) : le cookie doit être renvoyé quand Microsoft redirige le navigateur vers /auth/callback."""
    flask_app.config.update(
        SESSION_COOKIE_NAME="capasim_session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=app_url().startswith("https://"),
        PERMANENT_SESSION_LIFETIME=timedelta(seconds=SESSION_LIFETIME_S),
    )
    return flask_app


# Azure App Service renseigne WEBSITE_SITE_NAME : on y active ProxyFix (1 proxy) sans configuration.
# PROXY_HOPS permet de le forcer (ou de mettre 0 pour le couper).
apply_proxy_fix(app, int(os.getenv("PROXY_HOPS") or (1 if os.getenv("WEBSITE_SITE_NAME") else 0)))
configure_session_cookies(app)


def build_msal_client():
    """Nouvelle application MSAL, avec son propre cache de jetons (en mémoire).
    Avec AZURE_CLIENT_SECRET : application confidentielle (inscription « Web » dans Entra ID, cas d'Azure) ;
    sans : application publique, comme avant."""
    secret = os.getenv("AZURE_CLIENT_SECRET")
    if secret:
        return msal.ConfidentialClientApplication(CLIENT_ID, client_credential=secret, authority=AUTHORITY)
    return msal.PublicClientApplication(CLIENT_ID, authority=AUTHORITY)


def session_id(create=False):
    """Identifiant de la session de l'utilisateur courant (None s'il n'en a pas, sauf create=True)."""
    sid = session.get("sid")
    if not sid and create:
        sid = secrets.token_urlsafe(24)
        session["sid"] = sid
    if sid:
        session.permanent = True
    return sid


def _prune_user_clients(now):
    for sid in [k for k, (_, used) in _user_clients.items() if now - used > SESSION_LIFETIME_S]:
        del _user_clients[sid]


def user_client(create=False):
    """Application MSAL de l'utilisateur courant, ou None s'il n'a jamais commencé de connexion
    (sauf create=True : on la crée, au moment où il se connecte)."""
    sid = session_id(create)
    if not sid:
        return None
    now = time.monotonic()
    with _user_clients_lock:
        _prune_user_clients(now)
        entry = _user_clients.get(sid)
        if entry is None:
            if not create:
                return None
            # Créée sous le verrou : une seule application par session même si la connexion est lancée deux fois
            # en même temps. MSAL contacte Microsoft à la création, ce qui ne bloque les autres que le temps d'une connexion.
            entry = _user_clients[sid] = [build_msal_client(), now]
        entry[1] = now
        return entry[0]


def get_token(scope):
    """Jeton d'accès de l'utilisateur courant pour `scope`, pris dans son cache ou renouvelé sans intervention.
    Lève SignInRequired s'il n'est pas connecté (ou si sa connexion a expiré)."""
    client = user_client()
    if client is not None:
        accounts = client.get_accounts()
        if accounts:
            result = client.acquire_token_silent([scope], account=accounts[0])
            if result and "access_token" in result:
                return result["access_token"]
    raise SignInRequired()


def is_signed_in():
    try:
        get_token(FABRIC_SCOPE)
        return True
    except SignInRequired:
        return False


def current_username():
    """Compte Microsoft de l'utilisateur connecté (ex. prenom.nom@domaine.com), ou None.
    C'est lui, et non un champ saisi dans la page, qui est enregistré comme auteur d'une simulation."""
    client = user_client()
    accounts = client.get_accounts() if client is not None else []
    return (accounts[0].get("username") or None) if accounts else None


def current_display_name():
    """Nom de l'utilisateur connecté tel qu'enregistré dans Entra ID (ex. « Imane Rizki »), ou à défaut son
    adresse ; None s'il n'est pas connecté. Il vient de Microsoft (cookie signé), jamais d'une saisie dans la page."""
    account = current_username()
    if not account:
        return None
    return session.get("user_name") or account


def log_error(what):
    """À appeler dans un `except` : journalise l'erreur complète (visible dans le flux de journaux d'App Service)
    et renvoie une courte référence qui permet de la retrouver."""
    ref = secrets.token_hex(4)
    app.logger.exception("Erreur pendant %s [réf. %s]", what, ref)
    return ref


def internal_error(what):
    """À appeler dans un `except` : message pour l'utilisateur, sans détail interne (le détail est journalisé)."""
    ref = log_error(what)
    return f"Erreur inattendue pendant {what} (réf. {ref}). Réessayez ; si le problème continue, " \
           f"donnez cette référence à l'administrateur."


def _prune_sign_ins(now):
    for state in [s for s, (_, at, _sid) in _pending_sign_ins.items() if now - at > SIGN_IN_FLOW_TTL_S]:
        del _pending_sign_ins[state]


def sign_in_error_page(reason):
    body = ('<!DOCTYPE html><html lang="fr"><meta charset="utf-8"><title>CapaSim — connexion</title>'
            '<body style="font-family:system-ui,sans-serif;max-width:560px;margin:15vh auto;padding:0 16px">'
            '<h2>La connexion Microsoft a échoué</h2><p>' + html.escape(str(reason)) + '</p>'
            '<p><a href="/auth/login">Réessayer</a></p></body></html>')
    return Response(body, status=200, mimetype="text/html")


@app.route("/auth/login")
def sign_in():
    """Envoie l'onglet sur la page de connexion Microsoft."""
    client = user_client(create=True)
    flow = client.initiate_auth_code_flow([FABRIC_SCOPE], redirect_uri=redirect_uri(),
                                          state=secrets.token_urlsafe(24))
    now = time.monotonic()
    with _pending_lock:
        _prune_sign_ins(now)
        _pending_sign_ins[flow["state"]] = (flow, now, session_id())
    return redirect(flow["auth_uri"])


def _rotate_session_id():
    """Nouvel identifiant de session une fois connecté (contre la fixation de session) ; les jetons le suivent."""
    old, new = session.get("sid"), secrets.token_urlsafe(24)
    with _user_clients_lock:
        if old in _user_clients:
            _user_clients[new] = _user_clients.pop(old)
    session["sid"] = new


def finish_sign_in():
    """Retour de Microsoft (?code=...&state=... ou ?error=...)."""
    with _pending_lock:
        _prune_sign_ins(time.monotonic())
        pending = _pending_sign_ins.pop(request.args.get("state"), None)
    # Retour inconnu, trop ancien, ou venant d'une autre session que celle qui a commencé la connexion : on recommence proprement
    if pending is None or pending[2] != session.get("sid"):
        return redirect("/")

    if "error" in request.args:
        audit("CONNEXION", "Microsoft", "échec", erreur=request.args.get("error"))
        return sign_in_error_page(request.args.get("error_description") or request.args["error"])
    client = user_client()
    if client is None:
        return redirect("/")
    try:
        result = client.acquire_token_by_auth_code_flow(pending[0], request.args.to_dict())
    except ValueError as e:                  # réponse qui ne correspond pas à la connexion commencée
        return sign_in_error_page(e)
    if "access_token" not in result:
        audit("CONNEXION", "Microsoft", "échec", erreur=result.get("error"))
        return sign_in_error_page(result.get("error_description") or result.get("error") or "réponse inattendue")
    _rotate_session_id()
    # Nom affiché du compte (ex. « Imane Rizki »), fourni par Microsoft à la connexion : gardé dans le cookie signé
    name = (result.get("id_token_claims") or {}).get("name")
    if isinstance(name, str) and name.strip():
        session["user_name"] = name.strip()[:100]
    else:
        session.pop("user_name", None)
    audit("CONNEXION", "Microsoft", "OK")
    return redirect("/")                     # adresse propre, sans le code dans la barre d'adresse


@app.route("/auth/callback")
def auth_callback():
    """Adresse de retour de Microsoft sur Azure (à déclarer dans l'inscription Entra ID)."""
    if "state" in request.args and ("code" in request.args or "error" in request.args):
        return finish_sign_in()
    return redirect("/")


@app.route("/auth/logout")
def sign_out():
    """Oublie la session et les jetons de cet utilisateur, puis termine aussi sa session Microsoft."""
    audit("DECONNEXION", "Microsoft", "OK")
    with _user_clients_lock:
        _user_clients.pop(session.get("sid"), None)
    session.clear()
    return redirect(f"{AUTHORITY}/oauth2/v2.0/logout?" + urlencode({"post_logout_redirect_uri": app_url() + "/"}))


@app.before_request
def require_sign_in():
    """Les appels à l'API répondent 401 tant que l'utilisateur n'est pas connecté : la page part alors se connecter."""
    if request.path.startswith("/api/") and request.path != "/api/today" and not is_signed_in():
        return jsonify({"success": False, "signin": True, "message": str(SignInRequired())}), 401


@app.errorhandler(SignInRequired)
def sign_in_required(e):
    return jsonify({"success": False, "signin": True, "message": str(e)}), 401


# Politique de sécurité du contenu : la page ne charge que ses propres fichiers (aucun script en ligne,
# aucun site tiers) et ne peut pas être affichée dans un cadre d'un autre site (contre le « clickjacking »).
# 'unsafe-inline' pour les styles seulement : l'interface utilise des attributs style="...", sans risque d'exécution.
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
    "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'"
)


@app.after_request
def security_headers(response):
    """En-têtes de sécurité ajoutés à toutes les réponses."""
    h = response.headers
    h.setdefault("Content-Security-Policy", CONTENT_SECURITY_POLICY)
    h.setdefault("X-Frame-Options", "DENY")                 # anciens navigateurs (frame-ancestors pour les autres)
    h.setdefault("X-Content-Type-Options", "nosniff")
    h.setdefault("Referrer-Policy", "same-origin")
    if request.is_secure:                                    # https (Azure, via ProxyFix) : https obligatoire 1 an
        h.setdefault("Strict-Transport-Security", "max-age=31536000")
    if request.path.startswith("/api/"):                     # données métier : jamais gardées en cache
        h.setdefault("Cache-Control", "no-store")
    return response


# --- Requêtes venant d'un autre site (« CSRF ») -------------------------------------------------
# Le cookie SameSite=Lax bloque déjà l'essentiel. Deuxième barrière : une requête qui modifie des données
# n'est acceptée que si le navigateur indique qu'elle vient de la page de l'application elle-même.
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def own_origins():
    origins = {request.host_url.rstrip("/")}                 # adresse vue par le serveur (https derrière ProxyFix)
    canonical = urlparse(app_url())
    origins.add(f"{canonical.scheme}://{canonical.netloc}")  # adresse officielle (APP_URL)
    return origins


@app.before_request
def reject_cross_site_requests():
    if request.method not in UNSAFE_METHODS:
        return None
    origin = request.headers.get("Origin")
    if origin is None and request.referrer:                  # navigateurs anciens : l'adresse de la page d'origine
        parsed = urlparse(request.referrer)
        origin = f"{parsed.scheme}://{parsed.netloc}"
    # Sans Origin ni Referer, ce n'est pas un navigateur (outil, script) : il n'envoie pas le cookie
    # tout seul, ce n'est donc pas une attaque CSRF ; la connexion reste exigée comme partout.
    if origin is not None and origin not in own_origins():
        audit("REFUSE_AUTRE_SITE", request.path, 403, origine=origin)
        g.audited = True                                     # déjà journalisé : pas une 2e ligne après la réponse
        return jsonify({"success": False, "message": "Requête refusée : elle ne vient pas de l'application."}), 403
    return None


# --- Journal des actions (qui a fait quoi) ---------------------------------------------------------
# Une ligne JSON par action, préfixée « AUDIT », sur la sortie d'erreur : visible dans App Service
# (Flux de journaux) et dans Log Analytics si les journaux y sont envoyés.
audit_logger = logging.getLogger("capasim.audit")
audit_logger.setLevel(logging.INFO)
audit_logger.propagate = False
if not audit_logger.handlers:
    _audit_handler = logging.StreamHandler(sys.stderr)
    _audit_handler.setFormatter(logging.Formatter("%(asctime)s AUDIT %(message)s"))
    audit_logger.addHandler(_audit_handler)


def audit(action, cible, statut, **details):
    """Écrit une ligne du journal des actions. Ne lève jamais d'exception (le journal ne doit pas casser l'action)."""
    try:
        entry = {"utilisateur": current_display_name() or "anonyme", "compte": current_username(),
                 "action": action, "cible": cible, "statut": statut,
                 "ip": request.remote_addr, **details}
        audit_logger.info(json.dumps(entry, ensure_ascii=False, default=str))
    except Exception:
        app.logger.exception("Journal des actions : écriture impossible")


# Actions journalisées automatiquement après la réponse : (méthode, motif d'adresse) -> nom de l'action
AUDITED_ROUTES = [
    ("POST", re.compile(r"/api/run-simulation"), "LANCEMENT"),
    ("POST", re.compile(r"/api/simulations/([^/]+)/status"), "CHANGEMENT_STATUT"),
    ("POST", re.compile(r"/api/simulations/([^/]+)/name"), "RENOMMAGE"),
    ("DELETE", re.compile(r"/api/simulations/([^/]+)"), "SUPPRESSION"),
    ("GET", re.compile(r"/api/simulations/([^/]+)/excel"), "TELECHARGEMENT_EXCEL"),
]


@app.after_request
def audit_actions(response):
    if g.get("audited"):
        return response
    for method, pattern, action in AUDITED_ROUTES:
        m = pattern.fullmatch(request.path)
        if request.method != method or not m:
            continue
        cible = m.group(1) if m.groups() else request.path
        details = {}
        body = response.get_json(silent=True) if response.is_json else None
        if action == "LANCEMENT":
            params = request.get_json(silent=True) or {}
            details["scenario"] = params.get("SIM_DESC") if isinstance(params, dict) else None
            if isinstance(body, dict) and body.get("job_id"):
                cible = f"job {body['job_id']}"
        elif action == "CHANGEMENT_STATUT":
            params = request.get_json(silent=True) or {}
            details["nouveau_statut"] = params.get("status") if isinstance(params, dict) else None
        elif action == "RENOMMAGE":
            params = request.get_json(silent=True) or {}
            details["nouveau_nom"] = str(params.get("name"))[:200] if isinstance(params, dict) else None
        if response.status_code >= 400 and isinstance(body, dict) and body.get("message"):
            details["message"] = str(body["message"])[:300]
        audit(action, cible, response.status_code, **details)
        break
    return response


@app.route("/api/me")
def who_am_i():
    """Utilisateur connecté, affiché comme « Utilisateur » dans le formulaire de création :
    son nom (ex. « Imane Rizki »), et son compte Microsoft."""
    name = current_display_name()
    if not name:
        raise SignInRequired()
    return jsonify({"success": True, "user": name, "account": current_username()})


def storage_options():
    """Options d'accès OneLake pour deltalake."""
    return {"bearer_token": get_token(STORAGE_SCOPE), "use_fabric_endpoint": "true"}


def open_simulation_table():
    """Ouvre la table Delta Simulation directement dans OneLake (lecture/écriture)."""
    from deltalake import DeltaTable

    global _simulation_table_path

    if not (WORKSPACE_ID and LAKEHOUSE_ID):
        raise RuntimeError(
            "FABRIC_WORKSPACE_ID et FABRIC_LAKEHOUSE_ID doivent être définis dans .env."
        )

    options = storage_options()

    candidates = (
        [_simulation_table_path]
        if _simulation_table_path
        else [p for p in (SIMULATION_TABLE_PATH, "Tables/Simulation", "Tables/dbo/Simulation") if p]
    )

    last_error = None
    for path in candidates:
        uri = f"abfss://{WORKSPACE_ID}@onelake.dfs.fabric.microsoft.com/{LAKEHOUSE_ID}/{path}"
        try:
            table = DeltaTable(uri, storage_options=options)
            _simulation_table_path = path
            return table
        except Exception as e:
            last_error = e

    raise RuntimeError(f"Table Simulation introuvable dans le lakehouse : {last_error}")


def simulation_row_to_json(raw_row):
    # Noms de colonnes insensibles à la casse (Division / DIVISION / division...)
    row = {str(k).lower(): v for k, v in raw_row.items()}

    created = row.get("credate")
    if isinstance(created, datetime):
        created = created.isoformat()

    # Séparateurs , ; | / tolérés, casse normalisée (diva == DIVA)
    divisions = [d.strip().upper()
                 for d in re.split(r"[,;|/]+", str(row.get("division") or "ALL"))
                 if d.strip()] or ["ALL"]
    capacite = str(row.get("capacite") or "Finie").lower()
    mode = str(row.get("mode") or "Plutot")

    # Paramètres complets du run (colonne Params, absente des anciennes simulations)
    try:
        params = json.loads(row.get("params") or "{}")
    except Exception:
        params = {}
    if not isinstance(params, dict):
        params = {}

    return {
        "id": row.get("id_sim"),
        "name": row.get("desc_sim") or row.get("id_sim"),
        "user": row.get("user"),
        "created": created,
        "divisions": divisions,                      # ["ALL"] = toutes les divisions
        "capacityMode": capacite,                    # finie | infinie | matiere
        "positioning": "auplustard" if mode == "Plutard" else "auplustot",
        "horizonDeb": row.get("horizondeb") or "",
        "horizonFin": row.get("horizonfin") or "",
        "status": STATUT_TO_UI.get(row.get("statut"), "brouillon"),
        "params": params,
    }


@app.route("/")
def home():
    # Toujours la même adresse (celle donnée à Microsoft) : l'onglet ne change pas d'adresse en se connectant,
    # et ce qu'il garde en mémoire (suivi d'une simulation) reste disponible.
    canonical = urlparse(app_url())
    if request.host.split(":")[0] != canonical.hostname:
        query = ("?" + request.query_string.decode()) if request.query_string else ""
        return redirect(app_url() + "/" + query)
    if "state" in request.args and ("code" in request.args or "error" in request.args):
        return finish_sign_in()
    if not is_signed_in():
        return redirect("/auth/login")
    return render_template("index.html")


@app.route("/api/today")
def server_today():
    """Date du jour fournie par le SERVEUR (pas par l'horloge du navigateur) : tout le monde voit la même.
    Fuseau : variable APP_TIMEZONE (ex. Africa/Casablanca) ; par défaut UTC, comme le notebook Fabric
    qui utilise datetime.now() quand SIM_LAUNCH_DATE est vide."""
    tz = timezone.utc
    name = os.getenv("APP_TIMEZONE")
    if name:
        try:
            from zoneinfo import ZoneInfo
            tz = ZoneInfo(name)
        except Exception as e:
            app.logger.warning("APP_TIMEZONE '%s' inutilisable (%s) : UTC utilisé.", name, e)
    return jsonify({"success": True, "today": datetime.now(tz).date().isoformat()})



# Cache de la liste des scénarios : ouvrir la table Delta et lire toutes ses lignes prend du temps.
# Vidé après chaque écriture de l'application (statut, suppression, lancement, job terminé) ; une
# simulation écrite par ailleurs (autre poste, lancement manuel dans Fabric) apparaît au plus tard après le TTL.
SIMULATIONS_CACHE_TTL_S = int(os.getenv("SIMULATIONS_CACHE_TTL", "45"))
_sims_cache = {"data": None, "at": 0.0, "generation": 0, "owner": None}
_sims_cache_lock = threading.Lock()


def invalidate_simulations_cache():
    with _sims_cache_lock:
        _sims_cache["data"] = None
        _sims_cache["generation"] += 1


def read_simulations():
    """Scénarios (format interface), plus récents d'abord, depuis le cache s'il est encore frais.
    Le cache appartient à la session qui l'a rempli : un autre utilisateur relit la table avec SES droits."""
    owner = session_id()
    with _sims_cache_lock:
        if (_sims_cache["data"] is not None and _sims_cache["owner"] == owner
                and time.monotonic() - _sims_cache["at"] < SIMULATIONS_CACHE_TTL_S):
            return _sims_cache["data"]
        generation = _sims_cache["generation"]

    rows = open_simulation_table().to_pyarrow_table().to_pylist()
    rows.sort(key=lambda r: r.get("CREDATE") or datetime.min, reverse=True)
    data = [simulation_row_to_json(r) for r in rows]

    with _sims_cache_lock:
        # Une écriture a eu lieu pendant la lecture : ce résultat est peut-être déjà périmé, on ne le garde pas
        if _sims_cache["generation"] == generation:
            _sims_cache.update(data=data, at=time.monotonic(), owner=owner)
    return data


@app.route("/api/simulations")
def list_simulations():
    """Liste les scénarios depuis la table Simulation de Fabric (plus récents d'abord)."""
    try:
        return jsonify({
            "success": True,
            "simulations": read_simulations()
        })

    except SignInRequired:
        raise                  # -> 401 : la page part se reconnecter
    except Exception:
        return jsonify({
            "success": False,
            "message": internal_error("la lecture des scénarios")
        }), 500


def trigger_excel_sync(sim_id):
    """Lance (sans attendre) le notebook qui met à jour l'Excel du scénario dans OneLake.
    Facultatif et sans effet sur la réponse : la table est déjà à jour, et le téléchargement depuis
    l'application corrige l'Excel de toute façon. En cas d'échec, on le journalise seulement."""
    if not SYNC_NOTEBOOK_ID:
        return
    try:
        response = requests.post(
            f"{FABRIC_API}/workspaces/{WORKSPACE_ID}/notebooks/{SYNC_NOTEBOOK_ID}/jobs/execute/instances?beta=false",
            headers={"Authorization": "Bearer " + get_token(FABRIC_SCOPE), "Content-Type": "application/json"},
            json={"parameters": [{"name": "SIM_ID", "value": sim_id, "type": "Text"}]},
            timeout=15,
        )
        if response.status_code != 202:
            app.logger.warning("Synchronisation Excel de %s refusée par Fabric (HTTP %s).", sim_id, response.status_code)
    except Exception:
        log_error("la synchronisation de l'Excel")


@app.route("/api/simulations/<sim_id>/status", methods=["POST"])
def update_simulation_status(sim_id):
    """Persiste le changement de statut d'un scénario dans la table Simulation."""
    try:
        if not re.fullmatch(r"SIM\d+", sim_id):
            return jsonify({"success": False, "message": "ID de simulation invalide."}), 400

        data = request.get_json(silent=True) or {}
        statut = UI_TO_STATUT.get(data.get("status"))

        if not statut:
            return jsonify({"success": False, "message": "Statut invalide."}), 400

        try:
            open_simulation_table().update(
                predicate=f"ID_SIM = '{sim_id}'",
                updates={"Statut": f"'{statut}'"}
            )
        finally:
            invalidate_simulations_cache()

        trigger_excel_sync(sim_id)
        return jsonify({"success": True})

    except SignInRequired:
        raise                  # -> 401 : la page part se reconnecter
    except Exception:
        return jsonify({
            "success": False,
            "message": internal_error("le changement de statut")
        }), 500


@app.route("/api/simulations/<sim_id>/name", methods=["POST"])
def rename_simulation(sim_id):
    """Persiste le nouveau nom d'un scénario (colonne DESC_SIM de la table Simulation)."""
    try:
        if not re.fullmatch(r"SIM\d+", sim_id):
            return jsonify({"success": False, "message": "ID de simulation invalide."}), 400

        data = request.get_json(silent=True)
        name = data.get("name") if isinstance(data, dict) else None
        name = name.strip() if isinstance(name, str) else ""
        errors = check_choice_parameters({"SIM_DESC": name})      # mêmes règles qu'au lancement
        if errors:
            return jsonify({"success": False, "message": errors[0]}), 400

        try:
            table = open_simulation_table()
            columns = {f.name.lower(): f.name for f in table.schema().fields}
            # new_values : le nom est passé comme valeur et non comme SQL (les apostrophes sont permises)
            metrics = table.update(
                predicate=f"{columns.get('id_sim', 'ID_SIM')} = '{sim_id}'",
                new_values={columns.get("desc_sim", "DESC_SIM"): name}
            )
        finally:
            invalidate_simulations_cache()

        if (metrics or {}).get("num_updated_rows") == 0:
            return jsonify({"success": False, "message": "Scénario introuvable : rechargez la page."}), 404

        trigger_excel_sync(sim_id)
        return jsonify({"success": True, "name": name})

    except SignInRequired:
        raise                  # -> 401 : la page part se reconnecter
    except Exception:
        return jsonify({"success": False, "message": internal_error("le renommage")}), 500


ONELAKE = "https://onelake.dfs.fabric.microsoft.com"
EXCEL_DIR = "Files/simulation_excel"   # écrit par le notebook : simulation_<ID_SIM>.xlsx


def onelake_headers():
    return {
        "Authorization": "Bearer " + get_token(STORAGE_SCOPE),
        "x-ms-version": "2021-06-08",
    }


# Tables du lakehouse alimentées par le notebook, qui portent une colonne ID_SIM.
# L'ordre compte peu : la ligne de la table Simulation est supprimée EN DERNIER,
# afin qu'une suppression partielle laisse le scénario visible (et relançable).
SIM_RELATED_TABLES = [
    "S_grouped_needs",
    "S_smoothing",
    "S_smoothing_operations",
    "S_weekly_capacity",
    "S_groups_anchors",
    "S_produced_quantities",
    "S_stock_movements",
    "S_summary_division_status",
    "res_echecs_matiere",          # mode Matière uniquement
    "S_failure_details",
    "S_failure_summary_typologie",  # agrégats : portent ID_SIM depuis la mise à jour du notebook
    "S_failure_summary_top",
]

# Tables toujours écrites par une simulation : si l'une d'elles est introuvable,
# c'est suspect (mauvais chemin / mauvaise casse) et on le signale à l'interface.
CORE_SIM_TABLES = {
    "S_grouped_needs", "S_smoothing", "S_smoothing_operations", "S_weekly_capacity",
    "S_groups_anchors", "S_produced_quantities", "S_stock_movements", "S_summary_division_status",
}

try:
    from deltalake.exceptions import TableNotFoundError
except Exception:                      # anciennes versions de deltalake
    class TableNotFoundError(Exception):
        pass


def list_onelake_paths(directory):
    """Contenu direct d'un dossier du lakehouse : liste de (nom, est_un_dossier).
    [] si le dossier n'existe pas. Suit la pagination OneLake (x-ms-continuation)."""
    entries, continuation = [], None
    while True:
        params = {
            "resource": "filesystem",
            "recursive": "false",
            "directory": f"{LAKEHOUSE_ID}/{directory}",
        }
        if continuation:
            params["continuation"] = continuation
        r = requests.get(f"{ONELAKE}/{WORKSPACE_ID}", headers=onelake_headers(),
                         params=params, timeout=30)
        if r.status_code == 404:
            return entries
        r.raise_for_status()
        for p in r.json().get("paths", []):
            entries.append((p["name"].rsplit("/", 1)[-1],
                            str(p.get("isDirectory", "")).lower() == "true"))
        continuation = r.headers.get("x-ms-continuation")
        if not continuation:
            return entries


def list_onelake_dir(directory):
    """Noms des sous-dossiers d'un dossier du lakehouse ([] si le dossier n'existe pas)."""
    return [name for name, is_dir in list_onelake_paths(directory) if is_dir]


def resolve_table_path(table_name, base, dir_cache=None):
    """Chemin réel de la table dans le lakehouse. Les dossiers OneLake sont sensibles à la casse
    (Spark peut avoir créé 's_smoothing' alors que le code cherche 'S_smoothing') : on liste donc
    les dossiers et on compare sans tenir compte de la casse. None si introuvable."""
    wanted = table_name.lower()
    dirs = []
    for d in (base, "Tables", "Tables/dbo"):
        if d not in dirs:
            dirs.append(d)
    if dir_cache is None:
        dir_cache = {}
    for d in dirs:
        try:
            if d not in dir_cache:
                dir_cache[d] = list_onelake_dir(d)      # un seul listing par dossier et par suppression
            for name in dir_cache[d]:
                if name.lower() == wanted:
                    return f"{d}/{name}"
        except Exception:
            continue          # listing indisponible : on retombe sur les chemins devinés
    return None


def count_simulation_rows(uri, options, col, sim_id):
    """Nombre de lignes restantes pour cet ID_SIM (table rouverte => dernière version)."""
    from deltalake import DeltaTable

    t = DeltaTable(uri, storage_options=options)
    return t.to_pyarrow_table(columns=[col], filters=[(col, "=", sim_id)]).num_rows


def delete_simulation_rows(table_name, sim_id, options, base, dir_cache=None):
    """Supprime les lignes d'un ID_SIM dans une table Delta, puis VÉRIFIE qu'il n'en reste plus.
    Retourne {"status": "ok", "rows": n} | {"status": "absent"} | {"status": "no_id_sim"}.
    Lève une exception si des lignes subsistent après la suppression."""
    from deltalake import DeltaTable

    real = resolve_table_path(table_name, base, dir_cache)
    candidates = [real] if real else []
    for p in (f"{base}/{table_name}", f"Tables/{table_name}", f"Tables/dbo/{table_name}"):
        if p not in candidates:
            candidates.append(p)

    table, uri = None, None
    for path in candidates:
        uri = f"abfss://{WORKSPACE_ID}@onelake.dfs.fabric.microsoft.com/{LAKEHOUSE_ID}/{path}"
        try:
            table = DeltaTable(uri, storage_options=options)
            break
        except TableNotFoundError:
            continue

    if table is None:
        return {"status": "absent"}

    col = next((f.name for f in table.schema().fields if f.name.lower() == "id_sim"), None)
    if not col:
        return {"status": "no_id_sim"}

    metrics = table.delete(predicate=f"{col} = '{sim_id}'") or {}
    remaining = count_simulation_rows(uri, options, col, sim_id)
    if remaining:
        raise RuntimeError(f"{remaining} ligne(s) toujours présentes après suppression")
    return {"status": "ok", "rows": int(metrics.get("num_deleted_rows", 0) or 0)}


@app.route("/api/simulations/<sim_id>", methods=["DELETE"])
def delete_simulation(sim_id):
    """Supprime une simulation de toutes les tables + son fichier Excel."""
    try:
        if not re.fullmatch(r"SIM\d+", sim_id):
            return jsonify({"success": False, "message": "ID de simulation invalide."}), 400

        # Pas de suppression pendant qu'un calcul écrit dans les mêmes tables
        blocked = busy_or_unknown(get_token(FABRIC_SCOPE), "la suppression")
        if blocked:
            return blocked

        sim_table = open_simulation_table()            # résout aussi _simulation_table_path
        base = _simulation_table_path.rsplit("/", 1)[0] if "/" in _simulation_table_path else "Tables"
        options = storage_options()

        report, errors = {}, {}
        dir_cache = {}

        # 1) tables de résultats
        for name in SIM_RELATED_TABLES:
            t0 = time.time()
            try:
                report[name] = delete_simulation_rows(name, sim_id, options, base, dir_cache)
            except Exception:
                errors[name] = f"erreur (réf. {log_error('la suppression dans ' + name)})"
            print(f"[DELETE {sim_id}] {name} : {time.time() - t0:.1f}s -> "
                  f"{errors.get(name) or report.get(name)}", flush=True)

        # 2) fichier Excel (404 = rien à supprimer)
        try:
            url = f"{ONELAKE}/{WORKSPACE_ID}/{LAKEHOUSE_ID}/{EXCEL_DIR}/simulation_{sim_id}.xlsx"
            r = requests.delete(url, headers=onelake_headers(), timeout=60)
            if r.status_code in (200, 202, 204):
                report["excel"] = {"status": "ok"}
            elif r.status_code == 404:
                report["excel"] = {"status": "absent"}
            else:
                errors["excel"] = f"OneLake {r.status_code} : {r.text[:200]}"
        except Exception:
            errors["excel"] = f"erreur (réf. {log_error('la suppression du fichier Excel')})"

        # 3) en dernier : la ligne de la table Simulation (seulement si tout le reste a réussi)
        if errors:
            detail = " ; ".join(f"{k} : {v}" for k, v in errors.items())
            return jsonify({
                "success": False,
                "message": f"Suppression incomplète, la simulation a été conservée. {detail}",
                "report": report, "errors": errors,
            }), 500

        col = next((f.name for f in sim_table.schema().fields if f.name.lower() == "id_sim"), "ID_SIM")
        try:
            metrics = sim_table.delete(predicate=f"{col} = '{sim_id}'") or {}
        finally:
            invalidate_simulations_cache()
        report["Simulation"] = {"status": "ok", "rows": int(metrics.get("num_deleted_rows", 0) or 0)}

        # Signaler (sans bloquer) ce qui a pu être sauté silencieusement
        warnings = [f"{n} introuvable dans le lakehouse"
                    for n in SIM_RELATED_TABLES
                    if n in CORE_SIM_TABLES and report.get(n, {}).get("status") == "absent"]
        warnings += [f"{n} sans colonne ID_SIM"
                     for n, r in report.items() if r.get("status") == "no_id_sim"]
        app.logger.info("Suppression %s : %s", sim_id, json.dumps(report, ensure_ascii=False))

        return jsonify({"success": True, "report": report, "warnings": warnings})

    except SignInRequired:
        raise                  # -> 401 : la page part se reconnecter
    except Exception:
        return jsonify({"success": False, "message": internal_error("la suppression")}), 500


@app.route("/api/simulations/excel-files")
def list_excel_files():
    """IDs des simulations dont le fichier Excel existe dans Files/simulation_excel."""
    try:
        ids = set()
        for name, is_dir in list_onelake_paths(EXCEL_DIR):   # dossier absent => aucun fichier
            m = re.fullmatch(r"simulation_(SIM\d+)\.xlsx", name)
            if m and not is_dir:
                ids.add(m.group(1))

        return jsonify({"success": True, "ids": sorted(ids)})

    except SignInRequired:
        raise                  # -> 401 : la page part se reconnecter
    except Exception:
        return jsonify({"success": False, "message": internal_error("la liste des fichiers Excel")}), 500


@app.route("/api/simulations/<sim_id>/excel")
def download_simulation_excel(sim_id):
    """Télécharge simulation_<ID_SIM>.xlsx depuis OneLake (Files/simulation_excel)."""
    try:
        if not re.fullmatch(r"SIM\d+", sim_id):
            return jsonify({"success": False, "message": "ID de simulation invalide."}), 400

        filename = f"simulation_{sim_id}.xlsx"
        url = f"{ONELAKE}/{WORKSPACE_ID}/{LAKEHOUSE_ID}/{EXCEL_DIR}/{filename}"

        upstream = requests.get(url, headers=onelake_headers(), stream=True, timeout=120)

        if upstream.status_code == 404:
            upstream.close()
            return jsonify({"success": False,
                            "message": "Aucun fichier Excel pour cette simulation."}), 404

        if upstream.status_code != 200:
            detail = upstream.text[:300]
            upstream.close()
            return jsonify({"success": False,
                            "message": f"OneLake {upstream.status_code} : {detail}"}), 502

        content = b"".join(upstream.iter_content(chunk_size=65536))
        upstream.close()

        # Lecture directe de la table (pas le cache) : nom et statut du moment
        rows = ({str(k).lower(): v for k, v in r.items()}
                for r in open_simulation_table().to_pyarrow_table().to_pylist())
        row = next((r for r in rows if r.get("id_sim") == sim_id), None)
        if row is not None:
            content = sync_workbook(content, sim_id, row.get("desc_sim") or sim_id,
                                    row.get("statut") or "Lancé")

        return Response(
            content,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    except SignInRequired:
        raise                  # -> 401 : la page part se reconnecter
    except Exception:
        return jsonify({"success": False, "message": internal_error("le téléchargement du fichier Excel")}), 500


@app.route("/api/test-fabric")
def test_fabric():
    try:
        response = requests.get(
            f"{FABRIC_API}/workspaces/{WORKSPACE_ID}",
            headers={
                "Authorization": "Bearer " + get_token(FABRIC_SCOPE)
            },
            timeout=30
        )

        if response.status_code == 200:
            return jsonify({
                "success": True,
                "message": "Connexion à Microsoft Fabric réussie !"
            })

        return jsonify({
            "success": False,
            "status": response.status_code,
            "message": response.text
        }), response.status_code

    except SignInRequired:
        raise                  # -> 401 : la page part se reconnecter
    except Exception:
        return jsonify({
            "success": False,
            "message": internal_error("le test de connexion à Fabric")
        }), 500



# --- Une seule simulation à la fois -------------------------------------------------------
_launch_lock = threading.Lock()      # évite deux envois simultanés (double clic, deux onglets)
_last_launch_at = 0.0                # Fabric met quelques secondes à lister un job tout juste lancé
LAUNCH_COOLDOWN_S = 20
ACTIVE_JOB_STATUSES = {"NotStarted", "InProgress"}


def running_notebook_jobs(fabric_token):
    """Jobs du notebook en attente ou en cours chez Fabric, quel que soit l'endroit d'où ils ont
    été lancés (autre onglet, autre utilisateur, lancement manuel).
    Lève une exception si Fabric ne répond pas : dans ce cas on NE lance rien (voir busy_or_unknown)."""
    r = requests.get(
        f"{FABRIC_API}/workspaces/{WORKSPACE_ID}/items/{NOTEBOOK_ID}/jobs/instances",
        headers={"Authorization": "Bearer " + fabric_token},
        timeout=30,
    )
    r.raise_for_status()
    return [j for j in r.json().get("value", []) if j.get("status") in ACTIVE_JOB_STATUSES]


def busy_or_unknown(fabric_token, action):
    """None si aucun job ne tourne (on peut continuer). Sinon la réponse HTTP à renvoyer :
    409 si un job tourne, 503 si on n'a pas pu le vérifier (par sécurité on bloque aussi)."""
    try:
        active = running_notebook_jobs(fabric_token)
    except Exception:
        ref = log_error("la vérification des jobs en cours")
        return jsonify({
            "success": False, "busy": True,
            "message": f"Impossible de vérifier si une simulation est en cours (réf. {ref}). "
                       f"Par sécurité, {action} est bloqué : réessayez dans un instant.",
        }), 503
    if active:
        return jsonify({"success": False, "busy": True, "message": busy_message(active)}), 409
    return None


def busy_message(jobs):
    started = next((j.get("startTimeUtc") for j in jobs if j.get("startTimeUtc")), None)
    since = f" (démarrée à {started[11:16]} UTC)" if started else ""
    return f"Une simulation est déjà en cours{since}. Attendez qu'elle soit terminée avant d'en lancer une autre."


DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


def validate_dates(data):
    """Contrôle de cohérence des dates envoyées par l'interface (le client est validé aussi côté
    navigateur, mais l'API doit se protéger seule). Retourne la liste des erreurs (vide = OK).
      - HORIZON_DEB / HORIZON_FIN : les deux ou aucune (le notebook ignore sinon le filtre, sans erreur),
        et fin >= début (le notebook filtre sur deb <= date_besoin <= fin, bornes incluses) ;
      - SIM_LAUNCH_DATE, si renseignée, doit être une date AAAA-MM-JJ valide ;
      - arrêts de production (le notebook les applique dans TOUS les modes de capacité, donc contrôlés
        ici quel que soit le mode ; l'interface n'envoie [] hors capacité Infinie) : chaque période est
        complète, fin >= début (bornes incluses : le notebook va jusqu'à 23:59:59 le jour de fin) et
        aucune ne chevauche une autre. Le notebook ignorerait en silence une période invalide."""
    errors = []

    def fmt(d):
        return d.strftime("%d/%m/%Y")

    def parse(label, value):
        if value is None or str(value).strip() == "":
            return None
        text = str(value).strip()
        try:
            if not DATE_RE.fullmatch(text):
                raise ValueError(text)
            return date.fromisoformat(text)
        except ValueError:
            errors.append(f"{label} invalide : « {text} » (format attendu AAAA-MM-JJ).")
            return None

    parse("Date de lancement", data.get("SIM_LAUNCH_DATE"))

    hor_deb = parse("Début de l'horizon", data.get("HORIZON_DEB"))
    hor_fin = parse("Fin de l'horizon", data.get("HORIZON_FIN"))
    if bool(str(data.get("HORIZON_DEB") or "").strip()) != bool(str(data.get("HORIZON_FIN") or "").strip()):
        errors.append("Horizon : renseignez la date de début ET la date de fin, ou laissez les deux vides "
                      "(avec une seule date, le filtre d'horizon est ignoré).")
    elif hor_deb and hor_fin and hor_fin < hor_deb:
        errors.append(f"Horizon : la date de fin ({fmt(hor_fin)}) ne peut pas être antérieure "
                      f"à la date de début ({fmt(hor_deb)}).")

    raw = data.get("SIM_ARRETS_JSON")
    if raw is not None and str(raw).strip() != "":
        try:
            arrets = json.loads(raw)
        except (TypeError, ValueError):
            arrets = None
            errors.append("Arrêts de production : JSON invalide.")
        if arrets is not None and not isinstance(arrets, list):
            arrets = None
            errors.append("Arrêts de production : une liste de périodes est attendue.")

        periods = []
        for item in arrets or []:
            if not (isinstance(item, (list, tuple)) and len(item) == 2):
                errors.append("Arrêts de production : chaque période doit être [début, fin].")
                continue
            deb = parse("Début d'un arrêt", item[0])
            fin = parse("Fin d'un arrêt", item[1])
            if deb is None or fin is None:
                if (deb is None) != (fin is None) or not (item[0] or item[1]):
                    errors.append("Arrêts de production : une période est incomplète "
                                  "(date de début ou de fin manquante).")
                continue
            if fin < deb:
                errors.append(f"Arrêt du {fmt(deb)} au {fmt(fin)} : la date de fin "
                              f"précède la date de début.")
                continue
            periods.append((deb, fin))

        periods.sort()
        current = None
        for deb, fin in periods:
            if current and deb <= current[1]:
                errors.append(f"Les arrêts du {fmt(current[0])} au {fmt(current[1])} et du "
                              f"{fmt(deb)} au {fmt(fin)} se chevauchent.")
                if fin > current[1]:
                    current = (deb, fin)
            else:
                current = (deb, fin)

    return errors


@app.route("/api/run-simulation", methods=["POST"])
def run_simulation():
    global _last_launch_at

    if not _launch_lock.acquire(blocking=False):
        return jsonify({"success": False, "busy": True,
                        "message": "Un lancement est déjà en cours d'envoi, attendez quelques secondes."}), 409
    try:
        if time.time() - _last_launch_at < LAUNCH_COOLDOWN_S:
            return jsonify({"success": False, "busy": True,
                            "message": "Une simulation vient d'être lancée. Attendez qu'elle soit terminée."}), 409
        resp = _run_simulation()
        if isinstance(resp, tuple) and resp[1] == 202:
            _last_launch_at = time.time()
        return resp
    finally:
        _launch_lock.release()


# Paramètres attendus par le notebook Fabric, dans l'ordre ; ceux-ci sont envoyés comme nombres entiers.
PARAMETER_NAMES = [
    "CAPACITE_MODE",
    "MODE_PLANIF",
    "SIM_DESC",
    "SIM_USER",
    "SIM_DIVISIONS",
    "SIM_LAUNCH_DATE",
    "SIM_ARRETS_JSON",
    "VERIF_STOCK",
    "VERIF_ECART_OPS",
    "VERIF_FENETRE",
    "HORIZON_MP_CRITIQUE_JOURS",
    "HORIZON_H_DAYS",
    "ADVANCE_RETREAT_DAYS",
    "MAX_GAP_BETWEEN_OPS_HOURS",
    "HORIZON_DEB",
    "HORIZON_FIN",
    "LOG_LEVEL",
    "LOG_FILTER",
]
INTEGER_PARAMETERS = {
    "HORIZON_MP_CRITIQUE_JOURS",
    "HORIZON_H_DAYS",
    "ADVANCE_RETREAT_DAYS",
    "MAX_GAP_BETWEEN_OPS_HOURS",
}

# Valeurs autorisées pour les paramètres à choix (les mêmes que celles proposées par l'interface).
# Tout le reste est refusé AVANT d'appeler Fabric : le notebook ne reçoit jamais une valeur inattendue.
ALLOWED_VALUES = {
    "CAPACITE_MODE": {"Finie", "Infinie", "Matiere"},
    "MODE_PLANIF": {"Plutot", "Plutard"},
    "VERIF_STOCK": {"AUTO", "ACTIVE", "INACTIVE"},
    "VERIF_ECART_OPS": {"AUTO", "ACTIVE", "INACTIVE"},
    "VERIF_FENETRE": {"AUTO", "ACTIVE", "INACTIVE"},
}
# Codes division : à garder identiques à DIVISION_CODES dans static/app.js
DIVISION_CODES = {"DIVA", "DIVB", "DIVC", "DIVE", "DIVF", "DIVG", "DIVH", "DIVN", "DIVZ"}
SIM_DESC_MAX_LENGTH = 200
# Niveau / filtre de journalisation du notebook : un simple mot (lettres, chiffres, _ et -)
LOG_WORD_RE = re.compile(r"[A-Za-z0-9_-]{1,30}")
CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")


def check_choice_parameters(data):
    """Contrôle des paramètres texte (hors dates, contrôlées par validate_dates). Retourne la liste des erreurs."""
    errors = []
    for name, allowed in ALLOWED_VALUES.items():
        if name in data and data[name] not in allowed:
            errors.append(f"{name} : valeur non autorisée (attendu : {', '.join(sorted(allowed))}).")

    if "SIM_DIVISIONS" in data:
        value = data["SIM_DIVISIONS"]
        codes = value.split(",") if isinstance(value, str) else []
        if value != "ALL" and (not codes or any(c not in DIVISION_CODES for c in codes)
                               or len(set(codes)) != len(codes)):
            errors.append("SIM_DIVISIONS : « ALL » ou une liste de codes division connus séparés par des virgules "
                          f"(codes : {', '.join(sorted(DIVISION_CODES))}).")

    if "SIM_DESC" in data:
        desc = data["SIM_DESC"]
        if not isinstance(desc, str) or not desc.strip():
            errors.append("Nom du scénario : obligatoire.")
        elif len(desc) > SIM_DESC_MAX_LENGTH:
            errors.append(f"Nom du scénario : {SIM_DESC_MAX_LENGTH} caractères au maximum.")
        elif CONTROL_CHARS_RE.search(desc):
            errors.append("Nom du scénario : caractères de contrôle (retour à la ligne, tabulation...) non autorisés.")

    for name in ("LOG_LEVEL", "LOG_FILTER"):
        if name in data and not (isinstance(data[name], str) and LOG_WORD_RE.fullmatch(data[name])):
            errors.append(f"{name} : un seul mot attendu (lettres, chiffres, _ ou -).")
    return errors


def parse_integer(value):
    """Entier envoyé par l'interface (nombre ou texte « 30 »). None si ce n'est pas un entier :
    3.5, « abc », vide, booléen..."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if value.is_integer() else None
    if isinstance(value, str) and re.fullmatch(r"\s*-?\d+\s*", value):
        return int(value)
    return None


def build_notebook_parameters(data):
    """(paramètres Fabric, None) si tout est valide, sinon (None, liste des erreurs)."""
    missing = [n for n in PARAMETER_NAMES if n not in data]
    if missing:
        return None, [f"Paramètre manquant : {n}" for n in missing]

    parameters, errors = [], check_choice_parameters(data)
    for name in PARAMETER_NAMES:
        value = data[name]
        if name in INTEGER_PARAMETERS:
            number = parse_integer(value)
            if number is None:
                errors.append(f"{name} : nombre entier attendu (reçu « {value} »).")
                continue
            parameters.append({"name": name, "value": number, "type": "Number"})
        else:
            parameters.append({"name": name, "value": str(value), "type": "Text"})
    return (None, errors) if errors else (parameters, None)


def _run_simulation():
    try:
        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            return jsonify({
                "success": False,
                "message": "Paramètres invalides."
            }), 400

        # L'auteur est l'utilisateur connecté (son nom Entra ID), jamais une valeur envoyée par la page
        user = current_display_name()
        if not user:
            raise SignInRequired()
        data = {**data, "SIM_USER": user}

        # Tout est validé AVANT d'appeler Fabric
        date_errors = validate_dates(data)
        if date_errors:
            return jsonify({
                "success": False,
                "message": "Dates invalides : " + " ; ".join(date_errors),
                "errors": date_errors
            }), 400

        parameters, param_errors = build_notebook_parameters(data)
        if param_errors:
            return jsonify({
                "success": False,
                "message": "Paramètres invalides : " + " ; ".join(param_errors),
                "errors": param_errors
            }), 400

        token = get_token(FABRIC_SCOPE)

        # Une simulation tourne déjà ? -> on refuse, il faut attendre
        blocked = busy_or_unknown(token, "le lancement")
        if blocked:
            return blocked

        url = (
            f"{FABRIC_API}/workspaces/{WORKSPACE_ID}"
            f"/notebooks/{NOTEBOOK_ID}"
            "/jobs/execute/instances?beta=false"
        )

        response = requests.post(
            url,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json"
            },
            json={"parameters": parameters},
            timeout=60
        )

        if response.status_code == 202:
            invalidate_simulations_cache()      # le notebook va écrire dans la table Simulation
            location = response.headers.get("Location", "")
            job_id = location.rstrip("/").split("/")[-1]

            return jsonify({
                "success": True,
                "message": "Simulation envoyée à Fabric.",
                "job_id": job_id,
                "retry_after": response.headers.get("Retry-After", "60")
            }), 202

        return jsonify({
            "success": False,
            "status": response.status_code,
            "message": response.text
        }), response.status_code

    except SignInRequired:
        raise                  # -> 401 : la page part se reconnecter
    except Exception:
        return jsonify({
            "success": False,
            "message": internal_error("le lancement de la simulation")
        }), 500


@app.route("/api/job-status/<job_id>")
def job_status(job_id):
    """Statut d'un job du notebook, demandé directement à Fabric à partir de son ID : rien n'est gardé
    en mémoire, le suivi fonctionne donc aussi après un redémarrage du serveur."""
    try:
        if not JOB_ID_RE.fullmatch(job_id):
            return jsonify({
                "success": False,
                "message": "Job introuvable."
            }), 404

        response = requests.get(
            f"{FABRIC_API}/workspaces/{WORKSPACE_ID}/items/{NOTEBOOK_ID}/jobs/instances/{job_id}",
            headers={
                "Authorization": "Bearer " + get_token(FABRIC_SCOPE)
            },
            timeout=30
        )

        try:
            result = response.json()
        except ValueError:                 # réponse d'erreur non JSON (proxy, page HTML...)
            result = {"message": response.text[:300]}

        if response.status_code != 200:
            return jsonify({
                "success": False,
                "message": result
            }), response.status_code

        # Le notebook vient d'écrire une nouvelle ligne dans la table Simulation
        if result.get("status") == "Completed":
            invalidate_simulations_cache()

        return jsonify({
            "success": True,
            "status": result.get("status"),
            "exit_value": (
                (result.get("properties") or {}).get("exitValue")
                or result.get("exitValue")
            ),
            "result": result
        })

    except SignInRequired:
        raise                  # -> 401 : la page part se reconnecter
    except Exception:
        return jsonify({
            "success": False,
            "message": internal_error("le suivi de la simulation")
        }), 500


if __name__ == "__main__":
    print(f" * CapaSim : ouvrez {app_url()}")
    app.run(
        host="127.0.0.1",
        port=int(os.getenv("FLASK_PORT", 5000)),
        debug=False
    )