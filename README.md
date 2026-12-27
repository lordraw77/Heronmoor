<p align="center"><img src="brand/png/social-cover.png" alt="Heronmoor" width="640"></p>

A text RPG played in the browser (phone, tablet, PC), with fifth edition rules and grid combat.
Self-hosted. The engine decides everything; a language model is optional and only narrates.

Included adventure: **The Drowned Bell** (Italian and English, 4 difficulty levels).

> Status: prototype. One shared password, no personal accounts. See [docs/TODO.md](docs/TODO.md).

## Self-hosting with Docker

    cp .env.example .env      # set HERONMOOR_PASSWORD
    docker compose up -d --build

The game answers on http://127.0.0.1:8000. Any user name works; only the password counts.

**Network access.** Over HTTP the password travels in clear text: going beyond your home network requires HTTPS.
Keep `HERONMOOR_BIND=127.0.0.1` and put a reverse proxy in front, for example with Caddy:

    game.example.org {
        reverse_proxy 127.0.0.1:8000
    }

The server does not limit login attempts: use a long password or limit them on the proxy.

**Backup and restore**

    mkdir -p backup
    docker compose exec heronmoor python scripts/backup.py /data/copy.db
    docker compose cp heronmoor:/data/copy.db backup/

    # restore, with the game stopped
    docker compose stop
    docker compose cp backup/copy.db heronmoor:/data/games.db
    docker compose start

## Without Docker

    python3 -m venv .venv && . .venv/bin/activate
    pip install -r requirements-dev.txt
    cd web && npm ci && npm run build && cd ..
    python3 server.py                      # http://localhost:8000
    HERONMOOR_PASSWORD=... python3 server.py --host 0.0.0.0

## Development with Docker

    docker compose -f compose.dev.yaml up --build     # http://localhost:5173

Commands and working rules are in [CLAUDE.md](CLAUDE.md).

## Narration with a model

Any OpenAI-compatible endpoint (local or remote): `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`.
With a model you also get a text box: write what you want to do (the game proposes the action, you confirm it),
ask the game master a question, or talk to the characters you have met. The model never changes the game and is
never told the secrets. Your text is sent to the endpoint you configure.
It has not been tried with a real model yet.

## How to play
- Village map: tap a place to go there.
- Grid combat (1 square = 5 ft / 1.5 m): the light squares are reachable, one tap moves.
- The readied action has a golden border: tapping a marked enemy uses it.
- Burning Hands and Sleep: the first tap shows the area, the second casts.
- "End turn" closes the turn. "»" speeds up animations; the scroll opens clues and journal.

## License
Code: [GNU AGPL 3.0](LICENSE). Whoever offers a modified version over a network must offer its source
(`HERONMOOR_SOURCE_URL` shows the link in the game). Rules, icons and fonts: [NOTICE.md](NOTICE.md).
