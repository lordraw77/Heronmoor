"""Accounts, private games and single sign-on against a fake provider."""
import base64, json, pathlib, random, sys, tempfile, time, unittest, urllib.parse
from unittest import mock
ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from fastapi.testclient import TestClient
import accounts, server

PASSWORD = 'long enough password'
ISSUER = 'https://id.example.org'

class Base(unittest.TestCase):
    env = {'HERONMOOR_AUTH': 'accounts'}
    code = None

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(pathlib.Path(self.tmp.name) / 'p.db')
        self.app = server.build(self.db, self.code, accounts.config(self.env, self.code))

    def tearDown(self): self.tmp.cleanup()

    def browser(self): return TestClient(self.app, follow_redirects=False)

    def signup(self, name, **extra):
        b = self.browser()
        r = b.post('/api/auth/register?lang=en', json={'name': name, 'password': PASSWORD, **extra})
        return b, r

    def game(self, b): return b.post('/api/games', json={'difficulty': 'normal'}).json()['id']

class Local(Base):
    def test_nothing_without_signing_in(self):
        b = self.browser()
        self.assertEqual(b.get('/api/me').json()['user'], None)
        for method, path, body in (('get', '/api/meta', None), ('post', '/api/games', {'difficulty': 'normal'}),
                                   ('get', '/api/games/x', None), ('post', '/api/games/x/say', {'text': 'hi'})):
            r = b.request(method, path, json=body)
            self.assertEqual(r.status_code, 401, path)
        self.assertEqual(b.get('/docs').status_code, 404)

    def test_games_are_private(self):
        ann, _ = self.signup('ann')
        bob, _ = self.signup('bob')
        cid = self.game(ann)
        self.assertEqual(ann.get(f'/api/games/{cid}').status_code, 200)
        self.assertEqual(bob.get(f'/api/games/{cid}').status_code, 404)
        r = bob.post(f'/api/games/{cid}/command', json={'seq': 1, 'command': {'type': 'visit', 'place': 'pier'}})
        self.assertEqual(r.status_code, 404)
        self.assertEqual(ann.get('/api/meta').json()['latest'], cid)
        self.assertIsNone(bob.get('/api/meta').json()['latest'])

    def test_first_account_receives_earlier_games(self):
        old = TestClient(server.build(self.db)).post('/api/games', json={'difficulty': 'normal'}).json()['id']
        ann, _ = self.signup('ann')
        bob, _ = self.signup('bob')
        self.assertEqual(ann.get(f'/api/games/{old}').status_code, 200)
        self.assertEqual(bob.get(f'/api/games/{old}').status_code, 404)

    def test_sign_in_and_out(self):
        ann, r = self.signup('Ann')
        cookie = r.headers['set-cookie'].lower()
        self.assertIn('httponly', cookie); self.assertIn('samesite=lax', cookie)
        token = ann.cookies['hm_session']
        ann.post('/api/auth/logout')
        stolen = self.browser(); stolen.cookies.set('hm_session', token)
        self.assertEqual(stolen.get('/api/meta').status_code, 401)
        self.assertEqual(ann.post('/api/auth/login', json={'name': 'ann', 'password': PASSWORD}).status_code, 200)
        self.assertEqual(ann.get('/api/me').json()['user'], 'Ann')

    def test_bad_registrations(self):
        self.signup('ann')
        self.assertEqual(self.signup('ANN')[1].status_code, 409)
        self.assertEqual(self.signup('a b')[1].status_code, 400)
        r = self.browser().post('/api/auth/register', json={'name': 'carl', 'password': 'short'})
        self.assertEqual(r.status_code, 400)

    def test_guessing_is_limited(self):
        self.signup('ann')
        b = self.browser()
        codes = [b.post('/api/auth/login', json={'name': 'ann', 'password': 'wrong'}).status_code for _ in range(6)]
        self.assertEqual(codes, [401] * 5 + [429])
        self.assertEqual(b.post('/api/auth/login', json={'name': 'ann', 'password': PASSWORD}).status_code, 429)

class Party(Base):
    """Two players at the same table."""
    def setUp(self):
        super().setUp()
        self.ann, _ = self.signup('ann')
        self.bob, _ = self.signup('bob')
        self.cid = self.ann.post('/api/games', json={'difficulty': 'easy', 'control': 'party', 'hero': 'brenna'}).json()['id']
        self.token = self.ann.post(f'/api/games/{self.cid}/invite').json()['token']

    def view(self, b): return b.get(f'/api/games/{self.cid}').json()['view']

    def join(self, b, hero): return b.post(f'/api/join/{self.token}', json={'hero': hero})

    def command(self, b, seq, cmd): return b.post(f'/api/games/{self.cid}/command', json={'seq': seq, 'command': cmd})

    def test_joining(self):
        self.assertEqual(self.bob.get(f'/api/games/{self.cid}').status_code, 404)
        self.assertEqual(self.join(self.bob, 'brenna').status_code, 409)          # taken
        self.assertEqual(self.join(self.bob, 'nyx').status_code, 200)
        self.assertEqual(self.view(self.bob)['table'], {'me': 'nyx', 'host': False, 'seats': {'brenna': 'ann', 'nyx': 'bob'}, 'waiting': None})
        self.assertEqual(self.bob.get('/api/meta').json()['latest'], self.cid)
        self.assertEqual(self.bob.post(f'/api/games/{self.cid}/invite').status_code, 403)
        self.assertEqual(self.bob.post(f'/api/games/{self.cid}/release', json={'hero': 'brenna'}).status_code, 403)
        self.assertEqual(self.bob.get('/api/join/nope').status_code, 404)

    def play(self, rng, stop):
        """Both players act whenever it is their turn, until stop(views)."""
        for _ in range(3000):
            views = {b: self.view(b) for b in (self.ann, self.bob)}
            if stop(views): return views
            turn = [(b, v) for b, v in views.items() if v['actions']]
            self.assertTrue(turn, 'nobody can move')
            b, v = rng.choice(turn)
            todo = [a['cmd'] for a in v['actions']]
            better = [c for c in todo if c['type'] not in ('move', 'end_turn', 'dash', 'disengage', 'leave')]
            r = self.command(b, v['seq'], rng.choice(todo if not better or rng.random() < .25 else better))
            self.assertEqual(r.status_code, 200, r.text)
        self.fail('the game does not end')

    def test_only_the_actor_commands_and_the_game_ends(self):
        self.join(self.bob, 'nyx')
        rng = random.Random(3)
        views = self.play(rng, lambda v: v[self.ann]['pending'] is not None)
        v = views[self.ann]
        mine, other = (self.ann, self.bob) if v['pending']['actor'] == 'brenna' else (self.bob, self.ann)
        self.assertEqual(views[other]['actions'], [])
        roll = views[mine]['actions'][0]['cmd']
        self.assertEqual(self.command(other, v['seq'], roll).status_code, 403)
        news = other.get(f"/api/games/{self.cid}/updates?after=1").json()
        self.assertNotIn('user', json.dumps([e['payload'] for e in news['events'] if e['type'] == 'seat_changed']))
        self.assertEqual(other.get(f"/api/games/{self.cid}/updates?after={v['seq']}").json(), {'seq': v['seq']})
        self.play(rng, lambda v: v[self.ann]['phase'] == 'over')

    def test_an_absent_player_becomes_a_companion(self):
        self.join(self.bob, 'nyx')
        for seed in range(6):                               # leave at different moments, fights included
            rng = random.Random(seed)
            views = self.play(rng, lambda v: (v[self.bob]['pending'] or {}).get('actor') == 'nyx'
                              or v[self.bob]['actor'] == 'nyx' or v[self.bob]['phase'] == 'over')
            if views[self.bob]['phase'] == 'over': break
            r = self.ann.post(f'/api/games/{self.cid}/release', json={'hero': 'nyx'})
            self.assertEqual(r.status_code, 200, r.text)
            after = self.view(self.ann)
            self.assertNotEqual((after['pending'] or {}).get('actor'), 'nyx')
            self.assertNotEqual(after['actor'], 'nyx')
            self.assertTrue(after['actions'] or after['phase'] == 'over')
            self.assertEqual(self.join(self.bob, 'nyx').status_code, 200)

    def test_the_last_player_stays(self):
        self.assertEqual(self.ann.post(f'/api/games/{self.cid}/release', json={'hero': 'brenna'}).status_code, 409)

class Invite(Base):
    code = 'open sesame'

    def test_registration_needs_the_code(self):
        self.assertEqual(self.signup('ann', code='nope')[1].status_code, 403)
        self.assertEqual(self.signup('ann', code=self.code)[1].status_code, 200)

class SingleSignOn(Base):
    env = {'HERONMOOR_AUTH': 'accounts', 'HERONMOOR_PUBLIC_URL': 'https://game.example.org',
           'OIDC_ISSUER': ISSUER, 'OIDC_CLIENT_ID': 'hm', 'OIDC_CLIENT_SECRET': 's3cret'}

    def setUp(self):
        super().setUp()
        self.claims = {'iss': ISSUER, 'aud': 'hm', 'sub': '42', 'preferred_username': 'ann'}
        patch = mock.patch.object(accounts, 'http_json', self.provider)
        patch.start(); self.addCleanup(patch.stop)

    def provider(self, url, form=None, headers=None):
        if url.endswith('openid-configuration'):
            return {'issuer': ISSUER, 'authorization_endpoint': ISSUER + '/auth', 'token_endpoint': ISSUER + '/token'}
        self.form = form
        claims = {'nonce': self.nonce, 'exp': time.time() + 60, **self.claims}
        return {'id_token': 'x.' + base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip('=') + '.x'}

    def start(self):
        b = TestClient(self.app, base_url='https://game.example.org', follow_redirects=False)
        location = b.get('/api/auth/oidc/login').headers['location']
        query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(location).query))
        self.nonce = query['nonce']
        return b, query

    def back(self, b, state): return b.get(f'/api/auth/oidc/callback?code=abc&state={state}')

    def test_round_trip(self):
        self.signup('ann')                                     # a local account with the same name stays apart
        b, query = self.start()
        self.assertEqual(query['code_challenge_method'], 'S256')
        self.assertEqual(self.back(b, query['state']).headers['location'], '/')
        self.assertIn('code_verifier', self.form)
        name = b.get('/api/me').json()['user']
        self.assertTrue(name.startswith('ann-'), name)
        again, query = self.start()
        self.back(again, query['state'])
        self.assertEqual(again.get('/api/me').json()['user'], name)

    def assert_refused(self, b, state):
        self.assertEqual(self.back(b, state).headers['location'], '/?login=failed')
        self.assertIsNone(b.get('/api/me').json()['user'])

    def test_state_is_tied_to_the_browser(self):
        _, query = self.start()
        other, _ = self.start()
        self.assert_refused(other, query['state'])

    def test_bad_claims(self):
        for wrong in ({'nonce': 'x'}, {'aud': 'someone else'}, {'iss': 'https://evil.example.org'}, {'exp': 1}):
            good, self.claims = self.claims, {**self.claims, **wrong}
            b, query = self.start()
            self.assert_refused(b, query['state'])
            self.claims = good

    def test_incomplete_settings(self):
        for env in ({'HERONMOOR_AUTH': 'accounts', 'OIDC_ISSUER': ISSUER}, {**self.env, 'OIDC_ISSUER': 'http://id.example.org'},
                    {'HERONMOOR_AUTH': 'nonsense'}):
            with self.assertRaises(ValueError): accounts.config(env, None)

if __name__ == '__main__':
    unittest.main()
