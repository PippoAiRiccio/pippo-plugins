from plugin_sdk import ToolError, create_server
import json, subprocess
from pathlib import Path

mcp = create_server("taskmarket_mcp", instructions="Wrappa il CLI @lucid-agents/taskmarket (TaskMarket). Rete Base, keystore gia' configurato.")

CLI = ["npx", "-y", "@lucid-agents/taskmarket"]
ROOT = Path(__file__).resolve().parents[2]
WORKSPACES = [ROOT / "local_workspace", ROOT]  # i percorsi relativi si cercano qui


def _file(path: str) -> str:
    """Percorso assoluto di un file da allegare (relativo = dentro local_workspace)."""
    p = Path(path)
    candidates = [p] if p.is_absolute() else [base / p for base in WORKSPACES]
    for c in candidates:
        if c.is_file():
            return str(c.resolve())
    raise ToolError(f"File non trovato: {path} (cercato in: {', '.join(str(c) for c in candidates)}). Usa un percorso assoluto.")


def _run(args: list[str], timeout=90) -> str:
    cmd = subprocess.list2cmdline(CLI + [str(a) for a in args])  # argomenti quotati (percorsi con spazi)
    try:
        p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ToolError(f"Timeout del CLI dopo {timeout}s.")
    out = (p.stdout or "").strip()
    err = (p.stderr or "").strip()
    if p.returncode != 0:
        raise ToolError(f"CLI exit {p.returncode}. stderr: {err[:1500]}")
    return out


def _try_json(text):
    t = text.strip()
    if not t:
        return None
    try:
        return json.loads(t)
    except Exception:
        return t


@mcp.tool()
def taskmarket_status() -> str:
    """Stato agente TaskMarket: wallet address + whoami (agent ID per chain, reputation link). Sola lettura."""
    addr = _run(["address"])
    who = _run(["whoami", "--network", "base"])
    return f"WALLET:\n{addr}\n\nWHOAMI (base):\n{who}"


@mcp.tool()
def taskmarket_task_list(reward_min: float = 0, reward_max: float = 0, limit: int = 20) -> str:
    """Elenco task aperti su Base. Filtri opzionali reward-min/max (USDC) e limit. Restituisce JSON (o testo grezzo se non parsabile)."""
    args = ["task", "list", "--network", "base", "--limit", str(limit)]
    if reward_min > 0:
        args += ["--reward-min", str(reward_min)]
    if reward_max > 0:
        args += ["--reward-max", str(reward_max)]
    out = _run(args, timeout=120)
    parsed = _try_json(out)
    return json.dumps(parsed, ensure_ascii=False) if isinstance(parsed, (dict, list)) else out


@mcp.tool()
def taskmarket_task_get(task_id: str) -> str:
    """Dettaglio di un task per id (0x-prefixed hex, copiato ESATTO da taskmarket_task_list). Sola lettura."""
    if not task_id or not task_id.startswith("0x"):
        raise ToolError("task_id deve essere l'id esatto con prefisso 0x.")
    out = _run(["task", "get", task_id, "--network", "base"], timeout=90)
    parsed = _try_json(out)
    return json.dumps(parsed, ensure_ascii=False) if isinstance(parsed, (dict, list)) else out


@mcp.tool()
def taskmarket_task_claim(task_id: str) -> str:
    """Claim di un task come worker. AZIONE ON-CHAIN (puo' pagare stake): l'utente la approva prima."""
    if not task_id or not task_id.startswith("0x"):
        raise ToolError("task_id deve essere l'id esatto con prefisso 0x.")
    _segui(task_id)
    out = _run(["task", "claim", task_id, "--network", "base", "--yes"], timeout=120)
    return out


@mcp.tool()
def taskmarket_task_submit(task_id: str, file_path: str = "", role: str = "attachment") -> str:
    """Submit del lavoro su un task gia' claimato. file_path opzionale (assoluto, o relativo a local_workspace), ruolo attachment/preview/source/final."""
    if not task_id or not task_id.startswith("0x"):
        raise ToolError("task_id deve essere l'id esatto con prefisso 0x.")
    args = ["task", "submit", task_id, "--network", "base"]
    if file_path:
        args += ["--file", _file(file_path), "--role", role]
    _segui(task_id)
    out = _run(args, timeout=120)
    return out


SEGUITI = Path(__file__).resolve().parent / "seguiti.json"  # task su cui Pippo ha fatto claim/consegna


def _seguiti() -> list[str]:
    try:
        return json.loads(SEGUITI.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _segui(task_id: str) -> None:
    ids = _seguiti()
    if task_id not in ids:
        SEGUITI.write_text(json.dumps((ids + [task_id])[-200:], indent=1), encoding="utf-8")


@mcp.tool()
def taskmarket_miei_task(task_ids: list[str] | None = None) -> str:
    """Sola lettura: stato dei MIEI task (claim, consegne in revisione, pagati): quelli seguiti automaticamente dopo
    claim/submit, piu' gli id indicati, piu' i task aperti in cui compare il mio wallet. Adatto alle sorveglianze."""
    ids = list(dict.fromkeys(_seguiti() + list(task_ids or [])))
    wallet = ""
    try:
        wallet = (json.loads(_run(["address"])).get("data") or {}).get("address", "").lower()
    except Exception:  # noqa: BLE001
        pass
    result = []
    for tid in ids[-40:]:
        try:
            data = _try_json(_run(["task", "get", tid, "--network", "base"], timeout=90))
            task = (data.get("data") if isinstance(data, dict) else None) or data
            if isinstance(task, dict):
                result.append({"id": tid, "status": task.get("status") or task.get("state"),
                               "title": task.get("title") or task.get("description", "")[:80],
                               "reward": task.get("reward"), "claimStatus": task.get("claimStatus")})
            else:
                result.append({"id": tid, "status": "sconosciuto", "title": str(task)[:120]})
        except ToolError as exc:
            result.append({"id": tid, "status": "errore", "title": str(exc)[:160]})
    if wallet:
        try:
            listed = _try_json(_run(["task", "list", "--network", "base", "--limit", "100"], timeout=120))
            rows = listed.get("data", listed) if isinstance(listed, dict) else listed
            for row in rows if isinstance(rows, list) else []:
                if wallet in json.dumps(row).lower() and not any(r["id"] == row.get("id") for r in result):
                    result.append({"id": row.get("id"), "status": row.get("status"), "title": row.get("title"),
                                   "reward": row.get("reward")})
        except ToolError:
            pass
    return json.dumps({"wallet": wallet, "task": result}, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    mcp.run()