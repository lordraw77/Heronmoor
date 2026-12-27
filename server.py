#!/usr/bin/env python3
"""Heronmoor in the browser.  python3 server.py  ->  http://localhost:8000"""
import argparse, asyncio, base64, os, pathlib, secrets
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from fastapi.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import accounts
from engine import game, llm, rules, state as S
from engine.present import Presenter, error_text
from engine.store import Store

ROOT = pathlib.Path(__file__).parent
DATA = rules.load(ROOT / 'drowned_bell')
LEVELS = ['easy', 'normal', 'hard', 'expert']
TEXT_LENGTH = 300
SESSION, STATE = 'hm_session', 'hm_state'

class New(BaseModel):
    difficulty: str
    control: str = 'all'
    hero: str | None = None
    build: dict[str, dict[str, str]] | None = None

class Command(BaseModel):
    seq: int
    command: dict

class Login(BaseModel):
    name: str
    password: str
    code: str = ''

class Seat(BaseModel):
    hero: str

class Say(BaseModel):
    text: str
    npc: str | None = None

def health(c):
    if c['cur'] <= 0: return 'down'
    if c['cur'] == c['max']: return 'full'
    return 'bloodied' if c['cur'] <= c['max'] // 2 else 'hurt'

def foe_unit(p, fid, kind, pos, foe=None):
    return {'id': fid, 'side': 'foe', 'kind': kind, 'name': p.name(fid), 'pos': pos,
            'health': health(foe) if foe else 'full', 'out': bool(foe and foe['out']),
            'conditions': [p.word(x['name']) for x in foe['conditions'] if x['name'] != 'marked'] if foe else []}

def pc_unit(p, c, pos):
    return {'id': c['id'], 'side': 'pc', 'kind': c['id'], 'name': c['name'], 'pos': pos, 'health': health(c), 'out': c['dead'],
            'conditions': [p.word(x['name']) for x in c['conditions'] if x['name'] != 'marked']}

def creation(p):
    """The guided creation steps, with texts in the player's language."""
    return {cid: [{'id': step, 'name': p.t('build.' + step),
                   'options': [{'id': o['id'], 'name': p.t('build.' + o['id']), 'desc': p.t(f"build.{o['id']}.desc"),
                                'set': o.get('set', {})} for o in options]} for step, options in steps.items()]
            for cid, steps in DATA['party'].get('creation', {}).items()}

def present(store, cid, st, lang):
    return Presenter(DATA, st, lang, store.narrations(cid, lang))

def npcs_here(st):
    """Characters met in a visited or current place, when there is time to talk."""
    if st['phase'] not in ('explore', 'night', 'scene', 'who'): return []
    places = set(st['visited']) | {st['place']}
    return [n for n in DATA['npcs']['npcs'] if n.get('at') in places]

def journal(store, cid, p, last=60):
    out = []
    for e in store.events(cid)[-last:]:
        try: text = p.line(e) if e['type'] != 'queue' else None
        except (KeyError, StopIteration, ValueError): text = None
        if text: out.append(text)
    return out

def facts(p, st, npc=None):
    """What the model is told. Only what the players already know: never secrets or the truth of the adventure."""
    lines = []
    if npc:
        lines += [f"You are {npc['name']}, {p.t(npc['role'])}. What you want: {p.t(npc['goal'])}.",
                  f"Your attitude: {npc['attitude']}. How much the village trusts the party: {st['tracks']['trust']} out of 5."]
    if st['place']: lines.append(f"Place: {p.t('loc.' + st['place'])}.")
    lines.append('The party: ' + ', '.join(f"{c['name']} ({c['class']}, {c['cur']}/{c['max']} HP)" for c in st['party']) + '.')
    lines.append(f"Day {st['day']}. Clues found: " + ('; '.join(p.t('clue.' + c) for c in st['clues']) or 'none') + '.')
    return '\n'.join(lines)

def offered(st, player):
    """The commands this player may give. player: (user id, is host), or None without accounts."""
    todo = game.actions(DATA, st)
    return todo if player is None else [a for a in todo if game.may(st, a, *player)]

def table(st, player):
    """The online party as one player sees it: names only, no account ids."""
    if st['control'] != 'party': return None
    waiting = (st['pending'] or {}).get('actor', st['actor']) if st['phase'] in ('fight', 'roll', 'reaction') else None
    return {'me': game.seat_of(st, player[0]), 'host': player[1],
            'seats': {hero: s['name'] for hero, s in st['seats'].items()},
            'waiting': st['seats'].get(waiting, {}).get('name')}

def view(store, cid, lang, player=None):
    st = store.load(cid)
    p = present(store, cid, st, lang)
    fight = None
    if st['fight']:
        f = st['fight']
        units = [pc_unit(p, c, f['pos'][c['id']]) for c in st['party'] if c['id'] in f['pos']]
        units += [foe_unit(p, x['id'], x['kind'], f['pos'][x['id']], x) for x in f['foes']]
        me = S.pc(st, st['actor']) if st['actor'] else None
        fight = {'theme': f['grid']['theme'], 'rows': f['grid']['rows'], 'units': units, 'acted': f['acted'],
                 'move': max(0, game.movement_left(st, me)) if me else 0,
                 'title': p.t('enc.' + f['encounter'])}
    pend = st['pending']
    ending = None
    if st['over']:
        ending = {'title': p.u['party_lost'] if st['over'] == 'lost' else p.t('end.' + st['over']),
                  'text': p.t('end.' + st['over'] + '.long')}
    return {
        'id': cid, 'seq': st['seq'], 'phase': st['phase'], 'prompt': p.prompt(), 'place': st['place'], 'ending': ending,
        'status': {'act': rules.act(st), 'day': st['day'], 'actions': st['actions'], 'level': st['level'],
                   'trust': st['tracks']['trust'], 'difficulty': p.u[st['difficulty']], 'potions': st['items']['healing_potion']},
        'party': [{'id': c['id'], 'name': c['name'], 'cls': c['class'], 'cur': c['cur'], 'max': c['max'], 'ac': c['ac'],
                   'slots': c.get('slots', 0), 'slots_left': c['slots_left'], 'dead': c['dead'],
                   'mine': st['control'] == 'all' or (c['id'] == game.seat_of(st, player[0]) if st['control'] == 'party' else c['id'] == st['hero']),
                   'conditions': [p.word(x['name']) for x in c['conditions'] if x['name'] != 'marked']} for c in st['party']],
        'actor': st['actor'], 'fight': fight, 'model': llm.enabled(), 'table': table(st, player),
        'npcs': [{'id': n['id'], 'name': n['name'], 'role': p.t(n['role'])} for n in npcs_here(st)],
        'pending': pend and {'id': pend['id'], 'actor': pend['actor'], 'mode': pend.get('mode', 0), 'kind': pend['kind']},
        'places': [{'id': l['id'], 'name': p.t('loc.' + l['id']), 'seen': l['id'] in st['visited']}
                   for l in DATA['locations']['locations'] if l['id'] in game.open_places(DATA, st)],
        'clues': [p.t('clue.' + c) for c in st['clues']],
        'actions': [{'cmd': a, 'label': p.label(a)} for a in offered(st, player)],
    }

async def played(store, lang, cid, events, narrate=True):
    """Public events of a command, with their text and what is needed to animate them."""
    p = present(store, cid, store.load(cid), lang)
    out, by_seq = [], {}
    for e in events:
        if e['visibility'] != 'all' or e['type'] == 'queue': continue
        d = {'type': e['type'], 'payload': {k: v for k, v in e['payload'].items() if k not in ('then', 'hit_roll', 'stock', 'rumors', 'user')},
             'text': p.line(e)}
        by_seq[e['seq']] = d
        if e['type'] == 'encounter_started':
            pl = e['payload']
            units = [pc_unit(p, dict(c, conditions=[], cur=max(1, c['cur'])), pl['pos'][c['id']])
                     for c in p.st['party'] if c['id'] in pl['pos']]
            units += [foe_unit(p, f'{k}_{n}', k, pl['pos'][f'{k}_{n}']) for k, n in pl['foes']]
            d['board'] = {'theme': pl['grid']['theme'], 'rows': pl['grid']['rows'], 'units': units,
                          'title': p.t('enc.' + pl['encounter']), 'move': 0, 'acted': False}
        if e['type'] == 'foe_split':
            f = e['payload']
            kind = f['target'].rsplit('_', 1)[0]
            d['unit'] = foe_unit(p, f"{kind}_{f['n']}", kind, f['pos'])
        out.append(d)
    missing = {s: f for s, f in p.wanted.items() if s in by_seq and s not in p.narrations}
    if narrate and llm.enabled() and missing:
        texts = await asyncio.gather(*(run_in_threadpool(llm.narrate, f, lang) for f in missing.values()))
        narrated = {s: t for s, t in zip(missing, texts) if t}
        store.save_narrations(cid, lang, narrated)
        for s, t in narrated.items(): by_seq[s]['text'] = t
    return out

LOOPBACK = ('127.0.0.1', 'localhost', '::1')

def authorized(header, password):
    """HTTP Basic: any user name, only the shared password matters."""
    try:
        kind, value = header.split(' ', 1)
        given = base64.b64decode(value, validate=True).decode().split(':', 1)[1]
    except (ValueError, IndexError): return False
    return kind.lower() == 'basic' and secrets.compare_digest(given.encode(), password.encode())

def build(db, password=None, auth=None):
    """auth: the settings from accounts.config. Without them a single shared password protects everything."""
    app = FastAPI(title='Heronmoor', **({'docs_url': None, 'redoc_url': None, 'openapi_url': None} if auth else {}))
    if password and not auth:
        @app.middleware('http')
        async def gate(request, call_next):
            if request.url.path == '/healthz' or authorized(request.headers.get('authorization', ''), password):
                return await call_next(request)
            return Response(status_code=401, headers={'WWW-Authenticate': 'Basic realm="Heronmoor", charset="UTF-8"'})

    @app.get('/healthz')
    async def healthz(): return {'ok': True}
    store = Store(db, DATA)
    users = accounts.Accounts(store.db, auth) if auth else None

    def signed_in(request, lang):
        """The user's id; None when there are no accounts."""
        if not users: return None
        user = users.user(request.cookies.get(SESSION))
        if not user: raise HTTPException(401, error_text('sign in first', lang))
        return user[0]

    def secure(request): return auth['public_url'].startswith('https') or request.url.scheme == 'https'

    def open_session(request, response, uid):
        response.set_cookie(SESSION, users.start_session(uid), max_age=accounts.SESSION_DAYS * 86400,
                            httponly=True, samesite='lax', secure=secure(request))

    def address(request): return request.client.host if request.client else ''

    def refuse(e, lang): raise HTTPException(e.status, error_text(str(e), lang))

    @app.get('/api/me')
    async def me(request: Request):
        if not users: return {'accounts': False, 'user': None, 'oidc': False, 'code_required': False}
        user = users.user(request.cookies.get(SESSION))
        return {'accounts': True, 'user': user[1] if user else None, 'oidc': bool(auth['oidc']),
                'code_required': bool(auth['signup_code'])}

    if users:
        @app.post('/api/auth/register')
        async def register(body: Login, request: Request, response: Response, lang: str = 'it'):
            try: uid = users.register(body.name.strip(), body.password, body.code, address(request))
            except accounts.Refused as e: refuse(e, lang_ok(lang))
            open_session(request, response, uid)
            return {'ok': True}

        @app.post('/api/auth/login')
        async def login(body: Login, request: Request, response: Response, lang: str = 'it'):
            try: uid = users.login(body.name.strip(), body.password, address(request))
            except accounts.Refused as e: refuse(e, lang_ok(lang))
            open_session(request, response, uid)
            return {'ok': True}

        @app.post('/api/auth/logout')
        async def logout(request: Request, response: Response):
            token = request.cookies.get(SESSION)
            if token: users.end_session(token)
            response.delete_cookie(SESSION)
            return {'ok': True}

    if users and auth['oidc']:
        @app.get('/api/auth/oidc/login')
        async def sso(request: Request):
            try: state, url = await run_in_threadpool(users.begin)
            except accounts.Refused: return RedirectResponse('/?login=failed', 303)
            response = RedirectResponse(url, 303)
            response.set_cookie(STATE, state, max_age=accounts.PENDING_SECONDS, httponly=True, samesite='lax',
                                secure=secure(request))
            return response

        @app.get('/api/auth/oidc/callback')
        async def sso_back(request: Request, state: str = '', code: str = ''):
            try:
                # the state must come from this very browser
                if not state or not code or state != request.cookies.get(STATE): raise accounts.Refused('single sign-on failed')
                claims = await run_in_threadpool(users.exchange, state, code)
                response = RedirectResponse('/', 303)
                open_session(request, response, users.external_user(claims))
            except accounts.Refused: response = RedirectResponse('/?login=failed', 303)
            response.delete_cookie(STATE)
            return response

    def lang_ok(lang): return lang if lang in ('it', 'en') else 'it'

    def player(cid, uid): return None if uid is None else (uid, users.owns(cid, uid))

    def seat(cid, hero, uid, name, lang):
        try: return store.seat(cid, hero, uid, name)[1]
        except game.Rejected as e: raise HTTPException(409, error_text(str(e), lang))

    def check(cid, lang, uid):
        try:
            if users and not users.plays(cid, uid): raise ValueError    # someone else's game does not exist
            store.load(cid)
        except (TypeError, ValueError): raise HTTPException(404, error_text('game not found or from another version', lang))

    @app.get('/api/meta')
    async def meta(request: Request, lang: str = 'it'):
        lang = lang_ok(lang)
        uid = signed_in(request, lang)
        p = Presenter(DATA, {'party': []}, lang)
        last = users.latest(uid) if users else store.latest()
        try:
            if last: store.load(last)
        except ValueError: last = None
        return {'source': os.getenv('HERONMOOR_SOURCE_URL') or None, 'title': p.t('title'), 'premise': p.t('premise'), 'latest': last,
                'difficulties': [{'id': x, 'name': p.u[x]} for x in LEVELS],
                'creation': creation(p),
                'party': [{'id': c['id'], 'name': c['name'], 'cls': c['class'], 'hp': c['hp'], 'ac': c['ac'], 'dmg': c['dmg'],
                           'ranged': c.get('ranged', {}).get('dmg')} for c in DATA['party']['characters']]}

    @app.post('/api/games')
    async def new(body: New, request: Request, lang: str = 'it'):
        lang = lang_ok(lang)
        uid = signed_in(request, lang)
        if body.difficulty not in LEVELS: raise HTTPException(400, error_text('invalid difficulty', lang))
        if body.control == 'party' and not users: raise HTTPException(400, error_text('online games need accounts', lang))
        try: cid = store.create(body.difficulty, body.control, body.hero, build=body.build)
        except ValueError as e: raise HTTPException(400, error_text(str(e), lang))
        if users: users.claim(cid, uid)
        if body.control == 'party': seat(cid, body.hero, uid, users.user(request.cookies.get(SESSION))[1], lang)
        return {'id': cid}

    @app.get('/api/games/{cid}')
    async def get(cid: str, request: Request, lang: str = 'it'):
        lang = lang_ok(lang)
        uid = signed_in(request, lang)
        check(cid, lang, uid)
        p = present(store, cid, store.load(cid), lang)
        return {'view': view(store, cid, lang, player(cid, uid)), 'log': journal(store, cid, p)[-30:]}

    @app.get('/api/games/{cid}/updates')
    async def updates(cid: str, after: int, request: Request, lang: str = 'it'):
        """What the other players did since event number `after`."""
        lang = lang_ok(lang)
        uid = signed_in(request, lang)
        check(cid, lang, uid)
        seq = store.load(cid)['seq']
        if seq <= after: return {'seq': seq}
        events = store.events(cid, after)
        return {'seq': seq, 'events': await played(store, lang, cid, events if len(events) <= 150 else [], narrate=False),
                'view': view(store, cid, lang, player(cid, uid))}

    @app.post('/api/games/{cid}/command')
    async def command(cid: str, body: Command, request: Request, lang: str = 'it'):
        lang = lang_ok(lang)
        uid = signed_in(request, lang)
        check(cid, lang, uid)
        st = store.load(cid)
        if body.command in game.actions(DATA, st) and body.command not in offered(st, player(cid, uid)):
            raise HTTPException(403, error_text('not your turn', lang))
        try: _, events = store.execute(cid, dict(body.command, campaign_seq=body.seq))
        except game.Rejected as e: raise HTTPException(409, error_text(str(e), lang))
        return {'events': await played(store, lang, cid, events), 'view': view(store, cid, lang, player(cid, uid))}

    @app.post('/api/games/{cid}/say')
    async def say(cid: str, body: Say, request: Request, lang: str = 'it'):
        """Free text. Never changes the game: an action is only proposed, the player confirms it."""
        lang = lang_ok(lang)
        uid = signed_in(request, lang)
        check(cid, lang, uid)
        def fail(code, message): raise HTTPException(code, error_text(message, lang))
        if not llm.enabled(): fail(409, 'no model configured')
        text = body.text.strip()
        if not 0 < len(text) <= TEXT_LENGTH: fail(400, 'write between 1 and 300 characters')
        st = store.load(cid)
        p = present(store, cid, st, lang)
        if body.npc:
            npc = next((n for n in npcs_here(st) if n['id'] == body.npc), None)
            if not npc: fail(409, 'nobody by that name is here')
            reply = await run_in_threadpool(llm.speak, facts(p, st, npc), store.chat_history(cid, npc['id']), text, lang)
            if not reply: fail(503, 'the model did not answer')
            store.save_chat(cid, npc['id'], text, reply)
            return {'reply': reply, 'speaker': npc['name']}
        todo = [a for a in offered(st, player(cid, uid)) if a['type'] not in ('move', 'roll', 'react')]
        labels = [p.label(a) + (f" -> {p.name(a['target'])}" if a.get('target') else '') for a in todo]
        picked = await run_in_threadpool(llm.interpret, text, labels) if todo else None
        if picked is not None: return {'action': {'cmd': todo[picked], 'label': labels[picked]}}
        context = facts(p, st) + f"\nRight now: {p.prompt()}\nPossible actions: {', '.join(labels) or 'none'}\nRecent events:\n" \
            + '\n'.join(journal(store, cid, p)[-8:])
        reply = await run_in_threadpool(llm.answer, context, text, lang)
        if not reply: fail(503, 'the model did not answer')
        return {'reply': reply, 'speaker': None}

    if users:
        def hosted(cid, request, lang):
            uid = signed_in(request, lang)
            check(cid, lang, uid)
            return uid, users.owns(cid, uid)

        @app.post('/api/games/{cid}/invite')
        async def invite(cid: str, request: Request, lang: str = 'it'):
            lang = lang_ok(lang)
            if not hosted(cid, request, lang)[1]: raise HTTPException(403, error_text('only the host can do this', lang))
            if store.header(cid)['control'] != 'party': raise HTTPException(409, error_text('this game takes no players', lang))
            return {'token': users.invite(cid)}

        @app.post('/api/games/{cid}/release')
        async def release(cid: str, body: Seat, request: Request, lang: str = 'it'):
            """A player leaves their own seat; the host can free anybody's."""
            lang = lang_ok(lang)
            uid, host = hosted(cid, request, lang)
            if not host and game.seat_of(store.load(cid), uid) != body.hero:
                raise HTTPException(403, error_text('only the host can do this', lang))
            seat(cid, body.hero, None, None, lang)
            return {'ok': True}

        def invitation(token, lang):
            cid = users.invited(token)
            try: return cid, store.load(cid)
            except (TypeError, ValueError): raise HTTPException(404, error_text('invitation not valid', lang))

        @app.get('/api/join/{token}')
        async def join_info(token: str, request: Request, lang: str = 'it'):
            lang = lang_ok(lang)
            uid = signed_in(request, lang)
            cid, st = invitation(token, lang)
            return {'id': cid, 'seated': game.seat_of(st, uid),
                    'party': [{'id': c['id'], 'name': c['name'], 'player': st['seats'].get(c['id'], {}).get('name')}
                              for c in st['party']]}

        @app.post('/api/join/{token}')
        async def join(token: str, body: Seat, request: Request, lang: str = 'it'):
            lang = lang_ok(lang)
            uid = signed_in(request, lang)
            cid, st = invitation(token, lang)
            if game.seat_of(st, uid) is None:
                seat(cid, body.hero, uid, users.user(request.cookies.get(SESSION))[1], lang)
            users.joins(cid, uid)
            return {'id': cid}

    web = ROOT / 'web' / 'dist'
    if web.exists(): app.mount('/', StaticFiles(directory=web, html=True))
    return app

def dev():
    """Factory for uvicorn --reload (compose.dev.yaml)."""
    password = os.getenv('HERONMOOR_PASSWORD')
    return build(os.getenv('HERONMOOR_DB', 'games.db'), password, accounts.config(os.environ, password))

def main():
    import uvicorn
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('--host', default='127.0.0.1', help='use 0.0.0.0 to also play from phones and tablets on the local network')
    a.add_argument('--port', type=int, default=8000)
    a.add_argument('--db', default=os.getenv('HERONMOOR_DB', 'games.db'))
    args = a.parse_args()
    password = os.getenv('HERONMOOR_PASSWORD')
    if args.host not in LOOPBACK and not password and os.getenv('HERONMOOR_OPEN') != '1':
        a.error('to listen on the network set HERONMOOR_PASSWORD (or HERONMOOR_OPEN=1 on a trusted network)')
    try: auth = accounts.config(os.environ, password)
    except ValueError as e: a.error(str(e))
    uvicorn.run(build(args.db, password, auth), host=args.host, port=args.port)

if __name__ == '__main__':
    main()
