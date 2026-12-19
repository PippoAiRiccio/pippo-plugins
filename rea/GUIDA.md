REA (Reverse Engineer Anything): reverse engineering di binari, applicazioni e comportamento a runtime, collegato al
Ghidra della sandbox (local_workspace/strumenti/ghidra_12.2_PUBLIC). REA sta in local_workspace/strumenti/rea.

Due strumenti (REA ne ha oltre 230, qui passano tutti da questi due):
- rea_strumenti(cerca, dettagli): elenca o cerca gli strumenti di REA con i loro argomenti. Usalo SEMPRE prima di
  rea_esegui per avere nome e argomenti esatti. Esempi di ricerca: "overview", "function", "string", "call", "trace",
  "web".
- rea_esegui(strumento, argomenti): esegue lo strumento indicato con i suoi parametri (oggetto JSON). I percorsi dei
  file vanno dentro la cartella di lavoro.

Flusso tipico su un binario:
1. rea_esegui("open_binary", {"path": "<percorso assoluto>/app.exe", "provider_id": "ghidra"}), poi rea_esegui("binary_overview").
   Un solo file aperto alla volta; alla fine close_binary.
2. rea_strumenti("function") per decompilare/analizzare le funzioni interessanti (analyze_function, read_function_instructions)
3. search_strings (pattern) -> xrefs (address della stringa) -> analyze_function (procedure = indirizzo trovato,
   detail "complete" per lo pseudocodice).

Note:
- Il primo uso avvia REA e Ghidra: puo' richiedere un paio di minuti; poi resta pronto.
- Strumenti a doppio uso: per software che possiedi, ricerca di sicurezza, CTF, analisi di file tuoi. Ogni chiamata
  chiede la tua approvazione.
- REA puo' anche tracciare processi e app in esecuzione (famiglia "trace"/"capture"): usala con cautela, meglio su
  programmi di prova.
- Il metodo (da dove partire, come provare un'ipotesi, riconoscere i formati) e' nell'abilita' /reverse_engineering di questo plugin.
- Cartelle diverse per REA e Ghidra: Impostazioni > Plugin > REA.
