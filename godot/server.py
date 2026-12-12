import os
import re
import subprocess
from pathlib import Path

from plugin_sdk import SandboxViolation, ToolError, create_server, file_policy

mcp = create_server(
    "godot",
    instructions=(
        "Plugin per creare, eseguire ed esportare progetti Godot 4.x "
        "da riga di comando in modalita' headless."
    ),
)

GODOT_EXE = os.environ.get("GODOT_EXE", r"C:\Godot\Godot.exe")

_POLITICA = None
_VERSIONE = None

# Processi di gioco avviati in background: pid -> (Popen, file di log).
# Servono per poterli terminare e per non lasciare processi orfani.
_PROCESSI = {}
_EDITORI = {}  # editor aperti per l'utente: pid -> (processo, cartella del progetto); mai chiusi dal plugin

# 10-11/12 (goal O' Settebello, Fase 2): una finestra del gioco aperta sulla NVIDIA accanto al modello di Pippo gli
# toglieva memoria video e la scrittura scendeva da 90 a 1,5 token/s (un passo di 4 ore); l'ultima finestra restava
# aperta a fine turno. Le finestre di Godot vanno sulla scheda integrata quando un llama-server e' acceso (preferenza
# grafica di Windows "risparmio energia" per Godot.exe, messa solo per l'avvio e poi rimessa com'era), girano a FPS
# limitati e si chiudono da sole dopo un tempo massimo. GODOT_SCHEDA = auto (di serie) | integrata | dedicata.
_CHIAVE_GPU = r"Software\Microsoft\DirectX\UserGpuPreferences"
_FPS_FINESTRA = 30
_DURATA_FINESTRA_S = 600


def _modello_in_gpu() -> bool:
    """Vero se un llama-server (il modello di Pippo) e' acceso su questo PC."""
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq llama-server.exe", "/NH"],
                             capture_output=True, text=True, timeout=10).stdout
        return "llama-server" in out.lower()
    except Exception:
        return False


def _usa_integrata() -> bool:
    scelta = os.environ.get("GODOT_SCHEDA", "auto").strip().lower()
    if scelta in ("integrata", "risparmio"):
        return True
    if scelta in ("dedicata", "nvidia", "no"):
        return False
    return os.name == "nt" and _modello_in_gpu()


class _SullIntegrata:
    """Mette la preferenza grafica di Windows "risparmio energia" a Godot.exe per il tempo dell'avvio e poi la rimette
    com'era (anche se non c'era). Windows la legge quando Godot crea il dispositivo grafico, nel primo secondo."""

    def __init__(self, attiva: bool):
        self.attiva = attiva
        self.messa = False
        self._prima = None

    def __enter__(self):
        if not self.attiva:
            return self
        try:
            import winreg
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, _CHIAVE_GPU, 0,
                                    winreg.KEY_READ | winreg.KEY_SET_VALUE) as k:
                try:
                    self._prima = winreg.QueryValueEx(k, str(Path(GODOT_EXE)))[0]
                except FileNotFoundError:
                    self._prima = None
                winreg.SetValueEx(k, str(Path(GODOT_EXE)), 0, winreg.REG_SZ, "GpuPreference=1;")
            self.messa = True
        except Exception:  # senza la preferenza Godot parte sulla scheda di sempre: come prima
            self.messa = False
        return self

    def rimetti(self):
        if not self.messa:
            return
        self.messa = False
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _CHIAVE_GPU, 0, winreg.KEY_SET_VALUE) as k:
                if self._prima is None:
                    winreg.DeleteValue(k, str(Path(GODOT_EXE)))
                else:
                    winreg.SetValueEx(k, str(Path(GODOT_EXE)), 0, winreg.REG_SZ, self._prima)
        except Exception:
            pass

    def __exit__(self, *exc):
        self.rimetti()
        return False


def _scheda_dal_log(testo: str) -> str:
    """La riga di Godot 'Using Device: ...' dice su quale scheda disegna."""
    m = re.search(r"Using Device:\s*(.+)", testo or "")
    return m.group(1).strip() if m else ""


def _chiudi_finestre_aperte() -> list:
    """Chiude le finestre di gioco aperte prima da questo plugin (una sola alla volta: si accumulavano)."""
    chiusi = []
    for pid, (proc, _log, *resto) in list(_PROCESSI.items()):
        if resto and resto[0] and proc.poll() is None:
            try:
                _termina_processo(pid)
                chiusi.append(pid)
            except Exception:
                pass
    return chiusi


def _chiudi_dopo(pid: int, secondi: float) -> None:
    import threading

    def _chiudi():
        voce = _PROCESSI.get(pid)
        if voce and voce[0].poll() is None:
            try:
                _termina_processo(pid)
            except Exception:
                pass
    t = threading.Timer(secondi, _chiudi)
    t.daemon = True
    t.start()

# Nomi reserved di GDScript: usati come nome di nodo rendono il file .tscn
# (e lo script collegato) non valido.
_NOMI_RISERVATI = {
    "class", "class_name", "extends", "is", "in", "self", "signal",
    "func", "static", "const", "var", "break", "pass", "return",
    "continue", "elif", "else", "for", "if", "match", "when", "while",
    "await", "super", "assert", "and", "or", "not", "as", "void",
    "true", "false", "null", "PI", "TAU", "INF", "NAN", "FINITE",
}

# Scena radice minima usata come scena principale del progetto nuovo.
_SCENA_RADICE_MINIMA = '''[gd_scene load_steps=1 format=3]

[node name="Node2D" type="Node2D"]

'''


def _policy():
    """Politica di accesso del nucleo (sandbox + cartelle autorizzate)."""
    global _POLITICA
    if _POLITICA is None:
        _POLITICA = file_policy()
    return _POLITICA


def _percorso(percorso, write=False):
    """Valida un percorso arrivato dall'agente con la sandbox del nucleo."""
    try:
        return _policy().resolve(percorso, write=write)
    except SandboxViolation as e:
        raise ToolError(str(e))


def _versione_progetto():
    """Major.minor dell'eseguibile Godot in uso (es. '4.7'), senza patch.

    Serve per config/features di project.godot: scriverla a mano la rende
    sbagliata appena si cambia versione di Godot.
    """
    global _VERSIONE
    if _VERSIONE is not None:
        return _VERSIONE
    try:
        out = subprocess.run(
            [str(Path(GODOT_EXE)), "--version"],
            capture_output=True, text=True, timeout=15,
        )
        testo = (out.stdout or "") + (out.stderr or "")
    except Exception:
        testo = ""
    m = re.search(r"^(\d+)\.(\d+)", testo.strip())
    # Se l'eseguibile non risponde non invento la versione: uso quella
    # dell'ultima release supportata dal plugin e lo dico nel risultato.
    _VERSIONE = f"{m.group(1)}.{m.group(2)}" if m else "4.7"
    return _VERSIONE


def _run_godot(args, timeout=60, ferma_su_errore=False):
    """Esegue Godot con gli argomenti dati e restituisce il risultato.
    ferma_su_errore: uno script fermo su uno SCRIPT ERROR non arriva a quit() e Godot resterebbe
    aperto fino al timeout; se dopo l'errore non esce piu' nulla per _QUIETE_DOPO_ERRORE secondi,
    Godot si chiude e il risultato riporta l'errore (fermato_dopo_errore=True)."""
    exe = Path(GODOT_EXE)
    if not exe.exists():
        raise ToolError(
            f"Eseguibile Godot non trovato: {exe}. "
            "Imposta la variabile d'ambiente GODOT_EXE."
        )
    # Gli argomenti con spazi (es. il preset "Windows Desktop") vanno passati
    # come elementi INTERI della lista: subprocess li traquota' da solo su
    # Windows (list2cmdline). Mai spezzarli ne' aggiungerci virgolette a mano:
    # la doc dice "it must be surrounded with quotes", ma quelle virgolette le
    # mette gia' subprocess (verificato: passare '"Windows Desktop"' manda a
    # Godot il testo con le virgolette dentro e il preset non viene trovato).
    cmd = [str(exe)] + [a for a in args if a is not None]
    if ferma_su_errore:
        return _run_godot_sorvegliato(cmd, timeout)
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(Path.cwd()),
        )
        return {
            "ok": True,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "exit_code": result.returncode,
        }
    except subprocess.TimeoutExpired as exc:
        def _testo(v):
            if isinstance(v, bytes):
                return v.decode("utf-8", "replace")
            return v or ""
        parziale = (_testo(exc.stdout) + "\n" + _testo(exc.stderr)).strip()
        consiglio = ""
        if "--script" in cmd and "SCRIPT ERROR" in parziale:
            consiglio = (" The script stopped at the SCRIPT ERROR below before reaching quit(), so Godot kept "
                         "running until the timeout: fix that error (file and line in 'at:').")
        elif "--script" in cmd:
            consiglio = (" A script that extends SceneTree must end with quit(code) (quit(0) on success, "
                         "quit(1) on failure), otherwise Godot keeps running until the timeout.")
        raise ToolError(
            f"Timeout ({timeout}s) durante l'esecuzione di: {' '.join(cmd)}.{consiglio}"
            + (f"\nOutput prima del timeout (ultime righe):\n{parziale[-3000:]}" if parziale else
               "\nNessun output prima del timeout.")
        )
    except Exception as e:
        raise ToolError(f"Errore nell'esecuzione: {e}")


_QUIETE_DOPO_ERRORE = 4.0


def _run_godot_sorvegliato(cmd, timeout):
    """Come _run_godot, ma legge l'output mentre Godot gira e lo chiude se resta fermo dopo uno SCRIPT ERROR."""
    import threading
    import time

    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                encoding="utf-8", errors="replace", cwd=str(Path.cwd()))
    except Exception as e:
        raise ToolError(f"Errore nell'esecuzione: {e}")
    uscite = {"stdout": [], "stderr": []}
    stato = {"ultimo": time.monotonic(), "errore": False}

    def leggi(flusso, nome):
        for riga in flusso:
            uscite[nome].append(riga)
            stato["ultimo"] = time.monotonic()
            if "SCRIPT ERROR" in riga:
                stato["errore"] = True

    lettori = [threading.Thread(target=leggi, args=(proc.stdout, "stdout"), daemon=True),
               threading.Thread(target=leggi, args=(proc.stderr, "stderr"), daemon=True)]
    for x in lettori:
        x.start()
    inizio = time.monotonic()
    fermato = False
    while proc.poll() is None:
        ora = time.monotonic()
        if stato["errore"] and ora - stato["ultimo"] >= _QUIETE_DOPO_ERRORE:
            fermato = True
            break
        if ora - inizio >= timeout:
            break
        time.sleep(0.2)
    if proc.poll() is None:
        proc.kill()
        proc.wait(timeout=10)
    for x in lettori:
        x.join(timeout=5)
    stdout, stderr = "".join(uscite["stdout"]), "".join(uscite["stderr"])
    if proc.returncode is not None and not fermato and time.monotonic() - inizio >= timeout:
        parziale = (stdout + "\n" + stderr).strip()
        raise ToolError(
            f"Timeout ({timeout}s) durante l'esecuzione di: {' '.join(cmd)}. A script that extends SceneTree "
            "must end with quit(code) (quit(0) on success, quit(1) on failure), otherwise Godot keeps running "
            "until the timeout." + (f"\nOutput prima del timeout (ultime righe):\n{parziale[-3000:]}"
                                    if parziale else "\nNessun output prima del timeout."))
    return {"ok": True, "stdout": stdout, "stderr": stderr,
            "exit_code": 1 if fermato else proc.returncode, "fermato_dopo_errore": fermato}


def _errori_script(*testi):
    """Righe 'SCRIPT ERROR' (errori di GDScript, di parsing o a runtime) con la riga 'at:' che le segue.
    Godot in headless puo' uscire con codice 0 anche dopo un errore a runtime: queste righe lo rivelano."""
    righe = "\n".join(x or "" for x in testi).splitlines()
    trovati = []
    for i, riga in enumerate(righe):
        if "SCRIPT ERROR" in riga:
            dove = righe[i + 1].strip() if i + 1 < len(righe) and righe[i + 1].strip().startswith("at:") else ""
            trovati.append((riga.strip() + (" " + dove if dove else ""))[:400])
    return trovati[:30]


def _resolve_project_path(cartella_progetto, percorso_relativo):
    """Risolve un percorso relativo dentro il progetto, bloccando il path traversal.

    La cartella del progetto passa prima dalla sandbox del nucleo (file_policy):
    il progetto deve stare in local_workspace o in una cartella autorizzata.
    """
    base = _percorso(cartella_progetto)
    if not base.exists():
        raise ToolError(f"Cartella progetto non trovata: {base}")
    target = (base / percorso_relativo).resolve()
    # is_relative_to gestisce anche le differenze di maiuscole/minuscole di
    # Windows; startswith su stringhe le sbaglia (es. 'C:\a' vs 'C:\A').
    if not target.is_relative_to(base):
        raise ToolError(
            f"Percorso fuori dal progetto (path traversal): {percorso_relativo}"
        )
    return target


def _importa_progetto(proj_path, timeout=180):
    """Importa le risorse del progetto (--import) e ritorna il risultato.

    La doc ufficiale di Godot 4: '--import  Starts the editor, waits for any
    resources to be imported, and then quits.' Serve dopo aver creato un
    progetto o aggiunto file, prima di eseguirlo o esportarlo: senza la
    cartella .godot/ con le risorse importate l'export non funziona.
    """
    return _run_godot(["--headless", "--path", str(proj_path), "--import"], timeout=timeout)


@mcp.tool()
def godot_version() -> dict:
    """Restituisce la versione di Godot e il percorso dell'eseguibile."""
    # --version non richiede --headless (nessuna finestra si apre comunque).
    result = _run_godot(["--version"], timeout=15)
    version_str = result["stdout"].strip() or result["stderr"].strip()
    return {
        "esito": "ok" if result["exit_code"] == 0 else "errore",
        "versione": version_str,
        "eseguibile": str(GODOT_EXE),
        "stderr": result["stderr"],
    }


@mcp.tool()
def godot_crea_progetto(
    cartella: str,
    nome: str,
    renderer: str = "forward_plus",
    template: str = "default",
    crea_scena_principale: bool = False,
    scene_principale_relativa: str = "main.tscn",
) -> dict:
    """Crea un nuovo progetto Godot 4.x con project.godot valido.

    Se crea_scena_principale e' True viene scritta anche una scena radice
    minima e run/main_scene viene impostata su di essa (altrimenti resta
    vuota, come in un progetto Godot appena creato dall'editor)."""
    renderer_map = {
        "forward_plus": ("forward_plus", "mobile"),
        "gl_compatibility": ("gl_compatibility", "gl_compatibility"),
        "mobile": ("mobile", "mobile"),
    }
    if renderer not in renderer_map:
        raise ToolError(
            f"Renderer non valido: {renderer}. "
            "Usa: forward_plus, gl_compatibility, mobile."
        )

    proj_dir = _percorso(cartella, write=True)
    try:
        proj_dir.mkdir(parents=True, exist_ok=True)
    except Exception as e:
        raise ToolError(f"Impossibile creare la cartella: {e}")

    config_version = 5
    # Versione del progetto: stessa major.minor dell'eseguibile Godot usato.
    features_preset = _versione_progetto()
    renderer_method = renderer_map[renderer][0]
    rendering_driver = renderer_map[renderer][1]
    # La stringa "features" di project.godot dipende dal renderer: solo
    # gl_compatibility aggiunge l'etichetta "GL Compatibility". Scrivere
    # quell'etichetta per forward_plus o mobile rende il progetto incoerente.
    features_extra = ', "GL Compatibility"' if renderer == "gl_compatibility" else ""

    main_scene = ""
    scena_creata = None
    if crea_scena_principale:
        scena_relativa = scene_principale_relativa.strip().replace("\\", "/")
        if not scena_relativa:
            raise ToolError("scene_principale_relativa non puo' essere vuota.")
        if not scena_relativa.lower().endswith(".tscn"):
            scena_relativa += ".tscn"
        scena_file = proj_dir / scena_relativa
        try:
            scena_file.parent.mkdir(parents=True, exist_ok=True)
            scena_file.write_text(_SCENA_RADICE_MINIMA, encoding="utf-8")
        except Exception as e:
            raise ToolError(f"Impossibile scrivere la scena principale: {e}")
        main_scene = f"res://{scena_relativa}"
        scena_creata = str(scena_file)

    project_content = f"""; Engine configuration file.
; It's best edited using the editor UI and not directly,
; since the parameters that go here are not all obvious.

config_version={config_version}

[application]

config/name="{nome}"
run/main_scene="{main_scene}"
config/features=PackedStringArray("{features_preset}"{features_extra})

[rendering]

renderer/rendering_method="{renderer_method}"
renderer/rendering_method.mobile="{rendering_driver}"
"""

    project_file = proj_dir / "project.godot"
    try:
        project_file.write_text(project_content, encoding="utf-8")
    except Exception as e:
        raise ToolError(f"Impossibile scrivere project.godot: {e}")

    # Import delle risorse (--import): crea .godot/ con le risorse importate.
    # Best effort: se fallisce il progetto resta valido, ma lo segnalo.
    import_esito = "non eseguito"
    try:
        imp = _importa_progetto(proj_dir)
        import_esito = "ok" if imp["exit_code"] == 0 else f"fallito (exit {imp['exit_code']})"
    except ToolError as e:
        import_esito = f"fallito ({e})"

    return {
        "esito": "ok",
        "messaggio": f"Progetto '{nome}' creato in {proj_dir}",
        "file": str(project_file),
        "renderer": renderer_method,
        "features": [features_preset] + (["GL Compatibility"] if features_extra else []),
        "main_scene": main_scene,
        "scena_principale": scena_creata,
        "import_risorse": import_esito,
    }


@mcp.tool()
def godot_crea_script(
    cartella_progetto: str, percorso_relativo: str, codice: str
) -> dict:
    """Scrive un file .gd dentro il progetto, creando le cartelle mancanti."""
    if not percorso_relativo.endswith(".gd"):
        percorso_relativo += ".gd"

    target = _resolve_project_path(cartella_progetto, percorso_relativo)

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(codice, encoding="utf-8")
    except Exception as e:
        raise ToolError(f"Impossibile scrivere lo script: {e}")

    return {
        "esito": "ok",
        "messaggio": f"Script creato: {target}",
        "file": str(target),
    }


@mcp.tool()
def godot_crea_scena(
    cartella_progetto: str, percorso_relativo: str, nodi: list,
    carico_risorse: bool = False,
) -> dict:
    """Scrive un file .tscn testuale Godot 4 con i nodi indicati.

    Il primo elemento di `nodi` e' la radice; gli elementi successivi sono
    ALTRE RADICI nello stesso file (casi rari: di solito la radice e' una).
    Con `carico_risorse=True` la riga [gd_scene] dichiara load_steps=2, come
    serve quando la scena usa risorse esterne (script, mesh, immagini).
    """
    if not isinstance(nodi, list) or len(nodi) == 0:
        raise ToolError("Il parametro nodi deve essere una lista non vuota.")

    def _controlla_nodo(nodo, livello=0):
        if not isinstance(nodo, dict):
            raise ToolError(
                f"Il nodo al livello {livello} deve essere un oggetto, "
                f"non {type(nodo).__name__}."
            )
        nome = str(nodo.get("nome", "Node"))
        if nome in _NOMI_RISERVATI:
            raise ToolError(f"Nome di nodo riservato di GDScript: '{nome}'.")
        for figlio in nodo.get("figli", []) or []:
            _controlla_nodo(figlio, livello + 1)

    for i, nodo in enumerate(nodi):
        _controlla_nodo(nodo, i)

    if not percorso_relativo.endswith(".tscn"):
        percorso_relativo += ".tscn"

    target = _resolve_project_path(cartella_progetto, percorso_relativo)

    # load_steps = risorse esterne usate + 1 (la scena stessa).
    load_steps = 2 if carico_risorse else 1
    lines = [f'[gd_scene load_steps={load_steps} format=3]', '']

    def build_node(node_dict, parent_path=None):
        # In Godot 4 i figli NON si scrivono con l'indentazione: ogni nodo e'
        # una sezione [node] che indica il genitore con parent="<cammino>
        # (es. parent="Radice"). Senza parent Godot rifiuta la scena
        # ("node X does not specify its parent node").
        nome = node_dict.get("nome", "Node")
        tipo = node_dict.get("tipo", "Node")
        props = node_dict.get("proprieta", {})
        children = node_dict.get("figli", [])

        # Il percorso del genitore e' RELATIVO alla radice della scena: la
        # radice stessa si indica con "." (verificato con Godot 4.7: un
        # percorso sbagliato fa "Parent path ... has vanished" e la scena
        # non viene caricata).
        # I percorsi dei genitori sono RELATIVI alla radice della scena: la
        # radice stessa si indica con "." (verificato con Godot 4.7: un
        # percorso sbagliato fa "Parent path ... has vanished" e la scena
        # non viene caricata). Il nome della radice NON fa parte dei percorsi.
        if parent_path is None:
            attr = ""
            child_path = ""
        elif parent_path == "":
            attr = ' parent="."'
            child_path = nome
        else:
            attr = f' parent="{parent_path}"'
            child_path = f"{parent_path}/{nome}"
        lines.append(f'[node name="{nome}" type="{tipo}"{attr}]')

        for k, v in props.items():
            if isinstance(v, str):
                lines.append(f'{k} = "{v}"')
            elif isinstance(v, bool):
                lines.append(f"{k} = {str(v).lower()}")
            else:
                lines.append(f"{k} = {v}")

        for child in children:
            build_node(child, child_path)

    # nodi[0] e' la radice; gli eventuali elementi successivi vengono
    # scritti come RADICI AGGIUNTIVE nello stesso file, non come suoi figli.
    build_node(nodi[0])

    for extra in nodi[1:]:
        lines.append("")
        build_node(extra)

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("\n".join(lines), encoding="utf-8")
    except Exception as e:
        raise ToolError(f"Impossibile scrivere la scena: {e}")

    return {
        "esito": "ok",
        "messaggio": (
            f"Scena creata: {target} "
            f"(radici: {len(nodi)}, load_steps={load_steps})"
        ),
        "file": str(target),
        "radici": [str(n.get("nome", "Node")) for n in nodi],
    }


@mcp.tool()
def godot_esegui_script(
    cartella_progetto: str,
    script_relativo: str,
    argomenti: list = None,
) -> dict:
    """Esegue uno script GDScript in headless e restituisce stdout, stderr e exit code."""
    proj_path = _percorso(cartella_progetto)
    if not proj_path.exists():
        raise ToolError(f"Cartella progetto non trovata: {proj_path}")

    script_target = _resolve_project_path(
        cartella_progetto, script_relativo
    )
    if not script_target.exists():
        raise ToolError(f"Script non trovato: {script_target}")

    args = [
        "--headless",
        "--path", str(proj_path),
        "--script", str(script_target),
    ]
    if argomenti:
        args.extend(["--"] + [str(a) for a in argomenti])

    result = _run_godot(args, timeout=60, ferma_su_errore=True)
    errori = _errori_script(result["stdout"], result["stderr"])
    risposta = {
        "esito": "ok" if result["exit_code"] == 0 and not errori else "errore",
        "stdout": result["stdout"],
        "stderr": result["stderr"],
        "exit_code": result["exit_code"],
    }
    if errori:
        risposta["errori_script"] = errori
        if result.get("fermato_dopo_errore"):
            risposta["nota"] = ("The script stopped at a SCRIPT ERROR before reaching quit(); Godot was closed "
                                "after it went quiet. Fix the errors listed in errori_script (file and line in 'at:').")
        elif result["exit_code"] == 0:
            risposta["nota"] = ("Exit code 0 but Godot printed SCRIPT ERROR lines: the script did not run "
                                "correctly. Fix the errors listed in errori_script (file and line in 'at:').")
    return risposta


def _preset_disponibili(proj_path):
    """Legge export_presets.cfg e restituisce [(nome, piattaforma), ...].

    Il file e' INI: ogni sezione [preset:N] ha la chiave name="..." e, per
    le piattaforme con piu' varianti, platform=. Senza questo file Godot 4
    non sa quale preset usare e l'export fallisce con un errore generico.
    """
    import configparser

    presets_file = proj_path / "export_presets.cfg"
    if not presets_file.exists():
        raise ToolError(
            f"export_presets.cfg non trovato in {proj_path}: senza preset di "
            "esportazione Godot 4 non puo' esportare. Crea il preset da "
            "Editor > Project > Export... > Add Preset, oppure passa un "
            "progetto gia' configurato."
        )

    cfg = configparser.ConfigParser(strict=False, interpolation=None)
    try:
        cfg.read(presets_file, encoding="utf-8-sig")
    except Exception as e:
        raise ToolError(f"Impossibile leggere export_presets.cfg: {e}")

    preset = []
    for sezione in cfg.sections():
        if not sezione.lower().startswith("preset"):
            continue
        nome = cfg.get(sezione, "name", fallback="").strip().strip('"')
        piattaforma = cfg.get(sezione, "platform", fallback="").strip().strip('"')
        if nome:
            preset.append((nome, piattaforma))
    if not preset:
        raise ToolError(
            f"export_presets.cfg non contiene nessun preset in {proj_path}."
        )
    return preset


def _termina_processo(pid: int) -> dict:
    """Helper privato: termina un processo di gioco avviato in background.

    Non e' un tool MCP (nessun @mcp.tool()): viene chiamato da
    godot_lancia_gioco quando riceve termina_pid."""
    voce = _PROCESSI.pop(pid, None)
    if voce is None:
        raise ToolError(
            f"Nessun processo di gioco avviato da questo plugin con PID {pid}. "
            "Puoi terminare solo i PID restituiti da godot_lancia_gioco."
        )
    proc = voce[0]
    if proc.poll() is not None:
        return {"esito": "ok", "messaggio": f"Il processo {pid} era gia' terminato."}
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)
    return {
        "esito": "ok",
        "messaggio": f"Processo {pid} terminato (exit code {proc.returncode}).",
        "pid": pid,
        "exit_code": proc.returncode,
    }


@mcp.tool()
def godot_lancia_gioco(
    cartella_progetto: str,
    in_background: bool = True,
    scene_relativa: str = "",
    headless: bool = False,
    termina_pid: int = 0,
    debug: bool = False,
    quit_after: int = -1,
    durata_max_s: int = _DURATA_FINESTRA_S,
) -> dict:
    """Avvia il progetto Godot in headless o in finestra.

    headless=True aggiunge --headless (nessuna finestra, driver audio Dummy).
    Con termina_pid=<pid> non avvia nulla: termina il gioco in background
    avviato prima con questo tool e restituisce il suo exit code.
    debug=True aggiunge -d (command line debugger: funziona sia sul gioco
    sia su una singola scena). quit_after >= 0 aggiunge --quit-after <int>
    (il gioco si chiude dopo quel numero di iterazioni; 0 per disabilitare).
    In finestra: una sola alla volta (quella aperta prima si chiude), 30 FPS,
    sulla scheda integrata se il modello di Pippo e' sulla scheda video, e
    chiusa da sola dopo durata_max_s secondi (0 = resta aperta).
    """
    if termina_pid:
        return _termina_processo(int(termina_pid))

    proj_path = _percorso(cartella_progetto)
    if not proj_path.exists():
        raise ToolError(f"Cartella progetto non trovata: {proj_path}")

    finestra = not headless
    chiuse = _chiudi_finestre_aperte() if finestra else []
    args = ["--headless"] if headless else ["--max-fps", str(_FPS_FINESTRA)]
    if debug:
        args.append("-d")
    args += ["--path", str(proj_path)]
    if quit_after >= 0:
        args += ["--quit-after", str(int(quit_after))]

    if scene_relativa:
        scene_target = _resolve_project_path(
            cartella_progetto, scene_relativa
        )
        # la scena va passata come percorso (assoluto o relativo al progetto),
        # non come nome: Godot la cerca nella cartella del project.godot.
        args.append(str(scene_target))

    exe = Path(GODOT_EXE)
    if not exe.exists():
        raise ToolError(f"Eseguibile Godot non trovato: {exe}")

    cmd = [str(exe)] + args

    try:
        if in_background:
            # stdout/stderr verso un file: con PIPE il buffer si riempie e il
            # processo si blocca perche' nessuno legge.
            log_file = proj_path / "gioco.log"
            inizio_log = log_file.stat().st_size if log_file.exists() else 0
            log_handle = open(log_file, "ab")
            with _SullIntegrata(finestra and _usa_integrata()) as gpu:
                proc = subprocess.Popen(
                    cmd,
                    stdout=log_handle,
                    stderr=subprocess.STDOUT,
                    cwd=str(proj_path),
                )
                scheda = ""
                if finestra:
                    # la preferenza resta finche' Godot non ha scelto la scheda (riga "Using Device"), max 20 s
                    import time as _time
                    fine = _time.time() + 20
                    while _time.time() < fine and proc.poll() is None:
                        try:
                            with open(log_file, "rb") as f:
                                f.seek(inizio_log)
                                scheda = _scheda_dal_log(f.read().decode("utf-8", "replace"))
                        except OSError:
                            scheda = ""
                        if scheda:
                            break
                        _time.sleep(0.3)
            _PROCESSI[proc.pid] = (proc, log_file, finestra)
            durata = int(durata_max_s or 0)
            if finestra and durata > 0:
                _chiudi_dopo(proc.pid, durata)
            return {
                "esito": "ok",
                "messaggio": (
                    f"Progetto avviato in background (PID: {proc.pid}); "
                    f"log: {log_file}; per terminarlo usa termina_pid={proc.pid}"
                    + (f"; si chiude da solo tra {durata} s" if finestra and durata > 0 else "")
                    + (f"; chiuse le finestre aperte prima: {chiuse}" if chiuse else "")
                ),
                "pid": proc.pid,
                "log": str(log_file),
                "argomenti": args,
                **({"scheda": scheda or "non letta dal log",
                    "scheda_integrata_chiesta": gpu.attiva} if finestra else {}),
            }
        else:
            with _SullIntegrata(finestra and _usa_integrata()) as gpu:
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=300,
                    cwd=str(proj_path),
                )
            return {
                "esito": "ok" if result.returncode == 0 else "errore",
                "stdout": result.stdout,
                "stderr": result.stderr,
                "exit_code": result.returncode,
                "argomenti": args,
                **({"scheda": _scheda_dal_log(result.stdout + result.stderr),
                    "scheda_integrata_chiesta": gpu.attiva} if finestra else {}),
            }
    except subprocess.TimeoutExpired:
        raise ToolError("Timeout (300s) durante l'esecuzione del gioco.")
    except Exception as e:
        raise ToolError(f"Errore nell'avvio: {e}")


@mcp.tool()
def godot_esporta(
    cartella_progetto: str,
    cartella_destinazione: str,
    nome_file: str,
    piattaforma: str = "Windows Desktop",
    debug: bool = False,
) -> dict:
    """Esporta il progetto Godot per la piattaforma indicata.

    `piattaforma` e' il NOME DEL PRESET di export_presets.cfg (es.
    "Windows Desktop"), non il nome generico di una piattaforma: viene
    verificato prima di chiamare Godot, cos\u00ec l'errore e' chiaro.
    Con debug=True usa --export-debug invece di --export-release.
    """
    proj_path = _percorso(cartella_progetto)
    if not proj_path.exists():
        raise ToolError(f"Cartella progetto non trovata: {proj_path}")

    preset = _preset_disponibili(proj_path)
    nomi = [n for n, _ in preset]
    if piattaforma not in nomi:
        raise ToolError(
            f"Preset '{piattaforma}' non presente in export_presets.cfg. "
            f"Preset disponibili: {', '.join(nomi) if nomi else 'nessuno'}."
        )

    export_dir = _percorso(cartella_destinazione, write=True)
    export_dir.mkdir(parents=True, exist_ok=True)

    appdata = os.environ.get("APPDATA", "")
    templates_dir = Path(appdata) / "Godot" / "export_templates"

    # I template sono in cartelle "<versione>" (es. 4.7): confronto la
    # major.minor dell'eseguibile in uso, non la stringa "4.7" scritta a mano.
    versione = _versione_progetto()
    major, minor = versione.split(".")[:2]
    disponibili = []
    found_templates = False
    if templates_dir.exists():
        for sub in sorted(templates_dir.iterdir()):
            if not sub.is_dir():
                continue
            m = re.match(r"^(\d+)\.(\d+)", sub.name)
            if not m:
                continue
            disponibili.append(sub.name)
            if m.group(1) == major and m.group(2) == minor:
                found_templates = True

    if not found_templates:
        # Messaggio chiaro e non fallimentare: niente eccezione, il tool
        # risponde con esito 'errore' e le istruzioni per installarli.
        return {
            "esito": "errore",
            "messaggio": (
                f"I template di esportazione per Godot {versione} non sono "
                "installati. Per installarli: apri l'editor Godot > Editor > "
                "Manage Export Templates > Download and Install, oppure "
                "scarica il file .tpz da https://www.godotengine.org/download/ "
                "e installalo con Editor > Manage Export Templates > Install. "
                f"Cartella attesa: {templates_dir}"
                + (f" (trovate: {', '.join(disponibili)})" if disponibili else "")
            ),
            "versione_godot": versione,
            "cartella_template_attesa": str(templates_dir),
        }

    export_file = (export_dir / nome_file).resolve()

    # Prima dell'export importare le risorse: senza la cartella .godot/
    # aggiornata l'export non produce un file valido.
    try:
        imp = _importa_progetto(proj_path)
        if imp["exit_code"] != 0:
            return {
                "esito": "errore",
                "messaggio": "Import risorse (--import) fallito: correggere il progetto prima dell'export.",
                "stdout": imp["stdout"],
                "stderr": imp["stderr"],
                "exit_code": imp["exit_code"],
            }
    except ToolError as e:
        return {
            "esito": "errore",
            "messaggio": f"Import risorse (--import) non riuscito: {e}",
        }

    # Il preset con spazi (es. "Windows Desktop") va passato COME UN SINGOLO
    # elemento: la doc dice "it must be surrounded with quotes" ma le
    # virgolette le aggiunge gia' subprocess (list2cmdline). Aggiuntele a
    # mano le manda a Godot dentro il nome e il preset non viene trovato.
    args = [
        "--headless",
        "--path", str(proj_path),
        "--export-debug" if debug else "--export-release",
        piattaforma, str(export_file),
    ]

    result = _run_godot(args, timeout=300)

    if result["exit_code"] == 0 and export_file.exists():
        size = export_file.stat().st_size
        return {
            "esito": "ok",
            "messaggio": f"Export {'debug' if debug else 'release'} completato: {export_file}",
            "file": str(export_file),
            "dimensione_byte": size,
            "preset": piattaforma,
            "modalita": "debug" if debug else "release",
        }
    else:
        return {
            "esito": "errore",
            "messaggio": (
                f"Export {'debug' if debug else 'release'} fallito "
                f"(preset '{piattaforma}'): controlla stdout/stderr."
            ),
            "stdout": result["stdout"],
            "stderr": result["stderr"],
            "exit_code": result["exit_code"],
            "preset": piattaforma,
        }


@mcp.tool()
def godot_info_progetto(cartella_progetto: str) -> dict:
    """Legge project.godot e restituisce nome, versione, renderer, scene e script."""
    proj_path = _percorso(cartella_progetto)
    if not proj_path.exists():
        raise ToolError(f"Cartella progetto non trovata: {proj_path}")

    project_file = proj_path / "project.godot"
    if not project_file.exists():
        raise ToolError(f"project.godot non trovato in {proj_path}")

    try:
        content = project_file.read_text(encoding="utf-8")
    except Exception as e:
        raise ToolError(f"Impossibile leggere project.godot: {e}")

    nome = ""
    config_version = ""
    renderer_method = ""

    for line in content.splitlines():
        line_stripped = line.strip()
        if line_stripped.startswith("config/name="):
            nome = line_stripped.split("=", 1)[1].strip().strip('"')
        elif line_stripped.startswith("config_version="):
            config_version = line_stripped.split("=", 1)[1].strip()
        elif line_stripped.startswith("renderer/rendering_method="):
            renderer_method = line_stripped.split("=", 1)[1].strip().strip('"')

    scene_files = []
    script_files = []
    for root, dirs, files in os.walk(proj_path):
        for f in files:
            rel = str(Path(root, f).relative_to(proj_path))
            if f.endswith(".tscn"):
                scene_files.append(rel)
            elif f.endswith(".gd"):
                script_files.append(rel)

    return {
        "esito": "ok",
        "nome": nome,
        "config_version": config_version,
        "renderer": renderer_method,
        "scene": scene_files,
        "script": script_files,
    }


def _driver_disponibili() -> dict:
    """Estrae da 'Godot.exe --help' la lista dei driver di rendering e audio.

    La doc ufficiale non elenca i valori validi dei driver: rimanda a --help.
    Ritorna un dizionario con le chiavi 'rendering_driver' e 'audio_driver',
    ciascuna una lista di stringhe (vuote se l'esecuzione fallisce).
    """
    try:
        result = _run_godot(["--help"], timeout=15)
    except Exception:
        return {"rendering_driver": [], "audio_driver": []}

    testo = (result.get("stdout") or "") + (result.get("stderr") or "")
    rendering, audio = [], []
    in_rendering = in_audio = False

    for line in testo.splitlines():
        low = line.lower()
        if "--rendering-driver" in low:
            in_rendering = True
            in_audio = False
            continue
        if "--audio-driver" in low:
            in_audio = True
            in_rendering = False
            continue
        # una nuova opzione (inizia con -- o - seguita da lettera) chiude il blocco
        if re.match(r"^\s*(-{1,2}\w)", line):
            in_rendering = in_audio = False
            continue
        if in_rendering:
            m = re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\b", line)
            rendering.extend(m)
        elif in_audio:
            m = re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\b", line)
            audio.extend(m)

    return {
        "rendering_driver": sorted(set(rendering)),
        "audio_driver": sorted(set(audio)),
    }


@mcp.tool()
def godot_importa(cartella_progetto: str) -> dict:
    """Importa le risorse del progetto (immagini, suoni, font) in .godot/ con --headless --import.

    Va fatto la prima volta e dopo aver aggiunto o cambiato asset: senza import
    load("res://assets/x.png") e preload falliscono e gli screenshot sono vuoti."""
    proj_path = _percorso(cartella_progetto)
    if not (proj_path / "project.godot").exists():
        raise ToolError(f"project.godot non trovato in {proj_path}")
    result = _importa_progetto(proj_path, timeout=600)
    importati = sum(1 for _ in proj_path.rglob("*.import"))
    errori = [r for r in (result["stdout"] + "\n" + result["stderr"]).splitlines()
              if "ERROR" in r or "SCRIPT ERROR" in r][:30]
    return {
        "esito": "ok" if result["exit_code"] == 0 and not errori else "errore",
        "exit_code": result["exit_code"],
        "file_importati": importati,
        "errori": errori,
    }


# Script che carica UNA scena, aspetta qualche frame e salva quello che la finestra mostra. Gira con --script in
# finestra (in --headless Godot non disegna niente): la cattura e' la vista del giocatore, come la vede lui.
_SCRIPT_SCREENSHOT = '''extends SceneTree
# Scritto dal plugin godot (godot_screenshot): si puo' cancellare, viene riscritto a ogni cattura.
var _frames := 0
var _attesa := 30
var _uscita := ""

func _initialize() -> void:
    var argomenti := OS.get_cmdline_user_args()
    var scena: String = argomenti[0]
    _uscita = argomenti[1]
    _attesa = int(argomenti[2])
    var risorsa = load(scena)
    if risorsa == null or not risorsa is PackedScene:
        printerr("PIPPO_SCREENSHOT_ERRORE scena non caricata: " + scena)
        quit(2)
        return
    root.add_child(risorsa.instantiate())

func _process(_delta: float) -> bool:
    _frames += 1
    if _frames < _attesa:
        return false
    var immagine := root.get_texture().get_image()
    var errore := immagine.save_png(_uscita)
    if errore == OK:
        print("PIPPO_SCREENSHOT_OK %dx%d" % [immagine.get_width(), immagine.get_height()])
        quit(0)
    else:
        printerr("PIPPO_SCREENSHOT_ERRORE save_png: %d" % errore)
        quit(3)
    return false
'''


@mcp.tool()
def godot_screenshot(
    cartella_progetto: str,
    scena_relativa: str = "",
    percorso_png: str = "",
    frame_di_attesa: int = 30,
) -> dict:
    """Apre UNA scena in finestra, aspetta qualche frame e salva in PNG quello che mostra, poi chiude.

    scena_relativa: la scena da guardare (es. scenes/table.tscn); vuota = la scena principale del progetto.
    percorso_png: dove salvare (di serie .pippo/screenshot/<scena>.png nel progetto). frame_di_attesa: frame prima
    della cattura (30 = mezzo secondo; di piu' per animazioni di entrata). La finestra si apre per un attimo.
    Poi guarda il PNG con filesystem.guarda_immagine: e' il modo di vedere una scena, gli errori sono in 'log'."""
    import tempfile
    import time as _time

    proj_path = _percorso(cartella_progetto)
    project_file = proj_path / "project.godot"
    if not project_file.exists():
        raise ToolError(f"project.godot non trovato in {proj_path}")
    if scena_relativa:
        scena = _resolve_project_path(cartella_progetto, scena_relativa)
        if not scena.exists():
            raise ToolError(f"Scena non trovata: {scena}")
        res_scena = "res://" + scena.relative_to(proj_path).as_posix()
    else:
        m = re.search(r'^run/main_scene\s*=\s*"([^"]+)"', project_file.read_text(encoding="utf-8"), re.M)
        if not m:
            raise ToolError("Il progetto non ha una scena principale (run/main_scene): indica scena_relativa.")
        res_scena = m.group(1)
    nome = Path(res_scena).stem or "scena"
    if percorso_png:
        uscita = _percorso(percorso_png, write=True)
    else:
        uscita = _percorso(str(proj_path / ".pippo" / "screenshot" / f"{nome}.png"), write=True)
    uscita.parent.mkdir(parents=True, exist_ok=True)
    if uscita.exists():
        uscita.unlink()
    import_iniziale = None
    if not (proj_path / ".godot").exists():  # mai importato: senza import le texture non si caricano
        import_iniziale = _importa_progetto(proj_path, timeout=600)["exit_code"]
    # lo script sta fuori dal progetto: non sporca res:// e non entra negli export
    script = Path(tempfile.gettempdir()) / "pippo_godot_screenshot.gd"
    script.write_text(_SCRIPT_SCREENSHOT, encoding="utf-8")
    attesa = max(1, min(int(frame_di_attesa or 30), 1200))
    inizio = _time.time()
    with _SullIntegrata(_usa_integrata()) as gpu:
        result = _run_godot(["--path", str(proj_path), "--script", str(script), "--",
                             res_scena, str(uscita), str(attesa)], timeout=120)
    log = (result["stdout"] + "\n" + result["stderr"]).strip()
    errori = [r for r in log.splitlines() if "ERROR" in r][:30]
    if not uscita.exists():
        return {"esito": "errore", "messaggio": "Nessuna immagine salvata: leggi 'log' (scena che non si carica, "
                "script con errori, finestra che non si e' aperta).", "exit_code": result["exit_code"],
                "log": log[-4000:], "errori": errori}
    m = re.search(r"PIPPO_SCREENSHOT_OK (\d+)x(\d+)", log)
    return {
        "esito": "ok",
        "png": str(uscita),
        "dimensioni": f"{m.group(1)}x{m.group(2)}" if m else "",
        "scena": res_scena,
        "secondi": round(_time.time() - inizio, 1),
        "scheda": _scheda_dal_log(log),
        "scheda_integrata_chiesta": gpu.attiva,
        "import_iniziale": import_iniziale,
        "errori": errori,
        "messaggio": "Guarda il PNG con filesystem.guarda_immagine prima di dire com'e' la scena." + (
            " Ci sono errori nel log: leggili." if errori else ""),
    }


@mcp.tool()
def godot_apri_editor(cartella_progetto: str, scena_relativa: str = "") -> dict:
    """Apre l'editor di Godot sul progetto (e su una scena), per l'utente che vuole seguire il lavoro o lavorare
    insieme. L'editor e' dell'utente: non si chiude da solo e le finestre del gioco non lo chiudono. Se il modello di
    Pippo e' sulla scheda video, l'editor parte sulla scheda integrata (come le finestre del gioco)."""
    proj_path = _percorso(cartella_progetto)
    if not (proj_path / "project.godot").exists():
        raise ToolError(f"Nessun project.godot in {proj_path}")
    exe = Path(GODOT_EXE)
    if not exe.exists():
        raise ToolError(f"Eseguibile Godot non trovato: {exe}")
    for pid, voce in list(_EDITORI.items()):
        if voce[0].poll() is None and voce[1] == str(proj_path).lower():
            return {"esito": "ok", "pid": pid, "messaggio": f"L'editor di questo progetto e' gia' aperto (PID {pid})."}
    args = ["-e", "--path", str(proj_path)]
    if scena_relativa:
        args.append(str(_resolve_project_path(cartella_progetto, scena_relativa)))
    cartella_log = proj_path / ".pippo"
    cartella_log.mkdir(exist_ok=True)
    log_file = cartella_log / "editor.log"
    log_handle = open(log_file, "ab")
    inizio = log_file.stat().st_size
    import time as _time
    with _SullIntegrata(_usa_integrata()) as gpu:
        proc = subprocess.Popen([str(exe)] + args, stdout=log_handle, stderr=subprocess.STDOUT, cwd=str(proj_path))
        scheda, fine = "", _time.time() + 20
        while _time.time() < fine and proc.poll() is None and not scheda:
            try:
                with open(log_file, "rb") as f:
                    f.seek(inizio)
                    scheda = _scheda_dal_log(f.read().decode("utf-8", "replace"))
            except OSError:
                scheda = ""
            if not scheda:
                _time.sleep(0.3)
    _EDITORI[proc.pid] = (proc, str(proj_path).lower())
    return {
        "esito": "ok",
        "pid": proc.pid,
        "scheda": scheda or "non letta dal log",
        "scheda_integrata_chiesta": gpu.attiva,
        "log": str(log_file),
        "messaggio": ("Editor aperto per l'utente: non chiuderlo. Lui puo' cambiare scene e script mentre lavori: "
                      "prima di riscrivere un file che hai letto prima, rileggilo; le scene che ha aperto nell'editor "
                      "le salva lui (Ctrl+S o F5) e sovrascrivono le tue modifiche, quindi chiedi su quali file "
                      "lavora."),
    }


if __name__ == "__main__":
    mcp.run()