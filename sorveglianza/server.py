"""Plugin sorveglianza: controlli che svegliano Pippo solo quando c'e' qualcosa di nuovo + punto della situazione.

Il motore nativo dell'app (scheduler, core/watchers.py) esegue il controllo di sola lettura e decide se svegliare
Pippo; questo plugin:
  - crea, modifica, accende/spegne ed elimina le sorveglianze (salvate tra le attivita' programmate);
  - riceve l'esito di OGNI controllo (sorveglianza_registra, chiamato dallo scheduler) e aggiorna un unico file
    condiviso con il punto della situazione: data/sorveglianze/RECAP.md;
  - collega il recap ai progetti: nei progetti collegati Pippo lo trova sempre aggiornato nel contesto.
"""
from plugin_sdk import ToolError, create_server
import json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from core.scheduler import TaskStore  # noqa: E402

DATA = ROOT / "data"
STATE = DATA / "sorveglianze" / "stato.json"
RECAP = DATA / "sorveglianze" / "RECAP.md"
HISTORY = 12  # novita' ricordate per sorveglianza

mcp = create_server("sorveglianza", instructions="Sorveglianze: controlli che ti svegliano solo sulle novita' e un "
                                                 "recap condiviso (punto della situazione). Leggi GUIDA.md.")


def _store() -> TaskStore:
    return TaskStore(DATA / "attivita.json")


def _watches() -> list[dict]:
    return [t for t in _store().list() if t.get("sorveglianza")]


def _find(title: str) -> dict:
    key = " ".join(str(title or "").split()).lower()
    task = next((t for t in _watches() if t["title"].lower() == key), None)
    if task is None:
        raise ToolError(f"Nessuna sorveglianza '{title}'. Sorveglianze: {', '.join(t['title'] for t in _watches()) or 'nessuna'}.")
    return task


def _state() -> dict:
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _when(ts) -> str:
    return time.strftime("%d/%m %H:%M", time.localtime(ts)) if ts else "-"


def _write_recap(state: dict) -> str:
    """Un solo file con il punto della situazione di tutte le sorveglianze (riscritto a ogni controllo)."""
    lines = ["# Punto della situazione - sorveglianze", "",
             f"Aggiornato: {_when(time.time())}. Generato dal plugin sorveglianza a ogni controllo: non modificarlo a mano.", ""]
    for task in _watches():
        w = task["sorveglianza"]
        s = state.get(task["title"], {})
        lines += [f"## {task['title']} {'(accesa)' if task['enabled'] else '(spenta)'}",
                  f"- Controllo: `{w['strumento']}` · ultimo {_when(w.get('ultimo_controllo'))} · ora ogni {w.get('minuti_attuali')} min "
                  f"({w.get('minuti_min')}-{w.get('minuti_max')})",
                  f"- Esito: {task.get('last_status') or '-'}"]
        items = s.get("elementi") or w.get("ultimi_elementi") or []
        if items:
            lines.append(f"- Situazione attuale ({len(items)} elementi): " + "; ".join(str(i)[:90] for i in items[:12])
                         + (" ..." if len(items) > 12 else ""))
        for event in (s.get("storia") or [])[-5:][::-1]:
            lines.append(f"  - {_when(event['quando'])}: {event['testo'][:200]}")
        lines.append("")
    text = "\n".join(lines)
    RECAP.parent.mkdir(parents=True, exist_ok=True)
    RECAP.write_text(text, encoding="utf-8")
    return text


@mcp.tool()
def sorveglianza_elenco() -> str:
    """Sola lettura: le sorveglianze con strumento, intervallo attuale e ultimo esito."""
    rows = [f"- {t['title']}: {t['sorveglianza']['strumento']} ogni {t['sorveglianza'].get('minuti_attuali')} min "
            f"({t['sorveglianza']['minuti_min']}-{t['sorveglianza']['minuti_max']}), {'accesa' if t['enabled'] else 'spenta'}, "
            f"ultimo esito: {t.get('last_status') or '-'}" for t in _watches()]
    return "\n".join(rows) or "Nessuna sorveglianza."


@mcp.tool()
def sorveglianza_recap() -> str:
    """Sola lettura: il punto della situazione di tutte le sorveglianze (file data/sorveglianze/RECAP.md)."""
    return RECAP.read_text(encoding="utf-8") if RECAP.exists() else _write_recap(_state())


@mcp.tool()
def sorveglianza_crea(titolo: str, strumento: str, richiesta: str, argomenti: dict | None = None,
                      minuti_min: int = 15, minuti_max: int = 360) -> str:
    """Crea una sorveglianza: lo scheduler chiama da solo lo strumento di SOLA LETTURA indicato (nome completo, es.
    opentask_mcp.opentask_poll), confronta id e stati con quelli gia' visti e ti sveglia con 'richiesta' + l'elenco
    delle novita' solo quando ce ne sono; se non succede nulla l'intervallo raddoppia fino a minuti_max."""
    if any(t["title"].lower() == titolo.lower() for t in _watches()):
        raise ToolError(f"Esiste gia' '{titolo}': usa sorveglianza_modifica.")
    try:
        task = _store().create(titolo, richiesta, {}, True, {"strumento": strumento, "argomenti": argomenti or {},
                                                            "minuti_min": minuti_min, "minuti_max": minuti_max})
    except ValueError as exc:
        raise ToolError(str(exc))
    _write_recap(_state())
    return f"Sorveglianza '{task['title']}' creata e accesa: il primo controllo impara lo stato, poi ti sveglia solo sulle novita'."


@mcp.tool()
def sorveglianza_modifica(titolo: str, richiesta: str = "", strumento: str = "", minuti_min: int = 0, minuti_max: int = 0) -> str:
    """Modifica una sorveglianza (solo i campi indicati)."""
    task = _find(titolo)
    watch = {k: v for k, v in (("strumento", strumento), ("minuti_min", minuti_min), ("minuti_max", minuti_max)) if v}
    _store().update(task["id"], prompt=richiesta or None, sorveglianza=watch or None)
    return f"Sorveglianza '{task['title']}' aggiornata."


@mcp.tool()
def sorveglianza_accendi(titolo: str, accesa: bool = True) -> str:
    """Accende o spegne una sorveglianza."""
    task = _find(titolo)
    _store().update(task["id"], enabled=accesa)
    _write_recap(_state())
    return f"Sorveglianza '{task['title']}' {'accesa' if accesa else 'spenta'}."


@mcp.tool()
def sorveglianza_elimina(titolo: str) -> str:
    """Elimina una sorveglianza."""
    task = _find(titolo)
    _store().delete(task["id"])
    _write_recap(_state())
    return f"Sorveglianza '{task['title']}' eliminata."


@mcp.tool()
def sorveglianza_registra(titolo: str, stato: str, novita: list | None = None, elementi: list | None = None) -> str:
    """Uso interno dello scheduler: registra l'esito di un controllo e riscrive il recap condiviso."""
    state = _state()
    entry = state.setdefault(titolo, {"storia": []})
    entry["elementi"] = [str(i)[:200] for i in (elementi or [])][:40]
    entry["ultimo"] = time.time()
    if novita:
        entry["storia"] = (entry.get("storia", []) + [{"quando": time.time(), "testo": f"{len(novita)} novita': "
                                                        + "; ".join(str(n)[:80] for n in novita[:6])}])[-HISTORY:]
    elif stato.startswith("controllo non riuscito"):
        entry["storia"] = (entry.get("storia", []) + [{"quando": time.time(), "testo": stato}])[-HISTORY:]
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    _write_recap(state)
    return "ok"


@mcp.tool()
def sorveglianza_progetto(progetto: str, collega: bool = True) -> str:
    """Collega (o scollega) il recap delle sorveglianze a un progetto (nome o id): quando lavori in quel progetto
    trovi sempre il punto della situazione aggiornato nel contesto."""
    for folder in (DATA / "projects").iterdir():
        meta = folder / "project.json"
        if not meta.is_file():
            continue
        project = json.loads(meta.read_text(encoding="utf-8"))
        if progetto in (folder.name, project.get("id")) or str(project.get("name", "")).lower() == progetto.lower():
            project["recap_sorveglianze"] = bool(collega)
            meta.write_text(json.dumps(project, ensure_ascii=False, indent=1), encoding="utf-8")
            return f"Recap delle sorveglianze {'collegato al' if collega else 'scollegato dal'} progetto '{project.get('name')}'."
    raise ToolError(f"Progetto '{progetto}' non trovato.")


if __name__ == "__main__":
    mcp.run()
