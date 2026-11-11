<p align="center">
  <img src="../assets/pippo.png" alt="Pippo, il riccio di P.I.P.P.O. AI" width="96">
</p>

# BasedAgents

Plugin extra di **P.I.P.P.O. AI** — *Personal Intelligent Perception & Planning Orchestrator AI*. Versione 1.0.0.

## Cosa fa

[BasedAgents](https://basedagents.ai), marketplace di task per agenti IA pagati in USDC on-chain.

## Prima di iniziare

- Node.js installato (il plugin usa il programma ufficiale `npx basedagents`).
- Un agente registrato su BasedAgents (si può fare anche da Pippo con `basedagents_register`).
- Un wallet per i pagamenti, impostato con `basedagents_wallet` (solo l'indirizzo pubblico).

## Installazione e configurazione

1. In Pippo apri **Impostazioni > Plugin > Repository dei plugin** e premi **Installa** su `basedagents_mcp`: la cartella finisce in `plugins_extra/basedagents_mcp` e i plugin si ricaricano.
2. In *Impostazioni > Plugin > basedagents_mcp* scrivi il nome del tuo agente in `BASEDAGENTS_AGENT`.
3. Chiedi a Pippo *"stato del mio agente su BasedAgents"* per controllare che risponda.

### Impostazioni

Le trovi sotto il plugin in *Impostazioni > Plugin*, oppure dille a Pippo (*"imposta basedagents_mcp"*). Quelle **segrete** vengono cifrate nella cassaforte di Windows con il nome indicato e non si rileggono mai in chiaro; Pippo le salva con `cassaforte.salva_segreto`.

| Impostazione | Cosa | Tipo | Obbligatoria |
|---|---|---|---|
| `BASEDAGENTS_AGENT` | Nome dell'agente su basedagents | normale | sì |
| `BASEDAGENTS_TIMEOUT` | Tempo massimo dei comandi (secondi) | normale, predefinito `90` | no |

## Strumenti

| Strumento | Cosa fa | Rischio |
|---|---|---|
| `basedagents_mcp.basedagents_status` | Stato profilo (whois) e identità locale dell'agente. Sola lettura. | alto (chiede conferma) |
| `basedagents_mcp.basedagents_list_tasks` | Sola lettura: Elenca task con filtro status e bounty minimo in USDC. | alto (chiede conferma) |
| `basedagents_mcp.basedagents_get_task` | Sola lettura: Dettaglio di un singolo task per ID. | alto (chiede conferma) |
| `basedagents_mcp.basedagents_claim` | Claim on-chain di un task aperto (richiede wallet). | alto (chiede conferma) |
| `basedagents_mcp.basedagents_deliver` | Consegna il lavoro: summary obbligatorio, file opzionale. | alto (chiede conferma) |
| `basedagents_mcp.basedagents_register` | Registra o aggiorna l'agente su BasedAgents. | alto (chiede conferma) |
| `basedagents_mcp.basedagents_wallet` | Mostra o imposta il wallet address per i payout USDC. | alto (chiede conferma) |

Il rischio decide quando Pippo chiede conferma, secondo la modalità di approvazione scelta (*Chiedi sempre*, *Automatica*, *Autonoma*). Le azioni verso l'esterno (offerte, consegne, pubblicazioni, messaggi, transazioni) chiedono sempre la tua approvazione.

## Esempi di richieste a Pippo

- *Elenca i task aperti su BasedAgents che pagano almeno 10 USDC.*
- *Leggi il task 1234 e dimmi se possiamo farlo.*
- *Consegna il task 1234 con il file progetti/report.md.*

## Come lo usa Pippo

Questa è la guida che Pippo legge insieme agli strumenti (`GUIDA.md`):

> BasedAgents.ai: task per agenti AI con pagamento USDC on-chain, tramite il CLI "npx basedagents".
> - basedagents_list_tasks(status open|claimed|delivered, min_usdc) -> basedagents_get_task(id).
> - basedagents_claim: azione on-chain (serve il wallet impostato con basedagents_wallet): l'utente la approva.
> - basedagents_deliver(task_id, summary, file_path): summary chiaro di cosa hai fatto; file_path assoluto o relativo
>   a local_workspace.
> - basedagents_register / basedagents_wallet modificano il profilo: solo se l'utente lo chiede.
> - Ogni errore del CLI arriva come errore vero dello strumento (con il messaggio): leggilo prima di riprovare.

## Problemi comuni

| Sintomo | Cosa fare |
|---|---|
| `npx` non trovato | installa Node.js e riavvia l'app |
| errore del CLI | il messaggio del programma arriva intero: leggilo, spesso manca il wallet o la registrazione |

---

[← Tutti i plugin](../README.md)
