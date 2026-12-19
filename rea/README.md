<p align="center">
  <img src="../assets/pippo.png" alt="Pippo, il riccio di P.I.P.P.O. AI" width="96">
</p>

# REA - Reverse engineering

Plugin extra di **P.I.P.P.O. AI** — *Personal Intelligent Perception & Planning Orchestrator AI*. Versione 6.9.0.

## Cosa fa

REA (Reverse Engineer Anything) collegato a Ghidra: panoramica di binari, decompilazione, funzioni, stringhe, grafo delle chiamate, analisi a runtime.

## Prima di iniziare

- [REA](https://github.com/morluto/rea) e [Ghidra](https://github.com/NationalSecurityAgency/ghidra), da installare a mano: di serie in `local_workspace/strumenti/rea` e `local_workspace/strumenti/ghidra_12.2_PUBLIC`, oppure dove vuoi scrivendo le cartelle nelle impostazioni del plugin.
- Java per Ghidra.
- Da usare solo su software tuo, per ricerca di sicurezza o CTF.

## Installazione e configurazione

1. In Pippo apri **Impostazioni > Plugin > Repository dei plugin** e premi **Installa** su `rea`: la cartella finisce in `plugins_extra/rea` e i plugin si ricaricano.
2. Nella cartella di REA dai `npm install rea-agents --ignore-scripts` (serve Node.js 24 o 26 aggiornato) e scompatta Ghidra nella sua, o scrivi le loro cartelle nelle impostazioni del plugin.
3. L'abilità **Reverse engineering** arriva con il plugin: si carica da sola quando la richiesta ne parla, o con `/reverse_engineering`.
4. Chiedi a Pippo *"panoramica del binario local_workspace/prove/app.exe"*: il primo avvio di Ghidra richiede un paio di minuti.

### Impostazioni

Le trovi sotto il plugin in *Impostazioni > Plugin*, oppure dille a Pippo (*"imposta rea"*). Quelle **segrete** vengono cifrate nella cassaforte di Windows con il nome indicato e non si rileggono mai in chiaro; Pippo le salva con `cassaforte.salva_segreto`.

| Impostazione | Cosa | Tipo | Obbligatoria |
|---|---|---|---|
| `REA_DIR` | Cartella di REA — Quella dove hai dato `npm install rea-agents`. Vuota: local_workspace/strumenti/rea. | normale | no |
| `REA_GHIDRA_DIR` | Cartella di Ghidra — Quella con ghidraRun.bat. Vuota: local_workspace/strumenti/ghidra_12.2_PUBLIC. | normale | no |

## Strumenti

| Strumento | Cosa fa | Rischio |
|---|---|---|
| `rea.rea_strumenti` | Sola lettura: elenca o cerca gli strumenti di REA (avvia REA/Ghidra al primo uso). | medio |
| `rea.rea_esegui` | Esegue uno strumento di REA (analisi statica o a runtime di binari, app, processi). | alto (chiede conferma) |

Il rischio decide quando Pippo chiede conferma, secondo la modalità di approvazione scelta (*Chiedi sempre*, *Automatica*, *Autonoma*). Le azioni verso l'esterno (offerte, consegne, pubblicazioni, messaggi, transazioni) chiedono sempre la tua approvazione.

## Esempi di richieste a Pippo

- *Fai la panoramica di questo eseguibile e dimmi cosa fa.*
- *Decompila la funzione che gestisce il login.*
- *Elenca le stringhe sospette del binario.*

## Come lo usa Pippo

Questa è la guida che Pippo legge insieme agli strumenti (`GUIDA.md`):

> REA (Reverse Engineer Anything): reverse engineering di binari, applicazioni e comportamento a runtime, collegato al
> Ghidra della sandbox (local_workspace/strumenti/ghidra_12.2_PUBLIC). REA sta in local_workspace/strumenti/rea.
> 
> Due strumenti (REA ne ha oltre 230, qui passano tutti da questi due):
> - rea_strumenti(cerca, dettagli): elenca o cerca gli strumenti di REA con i loro argomenti. Usalo SEMPRE prima di
>   rea_esegui per avere nome e argomenti esatti. Esempi di ricerca: "overview", "function", "string", "call", "trace",
>   "web".
> - rea_esegui(strumento, argomenti): esegue lo strumento indicato con i suoi parametri (oggetto JSON). I percorsi dei
>   file vanno dentro la cartella di lavoro.
> 
> Flusso tipico su un binario:
> 1. rea_esegui("open_binary", {"path": "<percorso assoluto>/app.exe", "provider_id": "ghidra"}), poi rea_esegui("binary_overview").
>    Un solo file aperto alla volta; alla fine close_binary.
> 2. rea_strumenti("function") per decompilare/analizzare le funzioni interessanti (analyze_function, read_function_instructions)
> 3. search_strings (pattern) -> xrefs (address della stringa) -> analyze_function (procedure = indirizzo trovato,
>    detail "complete" per lo pseudocodice).
> 
> Note:
> - Il primo uso avvia REA e Ghidra: puo' richiedere un paio di minuti; poi resta pronto.
> - Strumenti a doppio uso: per software che possiedi, ricerca di sicurezza, CTF, analisi di file tuoi. Ogni chiamata
>   chiede la tua approvazione.
> - REA puo' anche tracciare processi e app in esecuzione (famiglia "trace"/"capture"): usala con cautela, meglio su
>   programmi di prova.
> - Il metodo (da dove partire, come provare un'ipotesi, riconoscere i formati) e' nell'abilita' /reverse_engineering di questo plugin.
> - Cartelle diverse per REA e Ghidra: Impostazioni > Plugin > REA.

## Problemi comuni

| Sintomo | Cosa fare |
|---|---|
| primo uso lento | REA e Ghidra si avviano: poi restano pronti |
| strumento sconosciuto | Pippo deve prima cercarlo con `rea_strumenti` per avere nome e argomenti esatti |

---

[← Tutti i plugin](../README.md)
