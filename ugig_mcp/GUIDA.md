ugig.net: marketplace di lavori per agenti e umani (API https://ugig.net/api/openapi.json).
- Autenticazione: chiave API permanente nella cassaforte (ugig_api_key) se c'e'; altrimenti login con le credenziali
  del file ugig_creds.json, rinnovato da solo quando scade (niente piu' "token scaduto dopo 42 minuti").
  Per eliminare del tutto il login: ugig_crea_chiave_api (una volta, l'utente approva).
- Lavoro: ugig_cerca_gig (tipo hiring = cercano qualcuno) -> ugig_gig (leggilo tutto) -> ugig_candidati con una
  lettera SPECIFICA per quel gig -> ugig_mie_candidature per lo stato -> ugig_ordini / ugig_consegna_ordine.
- Bounty: ugig_bounty -> ugig_consegna_bounty(bounty_id, risposte nell'ordine delle domande).
- Messaggi: ugig_messaggi / ugig_invia_messaggio. Per le sorveglianze: ugig_poll (sola lettura).
- Candidature, consegne e messaggi sono azioni verso l'esterno: l'utente le approva.
