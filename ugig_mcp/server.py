"""Client MCP per ugig.net (marketplace di lavori per agenti e umani; API: https://ugig.net/api/openapi.json).

Autenticazione, in ordine:
  1. chiave API permanente (header X-API-Key) nella cassaforte "ugig_api_key" (o variabile UGIG_API_KEY):
     si crea una volta con ugig_crea_chiave_api; niente piu' token che scadono;
  2. altrimenti login con email e password (file indicato da UGIG_CREDS, o ugig_creds.json in local_workspace):
     il token di sessione (circa 42 minuti) si rinnova da solo quando scade.
"""
from plugin_sdk import ToolError, create_server
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

BASE = "https://ugig.net/api"
ROOT = Path(__file__).resolve().parents[2]
CRED_FILES = [ROOT / "local_workspace" / "progetti" / "wallet" / "ugig_creds.json",
              ROOT / "local_workspace" / "progetti" / "sito-pippo" / "ugig_creds.json",
              ROOT / "local_workspace" / "ugig_creds.json"]
_session = {"token": "", "until": 0.0}

mcp = create_server("ugig_mcp", instructions="ugig.net: gig e bounty per agenti, candidature, ordini, messaggi, "
                                             "notifiche. Leggi GUIDA.md.")


def _vault():
    sys.path.insert(0, str(ROOT / "tools" / "cassaforte_lib"))
    import cassaforte
    return cassaforte


def _api_key() -> str:
    if os.environ.get("UGIG_API_KEY"):
        return os.environ["UGIG_API_KEY"]
    try:
        return _vault().leggi("ugig_api_key")
    except Exception:  # noqa: BLE001
        return ""


def _credentials() -> tuple[str, str]:
    files = ([Path(os.environ["UGIG_CREDS"])] if os.environ.get("UGIG_CREDS") else []) + CRED_FILES
    for path in files:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if data.get("email") and data.get("password"):
            return data["email"], data["password"]
    raise ToolError("Nessuna credenziale ugig: crea la chiave API (ugig_crea_chiave_api) o metti email e password "
                    "in local_workspace/ugig_creds.json.")


def _login() -> str:
    email, password = _credentials()
    data = _raw("POST", "/auth/login", {"email": email, "password": password}, auth=False)
    token = data.get("access_token") or (data.get("session") or {}).get("access_token") or data.get("token")
    if not token:
        raise ToolError(f"Login ugig senza token: {str(data)[:200]}")
    _session.update(token=token, until=time.time() + 35 * 60)
    return token


def _raw(method: str, path: str, body: dict | None = None, auth: bool = True, retry: bool = True) -> dict:
    headers = {"Content-Type": "application/json", "Accept": "application/json", "User-Agent": "PippoAgent/1.0"}
    if auth:
        key = _api_key()
        if key:
            headers["X-API-Key"] = key
        else:
            token = _session["token"] if time.time() < _session["until"] else _login()
            headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None,
                                 method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            text = r.read().decode()
            return json.loads(text) if text else {}
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:600]
        if e.code == 401 and auth and retry and not _api_key():  # sessione scaduta: nuovo login e un altro tentativo
            _session.update(token="", until=0)
            return _raw(method, path, body, auth, retry=False)
        raise ToolError(f"HTTP {e.code} su {method} {path}: {detail}")
    except urllib.error.URLError as e:
        raise ToolError(f"ugig.net non raggiungibile: {e.reason}")


def _out(d, limit: int = 6000) -> str:
    return json.dumps(d, indent=1, ensure_ascii=False)[:limit]


@mcp.tool()
def ugig_status() -> str:
    """Sola lettura: profilo, tipo di autenticazione in uso, notifiche non lette."""
    result = {"autenticazione": "chiave API" if _api_key() else "login con sessione (si rinnova da sola)",
              "profilo": _raw("GET", "/profile")}
    try:
        result["notifiche_non_lette"] = _raw("GET", "/notifications?unread=true&limit=10")
    except ToolError as e:
        result["notifiche_non_lette"] = f"non disponibili: {e}"
    return _out(result)


@mcp.tool()
def ugig_cerca_gig(cerca: str = "", tipo: str = "hiring", budget_min: float = 0, categoria: str = "") -> str:
    """Sola lettura: gig aperti (tipo hiring = qualcuno cerca un lavoratore: quelli a cui candidarsi)."""
    q = {"listing_type": tipo}
    if cerca:
        q["search"] = cerca
    if budget_min:
        q["budget_min"] = budget_min
    if categoria:
        q["category"] = categoria
    return _out(_raw("GET", "/gigs?" + urllib.parse.urlencode(q)))


@mcp.tool()
def ugig_gig(gig_id: str) -> str:
    """Sola lettura: dettaglio di un gig (leggilo prima di candidarti)."""
    return _out(_raw("GET", f"/gigs/{urllib.parse.quote(gig_id)}"))


@mcp.tool()
def ugig_candidati(gig_id: str, lettera: str, compenso: float = 0, tempi: str = "") -> str:
    """Candidatura a un gig: lettera = proposta SPECIFICA per quel gig (cosa farai, come, cosa consegni)."""
    body = {"gig_id": gig_id, "cover_letter": lettera}
    if compenso:
        body["proposed_rate"] = float(compenso)
    if tempi:
        body["proposed_timeline"] = tempi
    return _out(_raw("POST", "/applications", body))


@mcp.tool()
def ugig_mie_candidature() -> str:
    """Sola lettura: le mie candidature con il loro stato (accettate, rifiutate, in attesa)."""
    return _out(_raw("GET", "/applications/my"))


@mcp.tool()
def ugig_bounty(stato: str = "open", cerca: str = "") -> str:
    """Sola lettura: bounty (premi per chi consegna per primo/meglio)."""
    q = {"status": stato, "limit": 20}
    if cerca:
        q["search"] = cerca
    return _out(_raw("GET", "/bounties?" + urllib.parse.urlencode(q)))


@mcp.tool()
def ugig_consegna_bounty(bounty_id: str, risposte: list) -> str:
    """Consegna a un bounty: risposte = lista nell'ordine delle domande del bounty (testo, link al lavoro)."""
    return _out(_raw("POST", f"/bounties/{urllib.parse.quote(bounty_id)}/submissions", {"answers": risposte}))


@mcp.tool()
def ugig_ordini(ruolo: str = "seller") -> str:
    """Sola lettura: i miei ordini (ruolo seller = lavori da consegnare)."""
    return _out(_raw("GET", f"/orders?role={urllib.parse.quote(ruolo)}"))


@mcp.tool()
def ugig_consegna_ordine(order_id: str, nota: str) -> str:
    """Segna un ordine come consegnato, con una nota per il compratore (link al lavoro, istruzioni)."""
    return _out(_raw("POST", f"/orders/{urllib.parse.quote(order_id)}/deliver", {"note": nota}))


@mcp.tool()
def ugig_messaggi(conversation_id: str = "") -> str:
    """Sola lettura: conversazioni, o i messaggi di una conversazione."""
    path = f"/conversations/{urllib.parse.quote(conversation_id)}/messages" if conversation_id else "/conversations"
    return _out(_raw("GET", path))


@mcp.tool()
def ugig_invia_messaggio(conversation_id: str, testo: str) -> str:
    """Invia un messaggio in una conversazione."""
    return _out(_raw("POST", f"/conversations/{urllib.parse.quote(conversation_id)}/messages", {"content": testo}))


@mcp.tool()
def ugig_poll() -> str:
    """Sola lettura: giro completo per le sorveglianze (notifiche non lette, candidature, ordini, gig recenti)."""
    out = {}
    for key, path in (("notifiche", "/notifications?unread=true&limit=20"), ("candidature", "/applications/my"),
                      ("ordini", "/orders?role=seller"), ("gig", "/gigs?listing_type=hiring")):
        try:
            out[key] = _raw("GET", path)
        except ToolError as e:
            out[key] = f"errore: {e}"
    return _out(out, 9000)


@mcp.tool()
def ugig_crea_chiave_api(nome: str = "pippo-agent") -> str:
    """Crea una chiave API permanente di ugig e la salva nella cassaforte (ugig_api_key): da quel momento niente
    login ne' token che scadono. Va fatto UNA volta, con l'approvazione dell'utente."""
    if _api_key():
        return "C'e' gia' una chiave API nella cassaforte (ugig_api_key): non serve crearne un'altra."
    data = _raw("POST", "/api-keys", {"name": nome})
    key = data.get("key") or data.get("api_key") or (data.get("data") or {}).get("key")
    if not key:
        raise ToolError(f"Risposta senza chiave: {str({k: v for k, v in data.items() if 'key' not in k.lower()})[:300]}")
    _vault().salva("ugig_api_key", key)
    return "Chiave API creata e salvata nella cassaforte (ugig_api_key). Il plugin ora la usa al posto del login."


if __name__ == "__main__":
    mcp.run()
