# Heronmoor

GDR testuale con Game Master AI. Motore Python, API FastAPI, interfaccia Svelte 5 + Vite, SQLite.
Rispondere e commentare in italiano.

## Comandi
    python3 -m unittest tests.test_engine tests.test_server   # serve requirements-dev.txt
    python3 validate.py drowned_bell                          # valida il pacchetto avventura
    python3 simulate.py                                       # bilanciamento con i bot
    cd web && npm ci && npm run build                         # interfaccia in web/dist
    python3 server.py                                         # http://localhost:8000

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
