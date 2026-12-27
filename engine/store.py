"""Event log in SQLite: append only, one command = one transaction."""
import json, sqlite3, uuid
from . import game, rules, state as S

SNAPSHOT_EVERY = 100
SCHEMA = """
create table if not exists campaigns(id text primary key, header text not null);
create table if not exists events(campaign_id text, seq integer, type text, payload text, visibility text,
  context_key text, created_at text default current_timestamp,
  primary key(campaign_id, seq), unique(campaign_id, context_key));
create table if not exists snapshots(campaign_id text, seq integer, state text, primary key(campaign_id, seq));
create table if not exists narrations(campaign_id text, seq integer, lang text, text text, primary key(campaign_id, seq, lang));
create table if not exists chats(campaign_id text, npc text, question text, answer text);
create trigger if not exists no_update before update on events begin select raise(abort, 'the log is immutable'); end;
create trigger if not exists no_delete before delete on events begin select raise(abort, 'the log is immutable'); end;
"""

NAME_LENGTH = 20

def checked_build(party, build, only=None):
    """Player input -> what gets saved in the header. Raises on anything not offered by the package."""
    out, error = {}, ValueError('invalid character choices')
    for cid, picks in (build or {}).items():
        steps = party.get('creation', {}).get(cid)
        if steps is None or (only and cid != only): raise error
        kept = {}
        for key, value in picks.items():
            if key == 'name':
                value = ' '.join(value.split())
                if len(value) > NAME_LENGTH or not value.isprintable(): raise error
                if not value: continue
            elif value not in [o['id'] for o in steps.get(key, [])]: raise error
            kept[key] = value
        if kept: out[cid] = kept
    return out

def major(version): return version.split('.')[0]

class Store:
    def __init__(self, path, data):
        self.db, self.data = sqlite3.connect(path, check_same_thread=False), data
        self.db.executescript(SCHEMA)

    def create(self, difficulty, control='all', hero=None, rng=rules.SECRET, build=None):
        a = self.data['adventure']
        ids = [c['id'] for c in self.data['party']['characters']]
        if control not in ('all', 'one', 'party') or (control != 'all' and hero not in ids):
            raise ValueError('invalid control or character')
        cid = uuid.uuid4().hex
        header = {'adventure': a['id'], 'version': a['version'], 'difficulty': difficulty,
                  'control': control, 'hero': None if control == 'all' else hero}
        header['build'] = checked_build(self.data['party'], build, header['hero'] if control == 'one' else None)
        script = self.data['script']
        stock = {k: rng.choice(v) for k, v in script['stocking'].items()}     # fixed at creation
        rumors = rng.sample(script['rumors']['pool'], len(script['rumors']['pool']))
        first = {'seq': 1, 'type': 'campaign_created', 'payload': dict(header, stock=stock, rumors=rumors), 'visibility': 'all', 'key': None}
        with self.db:
            self.db.execute('insert into campaigns values(?,?)', (cid, json.dumps(header)))
            self._append(cid, [first])
        return cid

    def narrations(self, cid, lang):
        return dict(self.db.execute('select seq,text from narrations where campaign_id=? and lang=?', (cid, lang)))

    def save_narrations(self, cid, lang, texts):
        with self.db:
            self.db.executemany('insert or ignore into narrations values(?,?,?,?)', [(cid, s, lang, t) for s, t in texts.items()])

    def chat_history(self, cid, npc, limit=6):
        rows = self.db.execute('select question,answer from chats where campaign_id=? and npc=? order by rowid desc limit ?',
                               (cid, npc, limit)).fetchall()
        return rows[::-1]

    def save_chat(self, cid, npc, question, answer):
        with self.db: self.db.execute('insert into chats values(?,?,?,?)', (cid, npc, question, answer))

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
        if major(header['version']) != major(self.data['adventure']['version']):     # minor versions only add
            raise ValueError('the game belongs to another adventure version')
        row = snapshot and self.db.execute(
            'select seq,state from snapshots where campaign_id=? order by seq desc limit 1', (cid,)).fetchone()
        seq, start = (row[0], json.loads(row[1])) if row else (0, None)
        return S.fold(self.data, header, self.events(cid, seq, hidden=True), start)

    def _append(self, cid, events):
        self.db.executemany('insert into events(campaign_id,seq,type,payload,visibility,context_key) values(?,?,?,?,?,?)',
                            [(cid, e['seq'], e['type'], json.dumps(e['payload']), e['visibility'], e['key']) for e in events])

    def execute(self, cid, command, rng=None):
        """Applies a command. Save first, then return: what you see is already written."""
        st = self.load(cid)
        new, events = game.handle(self.data, st, command, *([rng] if rng else []))
        return self._save(cid, st, new, events)

    def seat(self, cid, hero, user, name=None):
        st = self.load(cid)
        return self._save(cid, st, *game.seat(self.data, st, hero, user, name))

    def _save(self, cid, st, new, events):
        try:
            with self.db:
                self._append(cid, events)
                if new['seq'] // SNAPSHOT_EVERY > st['seq'] // SNAPSHOT_EVERY:
                    self.db.execute('insert into snapshots values(?,?,?)', (cid, new['seq'], json.dumps(new)))
        except sqlite3.IntegrityError:
            raise game.Rejected('stale state: reload')
        return new, events
