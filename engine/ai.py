"""La tattica dei compagni (e del giocatore simulato): sceglie uno dei comandi validi."""
from . import grid, state as S
from .spells import SPELLS

def choose(data, st, todo):
    f = st['fight']
    me = S.pc(st, st['actor'])
    here = f['pos'][me['id']]
    foes = [x for x in f['foes'] if x['cur'] > 0 and not x['out']]
    end = {'type': 'end_turn'}
    if not foes: return end
    def pick(**want):
        return next((a for a in todo if all(a.get(k) == v for k, v in want.items())), None)
    moves = [tuple(a['to']) for a in todo if a['type'] == 'move']
    far = lambda p: min(grid.dist(p, f['pos'][x['id']]) for x in foes)

    downed = [c['id'] for c in st['party'] if c['cur'] == 0 and not c['dead'] and c['id'] != me['id']]
    for d in downed:
        c = pick(spell='healing_word', target=d) or pick(item='healing_potion', target=d)
        if c: return c
    if downed and st['items']['healing_potion'] and not f['bonus_used']:
        near = [p for p in moves if grid.adjacent(p, f['pos'][downed[0]])]
        if near: return {'type': 'move', 'to': list(near[0])}
    if pick(type='read_names'): return pick(type='read_names')
    if pick(type='second_wind') and me['cur'] <= me['max'] // 2: return pick(type='second_wind')
    if pick(type='escape') and (S.has(me, 'restrained') or S.has(me, 'grappled') and not pick(type='attack')):
        return pick(type='escape')

    melee = [a for a in todo if a['type'] == 'attack' and not a.get('ranged')]
    shots = [a for a in todo if a['type'] == 'attack' and a.get('ranged')]
    weakest = lambda acts: min(acts, key=lambda a: S.combatant(st, a['target'])['cur'])
    cls = me['class']
    if f['acted']:
        if pick(type='action_surge') and (melee or shots) and len(foes) > 1: return pick(type='action_surge')
    elif cls in ('cleric', 'wizard'):
        spells = [a for a in todo if a['type'] == 'cast' and a.get('target') and SPELLS[a['spell']]['target'] == 'foe']
        if cls == 'cleric':
            if len(foes) > 2 and not me['concentration'] and pick(spell='bless'): return pick(spell='bless')
            flame = [a for a in spells if a['spell'] == 'sacred_flame']
            if melee:
                a = weakest(melee)
                foe = S.combatant(st, a['target'])
                if not ('radiant' in foe.get('vulnerable', []) or foe['ac'] >= 15): return a
            if flame: return weakest(flame)
        else:
            cone = [a for a in spells if a['spell'] == 'burning_hands']
            for a in cone:                                  # solo se prende due nemici e nessun amico
                cells = set(grid.cone(f['grid'], here, f['pos'][a['target']], SPELLS['burning_hands']['cone']))
                hit = sum(tuple(f['pos'][x['id']]) in cells for x in foes)
                if hit >= 2 and not any(tuple(f['pos'][c['id']]) in cells for c in st['party'] if c['id'] != me['id'] and not c['dead']):
                    return a
            missiles = [a for a in spells if a['spell'] == 'magic_missile' and S.combatant(st, a['target'])['cur'] <= 10]
            if missiles: return weakest(missiles)
            bolts = [a for a in spells if a['spell'] == 'fire_bolt']
            if bolts: return weakest(bolts)
    elif melee:
        return weakest(melee)

    if moves and not f['acted']:
        if cls in ('fighter', 'rogue', 'cleric'):           # in mischia: raggiungi il nemico piu' debole possibile
            reach = [(x['cur'], p) for x in foes for p in moves if grid.adjacent(p, f['pos'][x['id']])]
            if reach and (cls != 'cleric' or not any(a['type'] == 'cast' and a['spell'] == 'sacred_flame' for a in todo if a.get('spell'))):
                return {'type': 'move', 'to': list(min(reach)[1])}
            if shots: return weakest(shots)
            if far(here) > 1:
                best = min(moves, key=far)
                if far(best) < far(here): return {'type': 'move', 'to': list(best)}
                if pick(type='dash'): return pick(type='dash')
        else:                                               # il mago si tiene a distanza ma a tiro
            best = min(moves, key=lambda p: (abs(far(p) - 5), far(p)))
            if abs(far(best) - 5) < abs(far(here) - 5) and far(here) > 12: return {'type': 'move', 'to': list(best)}
            if pick(type='dash') and far(here) > 12: return pick(type='dash')
    if not f['acted'] and shots: return weakest(shots)
    return end
