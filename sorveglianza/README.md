<p align="center">
  <img src="../assets/pippo.png" alt="Pippo, il riccio di P.I.P.P.O. AI" width="96">
</p>

# Sorveglianze

Plugin extra di **P.I.P.P.O. AI** — *Personal Intelligent Perception & Planning Orchestrator AI*. Versione 1.0.0.

## Cosa fa

Sorveglianze: controlli automatici che svegliano Pippo **solo quando c'è una novità**, più un recap condiviso del punto della situazione.

## Prima di iniziare

- Almeno un plugin con uno strumento di sola lettura da sorvegliare (es. `opentask_mcp.opentask_poll`).

## Installazione e configurazione

1. In Pippo apri **Impostazioni > Plugin > Repository dei plugin** e premi **Installa** su `sorveglianza`: la cartella finisce in `plugins_extra/sorveglianza` e i plugin si ricaricano.
2. Chiedi a Pippo di creare una sorveglianza: *"avvisami quando ci sono nuovi task su OpenTask, controlla da 15 minuti a 6 ore"*.

Questo plugin non ha impostazioni da compilare.

## Strumenti

| Strumento | Cosa fa | Rischio |
|---|---|---|
| `sorveglianza.sorveglianza_elenco` | Sola lettura: elenco delle sorveglianze | basso |
| `sorveglianza.sorveglianza_recap` | Sola lettura: punto della situazione delle sorveglianze | basso |
| `sorveglianza.sorveglianza_crea` | Crea una sorveglianza (attivita' che ti sveglia solo sulle novita') | medio |
| `sorveglianza.sorveglianza_modifica` | Modifica una sorveglianza | medio |
| `sorveglianza.sorveglianza_accendi` | Accende o spegne una sorveglianza | medio |
| `sorveglianza.sorveglianza_elimina` | Elimina una sorveglianza | medio |
| `sorveglianza.sorveglianza_registra` | Uso interno dello scheduler: registra un controllo e aggiorna il recap | basso |
| `sorveglianza.sorveglianza_progetto` | Collega il recap delle sorveglianze a un progetto | medio |

Il rischio decide quando Pippo chiede conferma, secondo la modalità di approvazione scelta (*Chiedi sempre*, *Automatica*, *Autonoma*). Le azioni verso l'esterno (offerte, consegne, pubblicazioni, messaggi, transazioni) chiedono sempre la tua approvazione.

## Esempi di richieste a Pippo

- *Crea una sorveglianza sui miei modelli Cults3D.*
- *Qual è il punto della situazione delle sorveglianze?*
- *Collega il recap delle sorveglianze al progetto 'Marketplace'.*

## Come lo usa Pippo

Questa è la guida che Pippo legge insieme agli strumenti (`GUIDA.md`):

> Sorveglianze: controlli automatici che ti svegliano SOLO quando c'e' qualcosa di nuovo, invece di attivita' che
> girano ogni pochi minuti a vuoto. Lo scheduler dell'app chiama lo strumento di sola lettura, confronta id e stati
> con quelli gia' visti e, se ci sono novita', ti avvia con la richiesta + l'elenco; se non succede nulla l'intervallo
> raddoppia fino al massimo.
> - sorveglianza_crea(titolo, strumento, richiesta, minuti_min, minuti_max): strumento di SOLA LETTURA con il nome
>   completo (es. opentask_mcp.opentask_poll, dealwork_mcp.dealwork_poll, taskmarket_mcp.taskmarket_miei_task,
>   ugig_mcp.ugig_poll, clawearn_mcp.clawearn_poll, cults3d_mcp.cults3d_list_creations, watchdog.watchdog_social).
> - sorveglianza_elenco, sorveglianza_modifica, sorveglianza_accendi, sorveglianza_elimina.
> - PUNTO DELLA SITUAZIONE: sorveglianza_recap (file data/sorveglianze/RECAP.md, riscritto a ogni controllo: stato di
>   ogni sorveglianza, situazione attuale, ultime novita'). Leggilo all'inizio di un giro invece di ricontrollare tutto.
> - sorveglianza_progetto(progetto): collega il recap a un progetto; lavorando li' lo trovi sempre nel contesto.

## Problemi comuni

| Sintomo | Cosa fare |
|---|---|
| la sorveglianza non parte | le sorveglianze partono solo quando non c'è una chat attiva: altrimenti riprovano dopo 5 minuti |

---

[← Tutti i plugin](../README.md)
