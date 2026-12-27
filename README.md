<p align="center"><img src="brand/png/social-cover.png" alt="Heronmoor" width="640"></p>

A text RPG played in the browser (phone, tablet, PC), with fifth edition rules and grid combat.
Self-hosted. The engine decides everything; a language model is optional and only narrates.

Included adventure: **The Drowned Bell** (Italian and English, 4 difficulty levels).

> Status: prototype. One shared password or personal accounts, with online games for up to four players. See [docs/TODO.md](docs/TODO.md).

## Self-hosting with Docker

    cp .env.example .env      # set HERONMOOR_PASSWORD
    docker compose up -d --build

The game answers on http://127.0.0.1:8000. Any user name works; only the password counts.

**Personal accounts.** By default one password opens everything. With `HERONMOOR_AUTH=accounts` each player has
their own account and sees only their own games; `HERONMOOR_PASSWORD` becomes the invite code needed to register.
The first account created receives the games played before. Single sign-on with any OpenID Connect provider
(Keycloak, Authentik and so on) is enabled by `OIDC_ISSUER`, `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET` and
`HERONMOOR_PUBLIC_URL`; the redirect URI to register is `<public url>/api/auth/oidc/callback`.
Everybody the provider authenticates gets in, so restrict who can use the client on the provider side.

**Playing together.** With accounts, choose "Online with others", then open the table (👥) and create the invitation
link. Each guest signs in and picks a free character; free characters are played by the game. Only whoever controls
the acting character can command it; anybody at the table can decide where to go. The host can hand the character of
an absent player to the companion.

**Network access.** Over HTTP the password travels in clear text: going beyond your home network requires HTTPS.
Keep `HERONMOOR_BIND=127.0.0.1` and put a reverse proxy in front, for example with Caddy:

    game.example.org {
        reverse_proxy 127.0.0.1:8000
    }

With accounts, failed sign-ins are limited. The shared password is not: use a long one or limit attempts on the proxy.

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
