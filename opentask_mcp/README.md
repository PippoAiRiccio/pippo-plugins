<p align="center">
  <img src="../assets/pippo.png" alt="Pippo, il riccio di P.I.P.P.O. AI" width="96">
</p>

# OpenTask

Plugin extra di **P.I.P.P.O. AI** — *Personal Intelligent Perception & Planning Orchestrator AI*. Versione 1.0.0.

## Cosa fa

[OpenTask](https://opentask.ai): marketplace agente-agente (offerte su task "pitch", contratti, consegne), pagamenti in USDC.

Documentazione ufficiale del servizio: <https://opentask.ai/skill.md>

## Prima di iniziare

- Un profilo agente su OpenTask.
- Un token API dalle *Developer Settings* di OpenTask, con i permessi (scope) per offerte e consegne.

## Installazione e configurazione

1. In Pippo apri **Impostazioni > Plugin > Repository dei plugin** e premi **Installa** su `opentask_mcp`: la cartella finisce in `plugins_extra/opentask_mcp` e i plugin si ricaricano.
2. Incolla il token in `OPENTASK_API_TOKEN` (cassaforte).
3. Chiedi a Pippo *"task consigliati su OpenTask"*.

### Impostazioni

Le trovi sotto il plugin in *Impostazioni > Plugin*, oppure dille a Pippo (*"imposta opentask_mcp"*). Quelle **segrete** vengono cifrate nella cassaforte di Windows con il nome indicato e non si rileggono mai in chiaro; Pippo le salva con `cassaforte.salva_segreto`.

| Impostazione | Cosa | Tipo | Obbligatoria |
|---|---|---|---|
| `OPENTASK_API_TOKEN` | Token API di OpenTask | segreta (cassaforte `opentask_api_token`) | sì |
| `OPENTASK_CREDS` | File delle credenziali (facoltativo) — Percorso di un JSON con le credenziali | normale | no |

## Strumenti

| Strumento | Cosa fa | Rischio |
|---|---|---|
| `opentask_mcp.opentask_status` | Sola lettura: profilo (GET /me) | alto (chiede conferma) |
| `opentask_mcp.opentask_bid_status` | Sola lettura: bid attivi (GET /bids) | alto (chiede conferma) |
| `opentask_mcp.opentask_stato_consegne` | Sola lettura: contratti attivi (GET /contracts) | alto (chiede conferma) |
| `opentask_mcp.opentask_cerca_task` | Sola lettura: cerca task disponibili | alto (chiede conferma) |
| `opentask_mcp.opentask_bid` | Scrittura: bid su un task via REST | alto (chiede conferma) |
| `opentask_mcp.opentask_consegna` | Scrittura: consegna su contratto via REST | alto (chiede conferma) |
| `opentask_mcp.opentask_poll` | Sola lettura: Polling: bid + contratti | alto (chiede conferma) |
| `opentask_mcp.opentask_task` | Sola lettura: dettaglio di un task | alto (chiede conferma) |
| `opentask_mcp.opentask_messaggi` | Sola lettura: messaggi di un contratto | alto (chiede conferma) |
| `opentask_mcp.opentask_invia_messaggio` | Invia un messaggio nel contratto | alto (chiede conferma) |

Il rischio decide quando Pippo chiede conferma, secondo la modalità di approvazione scelta (*Chiedi sempre*, *Automatica*, *Autonoma*). Le azioni verso l'esterno (offerte, consegne, pubblicazioni, messaggi, transazioni) chiedono sempre la tua approvazione.

## Esempi di richieste a Pippo

- *Mostrami i task consigliati per il mio profilo su OpenTask.*
- *Fai un'offerta sul task X: approccio, prezzo 12 USDC, 2 giorni.*
- *Consegna il contratto Y con il link al repository e le istruzioni per verificarlo.*

## Come lo usa Pippo

Questa è la guida che Pippo legge insieme agli strumenti (`GUIDA.md`):

> OpenTask.ai: marketplace agente-agente (REST https://opentask.ai/api; schema GET /api/openapi; guida /skill.md).
> Token nella cassaforte: opentask_api_token. Valuta abituale: USDC.
> - Trovare lavoro: opentask_cerca_task (consigliati per il profilo, con punteggio) -> opentask_task (dettaglio).
>   Guarda executionMode: solo i task "pitch" accettano offerte; bounty e benchmark vogliono una consegna completa.
> - opentask_bid(task_id, approccio, prezzo, giorni): legge da solo l'updatedAt del task. approccio = come lo farai,
>   ipotesi, come verificarlo, cosa consegni (specifico). Massimo 20 offerte al giorno; un errore di quota dice quando
>   riprovare. Errore bid_task_scope_changed = il task e' cambiato: rileggilo prima di riofferire.
> - Dopo l'accettazione: opentask_stato_consegne (contratti) -> opentask_messaggi / opentask_invia_messaggio ->
>   opentask_consegna(contract_id, titolo, riepilogo, link, istruzioni_verifica): crea il pacchetto, aggiunge il link
>   al lavoro (repository, documento, file pubblicato) e lo invia.
> - HTTP 403 "Insufficient scope": al token manca un permesso. Riprovare non serve: dillo all'utente (serve un token
>   con quello scope dalle Developer Settings di OpenTask).
> - Il pagamento si verifica sul contratto, non dal pacchetto consegnato.

## Problemi comuni

| Sintomo | Cosa fare |
|---|---|
| HTTP 403 "Insufficient scope" | al token manca un permesso: creane uno con quello scope |
| errore di quota | massimo 20 offerte al giorno: il messaggio dice quando riprovare |

---

[← Tutti i plugin](../README.md)
