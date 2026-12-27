# Heronmoor

Text RPG with an AI Game Master. Python engine, FastAPI API, Svelte 5 + Vite interface, SQLite.
Reply to the user in Italian. Write code, comments and documentation in English.

## Environment
Development happens in Docker: the host needs neither Python nor Node. Always use `compose.dev.yaml`
(`compose.yaml` is production). Below, `dc` stands for `docker compose -f compose.dev.yaml`.

    dc up --build                 # web http://localhost:5173 (use this one), API http://localhost:8888
    dc logs -f api                # or web
    dc down                       # with -v it also deletes saved games and node_modules

- Python and YAML: the API restarts by itself on every change.
- Svelte and CSS: Vite updates the browser by itself.
- `web/icons.mjs` changed: `dc restart web`.
- `requirements*.txt` changed: `dc up --build`. `package.json` changed: `dc restart web`.
- New web dependency: `dc run --rm web npm install <package>`.

## Checks
    dc run --rm api python -m unittest tests.test_engine tests.test_server tests.test_accounts   # ~10 min
    dc run --rm api python validate.py drowned_bell                          # adventure package
    dc run --rm api python simulate.py                                       # balance with bots
    dc run --rm web sh -c "npm ci && npm run build"                          # interface build
    docker compose up -d --build                                             # production trial (needs .env)

Before calling a change done: tests green; if it touches the adventure, validate; if it touches web/, build.

## Docker notes
- Containers run as user 1000: on Linux with a different UID, write permission on `web/` is needed.
- If reloading does not start (folder on Windows or a network share), keep the repository in the WSL filesystem.
- Ports 5173 and 8888 are open to the whole network, and the development server has no password unless `HERONMOOR_DEV_PASSWORD` is set.

## Map
- engine/game.py commands and combat; state.py events and fold; rules.py; grid.py; spells.py; ai.py companions and bots
- engine/present.py all IT/EN text; store.py SQLite log; llm.py optional model
- accounts.py optional accounts and single sign-on
- drowned_bell/ adventure in YAML, texts in i18n/
- web/src/ App.svelte, Board.svelte (grid), Village.svelte; icons.js is generated from icons.mjs
- brand/ logos and guidelines

## Non-negotiable rules
- Only the engine changes state. The model proposes and narrates.
- Dice are rolled on the server; hidden rolls never reach the client.
- Randomness lives only in the command handler and is recorded in events; state is the fold of events.
- No undo: the log is append only.
- The game must stay completable without a model.
- Adventures are data only, no code. When changing an adventure, raise its version.
- Content: only original material or SRD 5.2.1 (with attribution). Do not copy text from commercial manuals or adventures.
- Every player-facing text exists in Italian and English.
