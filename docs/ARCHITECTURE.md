# Architecture

    browser (Svelte) --HTTP/JSON--> server.py (FastAPI) --> engine --> SQLite (events)
                                                    \--> OpenAI-compatible model (optional)

- **Command -> events.** `game.handle(data, state, command)` returns the new state and the events.
- **State = fold of events**, with snapshots every 100. The log is never modified or deleted (SQL triggers).
- **Concurrency.** Every command carries `seq`: if it is stale the answer is 409 and the client reloads.
- **Model.** It narrates (cached per event and language), proposes an action from free text and voices characters.
  It only receives what the players already know. Narrations and conversations are kept outside the event log.
- **Visibility.** Events reserved for the game master never leave the API.
- **Adventures.** A YAML folder with i18n texts; a game remembers the version it was created with
  and loads under any later version with the same major number.
- **Character creation.** The choices are saved in the campaign header and applied to the package values.

## API
    GET  /api/meta
    POST /api/games                    {difficulty, control, hero, build}
    GET  /api/games/{id}
    POST /api/games/{id}/command       {seq, command}
    POST /api/games/{id}/say           {text, npc}   only with a model; never changes the game
    GET  /api/games/{id}/updates       ?after=seq    online party
    POST /api/games/{id}/invite        host only
    POST /api/games/{id}/release       {hero}
    GET  /api/join/{token}
    POST /api/join/{token}             {hero}
    GET  /healthz                      no password

## Departures from the initial design
SQLite instead of PostgreSQL and Redis, no WebSocket, a shared password unless accounts are turned on:
enough for a small instance. Clients of an online party ask for updates every 2 seconds.

## Accounts
`accounts.py`: passwords hashed with scrypt, sessions in SQLite behind an HttpOnly cookie, one owner per game.
Seats in an online party are events (`seat_changed`); `game.may` says who can command what.
Single sign-on is the OpenID Connect code flow with PKCE, state and nonce; users are matched by issuer and subject.
