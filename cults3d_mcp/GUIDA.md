Cults3D: vendita/condivisione di modelli 3D (API GraphQL https://cults3d.com/graphql), profilo <CULTS3D_USER>.
Chiave nella cassaforte: cults3d_api_key.
- Pubblicare un modello: 1) esporta lo STL (fusion360.export_stl) e fai un'immagine (verifica_cad.mostra_viste);
  2) cults3d_upload_file(percorso assoluto) per ogni file 3D e per ogni immagine -> file_key;
  3) cults3d_categorie -> category_id (e sottocategorie); 4) cults3d_create_creation(name, description,
  category_id, file_keys=[...], image_keys=[...], price=0 gratis oppure prezzo, currency="EUR", locale="EN",
  tags=[...]). Nome e descrizione in inglese per il pubblico internazionale, descrizione con misure, materiale e
  impostazioni di stampa consigliate.
- cults3d_update_creation: cambia solo i campi indicati (price -1 = invariato).
- cults3d_status e cults3d_list_creations: sola lettura (vendite, download, visualizzazioni).
- Pubblicare o modificare un listing e' un'azione pubblica: l'utente la approva.
