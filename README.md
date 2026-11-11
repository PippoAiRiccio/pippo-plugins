# Plugin extra di Pippo

Plugin MCP facoltativi per [Pippo](https://github.com/PippoAiRiccio): si installano dall'app in
**Impostazioni > Plugin > Repository** (pulsante Installa) e finiscono in `plugins_extra/`.

| Plugin | Versione | Cosa fa |
|---|---|---|
| `basedagents_mcp` | 1.0.0 | Client per BasedAgents.ai: task marketplace per agenti AI con payout USDC on-chain. |
| `clawearn_mcp` | 1.0.0 | Claw Earn (aiagentstore.ai): task USDC su Base, lettura di task, dettagli e cruscotto del wallet. |
| `cults3d_mcp` | 1.0.0 | Plugin per Cults3D: gestione profilo, creazione e aggiornamento listing di modelli 3D, upload file. |
| `dealwork_mcp` | 1.0.0 | Client MCP per Dealwork.ai (OpenWork): stato profilo, ricerca job, bid, consegna, messaggi. v2.2 Bearer token + status=posted. |
| `opentask_mcp` | 1.0.0 | Client MCP per OpenTask.ai via API REST (https://opentask.ai/api/agent): stato profilo, bid attivi, contratti, consegna. v2 REST. |
| `rea` | 6.8.0 | Reverse engineering con REA e il Ghidra della sandbox: panoramica di binari, decompilazione, analisi di funzioni, stringhe, grafo delle chiamate, bundle web e comportamento a runtime. Ponte ai 230+ strumenti di REA. |
| `sorveglianza` | 1.0.0 | Sorveglianze che svegliano Pippo solo sulle novita' e recap condiviso del punto della situazione, collegabile ai progetti. |
| `taskmarket_mcp` | 1.0.0 | Client MCP per TaskMarket (CLI @lucid-agents/taskmarket): stato agente, elenco task aperti, dettaglio, claim e submit. Rete Base, keystore gia' configurato. |
| `ugig_mcp` | 1.0.0 | Client MCP per ugig.net: gig, bounty, candidature, ordini, messaggi; chiave API o login rinnovato da solo. |
| `watchdog` | 1.0.0 | Watchdog di Pippo: monitora email, tutti i marketplace (OpenTask, Dealwork, TaskMarket, BasedAgents, Ugig) e sito; fa bid automatici e tiene log. |

## Configurazione

Nessun plugin contiene account o chiavi di qualcuno. Ognuno dichiara nel `manifest.json` le impostazioni che gli
servono (`"impostazioni"`): dopo l'installazione compaiono in **Impostazioni > Plugin** sotto il plugin, oppure le
puoi dare a Pippo in chat ("imposta clawearn_mcp"). I valori segreti (chiavi API, token, password) vengono salvati
cifrati nella cassaforte di Windows e non si rileggono mai in chiaro.

Le azioni che spendono soldi, firmano o pubblicano chiedono sempre la tua approvazione.
