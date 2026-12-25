"""Partite intere attraverso l'API, in italiano e in inglese."""
import pathlib, random, sys, tempfile, unittest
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


class Access(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(server.build(':memory:', 'segreta'))

    def test_without_or_wrong_password(self):
        for path in ('/api/meta', '/docs', '/'):
            self.assertEqual(self.client.get(path).status_code, 401)
        for header in ('Basic x', 'Bearer segreta', 'Basic ' + 'dTpubw=='):
            self.assertEqual(self.client.get('/api/meta', headers={'authorization': header}).status_code, 401)

    def test_right_password_and_health(self):
        self.assertEqual(self.client.get('/api/meta', auth=('chiunque', 'segreta')).status_code, 200)
        self.assertEqual(self.client.get('/healthz').status_code, 200)


if __name__ == '__main__':
    unittest.main()
