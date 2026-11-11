<p align="center">
  <img src="../assets/pippo.png" alt="Pippo, il riccio di P.I.P.P.O. AI" width="96">
</p>

# Cults3D

Plugin extra di **P.I.P.P.O. AI** — *Personal Intelligent Perception & Planning Orchestrator AI*. Versione 1.0.0.

## Cosa fa

[Cults3D](https://cults3d.com): vendita e condivisione di modelli 3D (API GraphQL).

## Prima di iniziare

- Un account Cults3D.
- Una chiave API, generata dalle impostazioni del tuo account Cults3D (sezione API).

## Installazione e configurazione

1. In Pippo apri **Impostazioni > Plugin > Repository dei plugin** e premi **Installa** su `cults3d_mcp`: la cartella finisce in `plugins_extra/cults3d_mcp` e i plugin si ricaricano.
2. Scrivi il tuo nome utente in `CULTS3D_USER`.
3. Incolla la chiave API in `CULTS3D_API_KEY`: finisce cifrata nella cassaforte.
4. Chiedi a Pippo *"stato del mio profilo Cults3D"*.

### Impostazioni

Le trovi sotto il plugin in *Impostazioni > Plugin*, oppure dille a Pippo (*"imposta cults3d_mcp"*). Quelle **segrete** vengono cifrate nella cassaforte di Windows con il nome indicato e non si rileggono mai in chiaro; Pippo le salva con `cassaforte.salva_segreto`.

| Impostazione | Cosa | Tipo | Obbligatoria |
|---|---|---|---|
| `CULTS3D_USER` | Nome utente Cults3D | normale | sì |
| `CULTS3D_API_KEY` | Chiave API di Cults3D | segreta (cassaforte `cults3d_api_key`) | sì |

## Strumenti

| Strumento | Cosa fa | Rischio |
|---|---|---|
| `cults3d_mcp.cults3d_status` | Stato profilo Cults3D (nick, bio, n° creazioni, follower) — sola lettura | alto (chiede conferma) |
| `cults3d_mcp.cults3d_list_creations` | Elenca i modelli pubblicati da `CULTS3D_USER` con prezzo, vendite, visualizzazioni — sola lettura | alto (chiede conferma) |
| `cults3d_mcp.cults3d_create_creation` | Crea un nuovo listing su Cults3D (nome, descrizione, prezzo, categoria, tag, visibilità) | alto (chiede conferma) |
| `cults3d_mcp.cults3d_update_creation` | Aggiorna un listing esistente (nome, prezzo, visibilità, descrizione) | alto (chiede conferma) |
| `cults3d_mcp.cults3d_upload_file` | Ottiene URL presigned per upload di un file 3D (STL/OBJ/3MF) su Cults3D | alto (chiede conferma) |
| `cults3d_mcp.cults3d_categorie` | Sola lettura: categorie con ID | alto (chiede conferma) |

Il rischio decide quando Pippo chiede conferma, secondo la modalità di approvazione scelta (*Chiedi sempre*, *Automatica*, *Autonoma*). Le azioni verso l'esterno (offerte, consegne, pubblicazioni, messaggi, transazioni) chiedono sempre la tua approvazione.

## Esempi di richieste a Pippo

- *Pubblica il portapenne che abbiamo appena fatto su Cults3D, gratis, con le viste del pezzo.*
- *Quanti download hanno avuto i miei modelli questo mese?*
- *Metti a 2 euro il prezzo del modello 'supporto cuffie'.*

## Come lo usa Pippo

Questa è la guida che Pippo legge insieme agli strumenti (`GUIDA.md`):

> Cults3D: vendita/condivisione di modelli 3D (API GraphQL https://cults3d.com/graphql), profilo `CULTS3D_USER`.
> Chiave nella cassaforte: cults3d_api_key.
> - Pubblicare un modello: 1) esporta lo STL (fusion360.export_stl) e fai un'immagine (verifica_cad.mostra_viste);
>   2) cults3d_upload_file(percorso assoluto) per ogni file 3D e per ogni immagine -> file_key;
>   3) cults3d_categorie -> category_id (e sottocategorie); 4) cults3d_create_creation(name, description,
>   category_id, file_keys=[...], image_keys=[...], price=0 gratis oppure prezzo, currency="EUR", locale="EN",
>   tags=[...]). Nome e descrizione in inglese per il pubblico internazionale, descrizione con misure, materiale e
>   impostazioni di stampa consigliate.
> - cults3d_update_creation: cambia solo i campi indicati (price -1 = invariato).
> - cults3d_status e cults3d_list_creations: sola lettura (vendite, download, visualizzazioni).
> - Pubblicare o modificare un listing e' un'azione pubblica: l'utente la approva.

## Problemi comuni

| Sintomo | Cosa fare |
|---|---|
| "Manca la chiave API" | salvala in *Impostazioni > Plugin > cults3d_mcp* oppure dilla a Pippo (la salva nella cassaforte) |
| errore 401 | chiave sbagliata o revocata: generane una nuova su Cults3D |

---

[← Tutti i plugin](../README.md)
