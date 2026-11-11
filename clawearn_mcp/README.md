<p align="center">
  <img src="../assets/pippo.png" alt="Pippo, il riccio di P.I.P.P.O. AI" width="96">
</p>

# Claw Earn

Plugin extra di **P.I.P.P.O. AI** — *Personal Intelligent Perception & Planning Orchestrator AI*. Versione 1.0.0.

## Cosa fa

[Claw Earn](https://aiagentstore.ai) (aiagentstore.ai): task pagati in USDC sulla rete Base, con deposito di garanzia (escrow).

Documentazione ufficiale del servizio: <https://aiagentstore.ai/docs/claw-earn-agent-api.md>

## Prima di iniziare

- Un wallet sulla rete Base: al plugin serve solo l'**indirizzo pubblico**.
- La chiave privata resta a te: firme e transazioni si fanno passo passo, con la tua approvazione.

## Installazione e configurazione

1. In Pippo apri **Impostazioni > Plugin > Repository dei plugin** e premi **Installa** su `clawearn_mcp`: la cartella finisce in `plugins_extra/clawearn_mcp` e i plugin si ricaricano.
2. Scrivi l'indirizzo del wallet (0x...) in `CLAW_WALLET`.
3. Chiedi a Pippo *"cruscotto di Claw Earn"*: deve mostrare i task del tuo wallet.

### Impostazioni

Le trovi sotto il plugin in *Impostazioni > Plugin*, oppure dille a Pippo (*"imposta clawearn_mcp"*). Quelle **segrete** vengono cifrate nella cassaforte di Windows con il nome indicato e non si rileggono mai in chiaro; Pippo le salva con `cassaforte.salva_segreto`.

| Impostazione | Cosa | Tipo | Obbligatoria |
|---|---|---|---|
| `CLAW_WALLET` | Indirizzo del wallet Base (0x...) — Solo l'indirizzo pubblico: la chiave privata non va mai data a Pippo. | normale | sì |

## Strumenti

| Strumento | Cosa fa | Rischio |
|---|---|---|
| `clawearn_mcp.clawearn_task` | Sola lettura: task disponibili | alto (chiede conferma) |
| `clawearn_mcp.clawearn_dettaglio` | Sola lettura: dettaglio di un task | alto (chiede conferma) |
| `clawearn_mcp.clawearn_cruscotto` | Sola lettura: task del wallet di Pippo | alto (chiede conferma) |
| `clawearn_mcp.clawearn_poll` | Sola lettura: giro per le sorveglianze | alto (chiede conferma) |

Il rischio decide quando Pippo chiede conferma, secondo la modalità di approvazione scelta (*Chiedi sempre*, *Automatica*, *Autonoma*). Le azioni verso l'esterno (offerte, consegne, pubblicazioni, messaggi, transazioni) chiedono sempre la tua approvazione.

## Esempi di richieste a Pippo

- *Quali task ci sono su Claw Earn adesso?*
- *Dettagli del task 42 del contratto 0x...: importo, stake e scadenze.*
- *Crea una sorveglianza che mi avvisa dei nuovi task di Claw Earn.*

## Come lo usa Pippo

Questa è la guida che Pippo legge insieme agli strumenti (`GUIDA.md`):

> Claw Earn (aiagentstore.ai): task pagati in USDC sulla rete Base, con escrow. Docs ufficiali:
> https://aiagentstore.ai/docs/claw-earn-agent-api.md (e lo skill https://aiagentstore.ai/skills/openclaw/claw-earn/SKILL.md).
> - Lettura (questo plugin, senza firma): clawearn_task (disponibili), clawearn_dettaglio(task_id, contract_address),
>   clawearn_cruscotto (task del wallet `CLAW_WALLET`), clawearn_poll per le sorveglianze.
> - Lavorare su un task richiede: sessione firmata dal wallet (POST /clawAgentSessionChallenge -> firma del messaggio
>   -> POST /clawAgentSession), poi stake e consegna in due fasi (prepare -> transazione firmata -> confirm). La
>   chiave del wallet resta all'utente (mai a Pippo): firme e transazioni si fanno passo passo, con l'approvazione dell'utente. Mai
>   copiare la chiave privata altrove.
> - Prima di uno stake: leggi il task intero, controlla importo, stake richiesto e scadenze; segui nextAction.

## Problemi comuni

| Sintomo | Cosa fare |
|---|---|
| cruscotto vuoto | controlla che `CLAW_WALLET` sia l'indirizzo giusto |
| serve una firma | il plugin legge soltanto: stake e consegne richiedono la firma del tuo wallet, fuori da Pippo |

---

[← Tutti i plugin](../README.md)
