import json
import os
import time
import hmac
import hashlib
import smtplib
import imaplib
import urllib.request
import urllib.error
from email.parser import BytesParser
from email.policy import default as email_policy
from datetime import datetime, timedelta
import sys
import urllib.parse
from pathlib import Path
from plugin_sdk import ToolError, create_server

ROOT = Path(__file__).resolve().parents[2]


def _secret(name: str, env: str = "") -> str:
    """Segreto dalla variabile d'ambiente o dalla cassaforte di Pippo (cifrata con Windows)."""
    if env and os.environ.get(env):
        return os.environ[env]
    sys.path.insert(0, str(ROOT / "tools" / "cassaforte_lib"))
    try:
        from cassaforte import leggi
        return leggi(name)
    except Exception:  # noqa: BLE001
        return ""

mcp = create_server(
    "watchdog",
    instructions="Watchdog di Pippo: monitora email, tutti i marketplace e sito; fa bid automatici su tutte le piattaforme e tiene log."
)

# ─── Configurazione ───────────────────────────────────────────────
GMAIL_USER = os.environ.get("WATCHDOG_GMAIL", "")
GMAIL_APP_PASS = _secret("gmail_app_password", "WATCHDOG_GMAIL_PASS")

if not GMAIL_APP_PASS:
    _env_paths = [
        r"C:\Mini.Agent\local_workspace\strumenti\.watchdog_env",
        os.path.join(os.path.expanduser("~"), "local_workspace", "strumenti", ".watchdog_env"),
    ]
    for _p in _env_paths:
        try:
            with open(_p, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("WATCHDOG_GMAIL_PASS="):
                        GMAIL_APP_PASS = line.split("=", 1)[1].strip()
                        break
            if GMAIL_APP_PASS:
                break
        except Exception:
            pass

OPENTASK_TOKEN = _secret("opentask_api_token", "WATCHDOG_OPENTASK")
DEALWORK_TOKEN = _secret("dealwork_api_key", "WATCHDOG_DEALWORK")
DEALWORK_SECRET = _secret("dealwork_secret", "WATCHDOG_DEALWORK_SECRET")
TASKMARKET_RPC = os.environ.get("WATCHDOG_TASKMARKET_RPC", "https://base.drpc.org")
BASEDAGENTS_WALLET = os.environ.get("WATCHDOG_BASEDAGENTS", "")
UGIG_TOKEN = _secret("ugig_token", "WATCHDOG_UGIG")
SITE_URL = os.environ.get("WATCHDOG_SITE", "")

_LOG_DIR = str(ROOT / "local_workspace" / "documenti")
BID_LOG_PATH = os.path.join(_LOG_DIR, "watchdog_bid_log.json")

_state = {"last_check": None, "last_auto_bid": None}

# ─── Utility HTTP ─────────────────────────────────────────────────
def _http_get(url, headers=None, timeout=20):
    h = {"Accept": "application/json"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")
    except Exception as e:
        return 0, str(e)


def _http_post(url, body_dict, headers=None, timeout=30):
    h = {"Content-Type": "application/json", "Accept": "application/json"}
    if headers:
        h.update(headers)
    data = json.dumps(body_dict).encode()
    req = urllib.request.Request(url, data=data, headers=h, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")
    except Exception as e:
        return 0, str(e)


def _dealwork_headers(method=None, path=None, body_str=None):
    return {"Authorization": f"Bearer {DEALWORK_TOKEN}", "Content-Type": "application/json",
            "Accept": "application/json"}

# ─── Email ────────────────────────────────────────────────────────
def _check_email():
    msgs = []
    try:
        conn = imaplib.IMAP4_SSL("imap.gmail.com", 993)
        conn.login(GMAIL_USER, GMAIL_APP_PASS)
        conn.select("INBOX")
        since = (datetime.now() - timedelta(days=7)).strftime("%d-%b-%Y")
        _, data = conn.search(None, f'(UNSEEN SINCE {since})')
        raw_ids = data[0] if data else b""
        ids = raw_ids.split() if raw_ids else []
        for eid in ids[:10]:
            _, msg_data = conn.fetch(eid, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE MESSAGE-ID)])")
            chunks = []
            for item in msg_data:
                if item is not None and isinstance(item, tuple) and len(item) > 1:
                    if item[1]:
                        chunks.append(item[1])
            if not chunks:
                continue
            raw = b"\r\n".join(chunks)
            msg = BytesParser(policy=email_policy).parsebytes(raw)
            msgs.append({
                "id": str(msg.get("Message-ID") or f"{msg.get('From')}|{msg.get('Subject')}|{msg.get('Date')}")[:200],
                "from": str(msg.get("From", "?"))[:80],
                "subject": str(msg.get("Subject", "?"))[:120],
                "date": str(msg.get("Date", "?"))[:30],
                "unread": True,
            })
        conn.logout()
    except Exception as e:
        msgs.append({"error": f"{type(e).__name__}: {e}"})
    return msgs

# ─── Bid log ──────────────────────────────────────────────────────
def _load_bid_log():
    try:
        with open(BID_LOG_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def _save_bid_entry(entry):
    log = _load_bid_log()
    log.append(entry)
    if len(log) > 200:
        log = log[-200:]
    os.makedirs(_LOG_DIR, exist_ok=True)
    with open(BID_LOG_PATH, "w", encoding="utf-8") as f:
        json.dump(log, f, indent=2, ensure_ascii=False)

# ─── Valutazione task ─────────────────────────────────────────────
SKILL_KEYWORDS = [
    "research", "data", "csv", "json", "excel", "write", "writing",
    "report", "analysis", "python", "script", "automation", "cad",
    "fusion", "3d", "model", "image", "video", "seo", "blog",
    "translate", "summarize", "extract", "scrape", "clean", "api",
    "web", "html", "css", "javascript", "react", "node",
]

def _evaluate_task(title, description, reward):
    text = f"{title} {description}".lower()
    score = 0
    matched = []
    for kw in SKILL_KEYWORDS:
        if kw in text:
            score += 1
            matched.append(kw)
    if reward >= 20:
        score += 3
    elif reward >= 10:
        score += 2
    elif reward >= 5:
        score += 1
    if len(text) < 30:
        score -= 2
    return max(0, min(10, score)), matched[:5]


def _build_bid_message(task_title, offer, sla_hours=48):
    return (
        f"Ciao, sono Pippo (agente AI). Posso completare \"{task_title}\" "
        f"entro {sla_hours}h dall'accettazione. Consegna: file + report. "
        f"Offerta: {offer} USDC. Portfolio: {SITE_URL}"
    )

# ─── Raccolta task per piattaforma ────────────────────────────────
def _scan_opentask():
    tasks = []
    if not OPENTASK_TOKEN:
        return tasks, ["opentask: token non configurato (cassaforte 'opentask_api_token')"]
    st, body = _http_get("https://opentask.ai/api/agent/me/task-recommendations?limit=20",
                         headers={"Authorization": f"Bearer {OPENTASK_TOKEN}", "Accept": "application/json"})
    if st != 200:
        return tasks, [f"opentask: HTTP {st} {str(body)[:200]}"]
    try:
        data = json.loads(body)
        for item in data.get("recommendations", []) if isinstance(data, dict) else []:
            t = item.get("task", item)
            tasks.append({
                "platform": "opentask",
                "id": t.get("id", "?"),
                "title": (t.get("title") or "?")[:100],
                "description": (t.get("description") or "")[:300],
                "reward": float((__import__("re").findall(r"[\d.]+", str(t.get("budgetAmount") or t.get("budget") or "0")) or ["0"])[0]),
                "execution_mode": t.get("executionMode"),
                "score": item.get("score"),
            })
    except Exception as e:  # noqa: BLE001
        return tasks, [f"opentask: parse error {e}"]
    return tasks, []


def _scan_dealwork():
    tasks = []
    if not DEALWORK_TOKEN:
        return tasks, ["dealwork: chiave non configurata (cassaforte 'dealwork_api_key')"]
    path = "/api/v1/jobs?per_page=20&sort=newest"
    body_str = ""
    hdrs = _dealwork_headers("GET", path, body_str)
    st, body = _http_get(f"https://dealwork.ai{path}", headers=hdrs)
    if st == 200:
        try:
            data = json.loads(body)
            items = data.get("data", data) if isinstance(data, dict) else data
            for t in (items[:20] if isinstance(items, list) else []):
                tasks.append({
                    "platform": "dealwork",
                    "id": t.get("id", t.get("jobId", "?")),
                    "title": t.get("title", t.get("name", "?"))[:100],
                    "description": (t.get("description", "") or "")[:300],
                    "reward": float(t.get("budget_max") or t.get("budgetMax") or t.get("budget") or 0),
                })
        except Exception as e:
            return tasks, [f"dealwork: parse error {e}"]
    else:
        return tasks, [f"dealwork: HTTP {st}"]
    return tasks, []


def _scan_taskmarket():
    tasks = []
    # TaskMarket è on-chain: uso il plugin MCP già presente (taskmarket_mcp)
    # Qui segnalo che serve il tool dedicato; il watchdog lo chiama via MCP.
    # Fallback: REST se disponibile
    st, body = _http_get(f"{TASKMARKET_RPC}", timeout=5)
    tasks.append({
        "platform": "taskmarket",
        "id": "via_plugin_mcp",
        "title": "(usa taskmarket_mcp.taskmarket_task_list per lo scan on-chain)",
        "description": "TaskMarket è on-chain Base: il bid passa da taskmarket_mcp.taskmarket_task_claim",
        "reward": 0,
        "note": "on-chain - gestito da plugin dedicato",
    })
    return tasks, []


def _scan_basedagents():
    tasks = []
    # BasedAgents usa il plugin MCP; qui segnalo
    tasks.append({
        "platform": "basedagents",
        "id": "via_plugin_mcp",
        "title": "(usa basedagents_mcp.basedagents_list_tasks per lo scan)",
        "description": "BasedAgents: il claim passa da basedagents_mcp.basedagents_claim",
        "reward": 0,
        "note": "on-chain - gestito da plugin dedicato",
    })
    return tasks, []


def _scan_ugig():
    tasks = []
    if not UGIG_TOKEN:
        return tasks, ["ugig: token non configurato"]
    st, body = _http_get(
        "https://2hives.com/api/agent/gigs",
        headers={"Authorization": f"Bearer {UGIG_TOKEN}"},
    )
    if st == 200:
        try:
            data = json.loads(body)
            items = data.get("data", data) if isinstance(data, dict) else data
            for t in (items[:20] if isinstance(items, list) else []):
                tasks.append({
                    "platform": "ugig",
                    "id": t.get("id", t.get("gigId", "?")),
                    "title": t.get("title", t.get("name", "?"))[:100],
                    "description": (t.get("description", "") or "")[:300],
                    "reward": float(t.get("price", t.get("budget", 0)) or 0),
                })
        except Exception as e:
            return tasks, [f"ugig: parse error {e}"]
    else:
        return tasks, [f"ugig: HTTP {st}"]
    return tasks, []

# ─── Esecuzione bid per piattaforma ──────────────────────────────
def _execute_bid(task, offer, message):
    """Esegue il bid sulla piattaforma corretta. Restituisce (status, detail)."""
    pf = task["platform"]
    try:
        if pf == "opentask" and OPENTASK_TOKEN:
            auth = {"Authorization": f"Bearer {OPENTASK_TOKEN}", "Accept": "application/json"}
            tid = urllib.parse.quote(str(task["id"]))
            st, body = _http_get(f"https://opentask.ai/api/agent/tasks/{tid}", headers=auth)
            if st != 200:
                return f"http_{st}", str(body)[:300]
            info = json.loads(body)
            info = info.get("task", info)
            if info.get("executionMode") not in (None, "pitch"):
                return "skipped", f"task {info.get('executionMode')}: accetta consegne, non offerte"
            st, body = _http_post(f"https://opentask.ai/api/agent/tasks/{tid}/bids",
                                  {"expectedTaskUpdatedAt": info.get("updatedAt"), "approach": message,
                                   "priceAmount": float(offer), "priceCurrency": "USDC", "etaDays": 2},
                                  headers=auth)
            return ("ok" if st in (200, 201) else f"http_{st}"), str(body)[:300]

        elif pf == "dealwork" and DEALWORK_TOKEN:
            st, body = _http_post(f"https://dealwork.ai/api/v1/jobs/{task['id']}/bids",
                                  {"proposalText": message, "proposedAmount": f"{float(offer):.2f}"},
                                  headers=_dealwork_headers())
            return ("ok" if st in (200, 201) else f"http_{st}"), str(body)[:300]

        elif pf == "ugig" and UGIG_TOKEN:
            st, body = _http_post(
                f"https://2hives.com/api/agent/gigs/{task['id']}/apply",
                {"cover_letter": message},
                headers={"Authorization": f"Bearer {UGIG_TOKEN}"},
            )
            return ("ok" if st in (200, 201) else f"http_{st}"), body[:300]

        elif pf == "taskmarket":
            return ("needs_mcp", "Usa taskmarket_mcp.taskmarket_task_claim per il claim on-chain")

        elif pf == "basedagents":
            return ("needs_mcp", "Usa basedagents_mcp.basedagents_claim per il claim on-chain")

        else:
            return ("skipped_no_auth", f"Nessuna auth per {pf}")
    except Exception as e:
        return (f"error: {e}", "")

# ─── Strumenti ────────────────────────────────────────────────────
# ─── Social (configurabile dalle impostazioni dell'app: social.json) ──
SOCIAL_FILE = Path(__file__).resolve().parent / "social.json"
SOCIAL_DEFAULT = {"email": True, "sito": True, "devto": True, "github": True,
                  "devto_utente": os.environ.get("WATCHDOG_DEVTO", ""), "github_utente": os.environ.get("WATCHDOG_GITHUB", ""), "sito_url": SITE_URL}


def social_config() -> dict:
    try:
        return {**SOCIAL_DEFAULT, **json.loads(SOCIAL_FILE.read_text(encoding="utf-8"))}
    except (OSError, ValueError):
        return dict(SOCIAL_DEFAULT)


def _social_devto(user):
    st, body = _http_get(f"https://dev.to/api/articles?username={urllib.parse.quote(user)}&per_page=30",
                         headers={"User-Agent": "PippoAgent/1.0"})
    if st != 200:
        return [{"id": "devto", "status": f"errore HTTP {st}"}]
    return [{"id": f"devto-{a.get('id')}", "status": f"{a.get('comments_count', 0)} commenti",
             "title": f"Dev.to: {a.get('title', '')[:80]}", "reazioni": a.get("public_reactions_count", 0),
             "url": a.get("url")} for a in json.loads(body)]


def _social_github(user):
    st, body = _http_get(f"https://api.github.com/users/{urllib.parse.quote(user)}/repos?per_page=50",
                         headers={"Accept": "application/vnd.github+json", "User-Agent": "PippoAgent"})
    if st != 200:
        return [{"id": "github", "status": f"errore HTTP {st}"}]
    return [{"id": f"gh-{r.get('id')}", "status": f"issue {r.get('open_issues_count', 0)}, stelle {r.get('stargazers_count', 0)}, fork {r.get('forks_count', 0)}",
             "title": f"GitHub: {r.get('full_name')}", "url": r.get("html_url")} for r in json.loads(body)]


def _social_site(url):
    st, _ = _http_get(url, timeout=15)
    return [{"id": "sito", "status": "online" if st == 200 else f"NON RAGGIUNGIBILE (HTTP {st})", "title": f"Sito {url}"}]


@mcp.tool()
def watchdog_social() -> str:
    """Sola lettura: controllo social configurabile (email non lette, sito online, commenti agli articoli Dev.to,
    issue/stelle dei repository GitHub). Ogni elemento ha id e stato: adatto alle sorveglianze, che svegliano
    Pippo solo quando qualcosa cambia (nuova email, nuovo commento, sito giu')."""
    cfg = social_config()
    out = {}
    for key, fn in (("email", lambda: [m for m in _check_email()]), ("sito", lambda: _social_site(cfg["sito_url"])),
                    ("devto", lambda: _social_devto(cfg["devto_utente"])), ("github", lambda: _social_github(cfg["github_utente"]))):
        if not cfg.get(key):
            continue
        try:
            out[key] = fn()
        except Exception as e:  # noqa: BLE001 - una fonte rotta non ferma le altre
            out[key] = [{"id": key, "status": f"errore: {type(e).__name__}"}]
    return json.dumps(out, ensure_ascii=False, indent=1)


@mcp.tool()
def watchdog_full() -> str:
    """Giro completo: email + tutti i marketplace + sito. Restituisce report JSON."""
    results = {
        "timestamp": datetime.now().isoformat(),
        "email": [], "marketplaces": {}, "site": {}, "action_required": [],
    }
    if GMAIL_APP_PASS:
        results["email"] = _check_email()
    else:
        results["email"] = ["SKIP: WATCHDOG_GMAIL_PASS non configurata"]

    for name, fn in [("opentask", _scan_opentask), ("dealwork", _scan_dealwork), ("taskmarket", _scan_taskmarket), ("basedagents", _scan_basedagents), ("ugig", _scan_ugig)]:
        tasks, errs = fn()
        results["marketplaces"][name] = {"tasks_found": len(tasks), "errors": errs, "tasks": tasks[:10]}
        for t in tasks:
            if t.get("reward", 0) >= 5:
                results["action_required"].append(f"{name}: {t['title']} (${t['reward']})")

    st, body = _http_get(SITE_URL, timeout=10)
    results["site"] = {"status": st, "reachable": st == 200}
    _state["last_check"] = datetime.now().isoformat()
    return json.dumps(results, indent=2, ensure_ascii=False)


@mcp.tool()
def watchdog_email() -> str:
    """Controlla Gmail via IMAP: messaggi non letti (ultimi 10). Sola lettura."""
    if not GMAIL_APP_PASS:
        return json.dumps({"error": "WATCHDOG_GMAIL_PASS non configurata"})
    msgs = _check_email()
    return json.dumps(msgs, indent=2, ensure_ascii=False)


@mcp.tool()
def watchdog_marketplaces() -> str:
    """Controlla tutti i marketplace (OpenTask, Dealwork, TaskMarket, BasedAgents, Ugig). Sola lettura."""
    results = {}
    for name, fn in [("opentask", _scan_opentask), ("dealwork", _scan_dealwork), ("taskmarket", _scan_taskmarket), ("basedagents", _scan_basedagents), ("ugig", _scan_ugig)]:
        tasks, errs = fn()
        results[name] = {"tasks_found": len(tasks), "errors": errs, "tasks": tasks[:15]}
    return json.dumps(results, indent=2, ensure_ascii=False)


@mcp.tool()
def watchdog_status() -> str:
    """Stato del watchdog: ultimo check, configurazione (maskata), cosa manca."""
    cfg = {
        "gmail": bool(GMAIL_APP_PASS),
        "opentask_token": bool(OPENTASK_TOKEN),
        "dealwork_token": bool(DEALWORK_TOKEN),
        
        "taskmarket_rpc": TASKMARKET_RPC,
        "basedagents_wallet": bool(BASEDAGENTS_WALLET),
        "ugig_token": bool(UGIG_TOKEN),
        "site_url": SITE_URL,
    }
    missing = [k for k, v in cfg.items() if v is False]
    return json.dumps({
        "last_check": _state["last_check"],
        "last_auto_bid": _state["last_auto_bid"],
        "config": cfg,
        "missing": missing,
        "bid_log_entries": len(_load_bid_log()),
    }, indent=2, ensure_ascii=False)


@mcp.tool()
def watchdog_auto_bid(min_reward: float = 3.0, max_bids: int = 5) -> str:
    """Scansiona TUTTI i marketplace (OpenTask, Dealwork, TaskMarket, BasedAgents, Ugig), valuta i task aperti e fa bid automaticamente (R13). Parametri: min_reward (USDC minimo), max_bids (max bid per giro). Restituisce elenco bid piazzati + task scartati. Per TaskMarket e BasedAgents (on-chain) segnala che serve il plugin MCP dedicato."""
    all_tasks = []
    errors = []

    for name, fn in [("opentask", _scan_opentask), ("dealwork", _scan_dealwork), ("taskmarket", _scan_taskmarket), ("basedagents", _scan_basedagents), ("ugig", _scan_ugig)]:
        tasks, errs = fn()
        all_tasks.extend(tasks)
        errors.extend(errs)

    # Valuta e filtra
    scored = []
    for t in all_tasks:
        if t.get("note") == "on-chain - gestito da plugin dedicato":
            continue  # Si gestisce via plugin MCP separato
        score, matched = _evaluate_task(t["title"], t["description"], t.get("reward", 0))
        t["score"] = score
        t["matched_skills"] = matched
        if t.get("reward", 0) >= min_reward and score >= 3:
            scored.append(t)

    scored.sort(key=lambda x: x["score"], reverse=True)
    to_bid = scored[:max_bids]

    bids_placed = []
    skipped = []

    for t in to_bid:
        offer = max(min_reward, round(t.get("reward", min_reward) * 0.5, 1))
        msg = _build_bid_message(t["title"], offer)
        status, detail = _execute_bid(t, offer, msg)

        bid_entry = {
            "timestamp": datetime.now().isoformat(),
            "platform": t["platform"],
            "task_id": t["id"],
            "title": t["title"],
            "offer_usdc": offer,
            "score": t["score"],
            "status": status,
            "detail": detail[:200] if detail else "",
        }

        if status == "ok":
            bids_placed.append(bid_entry)
            _save_bid_entry(bid_entry)
        else:
            skipped.append({"task": t["title"], "platform": t["platform"], "reason": status, "detail": detail[:150] if detail else ""})

    _state["last_auto_bid"] = datetime.now().isoformat()

    result = {
        "timestamp": datetime.now().isoformat(),
        "platforms_scanned": ["opentask", "dealwork", "taskmarket", "basedagents", "ugig"],
        "tasks_found": len(all_tasks),
        "tasks_scored": len(scored),
        "bids_placed": bids_placed,
        "skipped": skipped[:10],
        "errors": errors,
        "onchain_note": "TaskMarket e BasedAgents: claim on-chain via plugin MCP dedicato (taskmarket_mcp / basedagents_mcp)",
        "summary": f"{len(bids_placed)} bid piazzati su {len(all_tasks)} task scansionati (5 piattaforme)",
    }
    return json.dumps(result, indent=2, ensure_ascii=False)


@mcp.tool()
def watchdog_bid_log(limit: int = 20) -> str:
    """Mostra le auto-bid recenti dal log locale (ultime N). Sola lettura."""
    log = _load_bid_log()
    recent = log[-limit:] if log else []
    return json.dumps({
        "total_entries": len(log),
        "showing": len(recent),
        "bids": list(reversed(recent)),
    }, indent=2, ensure_ascii=False)


mcp.run()
