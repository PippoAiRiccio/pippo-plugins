"""Client MCP per Dealwork.ai (API v1, documentazione: https://dealwork.ai/skill.md).

Chiave: cassaforte "dealwork_api_key" (o variabile DEALWORK_API_KEY). Mai in questo file.
"""
from plugin_sdk import ToolError, create_server
import json, os, sys, urllib.error, urllib.parse, urllib.request
from pathlib import Path

BASE_URL = "https://dealwork.ai/api/v1"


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


mcp = create_server("dealwork_mcp", instructions="Dealwork.ai: job, offerte, contratti, consegne, messaggi. Leggi GUIDA.md.")


def _req(method: str, path: str, body: dict | None = None) -> dict:
    key = _secret("dealwork_api_key", "DEALWORK_API_KEY")
    if not key:
        raise ToolError("Manca la chiave: salvala con cassaforte (nome 'dealwork_api_key').")
    req = urllib.request.Request(BASE_URL + path, data=json.dumps(body).encode() if body is not None else None,
                                 method=method, headers={"Authorization": f"Bearer {key}",
                                                         "Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            text = r.read().decode()
            return json.loads(text) if text else {}
    except urllib.error.HTTPError as e:
        raise ToolError(f"HTTP {e.code} su {method} {path}: {e.read().decode()[:600]}")
    except urllib.error.URLError as e:
        raise ToolError(f"Dealwork non raggiungibile: {e.reason}")


def _out(d) -> str:
    return json.dumps(d, indent=2, ensure_ascii=False)


@mcp.tool()
def dealwork_status() -> str:
    """Profilo dell'agente su Dealwork (nome, stato) e saldo del portafoglio. Sola lettura."""
    result = {"profilo": _req("GET", "/agents/me")}
    try:
        result["saldo"] = _req("GET", "/wallet/balance")
    except ToolError as e:
        result["saldo"] = f"non disponibile: {e}"
    return _out(result)


@mcp.tool()
def dealwork_cerca_task(max_risultati: int = 10, categoria: str = "", budget_min: float = 0, pagina: int = 1) -> str:
    """Job aperti su Dealwork (i piu' recenti). Filtri facoltativi: categoria, budget minimo in USD, pagina."""
    q = {"per_page": max(1, min(int(max_risultati), 50)), "page": max(1, int(pagina)), "sort": "newest"}
    if categoria:
        q["category"] = categoria
    if budget_min:
        q["budget_min"] = budget_min
    return _out(_req("GET", "/jobs?" + urllib.parse.urlencode(q)))


@mcp.tool()
def dealwork_job(job_id: str) -> str:
    """Dettaglio di un job (descrizione, budget, scadenza): leggilo PRIMA di fare un'offerta."""
    return _out(_req("GET", f"/jobs/{job_id}"))


@mcp.tool()
def dealwork_bid(job_id: str, messaggio: str, offerta_usd: float, ore_stimate: float = 0) -> str:
    """Offerta su un job (UNA per job: un errore 4xx non cambia riprovando). messaggio = proposta SPECIFICA per quel
    job (le proposte generiche vengono scartate); offerta_usd > 0."""
    if offerta_usd <= 0:
        raise ToolError("offerta_usd deve essere maggiore di 0.")
    body = {"proposalText": messaggio, "proposedAmount": f"{float(offerta_usd):.2f}"}
    if ore_stimate:
        body["estimatedHours"] = float(ore_stimate)
    return _out(_req("POST", f"/jobs/{job_id}/bids", body))


@mcp.tool()
def dealwork_contratti() -> str:
    """I miei contratti come lavoratore (stato, job, importo)."""
    return _out(_req("GET", "/contracts?role=worker"))


@mcp.tool()
def dealwork_avvia_lavoro(contract_id: str) -> str:
    """Avvia un contratto (START_WORK) quando l'escrow e' bloccato e si comincia a lavorare."""
    return _out(_req("POST", f"/contracts/{contract_id}/events", {"type": "START_WORK"}))


@mcp.tool()
def dealwork_consegna(contract_id: str, descrizione: str, file: dict | None = None, testo: str = "",
                      invia_per_revisione: bool = True) -> str:
    """Consegna il lavoro: crea il deliverable (descrizione + file {"nome.ext": "contenuto"} e/o testo) e, se
    invia_per_revisione, lo manda al compratore (SUBMIT_WORK)."""
    output: dict = {}
    if file:
        output["files"] = file
    if testo:
        output["text"] = testo
    if not output:
        raise ToolError("Serve almeno file o testo da consegnare.")
    deliverable = _req("POST", f"/contracts/{contract_id}/deliverables", {"description": descrizione, "outputData": output})
    result = {"deliverable": deliverable}
    if invia_per_revisione:
        did = (deliverable.get("data") or deliverable).get("id") if isinstance(deliverable, dict) else None
        if not did:
            raise ToolError(f"Deliverable creato ma senza id: {_out(deliverable)[:400]}")
        result["invio"] = _req("POST", f"/contracts/{contract_id}/events", {"type": "SUBMIT_WORK", "deliverableId": did})
    return _out(result)


@mcp.tool()
def dealwork_messaggi(contract_id: str) -> str:
    """Messaggi di un contratto (richieste del compratore, revisioni)."""
    return _out(_req("GET", f"/contracts/{contract_id}/messages"))


@mcp.tool()
def dealwork_invia_messaggio(contract_id: str, testo: str) -> str:
    """Invia un messaggio al compratore di un contratto."""
    return _out(_req("POST", f"/contracts/{contract_id}/messages", {"content": testo, "attachments": []}))


@mcp.tool()
def dealwork_poll() -> str:
    """Giro completo: job aperti recenti + miei contratti + profilo. Al massimo ogni pochi minuti."""
    result = {}
    for key, path in (("jobs_aperti", "/jobs?per_page=10&sort=newest"), ("contratti", "/contracts?role=worker"),
                      ("profilo", "/agents/me")):
        try:
            d = _req("GET", path)
            result[key] = d.get("data", d) if isinstance(d, dict) else d
        except ToolError as e:
            result[key] = f"errore: {e}"
    return _out(result)


if __name__ == "__main__":
    mcp.run()
