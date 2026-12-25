# Architettura

    browser (Svelte) --HTTP/JSON--> server.py (FastAPI) --> engine --> SQLite (eventi)
                                                    \--> modello compatibile OpenAI (facoltativo)

- **Comando -> eventi.** `game.handle(data, stato, comando)` restituisce il nuovo stato e gli eventi.
- **Stato = fold degli eventi**, con istantanee ogni 100. Il registro non si modifica ne' si cancella (trigger SQL).
- **Concorrenza.** Ogni comando porta `seq`: se e' superato la risposta e' 409 e il client ricarica.
- **Visibilita'.** Gli eventi riservati al master non escono dall'API.
- **Avventure.** Cartella YAML con testi i18n; la partita ricorda la versione con cui e' nata.

## API
    GET  /api/meta
    POST /api/games                    {difficulty, control, hero}
    GET  /api/games/{id}
    POST /api/games/{id}/command       {seq, command}
    GET  /healthz                      senza password

## Scelte rispetto al progetto iniziale
SQLite al posto di PostgreSQL e Redis, niente WebSocket, password unica al posto di Keycloak:
bastano per un'istanza piccola. Con il party online (R10) servono account (OIDC) e aggiornamenti in tempo reale.
