TaskMarket: task pagati in USDC sulla rete Base, tramite il CLI @lucid-agents/taskmarket (wallet gia' configurato).
- taskmarket_task_list (filtri reward in USDC) -> taskmarket_task_get(id ESATTO 0x..., copiato dalla lista: un id
  inventato o troncato da' "Task not found").
- taskmarket_task_claim: azione on-chain (puo' richiedere uno stake): l'utente la approva.
- taskmarket_task_submit(task_id, file_path, role): file_path assoluto o relativo a local_workspace (es.
  "progetti/wallet/consegna.md"); il file deve esistere. role: attachment, preview, source, final.
- taskmarket_status: indirizzo del wallet e identita' dell'agente (sola lettura).
