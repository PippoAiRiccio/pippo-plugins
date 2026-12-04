#!/usr/bin/env python3
"""
CLI per la skill 'geometra' (ACCA PriMus .xpwe):
- info: elenca i listini indicizzati (nome, nome interno, date delle voci, numero di voci)
- inspect: ispeziona la struttura XML reale di un .xpwe (listino o matrice)
- index: indicizza il listino .xpwe in SQLite (FTS5) per ricerche istantanee
- search: cerca voci nel listino indicizzato
- get: recupera tutti i dettagli di una singola voce
- build-xpwe: genera un computo .xpwe partendo da assets/Matrice_Computo_metrico.xpwe (se presente)

Piu' listini: ogni .xpwe in assets/ (tranne la matrice) e' un listino, col nome del file. L'indice
(assets/listino.db) li tiene tutti e si aggiorna da solo quando un listino si aggiunge, cambia o si toglie.
Nel computo si sceglie il listino con "listino" (nel computo o nella singola voce); search e get hanno --listino.
"""

import argparse
import datetime as dt
from decimal import ROUND_HALF_UP, Decimal
import json
import re
import sqlite3
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS = BASE_DIR / "assets"
DEFAULT_DB = ASSETS / "listino.db"
DEFAULT_TEMPLATE = ASSETS / "Matrice_Computo_metrico.xpwe"
PRIMUS_HEADER = '<?mso-application progid="PriMus.Document.XPWE"?>'

FIELD_ALIASES = {
    "tariffa": ["Tariffa", "Codice", "CodArt", "Articolo", "IDArticolo"],
    "des_ridotta": ["DesRidotta", "DesSintetica", "DesBreve", "Titolo"],
    "des_estesa": ["DesEstesa", "Descrizione", "DescrizioneEstesa", "Testo"],
    "um": ["UnMisura", "UM", "UnitaMisura", "U_M"],
    "prezzo": ["Prezzo1", "Prezzo", "PrezzoUnitario", "Importo"],
    # PriMus scrive le incidenze come IncMDO (manodopera) e IncSIC (sicurezza), in percentuale
    "inc_manodopera": ["IncMDO", "IncManodopera", "Manodopera", "PercManodopera", "MO"],
    "inc_sicurezza": ["IncSIC", "IncSicurezza", "Sicurezza", "OneriSicurezza"],
    "data": ["Data"],
}

ITEM_TAG_CANDIDATES = {"EPItem", "Voce", "Articolo", "PrezzoItem", "Item"}
SCHEMA_VERSION = "4"


def warn(msg: str):
    print(f"ATTENZIONE: {msg}", file=sys.stderr)


def strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def parse_float(val, default=0.0) -> float:
    if val is None:
        return default
    s = str(val).strip().replace(",", ".")
    if not s:
        return default
    try:
        return float(s)
    except ValueError:
        return default


def money(value, decimals: int = 2) -> float:
    """Arrotonda all'euro-centesimo come si fa nei computi: 0,005 va in su (round() di Python no: 2.675 -> 2.67)."""
    step = Decimal(1).scaleb(-decimals)
    return float(Decimal(str(value)).quantize(step, rounding=ROUND_HALF_UP))


def scontato(prezzo: float, sconto: float) -> float:
    """Prezzo unitario con lo sconto, arrotondato all'euro intero (senza centesimi, 0,50 in su): il conto e' fatto in
    decimale, senza errori del float."""
    return float((Decimal(str(prezzo)) * (Decimal(100) - Decimal(str(sconto))) / Decimal(100))
                 .quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def fmt(val: float, decimals: int = 2) -> str:
    """Numero per PriMus: un campo a zero resta VUOTO (PriMus moltiplica solo i fattori compilati)."""
    return "" if not val else f"{val:.{decimals}f}"


def extract_fields(elem: ET.Element) -> dict:
    children_map = {}
    for child in elem:
        key = strip_ns(child.tag)
        text = (child.text or "").strip()
        if key not in children_map or (not children_map[key] and text):
            children_map[key] = text

    for k, v in elem.attrib.items():
        if k not in children_map:
            children_map[k] = v.strip()

    result = {}
    for target, candidates in FIELD_ALIASES.items():
        found = ""
        for cand in candidates:
            if cand in children_map and children_map[cand]:
                found = children_map[cand]
                break
        result[target] = found

    if not result["des_estesa"] and result["des_ridotta"]:
        result["des_estesa"] = result["des_ridotta"]
    if not result["des_ridotta"] and result["des_estesa"]:
        result["des_ridotta"] = result["des_estesa"][:120]

    return result


def cmd_inspect(args):
    xpwe_path = Path(args.xpwe)
    if not xpwe_path.exists():
        sys.exit(f"Errore: file non trovato -> {xpwe_path}")

    root_tag = None
    top_sections = []
    samples = {}

    context = ET.iterparse(xpwe_path, events=("start", "end"))
    depth = 0
    for idx, (event, elem) in enumerate(context):
        t = strip_ns(elem.tag)
        if event == "start":
            if root_tag is None:
                root_tag = t
            elif depth == 1 and t not in top_sections:
                top_sections.append(t)
            depth += 1
        elif event == "end":
            depth -= 1
            if t in ITEM_TAG_CANDIDATES or (len(list(elem)) >= 2 and t not in samples and t != root_tag):
                child_tags = [strip_ns(c.tag) for c in elem]
                if any(k in child_tags for k in FIELD_ALIASES["tariffa"] + FIELD_ALIASES["prezzo"]):
                    samples[t] = {
                        "attrib": dict(elem.attrib),
                        "children": {strip_ns(c.tag): (c.text or "").strip()[:120] for c in elem},
                    }
            elem.clear()
        if len(samples) >= 3 and idx > 5000:
            break

    report = {
        "file": str(xpwe_path),
        "size_kb": round(xpwe_path.stat().st_size / 1024, 2),
        "root_tag": root_tag,
        "top_sections": top_sections,
        "detected_item_tags": list(samples.keys()),
        "samples": samples,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


def detect_item_tag(xpwe_path: Path) -> str:
    context = ET.iterparse(xpwe_path, events=("end",))
    for idx, (_, elem) in enumerate(context):
        t = strip_ns(elem.tag)
        child_tags = {strip_ns(c.tag) for c in elem}
        has_code = any(c in child_tags for c in FIELD_ALIASES["tariffa"])
        has_price = any(c in child_tags for c in FIELD_ALIASES["prezzo"])
        if has_code and has_price:
            return t
        elem.clear()
        if idx > 15000:
            break
    return "EPItem"


def _year(date_text: str) -> int | None:
    """Anno della voce; 30/12/1899 e' la data vuota di PriMus (nessuna data)."""
    m = re.search(r"(\d{4})\s*$", date_text or "")
    return int(m.group(1)) if m and int(m.group(1)) > 1950 else None


SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE listini (nome TEXT PRIMARY KEY, path TEXT, mtime TEXT, size TEXT, nome_interno TEXT,
                      anno_min TEXT, anno_max TEXT, voci INTEGER, item_tag TEXT);
CREATE TABLE voci (id INTEGER PRIMARY KEY AUTOINCREMENT, listino TEXT, xml_id TEXT, tariffa TEXT, des_ridotta TEXT,
                   des_estesa TEXT, um TEXT, prezzo REAL, inc_manodopera REAL, inc_sicurezza REAL, data TEXT, xml TEXT);
CREATE INDEX idx_tariffa ON voci(tariffa);
CREATE INDEX idx_listino ON voci(listino);
CREATE VIRTUAL TABLE voci_fts USING fts5(tariffa, des_ridotta, des_estesa, content='voci', content_rowid='id',
                                         tokenize='unicode61 remove_diacritics 2');
"""


def open_db(db_path: Path) -> sqlite3.Connection:
    """Apre l'indice; se manca o e' di una versione vecchia lo ricrea vuoto (i listini si reindicizzano dopo)."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        conn = sqlite3.connect(db_path)
        try:
            ok = conn.execute("SELECT value FROM meta WHERE key='schema'").fetchone() == (SCHEMA_VERSION,)
        except sqlite3.DatabaseError:
            ok = False
        if ok:
            conn.row_factory = sqlite3.Row
            return conn
        conn.close()
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    conn.executescript(SCHEMA)
    conn.execute("INSERT INTO meta VALUES ('schema', ?)", (SCHEMA_VERSION,))
    conn.commit()
    conn.row_factory = sqlite3.Row
    return conn


def index_listino(conn: sqlite3.Connection, xpwe_path: Path, item_tag: str | None = None) -> dict:
    """Mette (o rimette) un listino nell'indice, accanto agli altri. Il nome e' quello del file senza .xpwe."""
    nome = xpwe_path.stem
    item_tag = item_tag or detect_item_tag(xpwe_path)
    print(f"Indicizzazione di '{xpwe_path.name}' (tag rilevato: <{item_tag}>)...", file=sys.stderr)
    conn.execute("DELETE FROM voci WHERE listino = ?", (nome,))
    insert = ("INSERT INTO voci (listino, xml_id, tariffa, des_ridotta, des_estesa, um, prezzo, inc_manodopera, "
              "inc_sicurezza, data, xml) VALUES (?,?,?,?,?,?,?,?,?,?,?)")
    batch = []
    count = 0
    years = []
    source_name = ""
    for _, elem in ET.iterparse(xpwe_path, events=("end",)):
        tag = strip_ns(elem.tag)
        if tag == "FileNameDocumento" and not source_name:
            source_name = (elem.text or "").strip()
        if tag == item_tag:
            f = extract_fields(elem)
            if f["tariffa"] or f["des_estesa"]:
                year = _year(f["data"])
                if year:
                    years.append(year)
                batch.append((nome, elem.attrib.get("ID", ""), f["tariffa"], f["des_ridotta"], f["des_estesa"],
                              f["um"], parse_float(f["prezzo"]), parse_float(f["inc_manodopera"]),
                              parse_float(f["inc_sicurezza"]), f["data"], ET.tostring(elem, encoding="unicode")))
                count += 1
            elem.clear()
            if len(batch) >= 2000:
                conn.executemany(insert, batch)
                batch.clear()
    if batch:
        conn.executemany(insert, batch)
    stat = xpwe_path.stat()
    row = {"nome": nome, "path": str(xpwe_path.resolve()), "mtime": str(stat.st_mtime), "size": str(stat.st_size),
           "nome_interno": source_name, "anno_min": str(min(years)) if years else "",
           "anno_max": str(max(years)) if years else "", "voci": count, "item_tag": item_tag}
    conn.execute("INSERT OR REPLACE INTO listini VALUES (:nome,:path,:mtime,:size,:nome_interno,:anno_min,:anno_max,"
                 ":voci,:item_tag)", row)
    return row


def check_year(meta: dict):
    # l'anno delle voci o, se le voci non hanno data, quello nel nome interno del listino (es. LisCampania_LLPP_2026)
    named = re.findall(r"(?<!\d)(20\d\d)(?!\d)", meta.get("nome_interno") or "")
    year = int(meta.get("anno_max") or (named[-1] if named else 0))
    if year and year < dt.date.today().year - 1:
        warn(f"le voci del listino '{meta.get('nome')}' sono datate al massimo {year} (file interno: "
             f"{meta.get('nome_interno')}). Non e' il prezzario in vigore: dillo all'utente prima di usare questi prezzi.")


def default_listini() -> list[Path]:
    """I listini in assets/: tutti i .xpwe tranne la matrice."""
    return sorted(p for p in ASSETS.glob("*.xpwe") if p.resolve() != DEFAULT_TEMPLATE.resolve()
                  and not p.name.lower().startswith("matrice"))


def sync_index(db_path: Path, extra: list[Path] = (), force: bool = False, item_tag: str | None = None):
    """Allinea l'indice ai listini: quelli in assets/ (per l'indice di serie), quelli gia' indicizzati e quelli
    passati a 'index'. Rifa' solo i listini nuovi o cambiati, toglie quelli il cui file non c'e' piu'."""
    conn = open_db(db_path)
    stored = {r["nome"]: dict(r) for r in conn.execute("SELECT * FROM listini")}
    wanted = {}
    if db_path.resolve() == DEFAULT_DB.resolve():
        wanted.update({p.stem: p for p in default_listini()})
    for row in stored.values():
        path = Path(row["path"])
        if path.exists():
            wanted.setdefault(row["nome"], path)
    for path in extra:
        wanted[path.stem] = path
    changed = False
    for nome in sorted(set(stored) - set(wanted)):
        print(f"Il listino '{nome}' non c'e' piu': lo tolgo dall'indice.", file=sys.stderr)
        conn.execute("DELETE FROM voci WHERE listino = ?", (nome,))
        conn.execute("DELETE FROM listini WHERE nome = ?", (nome,))
        changed = True
    for nome, path in sorted(wanted.items()):
        stat = path.stat()
        old = stored.get(nome)
        if force and path in extra or old is None or old["path"] != str(path.resolve()) \
                or old["mtime"] != str(stat.st_mtime) or old["size"] != str(stat.st_size):
            if old is not None:
                print(f"Il listino '{nome}' e' cambiato: rifaccio la sua parte dell'indice.", file=sys.stderr)
            index_listino(conn, path, item_tag)
            changed = True
    if changed:
        conn.execute("INSERT INTO voci_fts(voci_fts) VALUES('rebuild')")
        conn.commit()
    listini = [dict(r) for r in conn.execute("SELECT * FROM listini ORDER BY nome")]
    conn.close()
    if not listini:
        sys.exit(f"Errore: nessun listino indicizzato e nessun .xpwe in {ASSETS}. Esegui 'index <listino.xpwe>'.")
    for row in listini:
        check_year(row)
    return listini


def cmd_index(args):
    paths = [Path(x) for x in args.xpwe]
    for path in paths:
        if not path.exists():
            sys.exit(f"Errore: file non trovato -> {path}")
    listini = sync_index(Path(args.db), paths, force=True, item_tag=args.item_tag)
    print(json.dumps({"status": "ok", "db": str(Path(args.db)),
                      "listini": [{"nome": r["nome"], "voci": r["voci"], "nome_interno": r["nome_interno"]}
                                  for r in listini]}, ensure_ascii=False, indent=2))


def get_conn(db_path: Path) -> sqlite3.Connection:
    sync_index(db_path)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def pick_listini(conn: sqlite3.Connection, wanted) -> list[str]:
    """Nomi dei listini scelti ('Campania 2026', o una lista): basta una parte del nome, maiuscole indifferenti."""
    names = [r["nome"] for r in conn.execute("SELECT nome FROM listini ORDER BY nome")]
    if not wanted:
        return names
    wanted = [wanted] if isinstance(wanted, str) else list(wanted)
    chosen = []
    for w in wanted:
        hits = [n for n in names if n.lower() == str(w).lower()] or [n for n in names if str(w).lower() in n.lower()]
        if not hits:
            sys.exit(f"Errore: nessun listino corrisponde a '{w}'. Listini: {', '.join(names)}.")
        chosen += [h for h in hits if h not in chosen]
    return chosen


def _in(names: list[str]) -> tuple[str, list[str]]:
    return f"listino IN ({','.join('?' * len(names))})", names


def cmd_info(args):
    conn = get_conn(Path(args.db))
    rows = [dict(r) for r in conn.execute("SELECT nome, nome_interno, voci, anno_min, anno_max, path FROM listini")]
    conn.close()
    print(json.dumps({"listini": rows}, ensure_ascii=False, indent=2))


def _fts(conn, query: str, limit: int, names: list[str]):
    where, params = _in(names)
    try:
        return conn.execute(
            f"SELECT v.* FROM voci v JOIN voci_fts f ON v.id = f.rowid WHERE voci_fts MATCH ? AND v.{where} "
            "ORDER BY rank LIMIT ?", (query, *params, limit)).fetchall()
    except sqlite3.OperationalError:
        return []


def search_rows(conn, q: str, limit: int, names: list[str]) -> list:
    where, params = _in(names)
    q = q.strip()
    rows = []
    if " " not in q and any(ch.isdigit() for ch in q):
        rows = conn.execute(f"SELECT * FROM voci WHERE tariffa LIKE ? AND {where} LIMIT ?",
                            (f"%{q}%", *params, limit)).fetchall()

    tokens = re.sub(r"[^\w]", " ", q).split()
    if not rows and tokens:
        # 1) tutte le parole; 2) tutte le parole come radici (muratur* trova muratura e murature);
        # 3) almeno una parola, le voci che ne hanno di piu' in testa (una parola scritta diversa non azzera tutto)
        stems = [f'"{t[:max(4, len(t) - 2)]}"*' if len(t) > 4 else f'"{t}"' for t in tokens]
        for n, query in enumerate((" AND ".join(f'"{t}"' for t in tokens), " AND ".join(stems), " OR ".join(stems))):
            rows = _fts(conn, query, limit, names)
            if rows:
                return rows, n == 2 and len(tokens) > 1  # solo alcune parole: risultati parziali
    if not rows:
        rows = conn.execute(f"SELECT * FROM voci WHERE (des_estesa LIKE ? OR des_ridotta LIKE ?) AND {where} LIMIT ?",
                            (f"%{q}%", f"%{q}%", *params, limit)).fetchall()
    return rows, False


def _short(text: str, size: int) -> str:
    """Inizio e fine della descrizione: nel listino la variante (spessore, diametro, classe) sta in fondo."""
    text = " ".join(str(text or "").split())
    if len(text) <= size:
        return text
    tail = max(20, size // 2)
    return text[:size - tail - 3].rstrip() + " … " + text[-tail:].lstrip()


def cmd_search(args):
    """Una o piu' ricerche (una per argomento). Di serie un'uscita compatta, una riga per voce, che entra intera
    nella finestra del modello; --json per i campi completi. La descrizione intera di una voce: get."""
    conn = get_conn(Path(args.db))
    names = pick_listini(conn, args.listino)
    many_listini = len(names) > 1
    out_json = {}
    lines = []
    for q in args.query:
        rows, partial = search_rows(conn, q, args.limit, names)
        if args.json:
            out_json[q] = [{"listino": r["listino"], "tariffa": r["tariffa"], "um": r["um"], "prezzo": r["prezzo"],
                            "inc_manodopera": r["inc_manodopera"], "data": r["data"], "des_ridotta": r["des_ridotta"],
                            "des_estesa_preview": (r["des_estesa"] or "")[:240]} for r in rows]
            continue
        lines.append(f"## {q}: {len(rows)} voci" + ("" if rows else " (prova altre parole)")
                     + (" - PARZIALI: nessuna voce ha tutte le parole, controlla che siano la lavorazione giusta"
                        if partial else ""))
        for r in rows:
            where = f"[{r['listino']}] " if many_listini else ""
            lines.append(f"{where}{r['tariffa']} | {r['um']} | {r['prezzo']:.2f} | MO {r['inc_manodopera']:.0f}% | "
                         f"{_short(r['des_ridotta'] or r['des_estesa'], args.larghezza)}")
    conn.close()
    if args.json:
        print(json.dumps(out_json if len(args.query) > 1 else out_json[args.query[0]], ensure_ascii=False, indent=2))
    else:
        print("\n".join(lines))
        print("(codice | U.M. | prezzo | incidenza manodopera | descrizione breve; la descrizione completa: get <codice>)")


def find_voce(conn: sqlite3.Connection, tariffa: str, names: list[str]) -> list[sqlite3.Row]:
    """La voce con quel codice in ciascuno dei listini scelti (una riga per listino)."""
    where, params = _in(names)
    rows = conn.execute(f"SELECT * FROM voci WHERE tariffa = ? AND {where} ORDER BY listino",
                        (tariffa.strip(), *params)).fetchall()
    if not rows:
        # 30/11: nel listino Campania 2026 molte voci hanno " (CAM)" in coda al codice (criteri ambientali minimi) e
        # altre no. Il modello lo toglieva o lo aggiungeva a caso e build-xpwe rifiutava codici che get trovava: 20
        # minuti di tentativi, poi tutto in nuovi prezzi. Ora il codice vale con e senza la parte tra parentesi.
        base = base_code(tariffa)
        like = base.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        rows = [r for r in conn.execute(f"SELECT * FROM voci WHERE tariffa LIKE ? ESCAPE '\\' AND {where} "
                                        "ORDER BY listino", (like, *params))
                if base_code(r["tariffa"]) == base]
    seen = {}
    for row in rows:
        seen.setdefault(row["listino"], row)
    return list(seen.values())


# 30/11 (prova del geometra): voci scelte male che il file prendeva senza dire nulla. Il massetto di 5 cm pagato solo
# con il sovrapprezzo "per ogni cm di maggior spessore oltre i 4 cm" (3,35 EUR/mq) e 4 punti acqua pagati con un tubo
# di rame a metro (11,61 EUR/m) contato 4 volte. build-xpwe si ferma e spiega; se la scelta e' voluta, la voce lo dice.
SURCHARGE_RE = re.compile(r"per ogni (cm|centimetr|mm|millimetr|kg|m\b|metr|mq|ml|piano|ora)\w*.{0,60}?"
                          r"(oltre|in pi[uù]|maggior|eccedent|ulterior)|maggior(e)? spessore|sovrapprezzo|"
                          r"\bincremento\b|in aggiunta (al|alla|ai|alle) (prezz|voc)", re.I)
MEASURED_UM = {"m", "ml", "mq", "m2", "m²", "mc", "m3", "m³", "mq/cm", "kg", "t", "q"}
COUNT_RE = re.compile(r"\b(punt[oi]|pezz[oi]|pz|cad|n\.|numero|attacch[oi]|apparecch|sanitar[oi])\b", re.I)


def _article(tariffa: str) -> str:
    """Gruppo della voce nel listino: "CAM26_E07.010.030.B" -> "CAM26_E07.010" (base e sovrapprezzi stanno insieme)."""
    return ".".join(base_code(tariffa).split(".")[:2])


def suspicious_items(voci: list, rows: dict) -> list[str]:
    """Problemi delle voci di listino scelte male (vuoto se va tutto bene)."""
    out = []
    surcharge = {}
    for voce in voci:
        row = rows.get(voce["tariffa"])
        if row is None or voce.get("nuovo_prezzo"):
            continue
        text = f"{row['des_ridotta'] or ''} {row['des_estesa'] or ''}"
        if SURCHARGE_RE.search(text):
            surcharge[voce["tariffa"]] = SURCHARGE_RE.search(text).group(0)
    bases = {_article(v["tariffa"]) for v in voci if v["tariffa"] not in surcharge and not v.get("nuovo_prezzo")}
    for tariffa, words in surcharge.items():
        voce = next(v for v in voci if v["tariffa"] == tariffa)
        if _article(tariffa) not in bases and not voce.get("sovrapprezzo"):
            out.append(f"{tariffa} e' un sovrapprezzo («{words}»): da sola non paga la lavorazione. Aggiungi la sua "
                       f"voce base (cerca '{_article(tariffa).split('_', 1)[-1]}' o la lavorazione con search) e usale "
                       "insieme; se la voce da sola e' davvero voluta, metti \"sovrapprezzo\": true nella voce")
    for voce in voci:
        row = rows.get(voce["tariffa"])
        if row is None or voce.get("nuovo_prezzo") or voce.get("misura_a_numero"):
            continue
        um = str(row["um"] or "").strip().lower()
        misure = voce.get("misure") or []
        no_size = misure and all(not any(parse_float(m.get(k, 0), 0.0) for k in ("lunghezza", "larghezza", "altezza"))
                                 for m in misure)
        counted = " ".join(str(m.get("descrizione") or "") for m in misure) + " " + str(voce.get("descrizione") or "")
        if um in MEASURED_UM and no_size and COUNT_RE.search(counted):
            out.append(f"{voce['tariffa']} si paga a {row['um']} ma la misura conta dei pezzi («{counted.strip()[:60]}»): "
                       f"{round(sum(calc_measure_qty(m) for m in misure), 4):g} {row['um']} non sono "
                       f"{COUNT_RE.search(counted).group(0)}. Cerca una voce a cad/a corpo, misura i {row['um']} veri, "
                       "o crea un NP con l'analisi del prezzo; se e' giusto cosi' metti \"misura_a_numero\": true")
    # 30/11 notte (prova 3): il massetto a mq misurato 2,50 x 1,80 x 4 (lo spessore in cm come altezza) = 18 "mq":
    # quattro volte il dovuto. Vale per ogni voce: le dimensioni di una misura non possono essere piu' di quelle
    # dell'unita' (m: 1, mq: 2, mc: 3). Un coefficiente voluto nella terza colonna: "dimensioni_volute": true.
    dims_of = {"m": 1, "ml": 1, "mq": 2, "m2": 2, "m²": 2}
    for voce in voci:
        row = rows.get(voce["tariffa"])
        um = str((row["um"] if row is not None else voce.get("um")) or "").strip().lower().replace("∕", "/")
        if um not in dims_of or voce.get("dimensioni_volute"):
            continue
        if row is not None and SURCHARGE_RE.search(f"{row['des_ridotta'] or ''} {row['des_estesa'] or ''}"):
            continue  # "per ogni cm in piu'": la terza colonna e' il numero di cm, giusta
        for m in voce.get("misure") or []:
            used = [k for k in ("lunghezza", "larghezza", "altezza") if parse_float(m.get(k, 0), 0.0)]
            if len(used) > dims_of[um]:
                out.append(f"{voce['tariffa']} si paga a {um}, ma la misura «{str(m.get('descrizione') or '')[:50]}» "
                           f"ha {len(used)} dimensioni ({', '.join(used)}): {um} vuole {dims_of[um]}. Uno spessore o "
                           "un'altezza in piu' moltiplica la quantita' (4,5 mq x 4 cm = 18 non sono mq): lascialo a 0 "
                           "e, se conta, scegli la variante o il sovrapprezzo giusto; se il coefficiente e' voluto "
                           "metti \"dimensioni_volute\": true")
                break
    # 30/11 notte: "nuovo pavimento in gres" pagato con la sola posa di piastrelle "fornite dall'Amministrazione"
    # (22,05 EUR/mq): il pavimento c'era nel listino come fornitura e posa (E13.030.020, da 56,84 EUR/mq).
    for voce in voci:
        row = rows.get(voce["tariffa"])
        if row is None or voce.get("nuovo_prezzo") or voce.get("solo_posa"):
            continue
        if SUPPLIED_RE.search(f"{row['des_ridotta'] or ''} {row['des_estesa'] or ''}"):
            out.append(f"{voce['tariffa']} e' solo posa (il materiale lo fornisce il committente e non e' nel prezzo). "
                       "Se il materiale lo fornisce l'impresa usa una voce di fornitura e posa (proponi lo mostra) o "
                       "aggiungi la fornitura; se il committente fornisce davvero il materiale metti \"solo_posa\": true")
    return out


def base_code(tariffa: str) -> str:
    """Codice senza la parte finale tra parentesi: "CAM26_R02.060.040.A (CAM)" -> "CAM26_R02.060.040.A"."""
    return re.sub(r"\s*\([^()]*\)\s*$", "", str(tariffa or "").strip()).upper()


def cmd_get(args):
    """Una o piu' voci per codice (30/11: il modello ne chiedeva diverse insieme e riceveva un errore d'uso)."""
    conn = get_conn(Path(args.db))
    names = pick_listini(conn, args.listino)
    found, missing = [], []
    for tariffa in args.tariffa:
        rows = find_voce(conn, tariffa, names)
        where, params = _in(names)
        if not rows:  # codice dell'articolo senza la lettera (come lo scrive proponi): tutte le sue varianti
            like = base_code(tariffa).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + ".%"
            family = [r for r in conn.execute(f"SELECT * FROM voci WHERE tariffa LIKE ? ESCAPE '\\' AND {where} "
                                              "ORDER BY tariffa", (like, *params))
                      if family_code(r["tariffa"]) == base_code(tariffa)]
            if family:
                found += [{k: v for k, v in dict(r).items() if k in ("tariffa", "um", "prezzo", "inc_manodopera",
                                                                      "des_estesa", "listino")}
                          | ({"note": item_notes(r)} if item_notes(r) else {}) for r in family]
                continue
        if not rows:
            row = conn.execute(f"SELECT * FROM voci WHERE tariffa LIKE ? AND {where} LIMIT 1",
                               (f"%{tariffa}%", *params)).fetchone()
            rows = [row] if row else []
        if not rows:
            missing.append(tariffa)
            continue
        out = []
        for row in rows:
            data = dict(row)
            for key in ("xml", "id", "xml_id"):
                data.pop(key, None)
            if data.get("des_estesa"):  # la ridotta ripete l'estesa con "...": solo righe in piu' da leggere
                data.pop("des_ridotta", None)
            if not data.get("data"):
                data.pop("data", None)
            notes = item_notes(row)
            if notes:
                data["note"] = notes
            out.append(data)
        if len(out) > 1:
            warn(f"il codice {tariffa} e' in {len(out)} listini: nel computo indica quale con \"listino\".")
        found.append(out[0] if len(out) == 1 else out)
    conn.close()
    if found:
        print(json.dumps(found[0] if len(found) == 1 else found, ensure_ascii=False, indent=2))
    if missing:
        sys.exit(f"Voce non trovata: {', '.join(missing)}")


# --- proponi (30/11 notte) -------------------------------------------------------------------------------------
# Nella prova del bagno il modello ha speso 13 minuti in ~25 passi di search/get: la ricerca dava 8 varianti della
# stessa voce (e per "massetto" nessun massetto in malta), "punto acqua" trovava bonifiche forestali, l'uscita di get
# era cosi' lunga da finire in un file riletto a pezzi. proponi prende tutti i lavori in un comando e per ognuno da'
# poche voci, raggruppate per articolo con le loro varianti, e le note che servono a sceglierle.
SUPPLIED_RE = re.compile(r"fornit[oiae] dall['’ ]?\s*amministrazione|fornit[oiae] dal(la)? committen|"
                         r"esclus[ao] (la )?fornitura|\bsola posa\b|\bsolo posa\b", re.I)
DEMOLITION_RE = re.compile(r"\b(demoli|smont|rimoz|rimuov|scarific|asport|dismission)", re.I)
# Gergo di cantiere -> parole del listino. Le espressioni di piu' parole si riscrivono; le parole singole si cercano
# INSIEME alle loro equivalenti (mai al loro posto). Misurato su 62 lavori di ogni tipo (banco_voci, 30/11): gli
# errori della ricerca venivano quasi tutti da qui (finestre/infissi, tapparelle/avvolgibili, guaina/membrana...).
WORK_WORDS = [
    (re.compile(r"\bpunt[oi]\s+(d['’]\s*)?acqua\b", re.I), "allaccio apparecchi igienico sanitari"),
    (re.compile(r"\bpunt[oi]\s+(di\s+)?scarico\b", re.I), "allaccio apparecchi igienico sanitari scarico"),
    (re.compile(r"\bmessa\s+a\s+terra\b", re.I), "dispersore terra"),
    (re.compile(r"\b(he[abm]|ipe|upn|putrell[ae])\b", re.I), "profilati laminati"),
    (re.compile(r"\briscaldamento\s+a\s+pavimento\b", re.I), "sistema radiante pavimento"),
]
HEAD_BONUS = 2  # +2/+3/+4/+6 misurati uguali sui due banchi (110 lavori): si resta al valore piu' basso
WORD_ALTERNATIVES = {
    "finestra": ["infissi", "invetriata"], "finestre": ["infissi", "invetriata"], "serramenti": ["infissi"],
    "serramento": ["infissi"], "tapparella": ["avvolgibile"], "tapparelle": ["avvolgibile"],
    "ringhiera": ["inferriate", "parapetti"], "ringhiere": ["inferriate", "parapetti"], "ferro": ["acciaio"],
    "guaina": ["membrana"], "guaine": ["membrana"], "calcinacci": ["demolizione", "risulta"],
    "macerie": ["demolizione", "risulta"], "detriti": ["demolizione", "risulta"], "rinterro": ["reinterro"],
    "termosifone": ["radiatori"], "termosifoni": ["radiatori"], "climatizzatore": ["condizionatore"],
    "imbiancatura": ["tinteggiatura"], "pitturazione": ["tinteggiatura"], "mattonelle": ["piastrelle"],
    "water": ["vaso"], "wc": ["vaso"], "igloo": ["aerato"], "sbancamento": ["sezione", "aperta"],
    "grondaia": ["gronda"], "grondaie": ["gronda"], "discendenti": ["pluviali"], "piastrellato": ["piastrelle"],
    "portoncino": ["porta"], "blindato": ["blindata"], "antifurto": ["antintrusione"], "allarme": ["antintrusione"], "smantellamento": ["rimozione"], "smontaggio": ["rimozione"],
}
STOP_WORDS = {"della", "delle", "dello", "degli", "dei", "del", "per", "con", "sulla", "sullo", "sul", "nella", "nel",
              "stessa", "stesso", "superficie", "nuovo", "nuova", "nuovi", "nuove", "tutto", "tutta", "circa", "tipo",
              "una", "uno", "gli", "che", "fino", "rifacimento", "lavori", "lavoro", "fare", "fornire"}
UNIT_WORDS = {"cm", "mm", "mq", "mc", "ml", "kg", "cad", "m2", "m3"}
# Costi elementari (listino Campania: MT materiali, AT attrezzature, RU manodopera del restauro): servono alle analisi
# dei nuovi prezzi, non sono lavorazioni finite. proponi li salta, se non con --elementari.
ELEMENTARY_RE = re.compile(r"_(MT|AT|RU)\.", re.I)


def item_notes(row) -> list[str]:
    """Quello che il codice e il prezzo non dicono e che cambia la scelta della voce."""
    text = f"{row['des_ridotta'] or ''} {row['des_estesa'] or ''}"
    notes = []
    match = SURCHARGE_RE.search(text)
    if match:
        notes.append(f"SOVRAPPREZZO («{match.group(0)}»): si somma alla voce base dello stesso articolo, da solo "
                     "non paga la lavorazione")
    if SUPPLIED_RE.search(text):
        notes.append("SOLO POSA: il materiale lo fornisce il committente e non e' nel prezzo; se lo fornisce "
                     "l'impresa serve una voce di fornitura e posa (o la fornitura a parte)")
    if ELEMENTARY_RE.search(str(row["tariffa"])):
        notes.append("COSTO ELEMENTARE (materiale, attrezzatura o manodopera): senza posa ne' lavorazione, serve "
                     "alle analisi dei nuovi prezzi; nel computo va una voce di lavorazione")
    return notes


def family_code(tariffa: str) -> str:
    """Articolo della voce, senza la lettera della variante: "CAM26_E07.010.030.B (CAM)" -> "CAM26_E07.010.030"."""
    base = base_code(tariffa)
    parts = base.split(".")
    return ".".join(parts[:-1]) if len(parts) >= 4 else base


def work_terms(lavoro: str) -> list[str]:
    """Parole utili di un lavoro, gia' tradotte nelle parole del listino (senza numeri, unita' e parole vuote)."""
    text = lavoro
    for pattern, words in WORK_WORDS:
        text = pattern.sub(f" {words} ", text)
    out = []
    for token in re.sub(r"[^\w]", " ", text.lower()).split():
        if len(token) < 3 or token.isdigit() or token in STOP_WORDS or token in UNIT_WORDS or token in out:
            continue
        if re.fullmatch(r"\d+([.,]\d+)?[a-z]*", token):
            continue
        out.append(token)
    return out


def _stem(token: str) -> str:
    """Radice per la ricerca, al massimo 7 lettere: misurato sul banco dei 62 lavori (30/11), 5, 6 e 7 danno lo stesso
    risultato e 7 e' il piu' prudente; senza limite le parole lunghe non trovavano le varianti."""
    return token[:max(4, min(len(token) - 2, 7))] if len(token) > 4 else token


def _common_prefix(texts: list[str]) -> str:
    if len(texts) < 2:
        return ""
    first = min(texts, key=len)
    n = 0
    while n < len(first) and all(t[n] == first[n] for t in texts):
        n += 1
    cut = first[:n]
    return cut[:cut.rfind(" ") + 1] if " " in cut and n < len(first) else cut


def propose_families(conn, lavoro: str, names: list[str], how_many: int,
                     elementary: bool = False) -> tuple[list[str], list[str]]:
    """Gli articoli migliori per un lavoro (codici senza variante) e le parole cercate."""
    terms = work_terms(lavoro)
    if not terms:
        return [], terms
    # ogni parola con le sue equivalenti del listino: vale trovata se c'e' una qualsiasi
    groups_of = [[_stem(t)] + [_stem(a) for a in WORD_ALTERNATIVES.get(t, [])] for t in terms]
    stems = [g[0] for g in groups_of]
    where, params = _in(names)
    rows = []
    any_of = lambda g: "(" + " OR ".join(f'"{s}"*' for s in g) + ")"  # noqa: E731
    # prima le voci con tutte le parole, poi quelle con una parte: sempre entrambe, decide il punteggio (la voce giusta
    # puo' non avere una parola della richiesta: "trasporto a discarica dei calcinacci" -> "trasporto di materiale
    # proveniente da lavori di demolizione", senza "discarica")
    seen_ids = set()
    for query in (" AND ".join(any_of(g) for g in groups_of), " OR ".join(any_of(g) for g in groups_of)):
        try:
            found = conn.execute(f"SELECT v.* FROM voci v JOIN voci_fts f ON v.id = f.rowid WHERE voci_fts MATCH ? "
                                 f"AND v.{where} ORDER BY bm25(voci_fts, 0, 10, 1) LIMIT 400",
                                 (query, *params)).fetchall()
        except sqlite3.OperationalError:
            found = []
        rows += [r for r in found if r["id"] not in seen_ids]
        seen_ids |= {r["id"] for r in found}
    wants_demolition = bool(DEMOLITION_RE.search(lavoro))
    thickness = bool(re.search(r"\d\s*cm\b|spessore", lavoro, re.I))
    groups: dict[str, list] = {}
    for row in rows:
        if elementary or not ELEMENTARY_RE.search(row["tariffa"]):
            groups.setdefault(family_code(row["tariffa"]), []).append(row)
    scored = {}
    for rank, (family, members) in enumerate(groups.items()):
        texts = [" ".join(str(r["des_estesa"] or r["des_ridotta"] or "").split()).lower() for r in members]
        # titolo dell'articolo: la parte comune alle varianti (con una variante sola, l'inizio della descrizione)
        title = _common_prefix(texts) or str(members[0]["des_ridotta"] or texts[0]).split(" ... ")[0].lower()[:200]
        full = " ".join(texts)
        score = sum(3 if any(s in title for s in g) else 1 if any(s in full for s in g) else 0 for g in groups_of)
        if any(title.startswith(s) for s in groups_of[0]):
            score += HEAD_BONUS  # la prima parola del lavoro dice cos'e' ("controtelaio per le porte")
        # la voce E' una demolizione se il titolo comincia cosi' ("Trasporto di materiale ... di demolizione" no)
        is_demolition = bool(DEMOLITION_RE.match(title.lstrip(" \"'")))
        if is_demolition and not wants_demolition:
            score -= 10  # "massetto" non e' "demolizione di massetto"
        elif wants_demolition and not is_demolition:
            score -= 3
        units = {str(r["um"] or "").replace("∕", "/").lower() for r in members}
        if thickness and units & {"mq", "m2", "mq/cm"} and re.search(r"spessore|\bcm\b", full):
            score += 2  # "massetto 5 cm": una voce a mq con lo spessore, non un massetto a mc
        scored[family] = (score, -rank)
    best = sorted(scored, key=lambda f: scored[f], reverse=True)[:how_many]
    return best, terms


def cmd_proponi(args):
    """Tutti i lavori della richiesta in un comando: per ognuno gli articoli candidati con le varianti."""
    conn = get_conn(Path(args.db))
    names = pick_listini(conn, args.listino)
    where, params = _in(names)
    lines = []
    for lavoro in args.lavori:
        families, terms = propose_families(conn, lavoro, names, args.voci + args.altri, args.elementari)
        lines.append(f"## {lavoro}" + (f"  (cercato: {' '.join(terms)})" if terms else ""))
        if not families:
            lines.append("nessuna voce: prova altre parole con search, o un NP")
            continue
        others = []
        for n, family in enumerate(families, start=1):
            like = family.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            rows = [r for r in conn.execute(f"SELECT * FROM voci WHERE tariffa LIKE ? ESCAPE '\\' AND {where} "
                                            "ORDER BY tariffa", (like, *params)) if family_code(r["tariffa"]) == family]
            texts = [" ".join(str(r["des_estesa"] or r["des_ridotta"] or "").split()) for r in rows]
            prefix = _common_prefix(texts)
            title = prefix or texts[0]
            if n > args.voci:  # gli altri articoli in una riga: si vedono senza un'altra ricerca
                prices = sorted(r["prezzo"] for r in rows)
                span = f"{prices[0]:.2f}" if prices[0] == prices[-1] else f"{prices[0]:.2f}-{prices[-1]:.2f}"
                marks = {n.split(" ", 1)[0].split(":")[0].lower() for r in rows for n in item_notes(r)}
                marks = {"sovrapprezzo": "con sovrapprezzi", "solo": "SOLO POSA"}.keys() & marks
                tag = "".join(f" [{'SOLO POSA' if m == 'solo' else 'con sovrapprezzi'}]" for m in sorted(marks))
                others.append(f"   {family} | {rows[0]['um']} | {span} | {_short(title, 90)} ({len(rows)} var.){tag}")
                continue
            lines.append(f"{n}) {family} · {_short(title, args.larghezza + 60)}")
            notes = {note for r in rows for note in item_notes(r) if note.startswith("SOLO POSA")}
            lines += [f"   ! {note}" for note in sorted(notes)]
            for row, text in list(zip(rows, texts))[:args.varianti]:
                tail = text[len(prefix):].strip() if prefix else ""
                surcharge = " ← SOVRAPPREZZO: va con la voce base" if SURCHARGE_RE.search(text) else ""
                lines.append(f"   {row['tariffa']} | {row['um']} | {row['prezzo']:.2f}"
                             + (f" | {_short(tail, args.larghezza)}" if tail else "") + surcharge
                             + (f" [{row['listino']}]" if len(names) > 1 else ""))
            if len(rows) > args.varianti:
                lines.append(f"   … altre {len(rows) - args.varianti} varianti: get {family}.<lettera> o search")
        if others:
            lines += ["   altri articoli (varianti: proponi con parole piu' precise, o get <articolo>.<lettera>):"] + others
    conn.close()
    print("\n".join(lines))
    print("\n(codice | U.M. | prezzo di listino | variante. Scegli l'articolo giusto per ogni lavoro e la variante "
          "(spessore, dimensioni, materiale); un sovrapprezzo si somma alla sua voce base. Se nessuna va bene: search "
          "con altre parole o un NP. Descrizione intera: get <codice>)")


def calc_measure_qty(m: dict) -> float:
    pu = parse_float(m.get("parti_uguali", 1), 1.0)
    lu = parse_float(m.get("lunghezza", 0), 0.0)
    la = parse_float(m.get("larghezza", 0), 0.0)
    al = parse_float(m.get("altezza", 0), 0.0)
    factors = [v for v in (lu, la, al) if v != 0.0]
    prod = pu
    for v in factors:
        prod *= v
    if not factors and "quantita" in m:
        prod = parse_float(m["quantita"], 0.0)
    if m.get("detrazione", False) and prod > 0:
        prod = -prod
    return round(prod, 4)


def ensure_child(parent: ET.Element, tag: str) -> ET.Element:
    found = parent.find(tag)
    return found if found is not None else ET.SubElement(parent, tag)


def clear_children(elem: ET.Element):
    for child in list(elem):
        elem.remove(child)


def sub(parent: ET.Element, tag: str, text: str = "") -> ET.Element:
    node = ET.SubElement(parent, tag)
    node.text = text if text else None
    return node


def set_progetto(root: ET.Element, proj: dict, warnings: list):
    """Dati del progetto nei campi veri di PriMus (PweDGProgetto/PweDGDatiGenerali), non in campi nuovi."""
    dati = ensure_child(ensure_child(ensure_child(root, "PweDatiGenerali"), "PweDGProgetto"), "PweDGDatiGenerali")
    comune = str(proj.get("comune") or "").strip()
    provincia = str(proj.get("provincia") or "").strip()
    values = {
        "Comune": comune if not comune or comune.lower().startswith("comune") else f"Comune di {comune}",
        "Provincia": provincia if not provincia or provincia.lower().startswith("provincia") else f"Provincia di {provincia}",
        "Oggetto": str(proj.get("oggetto") or proj.get("titolo") or "").strip(),
        "Committente": str(proj.get("committente") or "").strip(),
        "Impresa": str(proj.get("impresa") or "").strip(),
        "ParteOpera": str(proj.get("parte_opera") or "").strip(),
    }
    for tag, value in values.items():
        if value:
            ensure_child(dati, tag).text = value
    if proj.get("progettista"):
        warnings.append("La matrice PriMus non ha un campo 'progettista': inseriscilo in PriMus (Dati generali).")
    left = [tag for tag in ("Comune", "Provincia", "Oggetto", "Committente")
            if "<" in (dati.findtext(tag) or "")]
    if left:
        warnings.append(f"Campi della matrice ancora da compilare: {', '.join(left)}.")


def category_item(parent: ET.Element, tag: str, item_id: int, code: str, title: str):
    node = ET.SubElement(parent, tag, ID=str(item_id))
    sub(node, "DesSintetica", title)
    sub(node, "DesEstesa")
    sub(node, "DataInit", "30/12/1899")
    sub(node, "Durata", "0")
    sub(node, "CodFase")
    sub(node, "Percentuale", "0")
    sub(node, "Codice", code)


def ep_item_from_listino(xml_text: str, ep_id: str) -> ET.Element:
    """La voce cosi' com'e' nel listino (descrizioni, prezzi, incidenze, data), senza i capitoli del listino."""
    item = ET.fromstring(xml_text)
    item.attrib["ID"] = ep_id
    for tag in ("IDSpCap", "IDCap", "IDSbCap"):
        node = item.find(tag)
        if node is not None:
            node.text = "0"
    return item


def ep_item_new(ep_id: str, voce: dict) -> ET.Element:
    """Nuovo prezzo (NP): stessi campi di una voce del listino."""
    item = ET.Element("EPItem", ID=ep_id)
    des_rid = voce.get("des_ridotta") or voce["tariffa"]
    analisi = voce.get("analisi")
    des_est = voce.get("des_estesa") or des_rid
    if analisi:
        des_est += "\n\nAnalisi del prezzo:\n" + (analisi if isinstance(analisi, str) else
                                                  "\n".join(f"- {a}" for a in analisi))
    for tag, text in (("TipoEP", "0"), ("Tariffa", voce["tariffa"]), ("Articolo", ""), ("DesRidotta", des_rid),
                      ("DesEstesa", des_est), ("DesBreve", ""), ("UnMisura", voce.get("um") or "cad"),
                      ("Prezzo1", f"{parse_float(voce.get('prezzo')):.2f}"), ("Prezzo2", "0"), ("Prezzo3", "0"),
                      ("Prezzo4", "0"), ("Prezzo5", "0"), ("IDSpCap", "0"), ("IDCap", "0"), ("IDSbCap", "0"),
                      ("CodiceWBSCAP", ""), ("Flags", "0"), ("Data", dt.date.today().strftime("%d/%m/%Y")),
                      ("AdrInternet", ""), ("IncSIC", f"{parse_float(voce.get('inc_sicurezza')):.2f}"),
                      ("IncMDO", f"{parse_float(voce.get('inc_manodopera')):.2f}"), ("IncMAT", "0"),
                      ("IncATTR", "0"), ("TagBIM", ""), ("PweEPAnalisi", "")):
        sub(item, tag, text)
    return item


def cmd_build_xpwe(args):
    spec_path = Path(args.spec_json)
    out_path = Path(args.output_xpwe)

    if out_path.exists() and not args.force:
        sys.exit(f"Errore: '{out_path}' esiste già. Usa un nome revisione (_rev02) o passa --force.")
    if not spec_path.is_file():
        sys.exit(f"Errore: file di specifica non trovato: {spec_path.resolve()} (un percorso relativo parte dalla "
                 f"cartella corrente, {Path.cwd()}). Passa il percorso completo del JSON e del file .xpwe da creare, "
                 "nella cartella del progetto (mai dentro la cartella dell'abilita').")
    try:
        spec = json.loads(spec_path.read_text(encoding="utf-8-sig"))  # anche un JSON salvato con il BOM
    except json.JSONDecodeError as exc:
        sys.exit(f"Errore: {spec_path} non e' un JSON valido (riga {exc.lineno}, colonna {exc.colno}: {exc.msg}).")
    cwd = Path.cwd().resolve()
    if not out_path.is_absolute() and (cwd == BASE_DIR or BASE_DIR in cwd.parents):
        sys.exit(f"Errore: '{out_path}' finirebbe dentro la cartella dell'abilita' ({Path.cwd()}). Passa il percorso "
                 "completo nella cartella del progetto.")
    voci = spec.get("voci", [])
    db_path = Path(args.db)
    conn = None
    if any(not v.get("nuovo_prezzo", False) for v in voci):
        conn = get_conn(db_path)

    # prima i controlli, poi il file: una voce che non e' nel listino non diventa un prezzo a zero
    rows = {}
    missing = []
    problems = []
    used_listini = []
    for voce in voci:
        if "tariffa" not in voce:
            sys.exit("Errore: ogni voce deve avere 'tariffa' (codice del listino o NP.xx).")
        if voce.get("nuovo_prezzo", False):
            if "prezzo" not in voce:
                missing.append(f"{voce['tariffa']} (nuovo prezzo senza 'prezzo')")
            continue
        # "listino" nella voce, altrimenti quello (o quelli) del computo, altrimenti tutti
        names = pick_listini(conn, voce.get("listino") or spec.get("listino") or spec.get("listini"))
        found = find_voce(conn, voce["tariffa"], names)
        if not found:
            missing.append(voce["tariffa"])
        elif len(found) > 1:
            problems.append(f"{voce['tariffa']} e' in piu' listini ({', '.join(r['listino'] for r in found)}): "
                            "indica quale con \"listino\" nella voce o nel computo")
        elif voce["tariffa"] in rows and rows[voce["tariffa"]]["listino"] != found[0]["listino"]:
            problems.append(f"{voce['tariffa']} preso da due listini diversi nello stesso computo: usa un solo listino "
                            "per codice (o crea un NP)")
        else:
            rows[voce["tariffa"]] = found[0]
            if found[0]["listino"] not in used_listini:
                used_listini.append(found[0]["listino"])
    if conn:
        conn.close()
    # 30/11: un NP a quantita' zero era finito nel computo senza che nessuno se ne accorgesse
    for voce in voci:
        qta = round(sum(calc_measure_qty(m) for m in voce.get("misure", [])), 4)
        if qta <= 0:
            problems.append(f"{voce['tariffa']}: quantita' totale {qta:g} (servono misure con lunghezza/larghezza/"
                            "altezza o, per una voce a corpo, \"quantita\")")
    problems += suspicious_items(voci, rows)
    if missing:
        problems.insert(0, "voci non trovate nei listini (cercale con 'search' o crea un NP con \"nuovo_prezzo\": "
                           f"true e 'prezzo'): {', '.join(missing)}")
    if problems:
        sys.exit("Errore: " + "; ".join(problems) + ". Nessun file scritto.")

    template_path = Path(args.template) if args.template else DEFAULT_TEMPLATE
    used_template = template_path.exists()
    if used_template:
        root = ET.parse(str(template_path)).getroot()
    else:
        root = ET.Element("PweDocumento")
    warnings = []
    set_progetto(root, spec.get("progetto", {}), warnings)

    # sconto (ribasso) in percentuale sui prezzi unitari: si applica a ogni voce tranne gli oneri della sicurezza,
    # che per legge non sono soggetti a ribasso (D.Lgs. 81/2008). Senza "sconto" i prezzi restano quelli del listino.
    sconto = parse_float(spec.get("sconto"), 0.0)
    if not 0 <= sconto < 100:
        sys.exit(f"Errore: 'sconto' deve essere una percentuale tra 0 e 100 (es. 10 per -10%), non {spec['sconto']}.")
    perc_node = root.find("PweDatiGenerali/PweDGProgetto/PweDGDatiGenerali/PercPrezzi")
    if sconto and perc_node is not None and parse_float(perc_node.text):
        warnings.append(f"La matrice aveva PercPrezzi = {perc_node.text}: messo a 0 per non applicare lo sconto due volte.")
        perc_node.text = "0"
    elif not sconto and perc_node is not None and parse_float(perc_node.text):
        warnings.append(f"La matrice ha PercPrezzi = {perc_node.text}: PriMus variera' i prezzi, i totali qui sotto "
                        "sono a prezzi pieni.")

    # categorie (DGCategorieItem) e, se servono, due supercategorie: lavori e oneri della sicurezza
    dg = ensure_child(root, "PweDatiGenerali")
    capcat = ensure_child(dg, "PweDGCapitoliCategorie")
    for tag in ("PweDGSuperCategorie", "PweDGCategorie", "PweDGSubCategorie"):
        old = capcat.find(tag)
        if old is not None:
            capcat.remove(old)
    has_safety = any(v.get("onere_sicurezza", False) for v in voci)
    super_ids = {}
    if has_safety:
        sc_node = ET.SubElement(capcat, "PweDGSuperCategorie")
        category_item(sc_node, "DGSuperCategorieItem", 1, "LAV", "Lavori")
        category_item(sc_node, "DGSuperCategorieItem", 2, "OS", "Oneri della sicurezza")
        super_ids = {False: "1", True: "2"}
    cats_node = ET.SubElement(capcat, "PweDGCategorie")
    cat_map = {}
    for idx, cat in enumerate(spec.get("categorie", []), start=1):
        code = str(cat.get("codice", f"{idx:02d}"))
        category_item(cats_node, "DGCategorieItem", idx, code, cat.get("descrizione", code))
        cat_map[code] = str(idx)
    unknown_cats = sorted({str(v["categoria"]) for v in voci
                           if v.get("categoria") and str(v["categoria"]) not in cat_map})
    if unknown_cats:
        warnings.append(f"Categorie usate dalle voci ma non elencate in 'categorie': {', '.join(unknown_cats)}.")

    mis = ensure_child(root, "PweMisurazioni")
    ep_node = ensure_child(mis, "PweElencoPrezzi")
    vc_node = ensure_child(mis, "PweVociComputo")
    clear_children(ep_node)
    clear_children(vc_node)

    ep_map = {}
    ep_sic = {}
    totale_lavori = 0.0
    totale_sicurezza = 0.0
    totale_manodopera = 0.0
    riepilogo_cat = {}
    nuovi_prezzi = []
    righe_voci = []  # per la tabella del riepilogo: i numeri veri del file, da copiare (non da ricalcolare)
    today = dt.date.today().strftime("%d/%m/%Y")

    for vc_idx, voce in enumerate(voci, start=1):
        tariffa = voce["tariffa"]
        is_np = bool(voce.get("nuovo_prezzo", False))
        row = rows.get(tariffa)
        prezzo_pieno = parse_float(voce["prezzo"]) if "prezzo" in voce else row["prezzo"]
        inc_mo = (parse_float(voce["inc_manodopera"]) if "inc_manodopera" in voce
                  else (row["inc_manodopera"] if row else 0.0))
        is_sic = bool(voce.get("onere_sicurezza", False))
        prezzo = prezzo_pieno if is_sic or not sconto else scontato(prezzo_pieno, sconto)

        if tariffa not in ep_map:
            ep_id = str(len(ep_map) + 1)
            ep_map[tariffa] = ep_id
            if is_np:
                ep_node.append(ep_item_new(ep_id, {**voce, "prezzo": prezzo}))
                nuovi_prezzi.append(tariffa)
            else:
                item = ep_item_from_listino(row["xml"], ep_id)
                if "prezzo" in voce:  # prezzo cambiato a mano: resta scritto nel file e negli avvisi
                    warnings.append(f"{tariffa}: prezzo cambiato rispetto al listino ({row['prezzo']} -> "
                                    f"{prezzo_pieno}).")
                if prezzo != row["prezzo"]:
                    item.find("Prezzo1").text = f"{prezzo:.2f}"
                ep_node.append(item)
        elif sconto and is_sic != ep_sic.get(tariffa, is_sic):
            sys.exit(f"Errore: la voce {tariffa} compare sia come onere della sicurezza sia come lavoro: con lo "
                     "sconto i due prezzi sarebbero diversi. Usa due codici distinti.")
        ep_sic.setdefault(tariffa, is_sic)

        misure = voce.get("misure", [])
        qta_voce = round(sum(calc_measure_qty(m) for m in misure), 4)
        importo_voce = money(Decimal(str(qta_voce)) * Decimal(str(prezzo)))
        mo_voce = money(Decimal(str(importo_voce)) * Decimal(str(inc_mo)) / 100)
        cat_code = str(voce.get("categoria", ""))

        vc_item = ET.SubElement(vc_node, "VCItem", ID=str(vc_idx))
        sub(vc_item, "IDEP", ep_map[tariffa])
        sub(vc_item, "Quantita", f"{qta_voce:.4f}")
        sub(vc_item, "DataMis", today)
        sub(vc_item, "Flags", "0")
        sub(vc_item, "IDSpCat", super_ids.get(is_sic, "0"))
        sub(vc_item, "IDCat", cat_map.get(cat_code, "0"))
        sub(vc_item, "IDSbCat", "0")
        righe = ET.SubElement(vc_item, "PweVCMisure")
        for rg_idx, m in enumerate(misure, start=1):
            lu = parse_float(m.get("lunghezza", 0))
            la = parse_float(m.get("larghezza", 0))
            al = parse_float(m.get("altezza", 0))
            pu = parse_float(m.get("parti_uguali", 1), 1.0)
            if not (lu or la or al) and "quantita" in m:
                pu = parse_float(m["quantita"])  # misura a corpo: la quantita' va nelle parti uguali
            if m.get("detrazione", False) and pu > 0:
                pu = -pu  # riga a detrarre: parti uguali negative (una sola volta, senza flag in piu')
            rg = ET.SubElement(righe, "RGItem", ID=str(rg_idx))
            sub(rg, "IDVV", "-2")
            sub(rg, "Descrizione", m.get("descrizione", ""))
            sub(rg, "PartiUguali", fmt(pu))
            sub(rg, "Lunghezza", fmt(lu))
            sub(rg, "Larghezza", fmt(la))
            sub(rg, "HPeso", fmt(al))
            sub(rg, "Quantita", f"{calc_measure_qty(m):.4f}")
            sub(rg, "Flags", "0")

        if is_sic:
            totale_sicurezza += importo_voce
        else:
            totale_lavori += importo_voce
        totale_manodopera += mo_voce
        key = cat_code or "Generale"
        riepilogo_cat[key] = money(riepilogo_cat.get(key, 0.0) + importo_voce)
        um = voce.get("um") or (row["um"] if row else "")
        righe_voci.append(((row["tariffa"] if row is not None and not is_np else tariffa), um, qta_voce, prezzo_pieno, prezzo, importo_voce, is_sic))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    # come i file di PriMus: l'intestazione mso-application e nessuna dichiarazione xml
    out_path.write_text(PRIMUS_HEADER + ET.tostring(root, encoding="unicode"), encoding="utf-8")
    ET.fromstring(out_path.read_text(encoding="utf-8").replace(PRIMUS_HEADER, "", 1))  # si rilegge

    summary = {
        "output": str(out_path),
        "template_usato": str(template_path) if used_template else "standard_integrato",
        "voci_computo": len(voci),
        "voci_elenco_prezzi": len(ep_map),
        "nuovi_prezzi": nuovi_prezzi,
        "sconto_percentuale": sconto,
        "riepilogo_categorie": riepilogo_cat,
        "listini_usati": used_listini,
        "totale_lavori_soggetti_a_ribasso": money(totale_lavori),
        "oneri_sicurezza": money(totale_sicurezza),
        "totale_generale": money(totale_lavori + totale_sicurezza),
        "incidenza_manodopera_stimata": money(totale_manodopera),
        "avvisi": warnings + ([f"Voci segnate come oneri della sicurezza (prezzo pieno, fuori dal ribasso): "
                               f"{', '.join(t for t, s in ep_sic.items() if s)}. Controlla che siano davvero costi della "
                               "sicurezza (ponteggi, DPI, recinzioni, segnaletica) e non lavorazioni."]
                              if any(ep_sic.values()) else []) + ([f"Sconto del {sconto:g}% applicato a tutti i prezzi unitari tranne gli oneri della "
                                "sicurezza (non soggetti a ribasso); prezzi scontati arrotondati all'euro intero "
                                "(0,50 in su)."] if sconto else []),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("\nRIEPILOGO PER L'UTENTE (copialo cosi' com'e': sono i numeri del file; non ricalcolare prezzi, sconto o "
          "totali)\n")
    print(riepilogo_markdown(righe_voci, sconto, summary))


def euro(value: float) -> str:
    """1655.7 -> '1.655,70' (formato italiano)."""
    return f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def riepilogo_markdown(righe: list, sconto: float, summary: dict) -> str:
    """Tabella delle voci e totali, coi numeri scritti nel file. 30/11: nei test il modello ricalcolava a mano il
    riepilogo e sbagliava (sconto applicato due volte ai prezzi del file, gia' scontati; sconto sul totale invece che
    sui prezzi arrotondati)."""
    head = "| Codice | U.M. | Quantità | Prezzo listino | " + ("Prezzo scontato | " if sconto else "") + "Importo |"
    lines = [head, "|" + "---|" * (head.count("|") - 1)]
    for tariffa, um, qta, pieno, prezzo, importo, is_sic in righe:
        quantita = f"{qta:,.4f}".rstrip("0").rstrip(".").replace(",", "X").replace(".", ",").replace("X", ".")
        cells = [tariffa + (" (sicurezza)" if is_sic else ""), um, quantita, euro(pieno)]
        if sconto:
            cells.append(euro(prezzo) + (" (non ribassabile)" if is_sic else ""))
        cells.append(euro(importo))
        lines.append("| " + " | ".join(cells) + " |")
    lines += ["", f"- Totale lavori soggetti a ribasso: {euro(summary['totale_lavori_soggetti_a_ribasso'])} €",
              f"- Oneri della sicurezza: {euro(summary['oneri_sicurezza'])} €",
              f"- **Totale generale: {euro(summary['totale_generale'])} €**",
              f"- Manodopera stimata: {euro(summary['incidenza_manodopera_stimata'])} €"]
    if sconto:
        lines.append(f"- Sconto del {sconto:g}% già applicato ai prezzi unitari (arrotondati all'euro intero), "
                     "non al totale; oneri della sicurezza esclusi.")
    if summary.get("nuovi_prezzi"):
        lines.append(f"- Nuovi prezzi: {', '.join(summary['nuovi_prezzi'])}")
    others = [a for a in summary.get("avvisi") or [] if not a.startswith("Sconto del")]
    if others:
        lines += ["", "Avvisi:"] + [f"- {a}" for a in others]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="CLI Geometra per listini e computi .xpwe (ACCA PriMus)")
    sub_p = parser.add_subparsers(dest="cmd", required=True)

    p_info = sub_p.add_parser("info", help="Quale listino e' indicizzato (nome interno, anni delle voci)")
    p_info.add_argument("--db", default=str(DEFAULT_DB))
    p_info.set_defaults(func=cmd_info)

    p_insp = sub_p.add_parser("inspect", help="Ispeziona la struttura XML reale di un .xpwe")
    p_insp.add_argument("xpwe")
    p_insp.set_defaults(func=cmd_inspect)

    p_idx = sub_p.add_parser("index", help="Aggiunge (o rifa') uno o piu' listini .xpwe nell'indice")
    p_idx.add_argument("xpwe", nargs="*", help="Listini da aggiungere; senza: quelli in assets/")
    p_idx.add_argument("--db", default=str(DEFAULT_DB))
    p_idx.add_argument("--item-tag", default=None, help="Override del tag XML voce (es. EPItem)")
    p_idx.set_defaults(func=cmd_index)

    p_src = sub_p.add_parser("search", help="Cerca voci nei listini (una ricerca per argomento)")
    p_src.add_argument("query", nargs="+", help='Parole da cercare; piu\' ricerche insieme: "massetto" "posa gres"')
    p_src.add_argument("--db", default=str(DEFAULT_DB))
    p_src.add_argument("--limit", type=int, default=8)
    p_src.add_argument("--json", action="store_true", help="Uscita JSON con i campi completi (piu' lunga)")
    p_src.add_argument("--larghezza", type=int, default=110, help="Caratteri della descrizione breve")
    p_src.add_argument("--listino", action="append", help="Solo in questo listino (anche una parte del nome)")
    p_src.set_defaults(func=cmd_search)

    p_pro = sub_p.add_parser("proponi", help="Voci candidate per tutti i lavori in un comando (un lavoro per argomento)")
    p_pro.add_argument("lavori", nargs="+", help='Un argomento per lavoro: "demolizione pavimento ceramica" "massetto 5 cm"')
    p_pro.add_argument("--db", default=str(DEFAULT_DB))
    p_pro.add_argument("--voci", type=int, default=3, help="Articoli per lavoro")
    p_pro.add_argument("--varianti", type=int, default=8, help="Varianti mostrate per articolo")
    p_pro.add_argument("--altri", type=int, default=5, help="Altri articoli in una riga sola, dopo i primi")
    p_pro.add_argument("--larghezza", type=int, default=90, help="Caratteri della descrizione della variante")
    p_pro.add_argument("--listino", action="append", help="Solo in questo listino (anche una parte del nome)")
    p_pro.add_argument("--elementari", action="store_true",
                       help="Anche i costi elementari (materiali, attrezzature): per le analisi dei nuovi prezzi")
    p_pro.set_defaults(func=cmd_proponi)

    p_get = sub_p.add_parser("get", help="Dettagli completi di una voce per codice tariffa")
    p_get.add_argument("tariffa", nargs="+", help="Uno o piu' codici (con o senza \" (CAM)\" in coda)")
    p_get.add_argument("--db", default=str(DEFAULT_DB))
    p_get.add_argument("--listino", action="append", help="Solo in questo listino (anche una parte del nome)")
    p_get.set_defaults(func=cmd_get)

    p_bld = sub_p.add_parser("build-xpwe", help="Genera un file .xpwe da un JSON di computo")
    p_bld.add_argument("spec_json")
    p_bld.add_argument("output_xpwe")
    p_bld.add_argument("--db", default=str(DEFAULT_DB))
    p_bld.add_argument("--template", default=None,
                       help="Percorso matrice .xpwe (default: assets/Matrice_Computo_metrico.xpwe)")
    p_bld.add_argument("--force", action="store_true")
    p_bld.set_defaults(func=cmd_build_xpwe)

    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    args.func(args)


if __name__ == "__main__":
    main()
