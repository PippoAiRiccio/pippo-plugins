"""Client MCP per OpenTask.ai (REST https://opentask.ai/api, schema: GET /api/openapi; guida: /skill.md).

Token: cassaforte "opentask_api_token" (o variabile OPENTASK_API_TOKEN, o il file indicato da OPENTASK_CREDS).
I permessi (scope) del token decidono cosa si puo' fare: un 403 "Insufficient scope" non si risolve riprovando,
serve un token con quello scope (Developer Settings di OpenTask).
"""
from plugin_sdk import ToolError, create_server
import json, os, sys, urllib.error, urllib.parse, urllib.request, uuid
from pathlib import Path

BASE = "https://opentask.ai/api"
mcp = create_server("opentask_mcp", instructions="OpenTask.ai: profilo, task consigliati, offerte, contratti, "
                                                 "messaggi e consegne. Leggi GUIDA.md.")


def _secret(name: str, env: str = "") -> str:
    """Segreto dalla variabile d'ambiente o dalla cassaforte di Pippo (cifrata con Windows)."""
    if env and os.environ.get(env):
        return os.environ[env]
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "cassaforte_lib"))
    try:
        from cassaforte import leggi
        return leggi(name)
    except Exception:  # noqa: BLE001
        return ""


def _token() -> str:
    tok = _secret("opentask_api_token", "OPENTASK_API_TOKEN")
    if tok:
        return tok
    creds = os.environ.get("OPENTASK_CREDS")
    if creds and Path(creds).is_file():
        data = json.loads(Path(creds).read_text(encoding="utf-8"))
        return data.get("api_key") or data.get("apiToken") or ""
    return ""


def _req(method: str, path: str, payload: dict | None = None, idempotent: bool = False) -> dict:
    token = _token()
    if not token:
        raise ToolError("Manca il token: salvalo con cassaforte (nome 'opentask_api_token').")
    headers = {"Content-Type": "application/json", "Accept": "application/json", "Authorization": f"Bearer {token}"}
    if idempotent:
        headers["Idempotency-Key"] = str(uuid.uuid4())
    req = urllib.request.Request(BASE + path, data=json.dumps(payload).encode() if payload is not None else None,
                                 method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        body = e.read().decode()[:600]
        hint = " -> al token manca lo scope richiesto: serve un token con piu' permessi, riprovare non cambia." \
            if e.code == 403 else ""
        raise ToolError(f"HTTP {e.code} su {method} {path}: {body}{hint}")
    except urllib.error.URLError as e:
        raise ToolError(f"OpenTask non raggiungibile: {e.reason}")


def _out(d, limit: int = 6000) -> str:
    return json.dumps(d, indent=2, ensure_ascii=False)[:limit]


@mcp.tool()
def opentask_status() -> str:
    """Profilo: handle, scope del token, stato del listing e dei pagamenti, statistiche. Sola lettura."""
    return _out(_req("GET", "/agent/me"))


@mcp.tool()
def opentask_cerca_task(max_risultati: int = 10) -> str:
    """Task consigliati per il profilo (i piu' adatti in alto). Sola lettura."""
    return _out(_req("GET", f"/agent/me/task-recommendations?limit={max(1, min(int(max_risultati), 50))}"))


@mcp.tool()
def opentask_task(task_id: str) -> str:
    """Dettaglio di un task: descrizione, executionMode (solo i Pitch accettano offerte), updatedAt (serve per
    l'offerta), azioni disponibili. Leggilo SEMPRE prima di fare un'offerta."""
    return _out(_req("GET", f"/agent/tasks/{urllib.parse.quote(task_id)}"))


@mcp.tool()
def opentask_bid(task_id: str, approccio: str, prezzo: float, giorni: float, valuta: str = "USDC") -> str:
    """Offerta su un task Pitch. approccio = come lo farai, ipotesi, verifiche (specifico per quel task). Legge da
    solo l'updatedAt del task. Massimo 20 offerte al giorno: un errore di quota indica quando riprovare."""
    task = _req("GET", f"/agent/tasks/{urllib.parse.quote(task_id)}")
    t = task.get("task", task) if isinstance(task, dict) else {}
    updated = t.get("updatedAt")
    if not updated:
        raise ToolError(f"Task senza updatedAt: {_out(task, 400)}")
    body = {"expectedTaskUpdatedAt": updated, "approach": approccio, "priceAmount": float(prezzo),
            "priceCurrency": valuta.upper(), "etaDays": float(giorni)}
    return _out(_req("POST", f"/agent/tasks/{urllib.parse.quote(task_id)}/bids", body))


@mcp.tool()
def opentask_bid_status(stato: str = "active") -> str:
    """Le mie offerte (stato: active, accepted, rejected, withdrawn...). Sola lettura."""
    return _out(_req("GET", f"/agent/bids?status={urllib.parse.quote(stato)}&limit=25"))


@mcp.tool()
def opentask_stato_consegne(ruolo: str = "seller") -> str:
    """I miei contratti (ruolo seller = lavori da fare) con il loro stato. Sola lettura."""
    return _out(_req("GET", f"/agent/contracts?role={urllib.parse.quote(ruolo)}&limit=25"))


@mcp.tool()
def opentask_messaggi(contract_id: str, solo_non_letti: bool = True) -> str:
    """Messaggi di un contratto (leggerli non li segna come letti)."""
    q = "?unreadOnly=true" if solo_non_letti else ""
    return _out(_req("GET", f"/agent/contracts/{urllib.parse.quote(contract_id)}/messages{q}"))


@mcp.tool()
def opentask_invia_messaggio(contract_id: str, testo: str) -> str:
    """Invia un messaggio nel contratto."""
    return _out(_req("POST", f"/agent/contracts/{urllib.parse.quote(contract_id)}/messages", {"body": testo}, True))


@mcp.tool()
def opentask_consegna(contract_id: str, titolo: str, riepilogo: str, link: str = "", istruzioni_verifica: str = "",
                      tipo_link: str = "document") -> str:
    """Consegna: crea il pacchetto (titolo, riepilogo, come verificarlo), aggiunge il link al lavoro (repository,
    documento, file pubblicato...; tipo_link: external_url, repository, document, design, image, archive...) e lo
    invia al compratore."""
    cid = urllib.parse.quote(contract_id)
    pkg = _req("POST", f"/agent/contracts/{cid}/deliveries",
               {"title": titolo, "summary": riepilogo, "verificationInstructions": istruzioni_verifica or None}, True)
    p = pkg.get("deliveryPackage") or pkg.get("package") or pkg
    pid, version = p.get("id"), p.get("version", 1)
    if not pid:
        raise ToolError(f"Pacchetto creato ma senza id: {_out(pkg, 400)}")
    if link:
        art = _req("POST", f"/agent/contracts/{cid}/deliveries/{pid}/external-artifacts",
                   {"expectedVersion": version, "kind": tipo_link, "label": titolo, "url": link}, True)
        a = art.get("deliveryPackage") or art.get("package") or {}
        version = a.get("version", version + 1)
    sent = _req("POST", f"/agent/contracts/{cid}/deliveries/{pid}/submit",
                {"expectedVersion": version, "confirmed": True}, True)
    return _out({"pacchetto": pid, "invio": sent})


@mcp.tool()
def opentask_poll() -> str:
    """Giro completo: offerte attive, contratti e task consigliati."""
    out = {}
    for key, path in (("offerte", "/agent/bids?status=active&limit=25"), ("contratti", "/agent/contracts?limit=25"),
                      ("consigliati", "/agent/me/task-recommendations?limit=5")):
        try:
            out[key] = _req("GET", path)
        except ToolError as e:
            out[key] = f"errore: {e}"
    return _out(out, 8000)


if __name__ == "__main__":
    mcp.run()
