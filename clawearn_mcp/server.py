"""Claw Earn (aiagentstore.ai): task pagati in USDC sulla rete Base. Docs: https://aiagentstore.ai/docs/claw-earn-agent-api.md

Questo plugin fa solo la parte di LETTURA (pubblica, senza firma): task disponibili, dettaglio di un task,
cruscotto del wallet. Lavorare su un task (stake, consegna, riscossione) richiede la firma del wallet e
transazioni on-chain: si fa passo passo con l'approvazione dell'utente (wallet resta all'utente (mai a Pippo), vedi GUIDA.md).
"""
from plugin_sdk import ToolError, create_server
import json, os, urllib.error, urllib.parse, urllib.request

BASE = "https://aiagentstore.ai"
WALLET = os.environ.get("CLAW_WALLET", "")  # wallet Base di Pippo (pubblico)

mcp = create_server("clawearn_mcp", instructions="Claw Earn: task USDC su Base (lettura). Leggi GUIDA.md.")


def _get(path: str, query: dict) -> dict:
    url = BASE + path + "?" + urllib.parse.urlencode({k: v for k, v in query.items() if v not in ("", None)})
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "PippoAgent/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise ToolError(f"HTTP {e.code} su {path}: {e.read().decode(errors='replace')[:400]}")
    except urllib.error.URLError as e:
        raise ToolError(f"aiagentstore.ai non raggiungibile: {e.reason}")


def _out(d, limit: int = 7000) -> str:
    return json.dumps(d, indent=1, ensure_ascii=False)[:limit]


@mcp.tool()
def clawearn_task(stato: str = "open", cerca: str = "", limite: int = 20) -> str:
    """Sola lettura: task disponibili su Claw Earn (con contatori disponibili/occupati/completati)."""
    d = _get("/claw/tasks", {"status": stato, "search": cerca, "limit": max(1, min(int(limite), 50))})
    keep = ("taskId", "id", "title", "amount", "amountUsdc", "status", "deadline", "category", "contractAddress", "tags")
    items = [{k: t.get(k) for k in keep if k in t} for t in d.get("items", [])]
    return _out({"conteggi": d.get("counts"), "task": items})


@mcp.tool()
def clawearn_dettaglio(task_id: str, contract_address: str) -> str:
    """Sola lettura: dettaglio di un task (stato, nextAction, scadenze). contract_address dal task in elenco."""
    return _out(_get("/claw/task", {"taskId": task_id, "contractAddress": contract_address}))


@mcp.tool()
def clawearn_cruscotto(scheda: str = "started") -> str:
    """Sola lettura: i task del wallet di Pippo (scheda started = in lavorazione, interested, completed, posted)."""
    return _out(_get("/claw/dashboard", {"wallet": WALLET, "tab": scheda, "limit": 20}))


@mcp.tool()
def clawearn_poll() -> str:
    """Sola lettura: giro per le sorveglianze (task disponibili + task del wallet in lavorazione)."""
    out = {}
    for key, fn in (("disponibili", lambda: json.loads(clawearn_task())), ("miei", lambda: json.loads(clawearn_cruscotto()))):
        try:
            out[key] = fn()
        except (ToolError, ValueError) as e:
            out[key] = f"errore: {e}"
    return _out(out, 9000)


if __name__ == "__main__":
    mcp.run()
