<p align="center"><img src="brand/png/copertina-social.png" alt="Heronmoor" width="640"></p>

GDR testuale da giocare nel browser (telefono, tablet, PC), con regole di quinta edizione e scontri su griglia.
Si ospita in proprio. Il motore decide tutto; un modello linguistico, facoltativo, serve solo a raccontare.

Avventura inclusa: **La campana sommersa** (italiano e inglese, 4 difficolta').

> Stato: prototipo. Una password condivisa, niente account personali. Vedi [docs/TODO.md](docs/TODO.md).

## Self-hosting con Docker

    cp .env.example .env      # scrivere HERONMOOR_PASSWORD
    docker compose up -d --build

Il gioco risponde su http://127.0.0.1:8000. Il nome utente e' libero, conta la password.

**Accesso dalla rete.** La password viaggia in chiaro su HTTP: per uscire dalla rete di casa serve HTTPS.
Lasciare `HERONMOOR_BIND=127.0.0.1` e mettere davanti un reverse proxy, per esempio con Caddy:

    gioco.example.org {
        reverse_proxy 127.0.0.1:8000
    }

Il server non limita i tentativi di accesso: usare una password lunga o limitarli sul proxy.

**Backup e ripristino**

    mkdir -p backup
    docker compose exec heronmoor python scripts/backup.py /data/copia.db
    docker compose cp heronmoor:/data/copia.db backup/

    # ripristino, a gioco fermo
    docker compose stop
    docker compose cp backup/copia.db heronmoor:/data/partite.db
    docker compose start

## Senza Docker

    python3 -m venv .venv && . .venv/bin/activate
    pip install -r requirements-dev.txt
    cd web && npm ci && npm run build && cd ..
    python3 server.py                      # http://localhost:8000
    HERONMOOR_PASSWORD=... python3 server.py --host 0.0.0.0

## Sviluppo con Docker

    docker compose -f compose.dev.yaml up --build     # http://localhost:5173

Comandi e regole di lavoro in [CLAUDE.md](CLAUDE.md).

## Narrazione con un modello

Qualsiasi endpoint compatibile OpenAI (locale o remoto): `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`.
Non e' ancora stata provata con un modello vero.

## Come si gioca
- Mappa del paese: si tocca un luogo per andarci.
- Scontri su griglia (1 casella = 1,5 m): le caselle chiare sono quelle raggiungibili, un tocco muove.
- L'azione gia' scelta ha il bordo dorato: toccando un nemico segnato la si usa.
- Mani brucianti e Sonno: il primo tocco mostra l'area, il secondo lancia.
- Il turno si chiude con "Fine turno". "»" velocizza le animazioni; la pergamena apre indizi e diario.

## Licenza
Codice: [GNU AGPL 3.0](LICENSE). Chi offre in rete una versione modificata deve offrirne il sorgente
(`HERONMOOR_SOURCE_URL` mostra il collegamento nel gioco). Regole, icone e font: [NOTICE.md](NOTICE.md).
