"""Optional personal accounts: local name and password, plus single sign-on with an OpenID Connect provider."""
import base64, hashlib, hmac, json, re, secrets, sqlite3, time, urllib.parse, urllib.request

SESSION_DAYS = 30
PENDING_SECONDS = 600
ATTEMPTS, WINDOW = 5, 300
NAME = re.compile(r'[A-Za-z0-9_.-]{3,30}')
SCHEMA = """
create table if not exists users(id integer primary key, name text not null unique collate nocase,
  password text, issuer text, subject text, unique(issuer, subject));
create table if not exists sessions(token text primary key, user_id integer not null, expires real not null);
create table if not exists owners(campaign_id text primary key, user_id integer not null);
create table if not exists members(campaign_id text, user_id integer, primary key(campaign_id, user_id));
create table if not exists invites(campaign_id text primary key, token text not null unique);
"""

class Refused(Exception):
    """A sign-in step that must not go through. status is the HTTP code."""
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status

def config(env, signup_code):
    """Settings from the environment; None means the shared password of old."""
    mode = env.get('HERONMOOR_AUTH') or 'shared'
    if mode == 'shared': return None
    if mode != 'accounts': raise ValueError('HERONMOOR_AUTH must be "shared" or "accounts"')
    out = {'signup_code': signup_code or None, 'public_url': (env.get('HERONMOOR_PUBLIC_URL') or '').rstrip('/'), 'oidc': None}
    oidc = {k: env.get('OIDC_' + k.upper()) or '' for k in ('issuer', 'client_id', 'client_secret')}
    if any(oidc.values()):
        if not all(oidc.values()) or not out['public_url']:
            raise ValueError('single sign-on needs OIDC_ISSUER, OIDC_CLIENT_ID, OIDC_CLIENT_SECRET and HERONMOOR_PUBLIC_URL')
        url = urllib.parse.urlsplit(oidc['issuer'])
        if url.scheme != 'https' and url.hostname not in ('localhost', '127.0.0.1'):
            raise ValueError('OIDC_ISSUER must use https')
        out['oidc'] = oidc
    return out

# ---- passwords ------------------------------------------------------------
def scrypt(password, salt): return hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1)

def hash_password(password):
    salt = secrets.token_bytes(16)
    return f'{salt.hex()}${scrypt(password, salt).hex()}'

DUMMY = hash_password(secrets.token_hex(16))       # an unknown name costs as much time as a wrong password

def matches(password, stored):
    salt, digest = (stored or DUMMY).split('$')
    return hmac.compare_digest(scrypt(password, bytes.fromhex(salt)).hex(), digest) and bool(stored)

class Limiter:
    """Failed attempts per key, kept in memory."""
    def __init__(self): self.failed = {}

    def check(self, key):
        limit = time.time() - WINDOW
        self.failed = {k: [t for t in v if t > limit] for k, v in self.failed.items() if v[-1] > limit}
        if len(self.failed.get(key, [])) >= ATTEMPTS: raise Refused('too many attempts: try again later', 429)

    def fail(self, key): self.failed.setdefault(key, []).append(time.time())

# ---- users, sessions, ownership ---------------------------------------------
class Accounts:
    def __init__(self, db, settings):
        self.db, self.settings, self.limiter = db, settings, Limiter()
        self.pending = {}                          # single sign-on round trips in progress
        db.executescript(SCHEMA)

    def _add(self, name, password=None, issuer=None, subject=None):
        with self.db:
            first = not self.db.execute('select 1 from users').fetchone()
            uid = self.db.execute('insert into users(name,password,issuer,subject) values(?,?,?,?)',
                                  (name, password, issuer, subject)).lastrowid
            if first:                              # games played before accounts existed go to the first one
                self.db.execute('insert or ignore into owners select id, ? from campaigns', (uid,))
        return uid

    def register(self, name, password, code, address):
        key = ('signup', address)
        self.limiter.check(key)
        expected = self.settings['signup_code']
        if expected and not hmac.compare_digest(code.encode(), expected.encode()):
            self.limiter.fail(key)
            raise Refused('wrong invite code', 403)
        if not NAME.fullmatch(name): raise Refused('name: 3 to 30 letters, digits, dots, dashes or underscores')
        if not 10 <= len(password) <= 200: raise Refused('password: 10 to 200 characters')
        try: return self._add(name, hash_password(password))
        except sqlite3.IntegrityError: raise Refused('that name is taken', 409)

    def login(self, name, password, address):
        key = (name.lower()[:30], address)
        self.limiter.check(key)
        row = self.db.execute('select id,password from users where name=?', (name,)).fetchone()
        if not matches(password[:200], row and row[1]):
            self.limiter.fail(key)
            raise Refused('wrong name or password', 401)
        return row[0]

    def start_session(self, uid):
        token = secrets.token_urlsafe(32)
        with self.db:
            self.db.execute('delete from sessions where expires<?', (time.time(),))
            self.db.execute('insert into sessions values(?,?,?)', (digest(token), uid, time.time() + SESSION_DAYS * 86400))
        return token

    def end_session(self, token):
        with self.db: self.db.execute('delete from sessions where token=?', (digest(token),))

    def user(self, token):
        """(id, name) behind a session cookie, or None."""
        return token and self.db.execute(
            'select u.id,u.name from sessions s join users u on u.id=s.user_id where s.token=? and s.expires>?',
            (digest(token), time.time())).fetchone()

    def claim(self, cid, uid):
        with self.db: self.db.execute('insert into owners values(?,?)', (cid, uid))

    def owns(self, cid, uid):
        return bool(self.db.execute('select 1 from owners where campaign_id=? and user_id=?', (cid, uid)).fetchone())

    def joins(self, cid, uid):
        with self.db: self.db.execute('insert or ignore into members values(?,?)', (cid, uid))

    def plays(self, cid, uid):
        """Host or guest of the game."""
        return self.owns(cid, uid) or bool(
            self.db.execute('select 1 from members where campaign_id=? and user_id=?', (cid, uid)).fetchone())

    def invite(self, cid):
        with self.db: self.db.execute('insert or ignore into invites values(?,?)', (cid, secrets.token_urlsafe(16)))
        return self.db.execute('select token from invites where campaign_id=?', (cid,)).fetchone()[0]

    def invited(self, token):
        row = self.db.execute('select campaign_id from invites where token=?', (token,)).fetchone()
        return row and row[0]

    def latest(self, uid):
        row = self.db.execute('select id from campaigns where id in (select campaign_id from owners where user_id=? '
                              'union select campaign_id from members where user_id=?) order by rowid desc limit 1',
                              (uid, uid)).fetchone()
        return row and row[0]

    # ---- single sign-on: authorization code flow with PKCE -------------------
    @property
    def redirect_uri(self): return self.settings['public_url'] + '/api/auth/oidc/callback'

    def provider(self):
        issuer = self.settings['oidc']['issuer']
        doc = http_json(issuer.rstrip('/') + '/.well-known/openid-configuration')
        if doc.get('issuer') != issuer: raise Refused('single sign-on failed')
        return doc

    def begin(self):
        """(state, address of the provider to send the browser to)."""
        doc = self.provider()
        state, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(3))
        now = time.time()
        self.pending = {k: v for k, v in self.pending.items() if v[2] > now}
        if len(self.pending) >= 1000: raise Refused('too many attempts: try again later', 429)
        self.pending[state] = (nonce, verifier, now + PENDING_SECONDS)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
        query = urllib.parse.urlencode({'response_type': 'code', 'client_id': self.settings['oidc']['client_id'],
                                        'redirect_uri': self.redirect_uri, 'scope': 'openid profile', 'state': state,
                                        'nonce': nonce, 'code_challenge': challenge, 'code_challenge_method': 'S256'})
        return state, doc['authorization_endpoint'] + ('&' if '?' in doc['authorization_endpoint'] else '?') + query

    def exchange(self, state, code):
        """Trades the code for the identity claims. Network only: safe to run in a thread."""
        nonce, verifier, expires = self.pending.pop(state, (None, None, 0))
        if expires < time.time(): raise Refused('single sign-on failed')
        oidc, doc = self.settings['oidc'], self.provider()
        basic = ':'.join(urllib.parse.quote_plus(oidc[k]) for k in ('client_id', 'client_secret'))
        answer = http_json(doc['token_endpoint'], {'grant_type': 'authorization_code', 'code': code,
                                                   'redirect_uri': self.redirect_uri, 'code_verifier': verifier},
                           {'Authorization': 'Basic ' + base64.b64encode(basic.encode()).decode()})
        # The token comes straight from the provider over TLS, so its signature need not be checked
        # (OpenID Connect Core, 3.1.3.7). The claims still are.
        try:
            part = answer['id_token'].split('.')[1]
            claims = json.loads(base64.urlsafe_b64decode(part + '=' * (-len(part) % 4)))
            audience = claims['aud'] if isinstance(claims['aud'], list) else [claims['aud']]
            good = (claims['iss'] == oidc['issuer'] and oidc['client_id'] in audience and claims['nonce'] == nonce
                    and claims['exp'] > time.time() and claims['sub']
                    and claims.get('azp', oidc['client_id']) == oidc['client_id'])
        except (KeyError, IndexError, ValueError, TypeError, AttributeError): raise Refused('single sign-on failed')
        if not good: raise Refused('single sign-on failed')
        return claims

    def external_user(self, claims):
        """Found by issuer and subject only: a matching name never links to an existing account."""
        row = self.db.execute('select id from users where issuer=? and subject=?', (claims['iss'], claims['sub'])).fetchone()
        if row: return row[0]
        wanted = re.sub(r'[^A-Za-z0-9_.-]', '', str(claims.get('preferred_username') or claims.get('name') or ''))[:24]
        name = wanted if NAME.fullmatch(wanted) else 'player'
        while self.db.execute('select 1 from users where name=?', (name,)).fetchone():
            name = f'{wanted or "player"}-{secrets.token_hex(2)}'
        return self._add(name, issuer=claims['iss'], subject=claims['sub'])

def digest(token): return hashlib.sha256(token.encode()).hexdigest()

def http_json(url, form=None, headers=None):
    data = urllib.parse.urlencode(form).encode() if form else None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data, headers or {}), timeout=10) as r:
            return json.load(r)
    except (OSError, ValueError) as e:
        print(f'(single sign-on: {type(e).__name__})')
        raise Refused('single sign-on failed', 502)
