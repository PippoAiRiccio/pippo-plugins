Sorveglianze: controlli automatici che ti svegliano SOLO quando c'e' qualcosa di nuovo, invece di attivita' che
girano ogni pochi minuti a vuoto. Lo scheduler dell'app chiama lo strumento di sola lettura, confronta id e stati
con quelli gia' visti e, se ci sono novita', ti avvia con la richiesta + l'elenco; se non succede nulla l'intervallo
raddoppia fino al massimo.
- sorveglianza_crea(titolo, strumento, richiesta, minuti_min, minuti_max): strumento di SOLA LETTURA con il nome
  completo (es. opentask_mcp.opentask_poll, dealwork_mcp.dealwork_poll, taskmarket_mcp.taskmarket_miei_task,
  ugig_mcp.ugig_poll, clawearn_mcp.clawearn_poll, cults3d_mcp.cults3d_list_creations, watchdog.watchdog_social).
- sorveglianza_elenco, sorveglianza_modifica, sorveglianza_accendi, sorveglianza_elimina.
- PUNTO DELLA SITUAZIONE: sorveglianza_recap (file data/sorveglianze/RECAP.md, riscritto a ogni controllo: stato di
  ogni sorveglianza, situazione attuale, ultime novita'). Leggilo all'inizio di un giro invece di ricontrollare tutto.
- sorveglianza_progetto(progetto): collega il recap a un progetto; lavorando li' lo trovi sempre nel contesto.
