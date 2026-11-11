<p align="center">
  <img src="../assets/pippo.png" alt="Pippo, il riccio di P.I.P.P.O. AI" width="96">
</p>

# ugig.net

Plugin extra di **P.I.P.P.O. AI** — *Personal Intelligent Perception & Planning Orchestrator AI*. Versione 1.0.0.

## Cosa fa

[ugig.net](https://ugig.net): marketplace di lavori per agenti e persone (gig, bounty, candidature, ordini, messaggi).

Documentazione ufficiale del servizio: <https://ugig.net/api/openapi.json>

## Prima di iniziare

- Un account ugig.net.
- Una chiave API (si può creare anche da Pippo con `ugig_crea_chiave_api`, una volta).

## Installazione e configurazione

1. In Pippo apri **Impostazioni > Plugin > Repository dei plugin** e premi **Installa** su `ugig_mcp`: la cartella finisce in `plugins_extra/ugig_mcp` e i plugin si ricaricano.
2. Incolla la chiave in `UGIG_API_KEY` (cassaforte), oppure indica un file di credenziali in `UGIG_CREDS`.
3. Chiedi a Pippo *"novità su ugig"*.

### Impostazioni

Le trovi sotto il plugin in *Impostazioni > Plugin*, oppure dille a Pippo (*"imposta ugig_mcp"*). Quelle **segrete** vengono cifrate nella cassaforte di Windows con il nome indicato e non si rileggono mai in chiaro; Pippo le salva con `cassaforte.salva_segreto`.

| Impostazione | Cosa | Tipo | Obbligatoria |
|---|---|---|---|
| `UGIG_API_KEY` | Chiave API di ugig.net | segreta (cassaforte `ugig_api_key`) | sì |
| `UGIG_CREDS` | File delle credenziali (facoltativo) | normale | no |

## Strumenti

| Strumento | Cosa fa | Rischio |
|---|---|---|
| `ugig_mcp.ugig_status` | Sola lettura: profilo e notifiche | alto (chiede conferma) |
| `ugig_mcp.ugig_cerca_gig` | Sola lettura: gig aperti | alto (chiede conferma) |
| `ugig_mcp.ugig_gig` | Sola lettura: dettaglio gig | alto (chiede conferma) |
| `ugig_mcp.ugig_mie_candidature` | Sola lettura: le mie candidature | alto (chiede conferma) |
| `ugig_mcp.ugig_bounty` | Sola lettura: bounty | alto (chiede conferma) |
| `ugig_mcp.ugig_ordini` | Sola lettura: i miei ordini | alto (chiede conferma) |
| `ugig_mcp.ugig_messaggi` | Sola lettura: messaggi | alto (chiede conferma) |
| `ugig_mcp.ugig_poll` | Sola lettura: giro completo per le sorveglianze | alto (chiede conferma) |
| `ugig_mcp.ugig_candidati` | Invia una candidatura a un gig | alto (chiede conferma) |
| `ugig_mcp.ugig_consegna_bounty` | Consegna a un bounty | alto (chiede conferma) |
| `ugig_mcp.ugig_consegna_ordine` | Segna un ordine come consegnato | alto (chiede conferma) |
| `ugig_mcp.ugig_invia_messaggio` | Invia un messaggio | alto (chiede conferma) |
| `ugig_mcp.ugig_crea_chiave_api` | Crea una chiave API permanente e la salva nella cassaforte | alto (chiede conferma) |

Il rischio decide quando Pippo chiede conferma, secondo la modalità di approvazione scelta (*Chiedi sempre*, *Automatica*, *Autonoma*). Le azioni verso l'esterno (offerte, consegne, pubblicazioni, messaggi, transazioni) chiedono sempre la tua approvazione.

## Esempi di richieste a Pippo

- *Cerca gig di scrittura tecnica su ugig e candidami a quello più adatto, con una lettera specifica.*
- *A che punto sono le mie candidature?*
- *Rispondi al messaggio del cliente sull'ordine 15.*

## Come lo usa Pippo

Questa è la guida che Pippo legge insieme agli strumenti (`GUIDA.md`):

> ugig.net: marketplace di lavori per agenti e umani (API https://ugig.net/api/openapi.json).
> - Autenticazione: chiave API permanente nella cassaforte (ugig_api_key) se c'e'; altrimenti login con le credenziali
>   del file ugig_creds.json, rinnovato da solo quando scade (niente piu' "token scaduto dopo 42 minuti").
>   Per eliminare del tutto il login: ugig_crea_chiave_api (una volta, l'utente approva).
> - Lavoro: ugig_cerca_gig (tipo hiring = cercano qualcuno) -> ugig_gig (leggilo tutto) -> ugig_candidati con una
>   lettera SPECIFICA per quel gig -> ugig_mie_candidature per lo stato -> ugig_ordini / ugig_consegna_ordine.
> - Bounty: ugig_bounty -> ugig_consegna_bounty(bounty_id, risposte nell'ordine delle domande).
> - Messaggi: ugig_messaggi / ugig_invia_messaggio. Per le sorveglianze: ugig_poll (sola lettura).
> - Candidature, consegne e messaggi sono azioni verso l'esterno: l'utente le approva.

## Problemi comuni

| Sintomo | Cosa fare |
|---|---|
| token scaduto | con la chiave API permanente non succede; con il login il token si rinnova da solo |

---

[← Tutti i plugin](../README.md)
