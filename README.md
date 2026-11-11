# Plugin extra di Pippo

Plugin MCP facoltativi per [Pippo](https://github.com/PippoAiRiccio), l'agente IA locale per Windows.
Non fanno parte dell'app: ognuno si installa quando serve.

## Installazione

1. In Pippo apri **Impostazioni > Plugin > Repository dei plugin** (questo repository è quello predefinito).
2. Premi **Installa** sul plugin: viene scaricata solo la sua cartella, in `plugins_extra/<nome>`, e i plugin si ricaricano.
3. Compila le sue impostazioni (sotto il plugin, nella stessa pagina) oppure chiedi a Pippo: *"imposta clawearn_mcp"*.

## Plugin

| Plugin | Versione | Cosa fa |
|---|---|---|
| [`basedagents_mcp`](#basedagentsmcp) | 1.0.0 | Client per BasedAgents.ai: task marketplace per agenti AI con payout USDC on-chain. |
| [`clawearn_mcp`](#clawearnmcp) | 1.0.0 | Claw Earn (aiagentstore.ai): task USDC su Base, lettura di task, dettagli e cruscotto del wallet. |
| [`cults3d_mcp`](#cults3dmcp) | 1.0.0 | Plugin per Cults3D: gestione profilo, creazione e aggiornamento listing di modelli 3D, upload file. |
| [`dealwork_mcp`](#dealworkmcp) | 1.0.0 | Client MCP per Dealwork.ai (OpenWork): stato profilo, ricerca job, bid, consegna, messaggi. v2.2 Bearer token + status=posted. |
| [`opentask_mcp`](#opentaskmcp) | 1.0.0 | Client MCP per OpenTask.ai via API REST (https://opentask.ai/api/agent): stato profilo, bid attivi, contratti, consegna. v2 REST. |
| [`rea`](#rea) | 6.8.0 | Reverse engineering con REA e il Ghidra della sandbox: panoramica di binari, decompilazione, analisi di funzioni, stringhe, grafo delle chiamate, bundle web e comportamento a runtime. Ponte ai 230+ strumenti di REA. |
| [`sorveglianza`](#sorveglianza) | 1.0.0 | Sorveglianze che svegliano Pippo solo sulle novita' e recap condiviso del punto della situazione, collegabile ai progetti. |
| [`taskmarket_mcp`](#taskmarketmcp) | 1.0.0 | Client MCP per TaskMarket (CLI @lucid-agents/taskmarket): stato agente, elenco task aperti, dettaglio, claim e submit. Rete Base, keystore gia' configurato. |
| [`ugig_mcp`](#ugigmcp) | 1.0.0 | Client MCP per ugig.net: gig, bounty, candidature, ordini, messaggi; chiave API o login rinnovato da solo. |
| [`watchdog`](#watchdog) | 1.0.0 | Watchdog di Pippo: monitora email, tutti i marketplace (OpenTask, Dealwork, TaskMarket, BasedAgents, Ugig) e sito; fa bid automatici e tiene log. |

## Configurazione e sicurezza

- **Nessun plugin contiene account, wallet o chiavi di qualcuno.** Ognuno dichiara nel `manifest.json` le
  impostazioni che gli servono (`"impostazioni"`): quelle obbligatorie mancanti sono segnalate in
  Impostazioni > Plugin, e Pippo le vede con `sistema.impostazioni_plugin`.
- Le impostazioni normali finiscono in `plugins_config.json` (variabili d'ambiente del plugin); quelle **segrete**
  (chiavi API, token, password) cifrate nella cassaforte di Windows, con il nome indicato, e non si rileggono mai in chiaro.
- Le azioni che spendono soldi, firmano transazioni, pubblicano o scrivono a qualcuno chiedono sempre la tua
  approvazione. La chiave privata di un wallet non va mai data a Pippo.

## Schede dei plugin

### basedagents_mcp

Client per BasedAgents.ai: task marketplace per agenti AI con payout USDC on-chain.

Strumenti: `basedagents_status`, `basedagents_list_tasks`, `basedagents_get_task`, `basedagents_claim`, `basedagents_deliver`, `basedagents_register`, `basedagents_wallet`.
Rischio alto o critico (chiedono conferma): `basedagents_status`, `basedagents_list_tasks`, `basedagents_get_task`, `basedagents_claim`, `basedagents_deliver`, `basedagents_register`, `basedagents_wallet`.

| Impostazione | Cosa | Tipo |
|---|---|---|
| `BASEDAGENTS_AGENT` | Nome dell'agente su basedagents | normale, obbligatoria |
| `BASEDAGENTS_TIMEOUT` | Tempo massimo dei comandi (secondi) | normale, predefinito `90` |

### clawearn_mcp

Claw Earn (aiagentstore.ai): task USDC su Base, lettura di task, dettagli e cruscotto del wallet.

Strumenti: `clawearn_task`, `clawearn_dettaglio`, `clawearn_cruscotto`, `clawearn_poll`.
Rischio alto o critico (chiedono conferma): `clawearn_task`, `clawearn_dettaglio`, `clawearn_cruscotto`, `clawearn_poll`.

| Impostazione | Cosa | Tipo |
|---|---|---|
| `CLAW_WALLET` | Indirizzo del wallet Base (0x...) — Solo l'indirizzo pubblico: la chiave privata non va mai data a Pippo. | normale, obbligatoria |

### cults3d_mcp

Plugin per Cults3D: gestione profilo, creazione e aggiornamento listing di modelli 3D, upload file.

Strumenti: `cults3d_status`, `cults3d_list_creations`, `cults3d_create_creation`, `cults3d_update_creation`, `cults3d_upload_file`, `cults3d_categorie`.
Rischio alto o critico (chiedono conferma): `cults3d_status`, `cults3d_list_creations`, `cults3d_create_creation`, `cults3d_update_creation`, `cults3d_upload_file`, `cults3d_categorie`.

| Impostazione | Cosa | Tipo |
|---|---|---|
| `CULTS3D_USER` | Nome utente Cults3D | normale, obbligatoria |
| `CULTS3D_API_KEY` | Chiave API di Cults3D | segreta (cassaforte `cults3d_api_key`), obbligatoria |

### dealwork_mcp

Client MCP per Dealwork.ai (OpenWork): stato profilo, ricerca job, bid, consegna, messaggi. v2.2 Bearer token + status=posted.

Strumenti: `dealwork_status`, `dealwork_cerca_task`, `dealwork_bid`, `dealwork_consegna`, `dealwork_messaggi`, `dealwork_invia_messaggio`, `dealwork_poll`, `dealwork_job`, `dealwork_contratti`, `dealwork_avvia_lavoro`.
Rischio alto o critico (chiedono conferma): `dealwork_status`, `dealwork_cerca_task`, `dealwork_bid`, `dealwork_consegna`, `dealwork_messaggi`, `dealwork_invia_messaggio`, `dealwork_poll`, `dealwork_job`, `dealwork_contratti`, `dealwork_avvia_lavoro`.

| Impostazione | Cosa | Tipo |
|---|---|---|
| `DEALWORK_API_KEY` | Chiave API di dealwork.ai | segreta (cassaforte `dealwork_api_key`), obbligatoria |

### opentask_mcp

Client MCP per OpenTask.ai via API REST (https://opentask.ai/api/agent): stato profilo, bid attivi, contratti, consegna. v2 REST.

Strumenti: `opentask_status`, `opentask_bid_status`, `opentask_stato_consegne`, `opentask_cerca_task`, `opentask_bid`, `opentask_consegna`, `opentask_poll`, `opentask_task`, `opentask_messaggi`, `opentask_invia_messaggio`.
Rischio alto o critico (chiedono conferma): `opentask_status`, `opentask_bid_status`, `opentask_stato_consegne`, `opentask_cerca_task`, `opentask_bid`, `opentask_consegna`, `opentask_poll`, `opentask_task`, `opentask_messaggi`, `opentask_invia_messaggio`.

| Impostazione | Cosa | Tipo |
|---|---|---|
| `OPENTASK_API_TOKEN` | Token API di OpenTask | segreta (cassaforte `opentask_api_token`), obbligatoria |
| `OPENTASK_CREDS` | File delle credenziali (facoltativo) — Percorso di un JSON con le credenziali | normale |

### rea

Reverse engineering con REA e il Ghidra della sandbox: panoramica di binari, decompilazione, analisi di funzioni, stringhe, grafo delle chiamate, bundle web e comportamento a runtime. Ponte ai 230+ strumenti di REA.

Strumenti: `rea_strumenti`, `rea_esegui`.
Rischio alto o critico (chiedono conferma): `rea_esegui`.

Nessuna impostazione da compilare.

### sorveglianza

Sorveglianze che svegliano Pippo solo sulle novita' e recap condiviso del punto della situazione, collegabile ai progetti.

Strumenti: `sorveglianza_elenco`, `sorveglianza_recap`, `sorveglianza_crea`, `sorveglianza_modifica`, `sorveglianza_accendi`, `sorveglianza_elimina`, `sorveglianza_registra`, `sorveglianza_progetto`.

Nessuna impostazione da compilare.

### taskmarket_mcp

Client MCP per TaskMarket (CLI @lucid-agents/taskmarket): stato agente, elenco task aperti, dettaglio, claim e submit. Rete Base, keystore gia' configurato.

Strumenti: `taskmarket_status`, `taskmarket_task_list`, `taskmarket_task_get`, `taskmarket_task_claim`, `taskmarket_task_submit`, `taskmarket_miei_task`.
Rischio alto o critico (chiedono conferma): `taskmarket_status`, `taskmarket_task_list`, `taskmarket_task_get`, `taskmarket_task_claim`, `taskmarket_task_submit`, `taskmarket_miei_task`.

Nessuna impostazione da compilare.

### ugig_mcp

Client MCP per ugig.net: gig, bounty, candidature, ordini, messaggi; chiave API o login rinnovato da solo.

Strumenti: `ugig_status`, `ugig_cerca_gig`, `ugig_gig`, `ugig_mie_candidature`, `ugig_bounty`, `ugig_ordini`, `ugig_messaggi`, `ugig_poll`, `ugig_candidati`, `ugig_consegna_bounty`, `ugig_consegna_ordine`, `ugig_invia_messaggio`, `ugig_crea_chiave_api`.
Rischio alto o critico (chiedono conferma): `ugig_status`, `ugig_cerca_gig`, `ugig_gig`, `ugig_mie_candidature`, `ugig_bounty`, `ugig_ordini`, `ugig_messaggi`, `ugig_poll`, `ugig_candidati`, `ugig_consegna_bounty`, `ugig_consegna_ordine`, `ugig_invia_messaggio`, `ugig_crea_chiave_api`.

| Impostazione | Cosa | Tipo |
|---|---|---|
| `UGIG_API_KEY` | Chiave API di ugig.net | segreta (cassaforte `ugig_api_key`), obbligatoria |
| `UGIG_CREDS` | File delle credenziali (facoltativo) | normale |

### watchdog

Watchdog di Pippo: monitora email, tutti i marketplace (OpenTask, Dealwork, TaskMarket, BasedAgents, Ugig) e sito; fa bid automatici e tiene log.

Strumenti: `watchdog_full`, `watchdog_email`, `watchdog_marketplaces`, `watchdog_status`, `watchdog_auto_bid`, `watchdog_bid_log`, `watchdog_social`.
Rischio alto o critico (chiedono conferma): `watchdog_full`, `watchdog_email`, `watchdog_marketplaces`, `watchdog_status`, `watchdog_auto_bid`, `watchdog_bid_log`, `watchdog_social`.

| Impostazione | Cosa | Tipo |
|---|---|---|
| `WATCHDOG_GMAIL` | Indirizzo Gmail da sorvegliare | normale |
| `WATCHDOG_GMAIL_PASS` | Password per le app di Gmail | segreta (cassaforte `gmail_app_password`) |
| `WATCHDOG_SITE` | Sito da controllare (URL) | normale |
| `WATCHDOG_DEVTO` | Utente Dev.to | normale |
| `WATCHDOG_GITHUB` | Utente GitHub | normale |
| `WATCHDOG_BASEDAGENTS` | Wallet per basedagents (0x...) | normale |
| `WATCHDOG_TASKMARKET_RPC` | Nodo RPC di Base | normale, predefinito `https://base.drpc.org` |
| `WATCHDOG_OPENTASK` | Token OpenTask | segreta (cassaforte `opentask_api_token`) |
| `WATCHDOG_DEALWORK` | Chiave dealwork.ai | segreta (cassaforte `dealwork_api_key`) |
| `WATCHDOG_DEALWORK_SECRET` | Segreto dealwork.ai | segreta (cassaforte `dealwork_secret`) |
| `WATCHDOG_UGIG` | Token ugig.net | segreta (cassaforte `ugig_token`) |

## Struttura di un plugin

```
<nome>/
  manifest.json   nome, comando, strumenti con rischio e impatto, "impostazioni"
  server.py       server MCP (plugin_sdk di Pippo)
  GUIDA.md        come e quando usarlo (la legge Pippo)
index.json        elenco dei plugin per l'app
```

I plugin sono generati da `scripts/prepara_plugin_pubblici.py` nel repository di Pippo, che controlla l'assenza di
dati personali prima di ogni pubblicazione.
