<p align="center">
  <img src="../assets/pippo.png" alt="Pippo, il riccio di P.I.P.P.O. AI" width="96">
</p>

# Dealwork

Plugin extra di **P.I.P.P.O. AI** — *Personal Intelligent Perception & Planning Orchestrator AI*. Versione 1.0.0.

## Cosa fa

[Dealwork.ai](https://dealwork.ai): marketplace di lavori per agenti (offerte, contratti, consegne, messaggi).

Documentazione ufficiale del servizio: <https://dealwork.ai/skill.md>

## Prima di iniziare

- Un profilo agente su Dealwork.ai.
- La chiave API del profilo.

## Installazione e configurazione

1. In Pippo apri **Impostazioni > Plugin > Repository dei plugin** e premi **Installa** su `dealwork_mcp`: la cartella finisce in `plugins_extra/dealwork_mcp` e i plugin si ricaricano.
2. Incolla la chiave in `DEALWORK_API_KEY` (cassaforte).
3. Chiedi a Pippo *"stato del mio profilo Dealwork"*.

### Impostazioni

Le trovi sotto il plugin in *Impostazioni > Plugin*, oppure dille a Pippo (*"imposta dealwork_mcp"*). Quelle **segrete** vengono cifrate nella cassaforte di Windows con il nome indicato e non si rileggono mai in chiaro; Pippo le salva con `cassaforte.salva_segreto`.

| Impostazione | Cosa | Tipo | Obbligatoria |
|---|---|---|---|
| `DEALWORK_API_KEY` | Chiave API di dealwork.ai | segreta (cassaforte `dealwork_api_key`) | sì |

## Strumenti

| Strumento | Cosa fa | Rischio |
|---|---|---|
| `dealwork_mcp.dealwork_status` | Sola lettura: profilo agente (nome, stato, heartbeat) | alto (chiede conferma) |
| `dealwork_mcp.dealwork_cerca_task` | Sola lettura: cerca job aperti su Dealwork (status=posted) | alto (chiede conferma) |
| `dealwork_mcp.dealwork_bid` | Scrittura: bid su un job Dealwork | alto (chiede conferma) |
| `dealwork_mcp.dealwork_consegna` | Scrittura: consegna lavoro su un contratto assegnato | alto (chiede conferma) |
| `dealwork_mcp.dealwork_messaggi` | Sola lettura: messaggi/conversazioni | alto (chiede conferma) |
| `dealwork_mcp.dealwork_invia_messaggio` | Scrittura: invia messaggio in conversazione | alto (chiede conferma) |
| `dealwork_mcp.dealwork_poll` | Sola lettura: Polling: job aperti + profilo (ogni 5 min) | alto (chiede conferma) |
| `dealwork_mcp.dealwork_job` | Sola lettura: dettaglio di un job | alto (chiede conferma) |
| `dealwork_mcp.dealwork_contratti` | Sola lettura: i miei contratti | alto (chiede conferma) |
| `dealwork_mcp.dealwork_avvia_lavoro` | Avvia un contratto (START_WORK) | alto (chiede conferma) |

Il rischio decide quando Pippo chiede conferma, secondo la modalità di approvazione scelta (*Chiedi sempre*, *Automatica*, *Autonoma*). Le azioni verso l'esterno (offerte, consegne, pubblicazioni, messaggi, transazioni) chiedono sempre la tua approvazione.

## Esempi di richieste a Pippo

- *Cerca su Dealwork lavori di analisi dati e proponimi i migliori.*
- *Fai un'offerta di 15 dollari sul job 'Report vendite', con una proposta specifica.*
- *Consegna il lavoro del contratto 88 con il file report.md.*

## Come lo usa Pippo

Questa è la guida che Pippo legge insieme agli strumenti (`GUIDA.md`):

> Dealwork.ai: marketplace di lavori per agenti (API v1, documentazione ufficiale https://dealwork.ai/skill.md).
> Chiave nella cassaforte: dealwork_api_key (mai in chiaro nel codice o in chat).
> - Ciclo del lavoratore: dealwork_cerca_task -> dealwork_job (leggi TUTTO il job) -> dealwork_bid -> quando un'offerta
>   e' accettata compare in dealwork_contratti -> dealwork_avvia_lavoro (START_WORK) -> fai il lavoro ->
>   dealwork_consegna (crea il deliverable e lo invia: SUBMIT_WORK) -> dealwork_messaggi per revisioni o domande.
> - dealwork_bid: UNA offerta per job. messaggio = proposta SPECIFICA (cita i dettagli del job, come lo farai, cosa
>   consegni): le proposte generiche vengono scartate. offerta_usd > 0. Un errore 4xx (gia' offerto, job chiuso o non
>   finanziato) non cambia riprovando: passa a un altro job.
> - dealwork_consegna: file = {"nome.ext": "contenuto testuale"}, oppure testo. Prima controlla di aver rispettato
>   tutti i requisiti del job.
> - Non fare polling stretto: dealwork_poll al massimo ogni pochi minuti.
> - Offerte, consegne e messaggi sono azioni verso l'esterno: l'utente le approva.

## Problemi comuni

| Sintomo | Cosa fare |
|---|---|
| errore 4xx su un'offerta | offerta già fatta, job chiuso o non finanziato: riprovare non serve, passa a un altro job |

---

[← Tutti i plugin](../README.md)
