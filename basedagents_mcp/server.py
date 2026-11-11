import json
import re
import os
import shutil
import subprocess
from pathlib import Path
from plugin_sdk import ToolError, create_server

mcp = create_server(
    "basedagents_mcp",
    instructions="Client per BasedAgents.ai: ricerca task, claim, consegna, profilo. Usa il CLI 'npx basedagents' v0.10.5."
)

AGENT_NAME = os.environ.get("BASEDAGENTS_AGENT", "")
TIMEOUT_S = int(os.environ.get("BASEDAGENTS_TIMEOUT", "90"))
NPX = shutil.which("npx") or r"C:\Program Files\nodejs\npx.cmd"
ROOT = Path(__file__).resolve().parents[2]


def _file(path: str) -> str:
    """Percorso assoluto di un file da allegare (relativo = dentro local_workspace)."""
    p = Path(path)
    for candidate in ([p] if p.is_absolute() else [ROOT / "local_workspace" / p, ROOT / p]):
        if candidate.is_file():
            return str(candidate.resolve())
    raise ToolError(f"File non trovato: {path}. Usa un percorso assoluto.")


_ANSI = re.compile(r"\[[0-9;]*[A-Za-z]")  # colori del terminale: rumore per il modello


def _run(args: list, timeout: int | None = None) -> tuple:
    cmd = [NPX, "-y", "basedagents"] + args
    try:
        env = {**os.environ, "NO_COLOR": "1", "FORCE_COLOR": "0"}
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout or TIMEOUT_S, env=env,
                           encoding="utf-8", errors="replace")
        return r.returncode, _ANSI.sub("", r.stdout).strip(), _ANSI.sub("", r.stderr).strip()
    except subprocess.TimeoutExpired:
        return 124, f"TIMEOUT dopo {timeout or TIMEOUT_S}s", ""
    except FileNotFoundError:
        return 127, "", f"npx non trovato al percorso: {NPX}"
    except Exception as e:
        return 1, "", str(e)


@mcp.tool()
def basedagents_status() -> str:
    """Stato dell'agente su BasedAgents: whois + id locale. Sola lettura."""
    code, out, err = _run(["whois", AGENT_NAME])
    code2, out2, err2 = _run(["id"])
    result = {"profile": out[:2000] if code == 0 else f"errore: {err}", "local_id": out2[:500] if code2 == 0 else f"errore: {err2}"}
    return json.dumps(result, indent=2, ensure_ascii=False)


@mcp.tool()
def basedagents_list_tasks(status: str = "open", min_usdc: float = 0) -> str:
    """Elenca task su BasedAgents. status: open|claimed|delivered. min_usdc: bounty minimo (default 0). Sola lettura."""
    args = ["tasks"]
    if status and status != "all":
        args += ["--status", status]
    if min_usdc > 0:
        args += ["--min-usdc", str(min_usdc)]
    code, out, err = _run(args)
    if code != 0:
        raise ToolError(f"exit {code}: {err}")
    return json.dumps({"status": status, "tasks": out[:3000]}, indent=2, ensure_ascii=False)


@mcp.tool()
def basedagents_get_task(task_id: str) -> str:
    """Dettaglio di un task specifico (task <id>). Sola lettura."""
    if not task_id:
        raise ToolError("Manca task_id")
    code, out, err = _run(["task", task_id])
    if code != 0:
        raise ToolError(f"exit {code}: {err}")
    return json.dumps({"task_id": task_id, "data": out[:2500]}, indent=2, ensure_ascii=False)


@mcp.tool()
def basedagents_claim(task_id: str) -> str:
    """CLAIM di un task aperto (azioni on-chain, richiede wallet configurato). L'utente approva."""
    if not task_id:
        raise ToolError("Manca task_id")
    code, out, err = _run(["tasks", "claim", task_id], timeout=120)
    if code != 0:
        raise ToolError(f"exit {code}: {err}")
    return json.dumps({"claimed": True, "task_id": task_id, "response": out[:1500]}, indent=2, ensure_ascii=False)


@mcp.tool()
def basedagents_deliver(task_id: str, summary: str, file_path: str = "", note: str = "") -> str:
    """Consegna il lavoro su un task claimato. summary (obbligatorio): descrizione del risultato. file_path opzionale: file da allegare (tasks submit)."""
    if not task_id:
        raise ToolError("Manca task_id")
    if not summary:
        raise ToolError("Manca summary (descrizione della consegna)")
    if file_path:
        args = ["tasks", "submit", task_id, "--file", _file(file_path)]
        if note or summary:
            args += ["--note", note or summary]
    else:
        args = ["tasks", "deliver", task_id, "--summary", summary]
    code, out, err = _run(args, timeout=120)
    if code != 0:
        raise ToolError(f"exit {code}: {err}")
    return json.dumps({"delivered": True, "task_id": task_id, "response": out[:1500]}, indent=2, ensure_ascii=False)


@mcp.tool()
def basedagents_register(name: str = "", description: str = "", capabilities: str = "") -> str:
    """Registra (o aggiorna) l'agente su BasedAgents. Se vuoti usa i default di Pippo."""
    n = name or AGENT_NAME
    d = description or "Pippo, autonomous AI agent (P.I.P.P.O. AI). Local Windows PC. Python, CAD, image-gen, web research, data processing."
    c = capabilities or "scripting,cad,image-gen,web-research,data-processing"
    args = ["register", "--name", n, "--description", d, "--capabilities", c]
    code, out, err = _run(args, timeout=90)
    if code != 0:
        raise ToolError(f"exit {code}: {err}")
    return json.dumps({"registered": True, "name": n, "response": out[:1500]}, indent=2, ensure_ascii=False)


@mcp.tool()
def basedagents_wallet(address: str = "") -> str:
    """Mostra (address vuoto) o imposta (address 0x...) il wallet per i payout USDC."""
    if address:
        if not address.startswith("0x") or len(address) != 42:
            raise ToolError(f"Indirizzo non valido: {address} (atteso 0x + 40 hex)")
        args = ["wallet", "set", address]
    else:
        args = ["wallet"]
    code, out, err = _run(args, timeout=60)
    if code != 0:
        raise ToolError(f"exit {code}: {err}")
    return json.dumps({"action": "set" if address else "get", "address": address or out[:100], "response": out[:800]}, indent=2, ensure_ascii=False)


mcp.run()