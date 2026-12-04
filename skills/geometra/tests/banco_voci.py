"""Banco della ricerca voci di primus_cli (30/11): lavori di ogni tipo e, per ognuno, i capitoli del listino Campania
2026 che un geometra considererebbe giusti (prefissi di codice, larghi apposta: il banco misura se la ricerca arriva
nella zona giusta del listino, la scelta fine resta al modello). Dice se proponi li mette fra i primi 3 articoli e fra
gli 8 mostrati. Da rifare dopo ogni modifica alla ricerca, su tutti e due gli elenchi:
    python tests/banco_voci.py tests/lavori_banco.txt       (62 lavori, usato per tarare: 61 e 62 il 30/11)
    python tests/banco_voci.py tests/lavori_controllo.txt   (48 lavori, attese fissate prima: 38 e 44 alla prima
                                                             prova, 40 e 46 dopo due parole di gergo)
VECCHIA_SEARCH=1 misura la search di prima (25 e 26 sul controllo). Con un altro listino servono attese nuove."""
import os
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import primus_cli as p  # noqa: E402

if os.environ.get("STEM_CAP"):  # prova di radici di altra lunghezza: STEM_CAP=6
    cap = int(os.environ["STEM_CAP"])
    p._stem = lambda t: t[:max(4, min(len(t) - 2, cap))] if len(t) > 4 else t

LAVORI = [line.split(" => ") for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines()
          if " => " in line and not line.startswith("#")]
conn = sqlite3.connect(p.DEFAULT_DB)
conn.row_factory = sqlite3.Row
names = p.pick_listini(conn, None)
top3 = top8 = 0
rows = []
for lavoro, attese in LAVORI:
    want = [a.strip() for a in attese.split("|")]
    if os.environ.get("VECCHIA_SEARCH"):  # confronto: la search di prima, 8 righe, famiglie nell'ordine
        found, _ = p.search_rows(conn, lavoro, 8, names)
        fams, terms = list(dict.fromkeys(p.family_code(r["tariffa"]) for r in found)), []
    else:
        fams, terms = p.propose_families(conn, lavoro, names, 8)
    hit = next((i for i, f in enumerate(fams) if any(f.startswith(w) for w in want)), None)
    top3 += hit is not None and hit < 3
    top8 += hit is not None
    first = fams[0] if fams else "-"
    title = ""
    if fams:
        r = conn.execute("SELECT des_ridotta FROM voci WHERE tariffa LIKE ? LIMIT 1", (fams[0] + "%",)).fetchone()
        title = (r["des_ridotta"] or "")[:70] if r else ""
    rows.append((lavoro, hit, first, title))
    mark = "OK " if hit is not None and hit < 3 else ("8  " if hit is not None else "NO ")
    print(f"{mark}{hit if hit is not None else '-'} | {lavoro} | 1°: {first} {title}")
print(f"\nprimi 3: {top3}/{len(LAVORI)} · primi 8: {top8}/{len(LAVORI)}")
