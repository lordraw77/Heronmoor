"""Command -> events. All randomness starts here and is written into the event.
Grid combat: positions and movement live in the state, geometry in grid.py."""
import copy
from . import ai, grid, rules, state as S
from .spells import SPELLS
from .story import Story

class Rejected(Exception):
    """Command not valid right now: the state does not change."""

MINDLESS = ('undead', 'construct', 'ooze')
HELPLESS = ('paralyzed', 'unconscious')

def can_act(c):
    return c['cur'] > 0 and not any(S.has(c, x) for x in HELPLESS + ('incapacitated',))

class Turn(Story):
    def __init__(self, data, st, rng):
        self.data, self.st, self.rng, self.events = data, copy.deepcopy(st), rng, []
        self.busy = False

    def emit(self, type, visibility='all', key=None, **payload):
        ev = {'seq': self.st['seq'] + 1, 'type': type, 'payload': payload, 'visibility': visibility, 'key': key}
        S.apply(self.data, self.st, ev)
        self.events.append(ev)

    @property
    def diff(self): return self.data['difficulty'][self.st['difficulty']]

    def controlled(self, cid):
        if self.st['control'] == 'party': return cid in self.st['seats']     # free seats are companions
        return self.st['control'] == 'all' or cid == self.st['hero']

    def d20(self, mode=0):
        dice = [self.rng.randint(1, 20) for _ in range(2 if mode else 1)]
        return (max(dice) if mode > 0 else min(dice)), dice

    def effects(self, effects):
        for e in effects:
            if 'set_flag' in e: self.emit('flag_set', flag=e['set_flag'])
            elif 'give' in e: self.emit('item_changed', item=e['give'], delta=1)
            elif 'add_track' in e:
                for k, v in e['add_track'].items():
                    t = self.data['adventure']['tracks'][k]
                    self.emit('track_changed', track=k, value=max(t['min'], min(t['max'], self.st['tracks'][k] + v)))
            elif 'spend_action' in e: self.emit('action_taken', cost=e['spend_action'])
            elif 'clue' in e:
                if e['clue'] not in self.st['clues']: self.emit('clue_found', clue=e['clue'])
            elif 'clue' in e:
                if e['clue'] not in self.st['clues']: self.emit('clue_found', clue=e['clue'])
            elif 'take' in e: self.emit('item_changed', item=e['take'], delta=-1)

    # ---- combat queue --------------------------------------------------
    @property
    def fight(self): return self.st['fight']

    def set_queue(self, q): self.emit('queue', visibility='gm', queue=q)

    def push(self, *steps): self.set_queue(list(steps) + self.fight['queue'])

    def who(self, cid): return S.combatant(self.st, cid)

    def alive_foes(self): return [f for f in self.fight['foes'] if f['cur'] > 0 and not f['out']]
    def standing(self): return [c for c in self.st['party'] if c['cur'] > 0]

    def encounter(self, enc_id):
        return next(e for e in self.data['encounters']['encounters'] if e['id'] == enc_id)

    def start_fight(self, enc_id, after, override=None):
        enc = self.encounter(enc_id)
        counts = dict(override or enc['monsters'][self.st['difficulty']])
        for m in enc.get('minus', []):                        # preparations remove one enemy
            if m['flag'] in self.st['flags'] and counts.get(m['monster'], 0) > 1: counts[m['monster']] -= 1
        alarm = enc.get('alarm')
        prepared = bool(alarm and alarm['flag'] in self.st['flags'])
        if prepared:
            for k, n in alarm.get('add', {}).items(): counts[k] = counts.get(k, 0) + n
        foes = [(kind, i + 1) for kind, n in counts.items() for i in range(n)]
        maps = self.data['maps']
        name = maps['encounters'][enc_id]
        g = grid.parse(maps['maps'][name])
        party = [c['id'] for c in self.st['party'] if not c['dead']]
        ids = party + [f'{k}_{n}' for k, n in foes]
        taken, pos = set(), {}
        for cid, p in zip(party, g['party']):
            pos[cid] = p
            taken.add(tuple(p))
        for i, cid in enumerate(ids[len(party):]):
            p = g['foes'][i] if i < len(g['foes']) else None
            if p is None or tuple(p) in taken: p = self.free_near(g, g['foes'][0], taken)
            pos[cid] = list(p)
            taken.add(tuple(p))
        self.emit('encounter_started', encounter=enc_id, after=after, foes=foes, map=name,
                  grid={'theme': g['theme'], 'rows': g['rows']}, pos=pos,
                  prepared=prepared and bool(alarm.get('prepared')))
        if prepared: self.emit('alarm_raised', encounter=enc_id)
        self.set_queue([{'s': 'initiative', 'actor': c['id']} for c in self.st['party'] if not c['dead']]
                       + [{'s': 'order'}])
        self.run()

    def run(self):
        """After a decision: the turn stays open until the player ends it."""
        f = self.fight
        if self.busy or not f or self.st['pending']: return       # there is a roll to make
        a = self.st['actor']
        if a and f['queue'] and f['queue'][0]['s'] == 'end_turn' and self.alive_foes() and self.standing() \
                and can_act(S.pc(self.st, a)):
            return self.emit('turn_started', actor=a)
        self.advance()

    # ---- space ---------------------------------------------------------
    def at(self, cid): return self.fight['pos'][cid]

    def free_near(self, g, start, taken):
        near = sorted(grid.paths(g, start, 30).items(), key=lambda o: o[1][0])
        return next(list(p) for p, _ in near if p not in taken)

    def fleeing(self): return [f['id'] for f in self.fight['foes'] if f['cur'] <= 0 or f['out']]

    def reach(self, cid, budget):
        """Squares cid can reach: enemies block, friends can be passed through."""
        return reachable(self.st, cid, budget)

    def speed(self, c):
        if any(S.has(c, x) for x in ('grappled', 'restrained', 'swallowed', 'paralyzed', 'unconscious')): return 0
        return c.get('speed', 6)

    def threats(self, side, frm, to):
        """Who can make an opportunity attack on someone moving from frm to to."""
        others = self.st['party'] if side == 'foe' else self.alive_foes()
        return [o for o in others if can_act(o) and not o['used_reaction']
                and grid.adjacent(self.at(o['id']), frm) and not grid.adjacent(self.at(o['id']), to)]

    def do_move(self, step):
        """Walks square by square; an opportunity attack interrupts, then movement resumes."""
        cid, path = step['actor'], step['path']
        c = self.who(cid)
        if c['cur'] <= 0 or c.get('out') or any(S.has(c, x) for x in HELPLESS + ('grappled', 'restrained', 'swallowed')): return
        side = 'pc' if 'class' in c else 'foe'
        start, done = self.at(cid), []
        for i, sq in enumerate(path):
            frm = done[-1] if done else start
            danger = [] if step.get('disengaged') else self.threats(side, frm, sq)
            danger = [o for o in danger if o['id'] not in step.get('passed', [])]
            if danger:
                if done: self.emit('moved', actor=cid, path=done)
                o = danger[0]
                self.emit('reaction_used', actor=o['id'])
                hit = {'s': 'foe_attack', 'foe': o['id'], 'attack': next(iter(o['attacks'])), 'target': cid} if side == 'pc' \
                    else {'s': 'opportunity', 'actor': o['id'], 'target': cid}
                self.push(hit, dict(step, path=path[i:], passed=step.get('passed', []) + [o['id']]))
                return
            done.append(sq)
            step = dict(step, passed=[])
        if done: self.emit('moved', actor=cid, path=done)

    def do_opportunity(self, step):
        cid, fid = step['actor'], step['target']
        c, f = S.pc(self.st, cid), self.who(fid)
        if not can_act(c) or f['cur'] <= 0 or f['out']: return
        self.emit('opportunity', actor=cid, target=fid)
        mode = self.mode(c, f)
        if self.controlled(cid):
            self.emit('roll_requested', id=f"r{self.st['seq'] + 1}", kind='attack', actor=cid, target=fid, mode=mode, oa=True)
            return True
        self.attack_as_companion(cid, fid)

    def do_resume(self, step):
        """Back to the turn after an interrupted move."""
        c = S.pc(self.st, step['actor'])
        if can_act(c) and self.controlled(c['id']) and self.alive_foes():
            self.emit('turn_started', actor=c['id'])
            return True

    def advance(self):
        """Advances until the player must decide or the fight ends."""
        while self.fight:
            if self.fight['order']:
                if not self.alive_foes(): return self.end_fight('won')
                if not self.standing(): return self.end_fight('lost')
            if not self.fight['queue']:
                self.next_turn()
                continue
            step, rest = self.fight['queue'][0], self.fight['queue'][1:]
            self.set_queue(rest)
            if getattr(self, 'do_' + step['s'])(step): return       # waiting for the player

    def request(self, **p):
        self.emit('roll_requested', id=f"r{self.st['seq'] + 1}", **p)     # unique id: resolves only once
        return True

    def do_initiative(self, step):
        cid = step['actor']
        if self.controlled(cid): return self.request(kind='initiative', actor=cid)
        d20, dice = self.d20()
        self.emit('roll_resolved', kind='initiative', actor=cid, die=20, value=d20, dice=dice)
        self.emit('initiative', actor=cid, total=d20 + S.pc(self.st, cid)['dex'])

    def do_order(self, step):
        rolls = [(v, 'pc', cid) for cid, v in self.fight['initiative'].items()]
        for f in self.fight['foes']:
            d20, _ = self.d20(1 if self.fight['prepared'] else 0)
            rolls.append((d20 + f['init'], 'foe', f['id']))
        rolls.sort(key=lambda o: -o[0])
        self.emit('order_set', order=[[s, i] for _, s, i in rolls])

    def next_turn(self):
        f = self.fight
        turn = (f['turn'] + 1) % len(f['order'])
        side, cid = f['order'][turn]
        self.emit('turn_advanced', turn=turn, actor=cid)
        c = self.who(cid)
        if side == 'foe':
            if c['cur'] > 0 and not c['out']:
                self.set_queue([{'s': 'foe_turn', 'foe': cid}, {'s': 'end_turn', 'actor': cid}])
            return
        if c['dead']: return
        self.expire('source_start', cid)
        aura = [{'s': 'aura', 'foe': x['id'], 'target': cid} for x in self.alive_foes() if 'aura' in x]
        self.set_queue(aura + [{'s': 'pc_turn', 'actor': cid}, {'s': 'end_turn', 'actor': cid}])

    def expire(self, when, cid):
        """Removes timed conditions tied to cid's turn."""
        for c in self.st['party'] + self.fight['foes']:
            for x in list(c['conditions']):
                if x.get('until') == when and x.get('source' if when == 'source_start' else 'owner') == cid:
                    self.emit('condition_removed', target=c['id'], name=x['name'])

    def do_end_turn(self, step):
        cid = step['actor']
        c = self.who(cid)
        for x in list(c['conditions']):
            if x.get('until') == 'target_end':
                if x.get('fresh'):                      # just applied: lasts until the end of the NEXT turn
                    self.emit('condition_removed', target=cid, name=x['name'])
                    self.emit('condition_added', target=cid, condition=dict(x, fresh=False))
                else:
                    self.emit('condition_removed', target=cid, name=x['name'])
        self.expire('source_end', cid)
        self.emit('turn_ended')

    def do_pc_turn(self, step):
        cid = step['actor']
        c = S.pc(self.st, cid)
        if c['cur'] == 0:
            if not c['dead'] and self.diff['death'] and c['saves_ok'] < 3:
                if self.controlled(cid): return self.request(kind='death_save', actor=cid)
                self.emit('death_save', actor=cid, d20=self.rng.randint(1, 20))
            return
        if S.has(c, 'prone'):                                   # standing up costs half the movement
            self.emit('condition_removed', target=cid, name='prone')
            self.emit('stood_up', actor=cid, cost=c.get('speed', 6) // 2)
        if not can_act(c): return
        self.emit('turn_started', actor=cid)
        if self.controlled(cid): return True
        self.push({'s': 'ai', 'actor': cid, 'n': 0})

    def do_ai(self, step):
        """A companion picks and runs one command at a time, under the player's rules."""
        cid = step['actor']
        c = S.pc(self.st, cid)
        if not can_act(c) or step['n'] > 8 or not self.alive_foes(): return
        self.emit('turn_started', actor=cid)
        cmd = ai.choose(self.data, self.st, actions(self.data, self.st))
        if cmd['type'] == 'end_turn': return
        self.push(dict(step, n=step['n'] + 1))
        self.busy = True
        self.perform(cmd)
        self.busy = False

    # ---- conditions, advantage, damage ---------------------------------
    def mode(self, attacker, target, ranged=False):
        """+1 advantage, -1 disadvantage, 0 normal."""
        adv = dis = False
        if any(S.has(target, x) for x in HELPLESS + ('restrained', 'swallowed')): adv = True
        if S.has(target, 'marked'): adv = True
        if S.has(target, 'prone'):
            if ranged: dis = True
            else: adv = True
        if any(S.has(attacker, x) for x in ('poisoned', 'restrained', 'prone', 'frightened', 'swallowed')): dis = True
        if any(x['name'] == 'grappled' and x.get('source') != target['id'] for x in attacker['conditions']): dis = True
        traits = attacker.get('traits', [])
        if 'pack_tactics' in traits and any(f is not attacker and f['kind'] and can_act(f) for f in self.alive_foes()): adv = True
        if 'blood_frenzy' in traits and target['cur'] < target['max']: adv = True
        if target.get('kind') == 'specter' and self.st['items'].get('lantern'): adv = True
        if ranged and self.fight.get('pos'):               # shooting with an enemy next to you is hard
            mine = self.at(attacker['id'])
            others = self.alive_foes() if 'class' in attacker else self.st['party']
            if any(can_act(o) and grid.adjacent(mine, self.at(o['id'])) for o in others): dis = True
        return int(adv) - int(dis)

    def add_condition(self, cid, name, **extra):
        c = self.who(cid)
        if name in c.get('cond_immune', []) or (S.has(c, name) and name != 'grappled'): return
        self.emit('condition_added', target=cid, condition=dict(name=name, **extra))
        if name in HELPLESS + ('incapacitated',) and c.get('concentration'): self.end_concentration(cid)

    def end_concentration(self, cid):
        spell = self.who(cid)['concentration']
        if not spell: return
        for c in self.st['party'] + self.fight['foes']:
            for x in list(c['conditions']):
                if x.get('spell') == spell and x.get('caster') == cid:
                    self.emit('condition_removed', target=c['id'], name=x['name'])
        self.emit('concentration', actor=cid, spell=None)

    def release(self, foe_id):
        """Frees whoever was grappled or swallowed by foe_id."""
        for c in self.st['party']:
            for x in list(c['conditions']):
                if x.get('source') == foe_id and x['name'] in ('grappled', 'restrained', 'swallowed'):
                    self.emit('condition_removed', target=c['id'], name=x['name'], source=foe_id)
                    if x['name'] == 'swallowed':
                        taken = {tuple(p) for p in self.fight['pos'].values()}
                        self.emit('moved', actor=c['id'], path=[self.free_near(self.fight['grid'], self.at(foe_id), taken)])

    def hurt_pc(self, cid, amount, source):
        c = S.pc(self.st, cid)
        was = c['cur']
        self.emit('damage', side='pc', target=cid, source=source, amount=amount)
        if not amount: return
        c = S.pc(self.st, cid)
        if was == 0 and self.diff['death'] and not c['dead']:      # damage to someone already down
            self.emit('death_failed', actor=cid)
        elif c['cur'] == 0 and was > 0:
            if self.diff['death'] and amount - was >= c['max']:
                self.emit('died', actor=cid)
            if S.has(c, 'unconscious'): self.emit('condition_removed', target=cid, name='unconscious')
            self.end_concentration(cid)
        elif c['concentration']:
            self.push({'s': 'save', 'actor': cid, 'ability': 'con', 'dc': max(10, amount // 2), 'then': {'concentration': True}})

    def hurt_foe(self, fid, amount, dtype, source, crit=False):
        f = self.who(fid)
        if dtype in f.get('immune', []): amount = 0
        elif dtype in f.get('resist', []): amount //= 2
        elif dtype in f.get('vulnerable', []): amount *= 2
        was = f['cur']
        self.emit('damage', side='foe', target=fid, source=source, amount=amount, dtype=dtype)
        f = self.who(fid)
        if not amount: return
        for name in ('unconscious', 'incapacitated'):
            if S.has(self.who(fid), name): self.emit('condition_removed', target=fid, name=name)
        if f['cur'] <= 0:
            if 'undead_fortitude' in f.get('traits', []) and not crit and dtype != 'radiant':
                if self.rng.randint(1, 20) + f['saves']['con'] >= 5 + amount:
                    self.emit('foe_endured', target=fid)
                    return
            self.release(fid)
        elif 'split' in f.get('traits', []) and not f['split'] and f['cur'] >= 10 and (
                was > f['max'] // 2 >= f['cur'] or dtype in ('slashing', 'lightning')):
            n = 1 + max(x['n'] for x in self.fight['foes'] if x['kind'] == f['kind'])
            where = self.free_near(self.fight['grid'], self.at(fid), {tuple(p) for p in self.fight['pos'].values()})
            self.emit('foe_split', target=fid, hp=f['cur'] // 2, n=n, pos=where)
        self.morale()

    def morale(self):
        rule = self.encounter(self.fight['encounter']).get('morale')
        if not rule or not self.fight['order']: return
        foes = self.fight['foes']
        left = self.alive_foes()
        if rule['at'] == 'half' and len(left) > len(foes) / 2: return
        if rule['at'] == 'leader' and any(f['kind'] == rule['leader'] for f in left): return
        for f in [f for f in left if not f['morale_done'] and f['type'] not in MINDLESS]:
            roll = self.rng.randint(1, 20) + f['saves']['wis']
            self.who(f['id'])['morale_done'] = True
            if roll >= rule['dc']: continue
            self.emit('foe_left', target=f['id'], how=rule['result'])
            self.emit('morale_broken', target=f['id'], how=rule['result'])
            self.release(f['id'])

    def save_bonus(self, cid):
        return self.rng.randint(1, 4) if S.has(self.who(cid), 'blessed') else 0

    def foe_save(self, fid, ability, dc):
        f = self.who(fid)
        auto = ability in ('str', 'dex') and any(S.has(f, x) for x in HELPLESS)
        d20, _ = self.d20(-1 if ability == 'dex' and S.has(f, 'restrained') else 0)
        ok = not auto and d20 + f['saves'][ability] >= dc
        self.emit('save_result', target=fid, ability=ability, ok=ok)
        return ok

    # ---- character saving throws ---------------------------------------
    def do_save(self, step):
        cid, ability = step['actor'], step['ability']
        c = S.pc(self.st, cid)
        if c['dead'] or c['cur'] == 0: return
        if ability in ('str', 'dex') and any(S.has(c, x) for x in HELPLESS):
            return self.after_save(cid, step, False)
        mode = -1 if ability == 'dex' and S.has(c, 'restrained') else 0
        p = dict(kind='save', actor=cid, ability=ability, dc=step['dc'], mode=mode, then=step['then'])
        if self.controlled(cid): return self.request(**p)
        d20, dice = self.d20(mode)
        self.emit('roll_resolved', kind='save', actor=cid, die=20, value=d20, dice=dice)
        self.finish_save(p, d20)

    def finish_save(self, p, d20):
        total = d20 + S.pc(self.st, p['actor'])['saves'][p['ability']] + self.save_bonus(p['actor'])
        ok = total >= p['dc']
        self.emit('save_result', target=p['actor'], ability=p['ability'], ok=ok, total=total)
        self.after_save(p['actor'], p, ok)

    def after_save(self, cid, p, ok):
        then = p['then']
        if 'amount' in then:                                  # area: half damage on a success
            return self.hurt_pc(cid, then['amount'] // 2 if ok else then['amount'], then['source'])
        if ok: return
        if then.get('concentration'): return self.end_concentration(cid)
        if 'condition' in then:
            self.add_condition(cid, then['condition'], **then.get('extra', {}))
        if 'dmg' in then:
            c = S.pc(self.st, cid)
            amount = c['cur'] if c['cur'] <= then.get('floor', 0) else rules.roll(then['dmg'], self.rng)
            self.hurt_pc(cid, amount, then['source'])
        if then.get('die'):
            self.emit('died', actor=cid)
            self.emit('healed', target=then['source'], amount=rules.roll(then['heal'], self.rng))

    # ---- monster turns -------------------------------------------------
    def target(self, among=None):
        targets = among or [c for c in self.standing() if not S.has(c, 'swallowed')] or self.standing()
        tactic = self.diff['tactic']
        if tactic == 'healer':
            return next((c for c in targets if c.get('spells') and c['class'] == 'cleric'), min(targets, key=lambda c: c['cur']))
        if tactic == 'weakest': return min(targets, key=lambda c: c['cur'])
        return self.rng.choice(targets)

    def do_aura(self, step):
        f = self.who(step['foe'])
        if f['cur'] <= 0 or f['out']: return
        ability, dc = f['aura']['save']
        until = {'until': 'source_start', 'source': step['target']} if f['aura']['condition'] == 'poisoned' else {'until': 'target_end'}
        self.push({'s': 'save', 'actor': step['target'], 'ability': ability, 'dc': dc,
                   'then': {'condition': f['aura']['condition'], 'extra': until}})

    def do_foe_turn(self, step):
        fid = step['foe']
        f = self.who(fid)
        if f['cur'] <= 0 or f['out']: return
        drowsy = next((x for x in f['conditions'] if x['name'] == 'incapacitated'), None)
        if drowsy:                      # Sleep: second saving throw, on a failure it falls asleep
            ok = self.foe_save(fid, 'wis', drowsy['dc'])
            self.emit('condition_removed', target=fid, name='incapacitated')
            if not ok: self.add_condition(fid, 'unconscious', spell=drowsy['spell'], caster=drowsy['caster'])
            return
        if not can_act(f): return
        stood = S.has(f, 'prone')
        if stood: self.emit('condition_removed', target=fid, name='prone')
        swallowed = next((c for c in self.st['party'] if any(x['name'] == 'swallowed' and x['source'] == fid for x in c['conditions'])), None)
        if swallowed:                                   # a swallower digests instead of biting
            self.hurt_pc(swallowed['id'], rules.roll(f['swallow']['dmg'], self.rng), fid)
            return
        if 'swallow' in f:
            held = next((c for c in self.standing() if any(x['name'] == 'grappled' and x.get('source') == fid for x in c['conditions'])), None)
            if held:
                self.emit('condition_removed', target=held['id'], name='grappled', source=fid)
                self.add_condition(held['id'], 'swallowed', source=fid)
                self.emit('moved', actor=held['id'], path=[self.at(fid)], swallowed=True)
                return
        if 'consume_life' in f:
            down = next((c for c in self.st['party'] if c['cur'] == 0 and not c['dead']
                         and grid.dist(self.at(fid), self.at(c['id'])) <= 2), None)
            if down and self.diff['death']:
                ability, dc = f['consume_life']['save']
                self.push({'s': 'consume', 'foe': fid, 'target': down['id'], 'ability': ability, 'dc': dc})
        toll = f.get('toll')
        if toll and f['cur'] <= f['max'] * toll['below']:
            if not f['charged'] and self.rng.randint(1, 6) >= toll['recharge']:
                self.emit('recharge', visibility='gm', actor=fid, charged=True)
            if self.who(fid)['charged']:
                amount = rules.roll(toll['dmg'], self.rng)
                self.emit('recharge', visibility='gm', actor=fid, charged=False)
                self.emit('spell_cast', caster=fid, spell='toll', target=None)
                self.push(*[{'s': 'save', 'actor': c['id'], 'ability': toll['save'][0], 'dc': toll['save'][1],
                             'then': {'source': fid, 'amount': amount}} for c in self.standing()
                             if grid.dist(self.at(fid), self.at(c['id'])) <= 12])
                return
        breath = f.get('breath')
        if breath:
            if not f['charged']:
                d6 = self.rng.randint(1, 6)
                if d6 >= breath['recharge']: self.emit('recharge', visibility='gm', actor=fid, charged=True)
            f = self.who(fid)
            options = [c for c in self.standing() if not S.has(c, breath.get('condition', 'none'))
                       and (not breath.get('needs') or S.has(c, breath['needs']))
                       and grid.dist(self.at(fid), self.at(c['id'])) <= 6
                       and grid.sight(self.fight['grid'], self.at(fid), self.at(c['id']))]
            if f['charged'] and options:
                t = self.rng.choice(options)
                then = {'source': fid}
                if 'condition' in breath:
                    then.update(condition=breath['condition'], extra={'escape': breath['escape'], 'source': 'web'})
                else: then.update(dmg=breath['dmg'], floor=breath['floor'])
                self.emit('recharge', visibility='gm', actor=fid, charged=False)
                self.emit('spell_cast', caster=fid, spell=breath['name'], target=t['id'])
                self.push({'s': 'save', 'actor': t['id'], 'ability': breath['save'][0], 'dc': breath['save'][1], 'then': then})
                return
        names = f.get('multiattack') or [next(iter(f['attacks']))]
        if f.get('alternate') and self.rng.randint(0, 1): names = [f['alternate']]
        path = self.approach_path(fid, stood)
        steps = [{'s': 'move', 'actor': fid, 'path': path}] if path else []
        self.push(*steps, *[{'s': 'foe_attack', 'foe': fid, 'attack': n} for n in names])

    def approach_path(self, fid, stood):
        """With nobody adjacent, moves towards the target; dashes at most to double speed."""
        f, here = self.who(fid), self.at(fid)
        speed = 0 if S.has(f, 'restrained') or S.has(f, 'grappled') else f.get('speed', 6)
        if stood: speed //= 2
        if not speed or any(grid.adjacent(here, self.at(c['id'])) for c in self.standing()): return None
        shooter = [a for a in f['attacks'].values() if a.get('ranged')]
        if not self.standing(): return None
        goal = self.at(self.target()['id'])
        every = self.reach(fid, 99)
        near = [(cost, len(path), p) for p, (cost, path) in every.items() if grid.adjacent(p, goal)]
        if near:
            path = every[min(near)[2]][1]
        else:                                                # target unreachable: get closer
            if not every: return None
            path = every[min(every, key=lambda p: (grid.dist(p, goal), every[p][0]))][1]
        budget = speed if shooter else speed * (1 if any(
            cost <= speed for cost, _, _ in near) else 2)
        spent, out, stops = 0, [], self.reach(fid, budget)
        for sq in path:
            spent += grid.cost(self.fight['grid'], sq)
            if spent > budget: break
            out.append(sq)
        while out and tuple(out[-1]) not in stops: out.pop()
        return out or None

    def do_consume(self, step):
        f, c = self.who(step['foe']), S.pc(self.st, step['target'])
        if c['dead'] or c['cur'] > 0: return
        then = {'die': True, 'source': f['id'], 'heal': f['consume_life']['heal']}
        p = dict(kind='save', actor=c['id'], ability=step['ability'], dc=step['dc'], mode=0, then=then)
        if self.controlled(c['id']): return self.request(**p)
        d20, dice = self.d20()
        self.emit('roll_resolved', kind='save', actor=c['id'], die=20, value=d20, dice=dice)
        self.finish_save(p, d20)

    def do_foe_attack(self, step):
        f = self.who(step['foe'])
        if f['cur'] <= 0 or f['out'] or not self.standing(): return
        atk = f['attacks'][step['attack']]
        here = self.at(f['id'])
        far = 1 if not atk.get('ranged') else 12
        if step.get('target'):                               # opportunity attack
            among = [c for c in self.standing() if c['id'] == step['target']]
        else:
            among = [c for c in self.standing() if not S.has(c, 'swallowed') and grid.dist(here, self.at(c['id'])) <= far
                     and grid.sight(self.fight['grid'], here, self.at(c['id']))]
        if not among: return
        t = self.target(among)
        d20, dice = self.d20(self.mode(f, t, atk.get('ranged', False)))
        self.emit('roll_resolved', visibility='gm', kind='foe_attack', actor=f['id'], die=20, value=d20, dice=dice)
        total = d20 + atk['hit']
        if d20 == 1 or (d20 != 20 and total < t['ac']):
            self.emit('damage', side='pc', target=t['id'], source=f['id'], amount=0)
            return
        hit = dict(step, target=t['id'], total=total, crit=d20 == 20 or any(S.has(t, x) for x in HELPLESS))
        if 'shield' in t.get('spells', []) and t['slots_left'] and not t['used_reaction'] and can_act(t) \
                and not S.has(t, 'shielded') and d20 != 20 and total < t['ac'] + 5:  # only if it blocks the hit
            if self.controlled(t['id']):
                self.push({'s': 'hit', 'hit': hit})
                self.emit('reaction_offered', id=f"r{self.st['seq'] + 1}", kind='shield', actor=t['id'], source=f['id'], hit_roll=total)
                return True
            self.cast_shield(t['id'])
        self.push({'s': 'hit', 'hit': hit})

    def cast_shield(self, cid):
        self.emit('resource_used', what='slot', actor=cid)
        self.emit('reaction_used', actor=cid)
        self.emit('spell_cast', caster=cid, spell='shield', target=cid)
        self.add_condition(cid, 'shielded', until='source_start', source=cid)

    def do_hit(self, step):
        h = step['hit']
        f, c = self.who(h['foe']), S.pc(self.st, h['target'])
        atk = f['attacks'][h['attack']]
        if S.has(c, 'shielded') and h['total'] < c['ac'] + 5:
            self.emit('damage', side='pc', target=c['id'], source=f['id'], amount=0)
            return
        amount = 0
        for i, (expr, _type) in enumerate(atk['dmg']):
            if i == 0 and atk.get('bloodied') and f['cur'] <= f['max'] // 2: expr = atk['bloodied']
            if i == 0 and atk.get('vs_grappled') and S.has(c, 'grappled'): expr = atk['vs_grappled']
            amount += rules.roll(expr, self.rng, h['crit'])
        cid = c['id']
        self.hurt_pc(cid, amount, f['id'])
        c = S.pc(self.st, cid)
        if c['cur'] == 0:
            if atk.get('drain_hp'): self.emit('drained', target=cid, what='hp', amount=amount)
            return
        if 'grapple' in atk and not S.has(c, 'grappled'):
            self.add_condition(cid, 'grappled', source=f['id'], escape=atk['grapple'])
            if atk.get('restrain'): self.add_condition(cid, 'restrained', source=f['id'])
        if 'save' in atk:
            self.push({'s': 'save', 'actor': cid, 'ability': atk['save'][0], 'dc': atk['save'][1],
                       'then': {'condition': atk['condition'], 'extra': {'until': atk['until'], 'fresh': self.acting() == cid}}})
        elif 'condition' in atk: self.add_condition(cid, atk['condition'])
        if atk.get('drain_hp'):
            self.emit('drained', target=cid, what='hp', amount=amount)
        if atk.get('drain_str'):
            self.emit('drained', target=cid, what='str', amount=rules.roll(atk['drain_str'], self.rng))
            if S.pc(self.st, cid)['str_now'] <= 0: self.emit('died', actor=cid)

    def acting(self):
        f = self.fight
        return f['order'][f['turn']][1]

    # ---- character actions ----------------------------------------------
    def attack_roll_mode(self, cid, p):
        ranged = p['kind'] == 'spell_attack' or p.get('ranged', False)
        return self.mode(S.pc(self.st, cid), self.who(p['target']), ranged)

    def attack(self, cid, fid, d20, spell=None, ranged=False):
        c, f = S.pc(self.st, cid), self.who(fid)
        sp = SPELLS.get(spell)
        ac = f['ac']
        weapon = c['ranged'] if ranged else c
        mode = self.mode(c, f, bool(sp) or ranged)
        if S.has(f, 'marked'): self.emit('condition_removed', target=fid, name='marked')
        magic = 1 if not sp and not ranged and cid == 'tamsin' and self.st['items'].get('magic_dagger') else 0
        total = d20 + (c['spell_hit'] if sp else weapon['hit'] + magic)
        if S.has(c, 'blessed'): total += self.rng.randint(1, 4)
        crit = d20 == 20 or (not sp and not ranged and any(S.has(f, x) for x in HELPLESS))
        hit = d20 != 1 and (d20 == 20 or total >= ac)
        if hit and d20 != 20 and not sp and 'parry' in f.get('traits', []) and not f['used_reaction'] \
                and can_act(f) and total < ac + 2:
            self.emit('reaction_used', actor=fid)
            hit = False
        if not hit:
            self.emit('damage', side='foe', target=fid, source=cid, amount=0, dtype=None)
            return
        if sp:
            amount, dtype = rules.roll(sp['dmg'], self.rng, crit), sp['type']
            if sp.get('mark'): self.add_condition(fid, 'marked', until='source_end', source=cid)
        else:
            amount, dtype = max(0, rules.roll(weapon['dmg'], self.rng, crit) + magic), weapon['dtype']
            ally = any(o['id'] != cid and can_act(o) for o in self.st['party'])
            if 'sneak' in c and (mode > 0 or (ally and mode == 0)):
                amount += rules.roll(c['sneak'], self.rng, crit)
        self.hurt_foe(fid, amount, dtype, cid, crit)

    def spell(self, cid, name, target=None):
        sp, c = SPELLS[name], S.pc(self.st, cid)
        if sp['level']: self.emit('resource_used', what='slot', actor=cid)
        self.emit('spell_cast', caster=cid, spell=name, target=target)
        if sp.get('concentration'):
            self.end_concentration(cid)
            self.emit('concentration', actor=cid, spell=name)
        if 'heal' in sp:
            self.restore(target, rules.roll(f"{sp['heal']}+{c['spell_mod']}", self.rng))
        elif name == 'bless':
            allies = sorted((o for o in self.st['party'] if o['cur'] > 0), key=lambda o: o['class'] in ('wizard',))
            for o in allies[:sp['targets']]:
                self.add_condition(o['id'], 'blessed', spell=name, caster=cid)
        elif 'darts' in sp:
            self.hurt_foe(target, sum(rules.roll(sp['dmg'], self.rng) for _ in range(sp['darts'])), sp['type'], cid)
        elif 'save' in sp:
            targets, friends = [target], []
            if 'cone' in sp:                                  # fire does not tell friend from foe
                cells = set(grid.cone(self.fight['grid'], self.at(cid), self.at(target), sp['cone']))
                targets = [f['id'] for f in self.alive_foes() if tuple(self.at(f['id'])) in cells]
                friends = [o['id'] for o in self.standing() if o['id'] != cid and tuple(self.at(o['id'])) in cells]
                self.emit('area', spell=name, cells=sorted(map(list, cells)))
            elif 'radius' in sp:
                targets = [f['id'] for f in self.alive_foes() if grid.dist(self.at(f['id']), self.at(target)) <= sp['radius']]
            dmg = rules.roll(sp['dmg'], self.rng) if 'dmg' in sp else 0      # a single roll for the whole area
            for fid in targets:
                ok = self.foe_save(fid, sp['save'], c['spell_dc'])
                if 'condition' in sp:
                    if not ok and self.who(fid)['type'] not in ('undead', 'construct'):
                        self.add_condition(fid, sp['condition'], spell=name, caster=cid, dc=c['spell_dc'])
                elif not ok: self.hurt_foe(fid, dmg, sp['type'], cid)
                elif sp.get('half'): self.hurt_foe(fid, dmg // 2, sp['type'], cid)
            if friends:
                self.push(*[{'s': 'save', 'actor': o, 'ability': sp['save'], 'dc': c['spell_dc'],
                             'then': {'source': cid, 'amount': dmg}} for o in friends])

    def restore(self, cid, amount):
        self.emit('healed', target=cid, amount=amount)

    def potion(self, target_id):
        self.emit('resource_used', what='healing_potion')
        self.restore(target_id, rules.roll('2d4+2', self.rng))

    def second_wind(self, cid):
        self.emit('resource_used', what='second_wind', actor=cid)
        self.restore(cid, rules.roll('1d10+1', self.rng))

    def escape(self, cid, d20):
        c = S.pc(self.st, cid)
        held = next(x for x in c['conditions'] if x.get('escape'))
        ok = d20 + c['escape'] >= held['escape']
        self.emit('save_result', target=cid, ability='escape', ok=ok, total=d20 + c['escape'])
        if ok:
            self.emit('condition_removed', target=cid, name=held['name'], source=held.get('source'))
            if held['name'] == 'grappled' and S.has(S.pc(self.st, cid), 'restrained'):
                self.emit('condition_removed', target=cid, name='restrained', source=held.get('source'))

    def attack_as_companion(self, cid, fid, spell=None, ranged=False):
        mode = self.mode(S.pc(self.st, cid), self.who(fid), bool(spell) or ranged)
        d20, dice = self.d20(mode)
        self.emit('roll_resolved', kind='attack', actor=cid, die=20, value=d20, dice=dice)
        self.attack(cid, fid, d20, spell, ranged)

    def end_fight(self, result):
        f = self.fight
        enc = self.encounter(f['encounter'])
        fled = any(x['out'] == 'flee' for x in f['foes'])
        calmed = any(x['out'] == 'calm' for x in f['foes'])
        revived = [c['id'] for c in self.st['party']
                   if not c['dead'] and c['cur'] == 0 and (result == 'won' or not self.diff['death'])]
        after = f['after']
        self.emit('encounter_ended', encounter=enc['id'], result=result, revived=revived)
        if result != 'won': return self.retreat(after)
        if fled: self.effects(enc.get('on_flee', []))
        if enc['id'] == 'FINALE' and not calmed: self.effects([{'set_flag': 'bellringer_destroyed'}])
        if not enc.get('repeat'): self.resolve_encounter(enc['id'])
        self.after_encounter(after)

    def names_known(self):
        return names_known(self.st)

    def action(self):
        if not self.fight['acted']: self.emit('action_used')

    def perform(self, cmd):
        """A combat command from the acting character (player or companion)."""
        me, kind = self.st['actor'], cmd['type']
        c = S.pc(self.st, me)
        sp = SPELLS.get(cmd.get('spell'), {})
        bonus = kind in ('second_wind', 'use_item') or sp.get('bonus')
        if kind == 'move':
            cost, path = reachable(self.st, me, movement_left(self.st, c))[tuple(cmd['to'])]
            self.emit('move_spent', actor=me, cost=cost)
            back = [{'s': 'resume', 'actor': me}] if self.controlled(me) else []
            self.push({'s': 'move', 'actor': me, 'path': path, 'disengaged': self.fight['disengaged']}, *back)
            if not self.busy: self.advance()
            return
        if kind == 'action_surge':
            self.emit('resource_used', what='surge', actor=me)
        elif kind in ('dash', 'disengage'):
            if c['class'] == 'rogue' and self.st['level'] >= 2 and not self.fight['bonus_used']:
                self.emit('bonus_used')                       # cunning action
            else: self.action()
            self.emit('dashed' if kind == 'dash' else 'disengaged', actor=me)
        elif kind == 'escape':
            self.action()
            self.ask(kind='escape', actor=me)
        elif kind == 'read_names':
            self.action()
            self.ask(kind='names', actor=me, target=cmd['target'], skill='persuasion', dc=13,
                     mode=1 if self.st['items'].get('clapper') else 0)
        elif kind == 'attack' or sp.get('attack'):
            self.action()
            p = dict(kind='attack' if kind == 'attack' else 'spell_attack', actor=me, target=cmd['target'])
            if cmd.get('ranged'): p['ranged'] = True
            if kind == 'cast':
                p['spell'] = cmd['spell']
                if sp['level']: self.emit('resource_used', what='slot', actor=me)
                self.emit('spell_cast', caster=me, spell=cmd['spell'], target=cmd['target'])
            p['mode'] = self.attack_roll_mode(me, p)
            self.ask(**p)
        elif bonus:
            self.emit('bonus_used')
            if kind == 'second_wind': self.second_wind(me)
            elif kind == 'use_item': self.potion(cmd['target'])
            else: self.spell(me, cmd['spell'], cmd['target'])
        else:
            self.action()
            self.spell(me, cmd['spell'], cmd.get('target'))
        self.run()

    def ask(self, **p):
        """Asks the player to roll; rolls at once for a companion."""
        self.request(**p)
        if not self.controlled(p['actor']): self.resolve(self.st['pending']['id'])

    def hand_over(self, cid):
        """A player left while the game was waiting for them: the companion carries on."""
        pending = self.st['pending']
        if pending and pending['actor'] == cid:
            if self.st['phase'] == 'reaction':
                self.emit('reaction_answered', actor=cid, use=False)
                self.run()
            else: self.resolve(pending['id'])
        if self.fight and not self.st['pending'] and self.st['actor'] == cid and not self.controlled(cid):
            self.push({'s': 'ai', 'actor': cid, 'n': 0})
            self.advance()

    # ---- player rolls and choices ---------------------------------------
    def resolve(self, roll_id):
        p = self.st['pending']
        if not p or p['id'] != roll_id: raise Rejected('roll not pending')
        kind, cid = p['kind'], p['actor']
        mode = p.get('mode', 0)
        d20, dice = self.d20(mode)
        extra = {}
        if 'skill' in p:
            total = d20 + S.pc(self.st, cid)['skills'].get(p['skill'], 0)
            extra = {'total': total, 'ok': total >= p['dc']}
        self.emit('roll_resolved', key=roll_id, request=roll_id, kind=kind, actor=cid, die=20, value=d20, dice=dice, **extra)
        if kind == 'check':
            loc = self.location(p['place'])
            self.effects(loc.get('on_success' if extra['ok'] else 'on_fail', []))
            if extra['ok']: self.emit('flag_set', flag=f"passed_{p['place']}")
            return self.scene()
        if kind == 'choice':
            return self.outcome(self.find(p['id_'], p['context']), extra['ok'], p['context'])
        if kind == 'challenge': return self.challenge_result(extra['ok'])
        if kind == 'initiative': self.emit('initiative', actor=cid, total=d20 + S.pc(self.st, cid)['dex'])
        elif kind == 'save': self.finish_save(p, d20)
        elif kind == 'death_save': self.emit('death_save', actor=cid, d20=d20)
        elif kind == 'escape': self.escape(cid, d20)
        elif kind == 'names':
            if extra['ok']:
                self.emit('names_progress', target=p['target'])
                if self.who(p['target'])['names'] >= 3:
                    self.emit('foe_left', target=p['target'], how='calm')
                    self.emit('flag_set', flag='names_read')
        else: self.attack(cid, p['target'], d20, p.get('spell'), p.get('ranged', False))
        self.run()

def seat_of(st, user):
    return next((h for h, s in st.get('seats', {}).items() if s['user'] == user), None)

def may(st, action, user, host):
    """Online party: may this player give this command now?"""
    if st['control'] != 'party': return True
    mine = seat_of(st, user)
    if st['phase'] in ('fight', 'roll', 'reaction'):
        return mine is not None and mine == (st['pending'] or {}).get('actor', st['actor'])
    if st['phase'] == 'who':
        return action['actor'] == mine or (host and action['actor'] not in st['seats'])
    return mine is not None or host                       # exploring: anyone at the table decides

def seat(data, st, hero, user, name=None, rng=rules.SECRET):
    """Gives a hero to a player, or (user None) back to the companions. Returns (new state, events)."""
    st = dict(st, seats=dict(st.get('seats', {})))
    if st['control'] != 'party' or st['over']: raise Rejected('this game takes no players')
    if hero not in [c['id'] for c in st['party']]: raise Rejected('that character is taken')
    if user is None:
        if hero not in st['seats']: raise Rejected('nobody plays that character')
        if len(st['seats']) == 1: raise Rejected('someone has to keep playing')
    elif hero in st['seats'] or seat_of(st, user): raise Rejected('that character is taken')
    t = Turn(data, st, rng)
    t.emit('seat_changed', hero=hero, user=user, name=name)
    if user is None: t.hand_over(hero)
    return t.st, t.events

def escape_needed(c):
    return any(x.get('escape') for x in c['conditions'])

def reachable(st, cid, budget):
    f = st['fight']
    pos = f['pos']
    up = [x['id'] for x in f['foes'] if x['cur'] > 0 and not x['out']]
    mine = [c['id'] for c in st['party'] if c['cur'] > 0]
    enemies, friends = (up, mine) if any(c['id'] == cid for c in st['party']) else (mine, up)
    blocked = [pos[i] for i in enemies]
    occupied = [pos[i] for i in friends if i != cid] + [pos[c['id']] for c in st['party'] if not c['dead'] and c['cur'] == 0]
    return grid.paths(f['grid'], pos[cid], budget, blocked, occupied)

def movement_left(st, me):
    if any(S.has(me, x) for x in ('grappled', 'restrained', 'swallowed')): return 0
    speed = me.get('speed', 6)
    return speed * (2 if st['fight']['dashed'] else 1) - st['fight']['moved']

def names_known(st):
    return 'all_names' in st['flags'] or ('three_names' in st['flags'] and 'nodding_drowned' in st['clues'])

def open_places(data, st):
    out = []
    for l in data['locations']['locations']:
        if data['script']['open'][l['id']] > rules.act(st): continue
        if 'requires' in l and not rules.cond(l['requires'], st): continue
        out.append(l['id'])
    return out

def actions(data, st):
    """Commands valid right now. Clients show only these."""
    phase = st['phase']
    if phase in ('explore', 'night'):
        out = [{'type': 'visit', 'place': l} for l in open_places(data, st)]
        return out + [{'type': 'rest'}] if phase == 'night' else out
    if phase == 'who':
        return [{'type': 'check', 'actor': c['id']} for c in st['party'] if not c['dead']]
    if phase == 'approach':
        t = Turn(data, st, None)
        return [{'type': 'choose', 'id': 'fight'}] + [{'type': 'choose', 'id': c['id']}
                                                     for c in t.approaches(st['approach']['encounter'])]
    if phase == 'scene':
        return [{'type': 'choose', 'id': c['id']} for c in Turn(data, st, None).choices()] + [{'type': 'leave'}]
    if phase == 'roll':
        return [{'type': 'roll', 'roll_id': st['pending']['id']}]
    if phase == 'reaction':
        return [{'type': 'react', 'roll_id': st['pending']['id'], 'use': u} for u in (True, False)]
    if phase != 'fight' or not st['actor']: return []
    me = S.pc(st, st['actor'])
    f = st['fight']
    pos, here = f['pos'], f['pos'][me['id']]
    inside = next((x['source'] for x in me['conditions'] if x['name'] == 'swallowed'), None)
    alive = [x for x in f['foes'] if x['cur'] > 0 and not x['out'] and (not inside or x['id'] == inside)]
    far = lambda i, r: grid.dist(here, pos[i]) <= r and (r <= 1 or grid.sight(f['grid'], here, pos[i]))
    foes = [x['id'] for x in alive]
    swallowed = {c['id'] for c in st['party'] if S.has(c, 'swallowed')}
    allies = [c for c in st['party'] if not c['dead'] and c['cur'] < c['max']
              and (c['id'] not in swallowed or c['id'] == me['id'])]
    near = lambda c, r: c['id'] == me['id'] or far(c['id'], r)
    out = [{'type': 'move', 'to': list(p)} for p in sorted(reachable(st, me['id'], movement_left(st, me)))] \
        if movement_left(st, me) > 0 else []
    bonus_free = not f['bonus_used']
    if not f['acted']:
        out += [{'type': 'attack', 'target': x} for x in foes if inside or far(x, 1)]
        if 'ranged' in me and not inside:
            out += [{'type': 'attack', 'target': x, 'ranged': True} for x in foes
                    if not far(x, 1) and far(x, me['ranged']['range'])]
    for name in me.get('spells', []):
        sp = SPELLS[name]
        if sp.get('reaction') or (sp['level'] and (not me['slots_left'] or f['slot_used'])): continue
        if (not bonus_free) if sp.get('bonus') else f['acted']: continue
        if sp['target'] == 'foe':
            out += [{'type': 'cast', 'spell': name, 'target': x} for x in foes if inside or far(x, sp['range'])]
        elif sp['target'] == 'ally':
            out += [{'type': 'cast', 'spell': name, 'target': c['id']} for c in allies if near(c, sp['range'])]
        elif me['concentration'] != name: out.append({'type': 'cast', 'spell': name})
    if not f['acted']:
        out += [{'type': 'read_names', 'target': x['id']} for x in alive
                if 'names_below' in x and x['cur'] <= x['max'] * x['names_below'] and names_known(st)]
    if bonus_free:
        if st['items']['healing_potion']:
            out += [{'type': 'use_item', 'item': 'healing_potion', 'target': c['id']} for c in allies if near(c, 1)]
        if me['wind_left'] and me['cur'] < me['max']: out.append({'type': 'second_wind'})
    nimble = me['class'] == 'rogue' and st['level'] >= 2 and bonus_free
    if not f['acted'] or nimble:
        if not f['dashed'] and movement_left(st, me) + me.get('speed', 6) > 0 and not escape_needed(me): out.append({'type': 'dash'})
        if not f['disengaged'] and any(grid.adjacent(here, pos[x]) for x in foes): out.append({'type': 'disengage'})
    if me.get('surge_left') and f['acted']: out.append({'type': 'action_surge'})
    if not f['acted'] and escape_needed(me): out.append({'type': 'escape'})
    out.append({'type': 'end_turn'})
    return out

def handle(data, st, command, rng=rules.SECRET):
    """Returns (new state, events). Does not modify the state passed in."""
    cmd = dict(command)
    seq = cmd.pop('campaign_seq', st['seq'])
    if seq != st['seq']: raise Rejected('stale state: reload')
    if cmd not in actions(data, st): raise Rejected('action not valid now')
    t = Turn(data, st, rng)
    kind = cmd['type']
    if kind == 'visit': t.visit(cmd['place'])
    elif kind == 'check':
        place = t.st['place']
        chk = t.location(place)['check']
        cid = cmd['actor']
        t.request(kind='check', actor=cid, place=place, skill=chk['skill'], dc=chk['dc'])
        if not t.controlled(cid): t.resolve(t.st['pending']['id'])
    elif kind == 'roll': t.resolve(cmd['roll_id'])
    elif kind == 'choose': t.choose(cmd['id'])
    elif kind == 'leave': t.leave()
    elif kind == 'rest': t.dawn()
    elif kind == 'react':
        cid = t.st['pending']['actor']
        t.emit('reaction_answered', key=cmd['roll_id'], actor=cid, use=cmd['use'])
        if cmd['use']: t.cast_shield(cid)
        t.run()
    elif kind == 'end_turn': t.advance()
    else: t.perform(cmd)
    return t.st, t.events
