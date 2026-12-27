"""State is the sum of the events. Only apply() changes it; no dice are rolled here."""
import copy

# informational events: they do not change the state
NOTES = {'night_started', 'night_event', 'save_result', 'attack_missed', 'morale_broken',
         'spell_cast', 'alarm_raised', 'outcome', 'area', 'opportunity'}

def fresh_pc(c):
    return dict(copy.deepcopy(c), cur=c['hp'], max=c['hp'], fails=0, saves_ok=0, dead=False, conditions=[],
                concentration=None, used_reaction=False, surge_left=0, dice_left=1, recovery=True, str_now=c['strength'], slots_left=c.get('slots', 0), wind_left=c.get('second_wind', 0))

def characters(data, header):
    """The party as built at campaign creation: package values plus the chosen options."""
    out = []
    for base in data['party']['characters']:
        c, pick = dict(base), header.get('build', {}).get(base['id'], {})
        for step, options in data['party'].get('creation', {}).get(c['id'], {}).items():
            c.update(next((o for o in options if o['id'] == pick.get(step)), options[0]).get('set', {}))
        c['name'] = pick.get('name', c['name'])
        out.append(c)
    return out

def initial(data, header):
    a, diff = data['adventure'], header['difficulty']
    return {'seq': 0, 'difficulty': diff, 'control': header['control'], 'hero': header['hero'],
            'day': 1, 'actions': a['clock']['day_actions'], 'flags': [], 'clues': [], 'visited': [],
            'tracks': {k: v['start'] for k, v in a['tracks'].items()},
            'items': {k: v[diff] for k, v in data['items']['starting'].items()},
            'party': [fresh_pc(c) for c in characters(data, header)],
            'level': 1, 'night': False, 'approach': None, 'challenge': None, 'used': [], 'stock': {},
            'rumors': [], 'rumor_day': 0, 'seats': {},
            'phase': 'explore', 'place': None, 'pending': None, 'fight': None, 'actor': None, 'over': None}

def fresh_foe(data, kind, n, difficulty='normal'):
    b = data['bestiary'][kind]
    hp = b['hp_by'][difficulty] if 'hp_by' in b else b['hp']
    return dict(copy.deepcopy(b), kind=kind, n=n, id=f'{kind}_{n}', cur=hp, max=hp, names=0, conditions=[],
                out=None, morale_done=False, charged=True, used_reaction=False, split=False)

def pc(st, cid):
    return next(c for c in st['party'] if c['id'] == cid)

def combatant(st, cid):
    for c in st['party']:
        if c['id'] == cid: return c
    return next(f for f in st['fight']['foes'] if f['id'] == cid)

def has(c, name):
    return any(x['name'] == name for x in c['conditions'])

def apply(data, st, ev):
    t, p = ev['type'], ev['payload']
    st['seq'] = ev['seq']
    f = st['fight']
    if t == 'seat_changed':
        seats = st.setdefault('seats', {})
        if p['user'] is None: seats.pop(p['hero'], None)
        else: seats[p['hero']] = {'user': p['user'], 'name': p['name']}
    elif t == 'action_taken':
        st['actions'] -= p['cost']
        st['place'] = p.get('place', st['place'])
    elif t == 'encounter_started':
        st['approach'], st['challenge'] = None, None
        st['fight'] = {'encounter': p['encounter'], 'after': p['after'], 'prepared': p['prepared'],
                       'foes': [fresh_foe(data, k, n, st['difficulty']) for k, n in p['foes']], 'order': [], 'turn': -1,
                       'queue': [], 'initiative': {}, 'bonus_used': False, 'slot_used': False,
                       'acted': False, 'moved': 0, 'dashed': False, 'disengaged': False,
                       'map': p['map'], 'grid': copy.deepcopy(p['grid']), 'pos': copy.deepcopy(p['pos'])}
        st['phase'] = 'fight'
    elif t == 'initiative':
        f['initiative'][p['actor']] = p['total']
    elif t == 'order_set':
        f['order'] = p['order']
    elif t == 'queue':
        f['queue'] = p['queue']
    elif t == 'turn_advanced':
        f['turn'], f['bonus_used'], f['slot_used'], st['actor'] = p['turn'], False, False, None
        f.update(acted=False, moved=0, dashed=False, disengaged=False)
        combatant(st, p['actor'])['used_reaction'] = False
    elif t == 'turn_started':
        st['phase'], st['actor'] = 'fight', p['actor']
    elif t == 'turn_ended':
        st['actor'], st['phase'] = None, 'fight'
    elif t == 'check_offered':
        st['phase'] = 'who'
    elif t == 'roll_requested':
        st['pending'], st['phase'] = p, 'roll'
    elif t == 'reaction_offered':
        st['pending'], st['phase'] = p, 'reaction'
    elif t == 'reaction_answered':
        st['pending'], st['phase'] = None, 'fight'
    elif t == 'roll_resolved':
        if p.get('request'):
            st['pending'], st['phase'] = None, 'fight' if st['fight'] else st['phase']
    elif t == 'damage':
        c = combatant(st, p['target'])
        c['cur'] -= p['amount']
        if p['side'] == 'pc': c['cur'] = max(0, c['cur'])
    elif t == 'foe_endured':
        combatant(st, p['target'])['cur'] = 1
    elif t == 'foe_split':
        c = combatant(st, p['target'])
        c['cur'] = c['max'] = p['hp']
        c['split'] = True
        new = fresh_foe(data, c['kind'], p['n'])
        new.update(cur=p['hp'], max=p['hp'], split=True)
        f['foes'].append(new)
        f['pos'][new['id']] = p['pos']
        f['order'].insert(f['turn'] + 1, ['foe', new['id']])
    elif t == 'foe_left':
        combatant(st, p['target'])['out'] = p['how']
    elif t == 'healed':
        c = combatant(st, p['target'])
        c['cur'] = min(c['max'], c['cur'] + p['amount'])
        if 'fails' in c: c['fails'], c['saves_ok'] = 0, 0
    elif t == 'condition_added':
        combatant(st, p['target'])['conditions'].append(dict(p['condition']))
    elif t == 'condition_removed':
        c = combatant(st, p['target'])
        c['conditions'] = [x for x in c['conditions'] if x['name'] != p['name']
                           or ('source' in p and x.get('source') != p['source'])]
    elif t == 'concentration':
        combatant(st, p['actor'])['concentration'] = p['spell']
    elif t == 'drained':
        c = pc(st, p['target'])
        if p['what'] == 'hp':
            c['max'] = max(0, c['max'] - p['amount'])
            c['cur'] = min(c['cur'], c['max'])
        else:
            c['str_now'] = max(0, c['str_now'] - p['amount'])
    elif t == 'death_failed':
        c = pc(st, p['actor'])
        c['fails'] += 1
        if c['fails'] >= 3: c['dead'] = True
    elif t == 'died':
        c = pc(st, p['actor'])
        c['dead'], c['cur'] = True, 0
    elif t == 'recharge':
        combatant(st, p['actor'])['charged'] = p['charged']
    elif t == 'reaction_used':
        combatant(st, p['actor'])['used_reaction'] = True
    elif t == 'resource_used':
        if p['what'] == 'healing_potion': st['items'][p['what']] -= 1
        elif p['what'] == 'slot':
            pc(st, p['actor'])['slots_left'] -= 1
            if f: f['slot_used'] = True
        elif p['what'] == 'hit_die':
            pc(st, p['actor'])['dice_left'] -= 1
        elif p['what'] == 'surge':
            pc(st, p['actor'])['surge_left'] -= 1
            f['acted'] = False
        else: pc(st, p['actor'])['wind_left'] -= 1
    elif t == 'bonus_used':
        f['bonus_used'] = True
    elif t == 'death_save':
        c, d20 = pc(st, p['actor']), p['d20']
        if d20 == 20: c['cur'], c['fails'], c['saves_ok'] = 1, 0, 0
        elif d20 >= 10: c['saves_ok'] += 1
        else: c['fails'] += 2 if d20 == 1 else 1
        if c['fails'] >= 3: c['dead'] = True
    elif t == 'encounter_ended':
        for cid in p['revived']: pc(st, cid)['cur'] = 1
        for c in st['party']: c['conditions'], c['concentration'] = [], None
        st['fight'], st['actor'], st['phase'], st['pending'] = None, None, 'explore', None
        if p['result'] == 'lost': st['place'] = None
    elif t == 'flag_set':
        if p['flag'] not in st['flags']: st['flags'].append(p['flag'])
    elif t == 'track_changed':
        st['tracks'][p['track']] = p['value']
    elif t == 'item_changed':
        st['items'][p['item']] = st['items'].get(p['item'], 0) + p['delta']
    elif t == 'clue_found':
        st['clues'].append(p['clue'])
    elif t == 'visit_ended':
        if p['place'] not in st['visited']: st['visited'].append(p['place'])
        st['place'], st['phase'] = None, 'explore'
    elif t == 'rested':
        for c in st['party']:
            if not c['dead']:
                c.update(max=c['hp'], cur=c['hp'], fails=0, saves_ok=0, str_now=c['strength'])
                if not p.get('short'):
                    c.update(dice_left=st['level'], recovery=True, slots_left=c.get('slots', 0), wind_left=c.get('second_wind', 0),
                             surge_left=c.get('surge', 0))
    elif t == 'day_advanced':
        st['day'], st['actions'], st['phase'], st['night'], st['place'] = p['day'], p['actions'], 'explore', False, None
    elif t == 'ending_reached':
        st['over'], st['phase'], st['fight'], st['pending'] = p['ending'], 'over', None, None
    elif t == 'short_rest':
        for c in st['party']:
            if c['dead']: continue
            if c.get('second_wind'): c['wind_left'] = min(c['second_wind'], c['wind_left'] + 1)
            if c.get('surge'): c['surge_left'] = c['surge']
            if c['class'] == 'wizard' and c['recovery'] and c['slots_left'] < c['slots']:     # once a day
                c['slots_left'] = min(c['slots'], c['slots_left'] + (st['level'] + 1) // 2)
                c['recovery'] = False
    elif t == 'campaign_created':
        st['stock'], st['rumors'] = dict(p.get('stock', {})), list(p.get('rumors', []))
    elif t == 'approach_offered':
        st['approach'], st['phase'] = p, 'approach'
    elif t == 'scene_opened':
        st['phase'], st['approach'], st['challenge'] = 'scene', None, None
    elif t == 'choice_used':
        st['used'].append(p['key_'])
    elif t == 'rumor_heard':
        st['rumors'].remove(p['rumor'])
        st['rumor_day'] = st['day']
    elif t == 'challenge_started':
        st['challenge'], st['approach'] = dict(p, ok=0, ko=0), None
    elif t == 'challenge_result':
        st['challenge']['ok' if p['ok'] else 'ko'] += 1
    elif t == 'challenge_ended':
        st['challenge'] = None
    elif t == 'night_opened':
        st['night'], st['phase'], st['place'] = True, 'night', None
    elif t == 'moved':
        f['pos'][p['actor']] = list(p['path'][-1])
    elif t == 'move_spent':
        f['moved'] += p['cost']
    elif t == 'stood_up':
        f['moved'] += p['cost']
    elif t == 'action_used':
        f['acted'] = True
    elif t == 'dashed':
        f['dashed'] = True
    elif t == 'disengaged':
        f['disengaged'] = True
    elif t == 'names_progress':
        combatant(st, p['target'])['names'] += 1
    elif t == 'level_up':
        st['level'] = p['level']
        for c in st['party']:
            up = data['party']['levels'][c['class']]
            c['hp'] += up['hp']
            c['dice_left'] += 1
            c['max'] += up['hp']
            if not c['dead']: c['cur'] += up['hp']
            for k, v in up.get(p['level'], {}).items():
                c[k] = v
                if k == 'slots': c['slots_left'] = v
                if k == 'second_wind': c['wind_left'] = v
                if k == 'surge': c['surge_left'] = v
    elif t not in NOTES:
        raise ValueError(f'unknown event: {t}')
    return st

def fold(data, header, events, start=None):
    st = copy.deepcopy(start) if start else initial(data, header)
    for ev in events:
        apply(data, st, ev)
    return st

def player_view(st):
    """What a client may see: no enemy stats, hit points or moves."""
    v = copy.deepcopy(st)
    v.pop('stock'); v.pop('rumors')
    if v['fight']:
        v['fight'].pop('queue')
        v['fight'].pop('initiative')
        v['fight']['foes'] = [{'id': f['id'], 'kind': f['kind'], 'n': f['n'], 'down': f['cur'] <= 0, 'out': f['out'],
                               'conditions': [x['name'] for x in f['conditions']]} for f in v['fight']['foes']]
    if v['pending']:
        v['pending'] = {k: x for k, x in v['pending'].items() if k not in ('then', 'hit_roll')}
    return v
