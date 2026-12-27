"""Story flow: days, nights, places, scenes, challenges and endings. Content lives in script.yaml."""
import itertools
from . import rules, state as S

class Story:
    @property
    def script(self): return self.data['script']

    def location(self, lid):
        return next(x for x in self.data['locations']['locations'] if x['id'] == lid)

    def done(self, enc_id): return f'done_{enc_id}' in self.st['flags']

    # ---- visit --------------------------------------------------------
    def visit(self, lid):
        night = self.st['night']
        self.emit('action_taken', cost=0 if night else 1, place=lid)
        if night and self.wander(): return
        self.approach_place()

    def wander(self):
        """At night there is a risk of a wandering encounter (hidden roll)."""
        w = self.script['wandering']
        d = self.rng.randint(1, w['die'])
        self.emit('roll_resolved', visibility='gm', kind='wander', die=w['die'], value=d)
        if d > w['on']: return False
        self.start_fight(w['encounter'][self.act()], 'wander')
        return True

    def act(self): return rules.act(self.st)

    def approach_place(self):
        lid = self.st['place']
        for f in self.script['fights'].get(lid, []):
            if not self.done(f['enc']) and rules.cond(f.get('when', {'all': []}), self.st):
                return self.begin(f['enc'], 'visit')
        self.arrive()

    def begin(self, enc_id, after):
        if self.approaches(enc_id):
            self.emit('approach_offered', encounter=enc_id, after=after)
        else:
            self.start_fight(enc_id, after)

    def approaches(self, enc_id):
        return [c for c in self.script['approaches'].get(enc_id, [])
                if rules.cond(c.get('when', {'all': []}), self.st)]

    def arrive(self):
        lid = self.st['place']
        loc = self.location(lid)
        if 'check' in loc and f'passed_{lid}' not in self.st['flags']:     # can be retried
            self.emit('check_offered', place=lid)
            return
        if 'check' not in loc and lid not in self.st['visited']:
            self.effects(loc.get('on_success', []))
        self.scene()

    def scene(self):
        if self.st['over']: return
        for c in self.location(self.st['place'])['clues']:
            if c not in self.st['clues']: self.emit('clue_found', clue=c)
        if self.choices(): self.emit('scene_opened', place=self.st['place'])
        else: self.leave()

    def choices(self):
        """Choices available in the current place."""
        lid, out = self.st['place'], []
        for c in self.script['choices']:
            if lid not in ([c['at']] if isinstance(c['at'], str) else c['at']): continue
            if c.get('group', c['id']) in self.st['used']: continue
            if rules.cond(c.get('when', {'all': []}), self.st): out.append(c)
        if lid == self.script['rumors']['at'] and self.st['rumor_day'] < self.st['day'] and self.st['rumors']:
            out.append({'id': 'rumor'})
        for p in self.data['puzzles']['puzzles']:
            if (p['type'] == 'ordering' and lid == p['at'] and rules.cond(p['requires'], self.st)
                    and not rules.cond({'flag': p['on_success'][0]['set_flag']}, self.st)):
                out += [{'id': f"{p['id']}:{','.join(o)}", 'puzzle': p['id'], 'order': list(o)}
                        for o in itertools.permutations(p['items'])]
        return out

    def choose(self, cid):
        if self.st['phase'] == 'approach':
            enc, after = self.st['approach']['encounter'], self.st['approach']['after']
            if cid == 'fight': return self.start_fight(enc, after)
            c = next(x for x in self.approaches(enc) if x['id'] == cid)
            return self.attempt(c, {'encounter': enc, 'after': after})
        c = next(x for x in self.choices() if x['id'] == cid)
        if cid == 'rumor':
            self.emit('rumor_heard', rumor=self.st['rumors'][0])
            return self.scene()
        if 'puzzle' in c: return self.solve(c)
        if c.get('once', True): self.emit('choice_used', key_=c.get('group', cid))
        self.attempt(c, None)

    def solve(self, c):
        p = next(x for x in self.data['puzzles']['puzzles'] if x['id'] == c['puzzle'])
        ok = c['order'] == p['solution']
        self.emit('outcome', id=p['id'], ok=ok)
        self.effects(p['on_success' if ok else 'on_fail'])
        if ok: self.scene()
        else: self.leave()                                    # the water rises: you have to come back

    def attempt(self, c, context):
        if 'challenge' in c:
            self.emit('challenge_started', id=c['id'], context=context)
            return self.challenge_step()
        if 'check' in c:
            return self.skill_roll('choice', c['check']['skill'], c['check']['dc'], id_=c['id'], context=context)
        self.outcome(c, True, context)

    def skill_roll(self, kind, skill, dc, who=None, mode=0, **extra):
        """The player's character rolls; when commanding everyone, the best suited one."""
        party = self.standing() or [x for x in self.st['party'] if not x['dead']]
        if who is None:
            hero = [x for x in party if x['id'] == self.st['hero']]
            if self.st['control'] == 'party':           # the best among the characters with a player
                hero, party = [], [x for x in party if x['id'] in self.st['seats']] or party
            who = (hero or sorted(party, key=lambda x: -x['skills'].get(skill, 0)))[0]['id']
        self.request(kind=kind, actor=who, skill=skill, dc=dc, mode=mode, **extra)
        if not self.controlled(who): self.resolve(self.st['pending']['id'])

    def find(self, cid, context):
        if context: return next(x for x in self.script['approaches'][context['encounter']] if x['id'] == cid)
        return next(x for x in self.script['choices'] if x['id'] == cid)

    def outcome(self, c, ok, context):
        self.emit('outcome', id=c['id'], ok=ok)
        self.effects(c.get('ok' if ok else 'ko', []))
        if context:                                           # alternative to fighting
            if not ok: return self.start_fight(context['encounter'], context['after'])
            self.resolve_encounter(context['encounter'])
            return self.after_encounter(context['after'])
        if ok and 'encounter' in c and not self.done(c['encounter']):
            return self.begin(c['encounter'], 'scene')
        self.scene()

    # ---- multi-roll challenges-----------------------------------------
    def challenge_step(self):
        ch = self.st['challenge']
        c = self.find(ch['id'], ch['context'])
        rule = c['challenge']
        party = self.standing() or [x for x in self.st['party'] if not x['dead']]
        hero = [x for x in party if x['id'] == self.st['hero']]
        if self.st['control'] == 'party':               # players take turns
            hero, party = [], [x for x in party if x['id'] in self.st['seats']] or party
        n = ch['ok'] + ch['ko']
        who = hero[0] if hero and n % 2 == 0 else party[n % len(party)]     # the hero rolls often
        mode = 1 if rule.get('advantage_flag') in self.st['flags'] else 0
        self.skill_roll('challenge', rule['skills'][n % len(rule['skills'])], rule['dc'], who=who['id'], mode=mode)

    def challenge_result(self, ok):
        self.emit('challenge_result', ok=ok)
        ch = self.st['challenge']
        c = self.find(ch['id'], ch['context'])
        rule, context = c['challenge'], ch['context']
        if 'rolls' in rule:                                   # crossing: each failure brings a monster aboard
            if ch['ok'] + ch['ko'] < rule['rolls']: return self.challenge_step()
            fails = ch['ko']
            self.emit('challenge_ended', ok=not fails)
            if not fails: return self.outcome(c, True, context)
            counts = dict(self.encounter(context['encounter'])['monsters'][self.st['difficulty']])
            counts[rule['monster']] = min(counts.get(rule['monster'], 0), fails)
            return self.start_fight(context['encounter'], context['after'], counts)
        if ch['ok'] < rule['need'] and ch['ko'] < rule['max_fail']: return self.challenge_step()
        won = ch['ok'] >= rule['need']
        self.emit('challenge_ended', ok=won)
        self.outcome(c, won, context)

    # ---- end of visits and encounters -----------------------------------
    def resolve_encounter(self, enc_id):
        self.emit('flag_set', flag=f'done_{enc_id}')
        self.effects(self.encounter(enc_id).get('on_win', []))

    def after_encounter(self, after):
        if self.check_over(): return
        if after == 'night': self.dawn()
        elif after == 'wander': self.approach_place()
        elif after == 'scene': self.scene()
        else: self.arrive()

    def retreat(self, after):
        """Non-lethal defeat: the visit is cut short."""
        if self.check_over(): return
        if after == 'night' or self.st['night']: self.dawn(short=after != 'night')
        elif self.st['actions'] <= 0: self.night()

    def leave(self):
        lid = self.st['place']
        self.emit('visit_ended', place=lid)
        if lid in self.st['stock'].values() and f'looted_{lid}' not in self.st['flags']:
            self.emit('flag_set', flag=f'looted_{lid}')
            self.emit('item_changed', item='healing_potion', delta=1)
        self.short_rest()
        self.progress()
        if self.check_over(): return
        if 'done_FINALE' in self.st['flags'] and 'village_saved' in self.st['flags']: return self.finalize()
        if self.st['night']: self.dawn(short=True)
        elif self.st['actions'] <= 0: self.night()

    def short_rest(self):
        """SRD short rest between places: Hit Dice, Second Wind, Arcane Recovery."""
        healed = []
        for c in [x for x in self.st['party'] if not x['dead'] and x['cur'] > 0]:
            die, con = c['hit_die'], c['con']
            left, cur = c['dice_left'], c['cur']
            while left and c['max'] - cur > die // 2:
                amount = self.rng.randint(1, die) + con
                self.emit('resource_used', what='hit_die', actor=c['id'])
                self.emit('healed', target=c['id'], amount=amount)
                left, cur = left - 1, min(c['max'], cur + amount)
                healed.append(c['id'])
        self.emit('short_rest')

    # ---- time -----------------------------------------------------------
    def night(self):
        self.emit('night_started', day=self.st['day'])
        enc = self.script['night_encounters'].get(self.st['day'])
        if enc and not self.done(enc):
            return self.begin(enc, 'night')
        table = self.data['events']['night_table']
        n = self.rng.randint(1, table['die'])
        self.emit('roll_resolved', visibility='gm', kind='night', die=table['die'], value=n)
        self.emit('night_event', text=table['entries'][n - 1]['text'])
        self.emit('night_opened', day=self.st['day'])

    def dawn(self, short=False):
        if self.check_over(): return
        if self.st['day'] >= self.data['adventure']['clock']['days']: return self.finalize()
        day = self.st['day'] + 1
        self.emit('rested', short=short)                       # those who stayed up recover no spells
        self.emit('day_advanced', day=day, actions=self.data['adventure']['clock']['day_actions'])
        for act in self.script['acts']:
            if day >= act['day'] and act['flag'] not in self.st['flags']:
                self.emit('flag_set', flag=act['flag'])
        self.progress()

    def progress(self):
        """Act and level transitions."""
        for act in self.script['acts']:
            if act['flag'] not in self.st['flags'] and rules.cond(act['when'], self.st):
                self.emit('flag_set', flag=act['flag'])
        while self.st['level'] < self.act():
            level = self.st['level'] + 1
            self.emit('level_up', level=level)

    def finalize(self):
        flags = self.st['flags']
        if 'village_saved' not in flags and not ('bellringer_destroyed' in flags and 'names_read' not in flags):
            self.emit('flag_set', flag='dam_broken')
        for end in sorted(self.data['endings']['endings'], key=lambda e: e['priority']):
            if rules.cond(end['when'], self.st):
                return self.emit('ending_reached', ending=end['id'])
        self.emit('ending_reached', ending='too_late')

    def check_over(self):
        if self.st['over']: return True
        if not any(c['cur'] > 0 for c in self.st['party']):
            self.emit('ending_reached', ending='lost')
        return bool(self.st['over'])
