#!/usr/bin/env python3
"""Validates an adventure package. Usage: validate.py FOLDER [PREVIOUS_VERSION_FOLDER]"""
import sys, itertools, pathlib, yaml

DIFF = ['easy', 'normal', 'hard', 'expert']
# XP budget per character (low, moderate, high) - SRD 5.2.1
BUDGET = {1: (50, 75, 100), 2: (100, 150, 200), 3: (150, 225, 400)}
CAP = {'easy': 0, 'normal': 1, 'hard': 2, 'expert': 2}
FILES = 'adventure npcs locations clues encounters monsters quests puzzles events items endings'.split()
OPTIONAL = ['script', 'bestiary', 'party']
BUILDABLE = {'hp', 'ac', 'dex', 'hit', 'dmg', 'dtype', 'ranged', 'skills', 'strength', 'sneak'}

def load(d):
    d = pathlib.Path(d)
    a = {f: yaml.safe_load((d / f'{f}.yaml').read_text()) for f in FILES}
    for f in OPTIONAL:
        if (d / f'{f}.yaml').exists(): a[f] = yaml.safe_load((d / f'{f}.yaml').read_text())
    a['i18n'] = {l: yaml.safe_load((d / 'i18n' / f'{l}.yaml').read_text()) for l in a['adventure']['languages']}
    return a

def walk(node):
    if isinstance(node, dict):
        yield node
        for v in node.values(): yield from walk(v)
    elif isinstance(node, list):
        for v in node: yield from walk(v)

def ids(a):
    m = a['monsters']
    return {
        'npc': [x['id'] for x in a['npcs']['npcs']],
        'location': [x['id'] for x in a['locations']['locations']],
        'clue': [x['id'] for x in a['clues']['clues']],
        'encounter': [x['id'] for x in a['encounters']['encounters']],
        'monster': list(m['srd_xp']) + [x['id'] for x in m['homebrew']],
        'quest': [x['id'] for x in a['quests']['quests']],
        'puzzle': [x['id'] for x in a['puzzles']['puzzles']],
        'item': [x['id'] for x in a['items']['items']],
        'ending': [x['id'] for x in a['endings']['endings']],
    }

def check(a):
    err, warn, I = [], [], ids(a)
    for kind, lst in I.items():
        for x in {x for x in lst if lst.count(x) > 1}: err.append(f'duplicate {kind}: {x}')
    ref = lambda kind, x, where: x in I[kind] or err.append(f'{where}: unknown {kind} "{x}"')
    for l in a['locations']['locations']:
        for e in l['encounters']: ref('encounter', e, l['id'])
        for c in l['clues']: ref('clue', c, l['id'])
    for q in a['quests']['quests']: ref('npc', q['giver'], q['id'])
    for n in a['npcs']['npcs']:
        if 'at' in n: ref('location', n['at'], n['id'])
    used_flags, set_flags = set(), {'bellringer_destroyed', 'garrick_exposed', 'sallow_deal'}  # set by the engine or during play
    set_flags |= {f'won_{e}' for e in I['encounter']}
    set_flags |= {f'done_{e}' for e in I['encounter']}
    set_flags |= {x['flag'] for x in a.get('script', {}).get('acts', [])}
    for f in FILES + [x for x in OPTIONAL if x in a]:
        for n in walk(a[f]):
            if 'flag' in n: used_flags.add(n['flag'])
            if 'set_flag' in n: set_flags.add(n['set_flag'])
            if 'give' in n: ref('item', n['give'], f)
            if 'item' in n: ref('item', n['item'], f)
            if 'clue' in n: ref('clue', n['clue'], f)
    for x in sorted(used_flags - set_flags): err.append(f'flag never set: {x}')
    # texts present in every language
    keys = {n[k] for f in FILES for n in walk(a[f]) for k in ('title', 'premise', 'gm_truth', 'role', 'goal', 'secret', 'text', 'non_combat') if isinstance(n.get(k), str)}
    keys |= {n['name'] for f in ('locations', 'encounters', 'monsters', 'quests', 'items') for n in walk(a[f]) if isinstance(n.get('name'), str)}
    for lang, tab in a['i18n'].items():
        for k in sorted(keys - set(tab)): err.append(f'[{lang}] missing text: {k}')
    # three clue rule
    for c in a['clues']['conclusions']:
        found = {x for l in a['locations']['locations'] for x in l['clues']}
        n = sum(1 for x in a['clues']['clues'] if x['reveals'] == c['id'] and x['id'] in found)
        if n < 3: err.append(f'{c["id"]}: only {n} reachable clues')
    # ordering puzzles: single solution
    for p in a['puzzles']['puzzles']:
        if p['type'] != 'ordering': continue
        def ok(o):
            for r in p['constraints']:
                if 'not_last' in r and o[-1] == r['not_last']: return False
                if 'immediately_after' in r:
                    x, y = r['immediately_after']
                    if o.index(x) != o.index(y) + 1: return False
            return True
        sol = [list(o) for o in itertools.permutations(p['items']) if ok(o)]
        if sol != [p['solution']]: err.append(f'{p["id"]}: solutions found {sol}')
    # monsters and XP budget
    xp = dict(a['monsters']['srd_xp']); xp.update({m['id']: m['xp'] for m in a['monsters']['homebrew']})
    size = a['adventure']['party_size']
    for e in a['encounters']['encounters']:
        for d in DIFF:
            if any(m not in xp for m in e['monsters'][d]):
                err.append(f'{e["id"]}: unknown monster'); continue
            tot = sum(xp[m] * n for m, n in e['monsters'][d].items())
            cap = BUDGET[e['level']][CAP[d]] * size
            if tot > cap: warn.append(f'encounter {e["id"]} {d}: {tot} XP over the budget of {cap}')
    # schema 2: morale and alarm (optional)
    for e in a['encounters']['encounters']:
        m, al = e.get('morale'), e.get('alarm')
        if (m or al or 'on_flee' in e) and a['adventure']['schema_version'] < 2:
            err.append(f'{e["id"]}: morale and alarm require schema_version 2')
        if m:
            if m.get('at') not in ('half', 'leader') or m.get('result') not in ('flee', 'surrender') or not isinstance(m.get('dc'), int):
                err.append(f'{e["id"]}: invalid morale')
            if m.get('at') == 'leader': ref('monster', m.get('leader'), e['id'])
        if al:
            if al.get('flag') not in set_flags: err.append(f'{e["id"]}: alarm on a flag never set')
            for k in al.get('add', {}): ref('monster', k, e['id'])
    if 'bestiary' in a:
        used = {m for e in a['encounters']['encounters'] for d in DIFF for m in e['monsters'][d]}
        for m in sorted(used - set(a['bestiary'])): err.append(f'monster without stats: {m}')
    if 'script' in a:
        sc = a['script']
        groups = list(sc['approaches'].values()) + [sc['choices']]
        for c in [c for g in groups for c in g]:
            for lang, tab in a['i18n'].items():
                if f"ch.{c['id']}" not in tab: err.append(f"[{lang}] missing text: ch.{c['id']}")
            if 'encounter' in c: ref('encounter', c['encounter'], c['id'])
            for at in ([c['at']] if isinstance(c.get('at'), str) else c.get('at', [])): ref('location', at, c['id'])
        for e in list(sc['approaches']) + list(sc['night_encounters'].values()) + list(sc['wandering']['encounter'].values()) \
                + [f['enc'] for l in sc['fights'].values() for f in l]:
            ref('encounter', e, 'script')
        for lang, tab in a['i18n'].items():
            keys = [f"rumor.{r}" for r in sc['rumors']['pool']] + [f"end.{e['id']}.long" for e in a['endings']['endings']]
            for k in keys:
                if k not in tab: err.append(f'[{lang}] missing text: {k}')
    for cid, steps in a.get('party', {}).get('creation', {}).items():
        for step, options in steps.items():
            for o in options:
                unknown = set(o.get('set', {})) - BUILDABLE
                if unknown: err.append(f'{cid}.{o["id"]}: fields that cannot be set {sorted(unknown)}')
                for lang, tab in a['i18n'].items():
                    for k in (f'build.{step}', f"build.{o['id']}", f"build.{o['id']}.desc"):
                        if k not in tab: err.append(f'[{lang}] missing text: {k}')
    return err, warn

def compat(old, new):
    """A game in progress can upgrade only if no id disappears."""
    o, n = ids(old), ids(new)
    removed = [f'{k}:{x}' for k in o for x in o[k] if x not in n[k]]
    v = lambda a: [int(p) for p in a['adventure']['version'].split('.')]
    if removed and v(new)[0] == v(old)[0]:
        return [f'removed {removed}: a new major version is required']
    return []

if __name__ == '__main__':
    new = load(sys.argv[1])
    err, warn = check(new)
    if len(sys.argv) > 2: err += compat(load(sys.argv[2]), new)
    for w in warn: print('WARNING', w)
    for e in err: print('ERROR', e)
    print(f'{len(err)} errors, {len(warn)} warnings')
    sys.exit(1 if err else 0)
