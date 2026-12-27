"""Pure functions: package loading, dice, conditions."""
import pathlib, random, re
import yaml

SECRET = random.SystemRandom()

def load(folder):
    d = pathlib.Path(folder)
    data = {p.stem: yaml.safe_load(p.read_text()) for p in d.glob('*.yaml')}
    data['i18n'] = {p.stem: yaml.safe_load(p.read_text()) for p in (d / 'i18n').glob('*.yaml')}
    return data

def roll(expr, rng, crit=False):
    """'2d4+2' -> total. A critical doubles the dice, not the modifier."""
    m = re.fullmatch(r'(\d+)d(\d+)([+-]\d+)?', expr)
    n, sides, mod = int(m[1]), int(m[2]), int(m[3] or 0)
    return sum(rng.randint(1, sides) for _ in range(n * (2 if crit else 1))) + mod

def act(st):
    return 1 + ('act1_done' in st['flags']) + ('act2_done' in st['flags'])

def cond(c, st):
    if 'act' in c: return act(st) >= c['act']
    if 'day' in c: return st['day'] >= c['day']
    if 'all' in c: return all(cond(x, st) for x in c['all'])
    if 'any' in c: return any(cond(x, st) for x in c['any'])
    if 'not' in c: return not cond(c['not'], st)
    if 'flag' in c: return c['flag'] in st['flags']
    if 'clue' in c: return c['clue'] in st['clues']
    if 'item' in c: return st['items'].get(c['item'], 0) > 0
    if 'track' in c: return st['tracks'][c['track']] >= c['gte']
    raise ValueError(f'unknown condition: {c}')
