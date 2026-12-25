#!/usr/bin/env python3
"""Percentuale di vittoria per incontro, con gruppo riposato.  python3 simulate.py [partite]"""
import random, sys, pathlib
from engine import ai, grid, rules, state as S
from engine.game import Turn, actions, handle

def naive(st, todo, rng):
    """Attacca a caso (il mago e il chierico usano il trucchetto): niente risorse, niente cure."""
    basic = [a for a in todo if a['type'] == 'attack'] if st['actor'] not in ('nyx',) else \
            [a for a in todo if a.get('spell') == 'fire_bolt']
    if not basic and not st['fight']['acted']:               # avanza a caso verso i nemici
        moves = [a for a in todo if a['type'] == 'move']
        alive = [st['fight']['pos'][f['id']] for f in st['fight']['foes'] if f['cur'] > 0 and not f['out']]
        here = st['fight']['pos'][st['actor']]
        far = lambda p: min(grid.dist(p, q) for q in alive)
        if moves and alive and far(here) > 1:
            best = min(moves, key=lambda a: far(a['to']))
            if far(best['to']) < far(here): return best
    if not basic: basic = [a for a in todo if a['type'] in ('escape', 'end_turn')]
    return rng.choice(basic)

def tactical(st, todo, rng, data=None):
    """La stessa tattica dei compagni."""
    return ai.choose(data, st, todo)

def play(data, enc, diff, smart, rng):
    st = S.initial(data, {'difficulty': diff, 'control': 'all', 'hero': None})
    t = Turn(data, st, rng)
    level = next(e for e in data['encounters']['encounters'] if e['id'] == enc)['level']
    for n in range(2, level + 1): t.emit('level_up', level=n)
    t.start_fight(enc, 'night')
    st, events = t.st, t.events
    while True:
        end = next((e for e in events if e['type'] == 'encounter_ended'), None)
        if end: return end['payload']['result'] == 'won'
        todo = actions(data, st)
        cmd = todo[0] if st['phase'] in ('roll', 'reaction') else (tactical if smart else naive)(st, todo, rng)
        st, events = handle(data, st, cmd, rng)

if __name__ == '__main__':
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 500
    data = rules.load(pathlib.Path(__file__).parent / 'drowned_bell')
    rng = random.Random(1)
    for enc in ('A', 'B', 'H', 'I'):
        for diff in ('easy', 'normal', 'hard', 'expert'):
            r = [100 * sum(play(data, enc, diff, s, rng) for _ in range(n)) / n for s in (False, True)]
            print(f'{enc} {diff:7} ingenuo {r[0]:5.1f}%  tattico {r[1]:5.1f}%')
