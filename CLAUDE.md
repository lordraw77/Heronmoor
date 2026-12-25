# Heronmoor

GDR testuale con Game Master AI. Motore Python, API FastAPI, interfaccia Svelte 5 + Vite, SQLite.
Rispondere e commentare in italiano.

## Ambiente
Si sviluppa in Docker: sull'host non servono ne' Python ne' Node. Usare sempre `compose.dev.yaml`
(`compose.yaml` e' la produzione). Di seguito `dc` sta per `docker compose -f compose.dev.yaml`.

    dc up --build                 # web http://localhost:5173 (usare questo), API http://localhost:8000
    dc logs -f api                # oppure web
    dc down                       # con -v cancella anche partite e node_modules

- Python e YAML: l'API si riavvia da sola a ogni modifica.
- Svelte e CSS: Vite aggiorna il browser da solo.
- `web/icons.mjs` cambiato: `dc restart web`.
- `requirements*.txt` cambiato: `dc up --build`. `package.json` cambiato: `dc restart web`.
- Nuova dipendenza web: `dc run --rm web npm install <pacchetto>`.

## Verifiche
    dc run --rm api python -m unittest tests.test_engine tests.test_server   # qualche minuto
    dc run --rm api python validate.py drowned_bell                          # pacchetto avventura
    dc run --rm api python simulate.py                                       # bilanciamento con i bot
    dc run --rm web sh -c "npm ci && npm run build"                          # build dell'interfaccia
    docker compose up -d --build                                             # prova di produzione (serve .env)

Prima di dire che una modifica e' finita: test verdi; se tocca l'avventura, validate; se tocca web/, build.

## Note Docker
- I container girano con utente 1000: su Linux, con un UID diverso, servono i permessi di scrittura su `web/`.
- Se il ricaricamento non parte (cartella su Windows o rete), tenere il repository nel filesystem di WSL.
- Il server di sviluppo non ha password: le porte sono solo su 127.0.0.1.

## Mappa
- engine/game.py comandi e combattimento; state.py eventi e fold; rules.py; grid.py; spells.py; ai.py compagni e bot
- engine/present.py tutti i testi IT/EN; store.py registro SQLite; llm.py modello facoltativo
- drowned_bell/ avventura in YAML, testi in i18n/
- web/src/ App.svelte, Board.svelte (griglia), Village.svelte; icons.js e' generato da icons.mjs
- brand/ loghi e linee guida

## Regole non negoziabili
- Solo il motore modifica lo stato. Il modello propone e racconta.
- I dadi nascono sul server; i tiri nascosti non arrivano mai al client.
- Il caso sta solo nel gestore del comando ed e' registrato negli eventi; lo stato e' il fold degli eventi.
- Niente annullamento: il registro e' di sola aggiunta.
- Il gioco deve restare completabile senza modello.
- Le avventure sono solo dati, senza codice. Cambiando un'avventura, alzare la sua versione.
- Contenuti: solo materiale originale o SRD 5.2.1 (con attribuzione). Non copiare testi da manuali o avventure commerciali.
- Ogni testo per il giocatore esiste in italiano e inglese.
