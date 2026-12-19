"""Plugin REA (Reverse Engineer Anything) per Pippo: ponte verso il server MCP di REA gia' presente in
local_workspace/strumenti/rea, collegato al Ghidra della sandbox.

REA espone oltre 230 strumenti di reverse engineering (panoramica di un binario, decompilazione e analisi di
funzioni, stringhe, grafo delle chiamate, analisi di bundle web, tracciamento del comportamento a runtime...).
Metterli tutti nel catalogo di Pippo lo appesantirebbe: qui ci sono due soli strumenti,
  - rea_strumenti(cerca): elenca/cerca gli strumenti di REA con i loro argomenti;
  - rea_esegui(strumento, argomenti): esegue uno di quegli strumenti.
Cosi' Pippo vede tutto REA ma il catalogo resta leggero.

Precauzioni: REA parte solo quando serve (il primo avvio carica Ghidra, puo' richiedere un paio di minuti);
Ghidra e' quello della sandbox (nessun download); ogni chiamata passa dalla solita approvazione (plugin creato
dall'agente, rischio alto); e' pensato per software che l'utente possiede, ricerca di sicurezza, CTF.
"""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import threading
from pathlib import Path
from typing import Any

from plugin_sdk import ToolError, create_server

ROOT = Path(__file__).resolve().parents[2]
# 19/12: chi li ha altrove lo scrive in Impostazioni > Plugin > REA
REA_DIR = Path(os.environ.get("REA_DIR") or ROOT / "local_workspace" / "strumenti" / "rea")
GHIDRA_DIR = Path(os.environ.get("REA_GHIDRA_DIR") or ROOT / "local_workspace" / "strumenti" / "ghidra_12.2_PUBLIC")


def _package() -> Path:
    """Il pacchetto di REA: la cartella stessa, o quella dove l'ha messo `npm install rea-agents`."""
    installed = REA_DIR / "node_modules" / "rea-agents"
    return installed if (installed / "package.json").is_file() else REA_DIR


STARTUP_TIMEOUT = 240          # il primo avvio carica Ghidra
CALL_TIMEOUT = 600             # un'analisi puo' essere lunga
MAX_OUTPUT = 40000

mcp = create_server("rea", instructions="Reverse engineering con REA (Ghidra della sandbox). Due strumenti: "
                                        "rea_strumenti per cercare, rea_esegui per eseguire. Leggi GUIDA.md.")


class _Bridge:
    """Tiene aperto, in un thread dedicato, un collegamento MCP al server di REA (un solo processo, riusato)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._session: Any = None
        self._ctx: Any = None
        self._tools: list[Any] | None = None

    def _ensure_loop(self) -> asyncio.AbstractEventLoop:
        if self._loop is None:
            self._loop = asyncio.new_event_loop()
            threading.Thread(target=self._loop.run_forever, daemon=True, name="rea-bridge").start()
        return self._loop

    async def _connect(self) -> None:
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        node = shutil.which("node")
        if not node:
            raise ToolError("Node.js non trovato: serve per avviare REA.")
        package = _package()
        launcher = package / "scripts" / "plugin-mcp-launcher.mjs"
        if not launcher.is_file():
            raise ToolError(f"REA non trovato in {REA_DIR}. Lo installa l'utente: in quella cartella "
                            "`npm install rea-agents --ignore-scripts` (circa 210 MB, github.com/morluto/rea), oppure scrive "
                            "la cartella giusta in Impostazioni > Plugin > REA. Intanto procedi senza REA: formato del file, "
                            "stringhe, strumenti per .NET, Java, Electron.")
        version = str(json.loads((package / "package.json").read_text(encoding="utf-8")).get("version") or "")
        env = {**os.environ, "GHIDRA_INSTALL_DIR": str(GHIDRA_DIR),
               "REA_GHIDRA_STARTUP_TIMEOUT_MS": str(STARTUP_TIMEOUT * 1000), "REA_LOG_LEVEL": "warn"}
        params = StdioServerParameters(command=node, args=[str(launcher), version], cwd=str(package), env=env)
        self._ctx = stdio_client(params)
        read, write = await self._ctx.__aenter__()
        self._session = ClientSession(read, write)
        await self._session.__aenter__()
        await self._session.initialize()
        self._tools = (await self._session.list_tools()).tools

    def _run(self, coro, timeout: float):
        loop = self._ensure_loop()
        return asyncio.run_coroutine_threadsafe(coro, loop).result(timeout=timeout + 10)

    def _alive(self) -> bool:
        return self._session is not None

    def tools(self) -> list[Any]:
        with self._lock:
            if not self._alive():
                self._run(self._connect(), STARTUP_TIMEOUT)
            return list(self._tools or [])

    def call(self, name: str, arguments: dict[str, Any]) -> str:
        with self._lock:
            if not self._alive():
                self._run(self._connect(), STARTUP_TIMEOUT)

            async def _do():
                return await self._session.call_tool(name, arguments)

            try:
                result = self._run(_do(), CALL_TIMEOUT)
            except Exception as exc:  # noqa: BLE001 - collegamento caduto: si riavvia REA una volta
                self._reset()
                self._run(self._connect(), STARTUP_TIMEOUT)
                result = self._run(_do(), CALL_TIMEOUT)  # noqa: F841 (se fallisce di nuovo, l'errore sale)
        text = "".join(getattr(c, "text", "") for c in getattr(result, "content", []))
        if getattr(result, "isError", False):
            raise ToolError(f"REA.{name}: {text[:1500]}")
        return text or "(nessun output)"

    def _reset(self) -> None:
        self._session = self._ctx = self._tools = None


_bridge = _Bridge()


def _schema(tool: Any) -> dict[str, Any]:
    return getattr(tool, "input_schema", None) or getattr(tool, "inputSchema", None) or {}


@mcp.tool()
def rea_strumenti(cerca: str = "", dettagli: bool = False) -> str:
    """Elenca o cerca gli strumenti di REA (oltre 230: reverse engineering di binari, app e comportamento a runtime).
    cerca: filtra per nome o descrizione (es. "function", "string", "overview", "trace", "web"). dettagli=True o una
    ricerca con pochi risultati includono lo schema completo degli argomenti di ogni strumento. Chiamalo PRIMA di
    rea_esegui per sapere nome e argomenti esatti."""
    needle = " ".join(cerca.lower().split())
    rows = []
    matches = [t for t in _bridge.tools()
               if not needle or needle in t.name.lower() or needle in (t.description or "").lower()]
    exact = [t for t in matches if t.name.lower() == needle.replace(" ", "_")]
    if exact:  # il nome esatto: solo lui, con i suoi argomenti ("open_binary" compare in altre 80 descrizioni)
        matches = exact
    full = dettagli or (0 < len(matches) <= 12)
    for tool in matches:
        schema = _schema(tool)
        required = schema.get("required", [])
        head = f"- {tool.name}({', '.join(required)}): {(tool.description or '').strip()[:140]}"
        if full and schema.get("properties"):
            args = "; ".join(f"{k}{'*' if k in required else ''}: {v.get('type', '?')}"
                             + (f" — {v.get('description', '')[:60]}" if v.get("description") else "")
                             for k, v in schema["properties"].items())
            head += f"\n    argomenti: {args}"
        rows.append(head)
    if not rows:
        return f"Nessuno strumento REA per '{cerca}'. Prova senza filtro per vederli tutti ({len(_bridge.tools())})."
    intro = f"{len(rows)} strumenti" + (f" per '{cerca}'" if cerca else f" su {len(_bridge.tools())}") + ":\n"
    return intro + "\n".join(rows)[:MAX_OUTPUT]


@mcp.tool()
def rea_esegui(strumento: str, argomenti: dict | None = None) -> str:
    """Esegue uno strumento di REA. strumento: il nome esatto (da rea_strumenti). argomenti: oggetto con i parametri
    richiesti da quello strumento (percorsi di file nella cartella di lavoro). Il primo uso avvia REA e Ghidra (fino a
    un paio di minuti)."""
    name = (strumento or "").strip()
    if not name:
        raise ToolError("Indica lo strumento REA da eseguire (vedi rea_strumenti).")
    valid = {t.name for t in _bridge.tools()}
    if name not in valid:
        from difflib import get_close_matches
        vicini = get_close_matches(name, valid, n=5)
        raise ToolError(f"Strumento REA '{name}' inesistente." + (f" Forse: {', '.join(vicini)}." if vicini else "")
                        + " Cercalo con rea_strumenti.")
    if argomenti is not None and not isinstance(argomenti, dict):
        raise ToolError("argomenti deve essere un oggetto JSON.")
    return _bridge.call(name, argomenti or {})[:MAX_OUTPUT]


if __name__ == "__main__":
    mcp.run()
