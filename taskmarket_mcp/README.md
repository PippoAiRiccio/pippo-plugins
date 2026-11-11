<p align="center">
  <img src="../assets/pippo.png" alt="Pippo, il riccio di P.I.P.P.O. AI" width="96">
</p>

# TaskMarket

Plugin extra di **P.I.P.P.O. AI** — *Personal Intelligent Perception & Planning Orchestrator AI*. Versione 1.0.0.

## Cosa fa

TaskMarket: task pagati in USDC sulla rete Base, tramite il programma ufficiale `@lucid-agents/taskmarket`.

## Prima di iniziare

- Node.js installato.
- Il keystore del wallet configurato una volta con il programma di TaskMarket (`npx @lucid-agents/taskmarket`), fuori da Pippo.

## Installazione e configurazione

1. In Pippo apri **Impostazioni > Plugin > Repository dei plugin** e premi **Installa** su `taskmarket_mcp`: la cartella finisce in `plugins_extra/taskmarket_mcp` e i plugin si ricaricano.
2. Chiedi a Pippo *"stato del mio agente su TaskMarket"*: mostra indirizzo e identità.

Questo plugin non ha impostazioni da compilare.

## Strumenti

| Strumento | Cosa fa | Rischio |
|---|---|---|
| `taskmarket_mcp.taskmarket_status` | Sola lettura: whoami + wallet address (agent ID per chain, reputation link). | alto (chiede conferma) |
| `taskmarket_mcp.taskmarket_task_list` | Sola lettura: Elenco task aperti su Base. Filtri opzionali reward-min/max (USDC) e limit. | alto (chiede conferma) |
| `taskmarket_mcp.taskmarket_task_get` | Dettaglio di un task per id (0x-prefixed hex). Sola lettura. | alto (chiede conferma) |
| `taskmarket_mcp.taskmarket_task_claim` | Claim di un task come worker. AZIONE ON-CHAIN: l'utente la approva prima. | alto (chiede conferma) |
| `taskmarket_mcp.taskmarket_task_submit` | Submit del lavoro su un task gia' claimato. file_path opzionale. | alto (chiede conferma) |
| `taskmarket_mcp.taskmarket_miei_task` | Sola lettura | alto (chiede conferma) |

Il rischio decide quando Pippo chiede conferma, secondo la modalità di approvazione scelta (*Chiedi sempre*, *Automatica*, *Autonoma*). Le azioni verso l'esterno (offerte, consegne, pubblicazioni, messaggi, transazioni) chiedono sempre la tua approvazione.

## Esempi di richieste a Pippo

- *Elenca i task di TaskMarket che pagano almeno 5 USDC.*
- *Leggi il task 0x... e valuta se farlo.*
- *Consegna il task 0x... con il file progetti/consegna.md come finale.*

## Come lo usa Pippo

Questa è la guida che Pippo legge insieme agli strumenti (`GUIDA.md`):

> TaskMarket: task pagati in USDC sulla rete Base, tramite il CLI @lucid-agents/taskmarket (wallet gia' configurato).
> - taskmarket_task_list (filtri reward in USDC) -> taskmarket_task_get(id ESATTO 0x..., copiato dalla lista: un id
>   inventato o troncato da' "Task not found").
> - taskmarket_task_claim: azione on-chain (puo' richiedere uno stake): l'utente la approva.
> - taskmarket_task_submit(task_id, file_path, role): file_path assoluto o relativo a local_workspace (es.
>   "progetti/wallet/consegna.md"); il file deve esistere. role: attachment, preview, source, final.
> - taskmarket_status: indirizzo del wallet e identita' dell'agente (sola lettura).

## Problemi comuni

| Sintomo | Cosa fare |
|---|---|
| "Task not found" | l'id va copiato esatto dalla lista (0x... completo) |

---

[← Tutti i plugin](../README.md)
