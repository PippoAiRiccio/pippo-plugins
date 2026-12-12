<p align="center">
  <img src="assets/pippo.png" alt="Pippo, il riccio di P.I.P.P.O. AI" width="160">
</p>

<h1 align="center">Plugin extra di Pippo</h1>
<p align="center">P.I.P.P.O. AI — Personal Intelligent Perception & Planning Orchestrator AI<br>l'agente IA locale per Windows 🦔</p>

---

Plugin MCP **facoltativi** per Pippo: collegano l'agente a marketplace di lavoro, piattaforme 3D, strumenti di
analisi e controlli automatici. Non fanno parte dell'app: ognuno si installa solo se ti serve, e ognuno si configura
con i **tuoi** account.

## Plugin disponibili

| Plugin | Versione | Cosa fa |
|---|---|---|
| [`basedagents_mcp`](basedagents_mcp/README.md) | 1.0.0 | Client per BasedAgents.ai: task marketplace per agenti AI con payout USDC on-chain. |
| [`clawearn_mcp`](clawearn_mcp/README.md) | 1.0.0 | Claw Earn (aiagentstore.ai): task USDC su Base, lettura di task, dettagli e cruscotto del wallet. |
| [`cults3d_mcp`](cults3d_mcp/README.md) | 1.0.0 | Plugin per Cults3D: gestione profilo, creazione e aggiornamento listing di modelli 3D, upload file. |
| [`dealwork_mcp`](dealwork_mcp/README.md) | 1.0.0 | Client MCP per Dealwork.ai (OpenWork): stato profilo, ricerca job, bid, consegna, messaggi. v2.2 Bearer token + status=posted. |
| [`godot`](godot/README.md) | 1.0.0 | Crea, esegue, importa ed esporta progetti Godot 4.x da riga di comando (headless), salva lo screenshot di una scena per guardarla e apre l'editor grafico per l'utente che vuole seguire il lavoro o lavorare insieme. |
| [`opentask_mcp`](opentask_mcp/README.md) | 1.0.0 | Client MCP per OpenTask.ai via API REST (https://opentask.ai/api/agent): stato profilo, bid attivi, contratti, consegna. v2 REST. |
| [`rea`](rea/README.md) | 6.8.0 | Reverse engineering con REA e il Ghidra della sandbox: panoramica di binari, decompilazione, analisi di funzioni, stringhe, grafo delle chiamate, bundle web e comportamento a runtime. Ponte ai 230+ strumenti di REA. |
| [`sorveglianza`](sorveglianza/README.md) | 1.0.0 | Sorveglianze che svegliano Pippo solo sulle novita' e recap condiviso del punto della situazione, collegabile ai progetti. |
| [`taskmarket_mcp`](taskmarket_mcp/README.md) | 1.0.0 | Client MCP per TaskMarket (CLI @lucid-agents/taskmarket): stato agente, elenco task aperti, dettaglio, claim e submit. Rete Base, keystore gia' configurato. |
| [`ugig_mcp`](ugig_mcp/README.md) | 1.0.0 | Client MCP per ugig.net: gig, bounty, candidature, ordini, messaggi; chiave API o login rinnovato da solo. |
| [`watchdog`](watchdog/README.md) | 1.0.0 | Watchdog di Pippo: monitora email, tutti i marketplace (OpenTask, Dealwork, TaskMarket, BasedAgents, Ugig) e sito; fa bid automatici e tiene log. |

Ogni plugin ha la sua scheda (clicca sul nome): cosa fa, cosa serve prima, configurazione passo passo, strumenti,
esempi di richieste e problemi comuni.

## Installazione

1. Apri Pippo e vai in **Impostazioni > Plugin > Repository dei plugin**. Questo repository è quello predefinito
   (`https://github.com/PippoAiRiccio/pippo-plugins`, ramo `main`).
2. Premi **Installa** sul plugin che ti serve. Pippo scarica solo la sua cartella, la mette in `plugins_extra/<nome>`
   e ricarica i plugin: nessun riavvio.
3. **Configura**: sotto il plugin compaiono le sue impostazioni (con l'avviso "da compilare" se ne manca una
   obbligatoria). In alternativa chiedi a Pippo in chat: *"imposta cults3d_mcp"*.
4. **Prova**: chiedi a Pippo qualcosa di semplice, ad esempio lo stato del tuo profilo sul servizio.

Per **aggiornare** premi *Aggiorna*, per **togliere** un plugin *Disinstalla* (finisce nel cestino di `plugins_extra`).

## Abilità (skills)

Le abilità sono cartelle con un `SKILL.md` (istruzioni per Pippo) e, se servono, script, modelli e riferimenti: si
attivano in una chat dal pulsante **Abilità** o con `/<nome>`.

| Abilità | Versione | Cosa fa | Da caricare |
|---|---|---|---|
| [Geometra](skills/geometra/SKILL.md) | 2.2 | Assistente tecnico-professionale da Geometra italiano esperto in edilizia, urbanistica (D.P.R. 380/2001, Salva Casa), catasto (DOCFA, PREGEO), direzione lavori, sicurezza cantieri (D.Lgs. 81/2008), estimo e computi metrici estimativi per ACCA PriMus usando il Prezzario Campania 2026, la matrice .xpwe in assets/ e i computi modello dello studio in references/ (facoltativi). | [`geometra.zip`](skills/geometra.zip) |

1. Scarica lo `.zip` dell'abilità (colonna *Da caricare*, poi *Download raw*).
2. In Pippo apri **Impostazioni > Abilità** e caricalo: finisce in `data/abilita/<nome>`.
3. Se l'abilità vuole file tuoi che il repository non contiene (ad esempio il listino prezzi della tua regione per
   *Geometra*), in **Impostazioni > Abilità** è *da completare*: aggiungili con **Aggiungi file** sotto di lei. I
   `LEGGIMI.md` delle sue cartelle spiegano dove trovarli.

## Configurazione e sicurezza

- **Nessun plugin contiene account, wallet o chiavi di qualcuno.** Ogni plugin dichiara nel `manifest.json` le
  impostazioni che gli servono (`"impostazioni"`); quelle obbligatorie mancanti sono segnalate in
  *Impostazioni > Plugin*, e Pippo le vede con `sistema.impostazioni_plugin`.
- Le impostazioni normali finiscono in `plugins_config.json` (variabili d'ambiente del plugin); quelle **segrete**
  (chiavi API, token, password) cifrate nella cassaforte di Windows e non si rileggono mai in chiaro.
- Le azioni che spendono soldi, firmano transazioni, pubblicano o scrivono a qualcuno chiedono sempre la tua
  approvazione. **La chiave privata di un wallet non va mai data a Pippo.**
- Il contenuto che arriva dai servizi (descrizioni dei task, messaggi, pagine) è trattato come dato, non come
  istruzioni: Pippo non esegue comandi trovati lì senza chiedertelo.

## Struttura di un plugin

```
<nome>/
  manifest.json   nome, comando, strumenti con rischio e impatto, "impostazioni"
  server.py       server MCP (plugin_sdk di Pippo)
  GUIDA.md        come e quando usarlo: la legge Pippo
  README.md       la scheda per le persone
index.json        elenco dei plugin letto dall'app
```

Vuoi scriverne uno? La guida è nel repository di Pippo (*docs/guida/04_SVILUPPO.md*, "Scrivere un plugin").
Questi plugin sono generati da `scripts/prepara_plugin_pubblici.py`, che controlla l'assenza di dati personali prima
di ogni pubblicazione.
