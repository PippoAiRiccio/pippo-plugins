Watchdog di Pippo: un giro di controllo su email (Gmail), marketplace e sito, con registro delle offerte.
Credenziali dalla cassaforte: opentask_api_token, dealwork_api_key, gmail_app_password, ugig_token (quelle che
mancano compaiono in watchdog_status alla voce "missing": non sono errori del watchdog).
- watchdog_full: giro completo (email + marketplace + sito), restituisce cio' che e' nuovo o da gestire.
- watchdog_marketplaces: OpenTask (task consigliati) e Dealwork (job recenti) letti davvero; TaskMarket e
  BasedAgents sono on-chain: per loro usa i plugin dedicati (taskmarket_mcp, basedagents_mcp).
- watchdog_auto_bid(min_reward, max_bids): fa offerte vere con un messaggio standard. Preferisci offerte scritte a
  mano con i plugin dedicati (proposte specifiche vincono); usalo solo se l'utente lo chiede, con max_bids basso.
- Il registro delle offerte e' in local_workspace/documenti/watchdog_bid_log.json.
- Ugig e Claw Earn: usa i plugin dedicati (ugig_mcp, clawearn_mcp); le sorveglianze li controllano da sole.
- watchdog_social (sola lettura): email non lette, sito online, commenti Dev.to, issue/stelle GitHub. Le fonti si scelgono nelle impostazioni dell'app (Plugin > Watchdog > Sorveglianza social); la sorveglianza ti sveglia solo quando qualcosa cambia. Non serve chiamarlo a mano a intervalli.
