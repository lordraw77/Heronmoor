"""Registro degli eventi in SQLite: solo aggiunte, un comando = una transazione."""
import json, sqlite3, uuid
from . import game, rules, state as S

SNAPSHOT_EVERY = 100
SCHEMA = """
create table if not exists campaigns(id text primary key, header text not null);
create table if not exists events(campaign_id text, seq integer, type text, payload text, visibility text,
  context_key text, created_at text default current_timestamp,
  primary key(campaign_id, seq), unique(campaign_id, context_key));
create table if not exists snapshots(campaign_id text, seq integer, state text, primary key(campaign_id, seq));
create trigger if not exists no_update before update on events begin select raise(abort, 'registro immutabile'); end;
create trigger if not exists no_delete before delete on events begin select raise(abort, 'registro immutabile'); end;
"""

class Store:
    def __init__(self, path, data):
        self.db, self.data = sqlite3.connect(path, check_same_thread=False), data
        self.db.executescript(SCHEMA)

    def create(self, difficulty, control='all', hero=None, rng=rules.SECRET):
        a = self.data['adventure']
        ids = [c['id'] for c in self.data['party']['characters']]
        if control not in ('all', 'one') or (control == 'one' and hero not in ids):
            raise ValueError('controllo o personaggio non valido')
        cid = uuid.uuid4().hex
        header = {'adventure': a['id'], 'version': a['version'], 'difficulty': difficulty,
                  'control': control, 'hero': hero if control == 'one' else None}
        script = self.data['script']
        stock = {k: rng.choice(v) for k, v in script['stocking'].items()}     # fissato alla creazione
        rumors = rng.sample(script['rumors']['pool'], len(script['rumors']['pool']))
        first = {'seq': 1, 'type': 'campaign_created', 'payload': dict(header, stock=stock, rumors=rumors), 'visibility': 'all', 'key': None}
        with self.db:
            self.db.execute('insert into campaigns values(?,?)', (cid, json.dumps(header)))
            self._append(cid, [first])
        return cid

    def latest(self):
        row = self.db.execute('select id from campaigns order by rowid desc limit 1').fetchone()
        return row and row[0]

    def header(self, cid):
        return json.loads(self.db.execute('select header from campaigns where id=?', (cid,)).fetchone()[0])

    def events(self, cid, after=0, hidden=False):
        q = 'select seq,type,payload,visibility,context_key from events where campaign_id=? and seq>?'
        if not hidden: q += " and visibility='all'"
        return [{'seq': s, 'type': t, 'payload': json.loads(p), 'visibility': v, 'key': k}
                for s, t, p, v, k in self.db.execute(q + ' order by seq', (cid, after))]

    def load(self, cid, snapshot=True):
        header = self.header(cid)
        if header['version'] != self.data['adventure']['version']:
            raise ValueError("la partita è di un'altra versione dell'avventura")
        row = snapshot and self.db.execute(
            'select seq,state from snapshots where campaign_id=? order by seq desc limit 1', (cid,)).fetchone()
        seq, start = (row[0], json.loads(row[1])) if row else (0, None)
        return S.fold(self.data, header, self.events(cid, seq, hidden=True), start)

    def _append(self, cid, events):
        self.db.executemany('insert into events(campaign_id,seq,type,payload,visibility,context_key) values(?,?,?,?,?,?)',
                            [(cid, e['seq'], e['type'], json.dumps(e['payload']), e['visibility'], e['key']) for e in events])

    def execute(self, cid, command, rng=None):
        """Applica un comando. Prima si salva, poi si restituisce: cio' che si vede e' gia' scritto."""
        st = self.load(cid)
        new, events = game.handle(self.data, st, command, *([rng] if rng else []))
        try:
            with self.db:
                self._append(cid, events)
                if new['seq'] // SNAPSHOT_EVERY > st['seq'] // SNAPSHOT_EVERY:
                    self.db.execute('insert into snapshots values(?,?,?)', (cid, new['seq'], json.dumps(new)))
        except sqlite3.IntegrityError:
            raise game.Rejected('stato superato: ricaricare')
        return new, events
