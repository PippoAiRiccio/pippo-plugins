<p align="center">
  <img src="../assets/pippo.png" alt="Pippo, il riccio di P.I.P.P.O. AI" width="96">
</p>

# REA - Reverse engineering

Plugin extra di **P.I.P.P.O. AI** — *Personal Intelligent Perception & Planning Orchestrator AI*. Versione 6.8.0.

## Cosa fa

REA (Reverse Engineer Anything) collegato a Ghidra: panoramica di binari, decompilazione, funzioni, stringhe, grafo delle chiamate, analisi a runtime.

## Prima di iniziare

- REA in `local_workspace/strumenti/rea` e Ghidra in `local_workspace/strumenti/ghidra_12.2_PUBLIC` (da installare a mano).
- Java per Ghidra.
- Da usare solo su software tuo, per ricerca di sicurezza o CTF.

## Installazione e configurazione

1. In Pippo apri **Impostazioni > Plugin > Repository dei plugin** e premi **Installa** su `rea`: la cartella finisce in `plugins_extra/rea` e i plugin si ricaricano.
2. Metti REA e Ghidra nelle cartelle indicate.
3. Chiedi a Pippo *"panoramica del binario local_workspace/prove/app.exe"*: il primo avvio di Ghidra richiede un paio di minuti.

Questo plugin non ha impostazioni da compilare.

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
> 1. rea_strumenti("overview") -> rea_esegui("binary_overview", {"path": "local_workspace/.../app.exe"})
> 2. rea_strumenti("function") per decompilare/analizzare le funzioni interessanti (analyze_function, read_function_instructions)
> 3. rea_strumenti("string") / "call" per stringhe e grafo delle chiamate.
> 
> Note:
> - Il primo uso avvia REA e Ghidra: puo' richiedere un paio di minuti; poi resta pronto.
> - Strumenti a doppio uso: per software che possiedi, ricerca di sicurezza, CTF, analisi di file tuoi. Ogni chiamata
>   chiede la tua approvazione.
> - REA puo' anche tracciare processi e app in esecuzione (famiglia "trace"/"capture"): usala con cautela, meglio su
>   programmi di prova.

## Problemi comuni

| Sintomo | Cosa fare |
|---|---|
| primo uso lento | REA e Ghidra si avviano: poi restano pronti |
| strumento sconosciuto | Pippo deve prima cercarlo con `rea_strumenti` per avere nome e argomenti esatti |

---

[← Tutti i plugin](../README.md)
