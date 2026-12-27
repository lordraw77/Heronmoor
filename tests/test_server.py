"""Full games through the API, in Italian and English."""
import pathlib, random, sys, tempfile, unittest
from unittest import mock
ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from fastapi.testclient import TestClient
import server

class Api(unittest.TestCase):
    def test_full_games(self):
        with tempfile.TemporaryDirectory() as d:
            api = TestClient(server.build(str(pathlib.Path(d) / 'p.db')))
            for i in range(24):
                rng, lang = random.Random(i), ['it', 'en'][i % 2]
                body = {'difficulty': server.LEVELS[i % 4], 'control': 'one' if i % 3 == 0 else 'all', 'hero': 'aldric'}
                cid = api.post('/api/games', json=body).json()['id']
                v = api.get(f'/api/games/{cid}?lang={lang}').json()['view']
                for _ in range(2500):
                    if v['phase'] == 'over': break
                    todo = [a['cmd'] for a in v['actions']]
                    better = [c for c in todo if c['type'] not in ('move', 'end_turn', 'dash', 'disengage', 'leave')]
                    if not better or rng.random() < .25: better = todo
                    r = api.post(f'/api/games/{cid}/command?lang={lang}', json={'seq': v['seq'], 'command': rng.choice(better)})
                    self.assertEqual(r.status_code, 200, r.text)
                    for e in r.json()['events']: self.assertNotIn('loc.', e['text'] or '')
                    v = r.json()['view']
                self.assertEqual(v['phase'], 'over')
                self.assertEqual(api.get(f'/api/games/{cid}?lang={lang}').status_code, 200)

    def test_bad_requests(self):
        with tempfile.TemporaryDirectory() as d:
            api = TestClient(server.build(str(pathlib.Path(d) / 'p.db')))
            self.assertEqual(api.get('/api/games/nope').status_code, 404)
            cid = api.post('/api/games', json={'difficulty': 'normal'}).json()['id']
            r = api.post(f'/api/games/{cid}/command', json={'seq': 0, 'command': {'type': 'visit', 'place': 'pier'}})
            self.assertEqual(r.status_code, 409)


class Model(unittest.TestCase):
    """A fake model: records what it is told and answers what the test wants."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.api = TestClient(server.build(str(pathlib.Path(self.tmp.name) / 'p.db')))
        self.calls, self.reply = [], 'hello'
        def chat(system, user, history=()):
            self.calls.append((system, user, list(history)))
            return self.reply
        self.patches = [mock.patch.object(server.llm, 'chat', chat), mock.patch.object(server.llm, 'enabled', lambda: True)]
        for p in self.patches: p.start()
        self.cid = self.api.post('/api/games', json={'difficulty': 'normal'}).json()['id']

    def tearDown(self):
        for p in self.patches: p.stop()
        self.tmp.cleanup()

    def get(self): return self.api.get(f'/api/games/{self.cid}?lang=en').json()

    def say(self, text, npc=None):
        return self.api.post(f'/api/games/{self.cid}/say?lang=en', json={'text': text, 'npc': npc})

    def visit_inn(self):
        v = self.get()['view']
        return self.api.post(f'/api/games/{self.cid}/command?lang=en',
                             json={'seq': v['seq'], 'command': {'type': 'visit', 'place': 'inn'}}).json()

    def test_npcs_remember_and_never_get_secrets(self):
        self.assertEqual(self.say('hi', 'elowen').status_code, 409)          # not met yet
        self.assertIn('elowen', [n['id'] for n in self.visit_inn()['view']['npcs']])
        self.say('Where is your brother?', 'elowen')
        self.assertEqual(self.say('And then?', 'elowen').json()['speaker'], 'Elowen Thorne')
        system, user, history = self.calls[-1]
        self.assertEqual(history[0]['content'], 'Where is your brother?')
        told = ' '.join(s for s, _, _ in self.calls)
        english = server.DATA['i18n']['en']
        for hidden in [english['truth']] + [english[n['secret']] for n in server.DATA['npcs']['npcs']]:
            self.assertNotIn(hidden, told)

    def test_free_text_proposes_but_does_not_act(self):
        before = self.get()['view']
        self.reply = '1'
        action = self.say('let us go').json()['action']
        self.assertIn(action['cmd'], [a['cmd'] for a in before['actions']])
        self.reply = '0'
        self.assertEqual(self.say('what is this place?').json()['reply'], '0')
        self.assertEqual(self.get()['view']['seq'], before['seq'])

    def test_narration_is_asked_once(self):
        self.reply = 'A narrated line.'
        self.visit_inn()
        asked = len(self.calls)
        first, second = self.get()['log'], self.get()['log']
        self.assertEqual((first, len(self.calls)), (second, asked))

    def test_model_failure_and_long_text(self):
        self.assertEqual(self.say('x' * 301).status_code, 400)
        self.reply = None
        self.assertEqual(self.say('hello?').status_code, 503)

    def test_without_a_model(self):
        with mock.patch.object(server.llm, 'enabled', lambda: False):
            self.assertFalse(self.get()['view']['model'])
            self.assertEqual(self.say('hi').status_code, 409)


class Access(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(server.build(':memory:', 'secret'))

    def test_without_or_wrong_password(self):
        for path in ('/api/meta', '/docs', '/'):
            self.assertEqual(self.client.get(path).status_code, 401)
        for header in ('Basic x', 'Bearer secret', 'Basic ' + 'dTpubw=='):
            self.assertEqual(self.client.get('/api/meta', headers={'authorization': header}).status_code, 401)

    def test_right_password_and_health(self):
        self.assertEqual(self.client.get('/api/meta', auth=('anyone', 'secret')).status_code, 200)
        self.assertEqual(self.client.get('/healthz').status_code, 200)


if __name__ == '__main__':
    unittest.main()
