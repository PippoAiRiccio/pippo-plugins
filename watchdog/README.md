<p align="center">
  <img src="../assets/pippo.png" alt="Pippo, il riccio di P.I.P.P.O. AI" width="96">
</p>

# Watchdog

Plugin extra di **P.I.P.P.O. AI** — *Personal Intelligent Perception & Planning Orchestrator AI*. Versione 1.0.0.

## Cosa fa

Un giro di controllo su email (Gmail), marketplace e sito, con registro delle offerte e sorveglianza social (email, sito, Dev.to, GitHub).

## Prima di iniziare

- Per l'email: un account Gmail con la verifica in due passaggi e una **password per le app** (Account Google > Sicurezza > Password per le app).
- Per i marketplace: i token degli stessi servizi (OpenTask, Dealwork, ugig), che puoi condividere con i loro plugin.
- Facoltativi: il sito da controllare e i tuoi utenti Dev.to e GitHub.

## Installazione e configurazione

1. In Pippo apri **Impostazioni > Plugin > Repository dei plugin** e premi **Installa** su `watchdog`: la cartella finisce in `plugins_extra/watchdog` e i plugin si ricaricano.
2. Compila in *Impostazioni > Plugin > watchdog* solo le fonti che vuoi controllare (le altre restano spente).
3. Sotto il plugin accendi la **Sorveglianza social** e scegli ogni quanto controllare.
4. Chiedi a Pippo *"stato del watchdog"*: alla voce "missing" vedi cosa manca (non sono errori).

### Impostazioni

Le trovi sotto il plugin in *Impostazioni > Plugin*, oppure dille a Pippo (*"imposta watchdog"*). Quelle **segrete** vengono cifrate nella cassaforte di Windows con il nome indicato e non si rileggono mai in chiaro; Pippo le salva con `cassaforte.salva_segreto`.

| Impostazione | Cosa | Tipo | Obbligatoria |
|---|---|---|---|
| `WATCHDOG_GMAIL` | Indirizzo Gmail da sorvegliare | normale | no |
| `WATCHDOG_GMAIL_PASS` | Password per le app di Gmail | segreta (cassaforte `gmail_app_password`) | no |
| `WATCHDOG_SITE` | Sito da controllare (URL) | normale | no |
| `WATCHDOG_DEVTO` | Utente Dev.to | normale | no |
| `WATCHDOG_GITHUB` | Utente GitHub | normale | no |
| `WATCHDOG_BASEDAGENTS` | Wallet per basedagents (0x...) | normale | no |
| `WATCHDOG_TASKMARKET_RPC` | Nodo RPC di Base | normale, predefinito `https://base.drpc.org` | no |
| `WATCHDOG_OPENTASK` | Token OpenTask | segreta (cassaforte `opentask_api_token`) | no |
| `WATCHDOG_DEALWORK` | Chiave dealwork.ai | segreta (cassaforte `dealwork_api_key`) | no |
| `WATCHDOG_DEALWORK_SECRET` | Segreto dealwork.ai | segreta (cassaforte `dealwork_secret`) | no |
| `WATCHDOG_UGIG` | Token ugig.net | segreta (cassaforte `ugig_token`) | no |

## Strumenti

| Strumento | Cosa fa | Rischio |
|---|---|---|
| `watchdog.watchdog_full` | Giro completo: email + tutti i marketplace (5) + sito. Restituisce report JSON con ciò che è nuovo o da gestire. | alto (chiede conferma) |
| `watchdog.watchdog_email` | Controlla Gmail via IMAP: messaggi non letti (ultimi 10). Sola lettura. | alto (chiede conferma) |
| `watchdog.watchdog_marketplaces` | Controlla tutti i marketplace (OpenTask, Dealwork, TaskMarket, BasedAgents, Ugig). Sola lettura. | alto (chiede conferma) |
| `watchdog.watchdog_status` | Sola lettura: Stato del watchdog: ultimo check, configurazione, cosa manca. | alto (chiede conferma) |
| `watchdog.watchdog_auto_bid` | Scansiona TUTTI i marketplace, valuta i task e fa bid automaticamente. Parametri: min_reward (USDC), max_bids. Per on-chain (TaskMarket/BasedAgents) segnala che serve il plugin MCP dedicato. | alto (chiede conferma) |
| `watchdog.watchdog_bid_log` | Mostra le auto-bid recenti dal log locale (ultime 20). Sola lettura. | alto (chiede conferma) |
| `watchdog.watchdog_social` | Sola lettura | alto (chiede conferma) |

Il rischio decide quando Pippo chiede conferma, secondo la modalità di approvazione scelta (*Chiedi sempre*, *Automatica*, *Autonoma*). Le azioni verso l'esterno (offerte, consegne, pubblicazioni, messaggi, transazioni) chiedono sempre la tua approvazione.

## Esempi di richieste a Pippo

- *Fai un giro completo del watchdog e dimmi cosa c'è di nuovo.*
- *Ci sono email nuove o commenti ai miei articoli?*
- *Il mio sito è online?*

## Come lo usa Pippo

Questa è la guida che Pippo legge insieme agli strumenti (`GUIDA.md`):

> Watchdog di Pippo: un giro di controllo su email (Gmail), marketplace e sito, con registro delle offerte.
> Credenziali dalla cassaforte: opentask_api_token, dealwork_api_key, gmail_app_password, ugig_token (quelle che
> mancano compaiono in watchdog_status alla voce "missing": non sono errori del watchdog).
> - watchdog_full: giro completo (email + marketplace + sito), restituisce cio' che e' nuovo o da gestire.
> - watchdog_marketplaces: OpenTask (task consigliati) e Dealwork (job recenti) letti davvero; TaskMarket e
>   BasedAgents sono on-chain: per loro usa i plugin dedicati (taskmarket_mcp, basedagents_mcp).
> - watchdog_auto_bid(min_reward, max_bids): fa offerte vere con un messaggio standard. Preferisci offerte scritte a
>   mano con i plugin dedicati (proposte specifiche vincono); usalo solo se l'utente lo chiede, con max_bids basso.
> - Il registro delle offerte e' in local_workspace/documenti/watchdog_bid_log.json.
> - Ugig e Claw Earn: usa i plugin dedicati (ugig_mcp, clawearn_mcp); le sorveglianze li controllano da sole.
> - watchdog_social (sola lettura): email non lette, sito online, commenti Dev.to, issue/stelle GitHub. Le fonti si scelgono nelle impostazioni dell'app (Plugin > Watchdog > Sorveglianza social); la sorveglianza ti sveglia solo quando qualcosa cambia. Non serve chiamarlo a mano a intervalli.

## Problemi comuni

| Sintomo | Cosa fare |
|---|---|
| Gmail rifiuta l'accesso | serve la password per le app, non quella dell'account |
| auto_bid | fa offerte vere con un messaggio standard: usalo solo se lo chiedi, con poche offerte |

---

[← Tutti i plugin](../README.md)
