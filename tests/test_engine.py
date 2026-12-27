import json, pathlib, random, sqlite3, sys, tempfile, unittest
ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from engine import rules, state as S
from engine.game import Turn, Rejected, actions, handle
from engine.store import Store
import validate

DATA = rules.load(ROOT / 'drowned_bell')
DIFFS = ['easy', 'normal', 'hard', 'expert']

def open_fight(t, encounter, foes, prepared=False):
    """Hand-built fight: everyone close, in a row, on an empty field."""
    ids = [c['id'] for c in t.st['party']]
    pos = {c: [i, 5] for i, c in enumerate(ids)}
    pos.update({f'{k}_{n}': [i, 4] for i, (k, n) in enumerate(foes)})
    t.emit('encounter_started', encounter=encounter, after='night', foes=foes, prepared=prepared,
           map='test', grid={'theme': 'grass', 'rows': ['.' * 10] * 10}, pos=pos)

def autoplay(store, cid, rng, stop=lambda st: False):
    st = store.load(cid)
    for _ in range(8000):
        if st['over'] or stop(st): return st
        todo = actions(DATA, st)                            # random, but without walking forever
        better = [a for a in todo if a['type'] not in ('move', 'end_turn', 'dash', 'disengage')]
        if not better or rng.random() < .25: better = todo
        st, _ev = store.execute(cid, rng.choice(better), rng)
    raise AssertionError('the game does not end')

class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = str(pathlib.Path(self.tmp.name) / 'p.db')
        self.store = Store(self.path, DATA)
    def tearDown(self):
        self.store.db.close(); self.tmp.cleanup()

    def to_roll(self, control='all', hero=None):
        cid, rng = self.store.create('normal', control, hero), random.Random(4)
        return cid, autoplay(self.store, cid, rng, lambda s: s['phase'] == 'roll'), rng

class Events(Base):
    def test_state_is_the_sum_of_events(self):
        for i in range(400):
            rng = random.Random(i)
            control = 'one' if i % 2 else 'all'
            cid = self.store.create(DIFFS[i % 4], control, 'nyx' if control == 'one' else None)
            end = autoplay(self.store, cid, rng)
            self.assertEqual(end, self.store.load(cid, snapshot=False))
            self.assertEqual(end, self.store.load(cid))

    def test_resume_keeps_pending_roll(self):
        cid, st, _ = self.to_roll()
        again = Store(self.path, DATA)
        self.assertEqual(again.load(cid), st)
        self.assertEqual(actions(DATA, again.load(cid)), [{'type': 'roll', 'roll_id': st['pending']['id']}])
        again.db.close()

    def test_a_roll_resolves_once(self):
        cid, st, _ = self.to_roll()
        cmd = {'type': 'roll', 'roll_id': st['pending']['id']}
        self.store.execute(cid, cmd)
        with self.assertRaises(Rejected): self.store.execute(cid, cmd)

    def test_stale_and_illegal_commands(self):
        cid = self.store.create('normal')
        with self.assertRaises(Rejected): self.store.execute(cid, {'type': 'visit', 'place': 'pier', 'campaign_seq': 0})
        with self.assertRaises(Rejected): self.store.execute(cid, {'type': 'visit', 'place': 'dam'})
        self.assertEqual(len(self.store.events(cid)), 1)

    def test_two_writers_cannot_fork(self):
        cid = self.store.create('normal')
        st = self.store.load(cid)
        _, a = handle(DATA, st, {'type': 'visit', 'place': 'pier'}, random.Random(1))
        _, b = handle(DATA, st, {'type': 'visit', 'place': 'mill'}, random.Random(2))
        with self.store.db: self.store._append(cid, a)
        with self.assertRaises(sqlite3.IntegrityError), self.store.db: self.store._append(cid, b)

    def test_log_is_append_only(self):
        self.store.create('normal')
        for q in ('delete from events', "update events set type='x'"):
            with self.assertRaises(sqlite3.DatabaseError): self.store.db.execute(q)

    def test_hidden_rolls_and_foe_stats_stay_hidden(self):
        cid = self.store.create('normal')
        st = autoplay(self.store, cid, random.Random(9), lambda s: s['fight'] is not None)
        self.assertNotIn('cur', S.player_view(st)['fight']['foes'][0])
        autoplay(self.store, cid, random.Random(9))
        self.assertTrue(any(e['visibility'] == 'gm' for e in self.store.events(cid, hidden=True)))
        public = self.store.events(cid)
        self.assertFalse(any(e['visibility'] == 'gm' for e in public))

    def test_companions_play_alone(self):
        cid = self.store.create('normal', 'one', 'tamsin')
        st, rng = self.store.load(cid), random.Random(5)
        for _ in range(500):
            if st['over']: break
            if st['actor']: self.assertEqual(st['actor'], 'tamsin')
            if st['pending'] and st['pending']['kind'] != 'check': self.assertEqual(st['pending']['actor'], 'tamsin')
            st, _ev = self.store.execute(cid, rng.choice(actions(DATA, st)), rng)
        self.assertTrue(st['over'])

class Creation(Base):
    def test_defaults_are_the_package_values(self):
        picks = {c: {k: v[0]['id'] for k, v in steps.items()} for c, steps in DATA['party']['creation'].items()}
        a = self.store.load(self.store.create('normal', rng=random.Random(1)))
        b = self.store.load(self.store.create('normal', rng=random.Random(1), build=picks))
        self.assertEqual(a, b)

    def test_choices_are_applied_and_survive_a_reload(self):
        cid = self.store.create('normal', build={'brenna': {'name': '  Ada   Reed ', 'gear': 'greatsword'}})
        c = S.pc(self.store.load(cid, snapshot=False), 'brenna')
        self.assertEqual((c['name'], c['ac'], c['dmg'], c['hp']), ('Ada Reed', 15, '2d6+3', 12))

    def test_bad_choices_are_rejected(self):
        for build in ({'nobody': {}}, {'brenna': {'gear': 'staff'}}, {'brenna': {'ac': '30'}},
                      {'brenna': {'name': 'x' * 21}}):
            with self.assertRaises(ValueError): self.store.create('normal', build=build)
        with self.assertRaises(ValueError): self.store.create('normal', 'one', 'nyx', build={'brenna': {'name': 'Ada'}})

    def test_every_option_can_be_played(self):
        for i in range(3):
            build = {c: {k: v[i]['id'] for k, v in steps.items()} for c, steps in DATA['party']['creation'].items()}
            cid = self.store.create('easy', rng=random.Random(i), build=build)
            self.assertTrue(autoplay(self.store, cid, random.Random(i))['over'])

    def test_older_minor_version_still_loads(self):
        cid = self.store.create('normal')
        for version, loads in (('1.3.0', True), ('0.9.0', False)):
            header = dict(self.store.header(cid), version=version)
            header.pop('build', None)
            with self.store.db: self.store.db.execute('update campaigns set header=? where id=?', (json.dumps(header), cid))
            if loads: self.assertEqual(S.pc(self.store.load(cid), 'brenna')['name'], 'Brenna')
            else:
                with self.assertRaises(ValueError): self.store.load(cid)

class Rules(unittest.TestCase):
    def setUp(self):
        t = Turn(DATA, S.initial(DATA, {'difficulty': 'normal', 'control': 'all', 'hero': None}), random.Random(3))
        open_fight(t, 'A', [('zombie', 1)])
        t.emit('order_set', order=[['foe', 'zombie_1']])
        self.t = t

    def test_natural_1_and_20(self):
        self.t.attack('brenna', 'zombie_1', 1)
        self.assertEqual(self.t.events[-1]['payload']['amount'], 0)
        self.t.attack('brenna', 'zombie_1', 20)
        self.assertGreater(self.t.events[-1]['payload']['amount'], 0)

    def test_death_saves(self):
        self.t.emit('death_save', actor='brenna', d20=1); self.t.emit('death_save', actor='brenna', d20=5)
        self.assertTrue(S.pc(self.t.st, 'brenna')['dead'])

    def test_tracks_are_clamped(self):
        self.t.effects([{'add_track': {'trust': 99}}])
        self.assertEqual(self.t.st['tracks']['trust'], 5)

    def test_package_is_valid(self):
        err, _ = validate.check(validate.load(ROOT / 'drowned_bell'))
        self.assertEqual(err, [])

class Full(unittest.TestCase):
    def turn(self, foes, seed=3, prepared=False, encounter='A'):
        t = Turn(DATA, S.initial(DATA, {'difficulty': 'normal', 'control': 'all', 'hero': None}), random.Random(seed))
        open_fight(t, encounter, foes, prepared)
        t.emit('order_set', order=[['foe', f'{k}_{n}'] for k, n in foes])
        return t

    def test_resist_vulnerable_immune(self):
        t = self.turn([('skeleton', 1), ('swarm_of_rats', 1)])
        t.hurt_foe('skeleton_1', 4, 'bludgeoning', 'aldric')
        self.assertEqual(t.who('skeleton_1')['cur'], 13 - 8)
        t.hurt_foe('swarm_of_rats_1', 9, 'slashing', 'brenna')
        self.assertEqual(t.who('swarm_of_rats_1')['cur'], 14 - 4)

    def test_advantage_and_conditions(self):
        t = self.turn([('wolf', 1), ('wolf', 2)])
        wolf, brenna = t.who('wolf_1'), S.pc(t.st, 'brenna')
        self.assertEqual(t.mode(wolf, brenna), 1)                       # pack tactics
        t.add_condition('wolf_1', 'poisoned')
        self.assertEqual(t.mode(t.who('wolf_1'), brenna), 0)            # they cancel out
        t.add_condition('brenna', 'prone')
        self.assertEqual(t.mode(S.pc(t.st, 'brenna'), t.who('wolf_2')), -1)

    def test_grapple_swallow_and_release(self):
        t = self.turn([('giant_toad', 1)], encounter='B')
        t.add_condition('nyx', 'grappled', source='giant_toad_1', escape=12)
        t.do_foe_turn({'foe': 'giant_toad_1'})
        self.assertTrue(S.has(S.pc(t.st, 'nyx'), 'swallowed'))
        t.do_foe_turn({'foe': 'giant_toad_1'})
        self.assertLess(S.pc(t.st, 'nyx')['cur'], 8)
        t.hurt_foe('giant_toad_1', 99, 'slashing', 'brenna')
        self.assertEqual(S.pc(t.st, 'nyx')['conditions'], [])

    def test_concentration_breaks_at_zero_hp(self):
        t = self.turn([('zombie', 1)])
        t.spell('aldric', 'bless')
        self.assertTrue(S.has(S.pc(t.st, 'brenna'), 'blessed'))
        t.hurt_pc('aldric', 10, 'zombie_1')
        self.assertFalse(S.has(S.pc(t.st, 'brenna'), 'blessed'))

    def test_morale_and_no_fear_for_undead(self):
        t = self.turn([('giant_rat', n) for n in range(1, 6)], encounter='H')
        for n in (1, 2, 3):
            t.hurt_foe(f'giant_rat_{n}', 99, 'fire', 'nyx')
        self.assertTrue(all(f['morale_done'] for f in t.alive_foes()))
        for seed in range(30):
            z = self.turn([('zombie', 1), ('zombie', 2)], seed=seed, encounter='H')
            z.hurt_foe('zombie_1', 99, 'radiant', 'aldric')
            self.assertFalse(any(f['out'] for f in z.fight['foes']))

    def test_alarm_reinforces_linked_encounter(self):
        def count(flags):
            t = Turn(DATA, S.initial(DATA, {'difficulty': 'normal', 'control': 'all', 'hero': None}), random.Random(1))
            t.st['flags'] = flags
            t.start_fight('O', 'night')
            start = next(e for e in t.events if e['type'] == 'encounter_started')
            return len(start['payload']['foes']), start['payload']['prepared']
        (calm, p0), (warned, p1) = count([]), count(['alarm_rook'])
        self.assertEqual((warned - calm, p0, p1), (2, False, True))

    def test_player_rolls_initiative(self):
        t = Turn(DATA, S.initial(DATA, {'difficulty': 'normal', 'control': 'one', 'hero': 'nyx'}), random.Random(2))
        t.start_fight('A', 'night')
        self.assertEqual((t.st['pending']['kind'], t.st['pending']['actor']), ('initiative', 'nyx'))

class Grid(unittest.TestCase):
    def fight(self, foes=(('zombie', 1),), pos=None, rows=None):
        t = Turn(DATA, S.initial(DATA, {'difficulty': 'normal', 'control': 'all', 'hero': None}), random.Random(3))
        open_fight(t, 'A', list(foes))
        t.st['fight']['pos'].update(pos or {})
        if rows: t.st['fight']['grid']['rows'] = rows
        t.emit('order_set', order=[['pc', 'brenna']] + [['foe', f'{k}_{n}'] for k, n in foes])
        t.set_queue([{'s': 'end_turn', 'actor': 'brenna'}])
        t.emit('turn_started', actor='brenna')
        return t

    def test_walls_water_and_enemies_limit_movement(self):
        rows = ['..........', '..........', '..........', '..#.......', '..#.......', '..#.......', '..........', '..........', '..........', '..........']
        t = self.fight(pos={'brenna': [1, 4], 'zombie_1': [9, 9]}, rows=rows)
        moves = {tuple(a['to']) for a in actions(DATA, t.st) if a['type'] == 'move'}
        self.assertNotIn((2, 4), moves)                     # wall
        self.assertNotIn((9, 4), moves)                     # too far
        self.assertIn((5, 3), moves)                        # reachable by going around

    def test_melee_needs_adjacency(self):
        t = self.fight(pos={'brenna': [0, 9], 'zombie_1': [0, 1]})
        kinds = [a for a in actions(DATA, t.st) if a['type'] == 'attack']
        self.assertTrue(all(a.get('ranged') for a in kinds) and not kinds)     # 8 squares: beyond javelin range
        t.st['fight']['pos']['zombie_1'] = [0, 5]
        self.assertEqual([a.get('ranged') for a in actions(DATA, t.st) if a['type'] == 'attack'], [True])

    def test_leaving_reach_provokes_unless_disengaged(self):
        for disengage in (False, True):
            t = self.fight(pos={'brenna': [5, 5], 'zombie_1': [5, 4]})
            st, rng = t.st, random.Random(1)
            if disengage: st, _ = handle(DATA, st, {'type': 'disengage'}, rng)
            _, events = handle(DATA, st, {'type': 'move', 'to': [5, 8]}, rng)
            self.assertEqual(any(e['type'] == 'reaction_used' for e in events), not disengage)

    def test_turn_stays_open_after_attacking(self):
        t = self.fight(pos={'brenna': [5, 5], 'zombie_1': [5, 4]})
        rng = random.Random(8)
        st, _ = handle(DATA, t.st, {'type': 'attack', 'target': 'zombie_1'}, rng)
        st, _ = handle(DATA, st, {'type': 'roll', 'roll_id': st['pending']['id']}, rng)
        kinds = {a['type'] for a in actions(DATA, st)}
        self.assertIn('move', kinds)
        self.assertNotIn('attack', kinds)

    def test_player_rolls_opportunity_attack(self):
        t = self.fight(pos={'brenna': [5, 5], 'zombie_1': [5, 4]})
        t.set_queue([{'s': 'move', 'actor': 'zombie_1', 'path': [[5, 3], [5, 2]]}])
        t.advance()
        self.assertEqual((t.st['pending']['kind'], t.st['pending']['actor'], t.st['pending'].get('oa')), ('attack', 'brenna', True))

    def test_burning_hands_also_hits_friends(self):
        t = self.fight(pos={'nyx': [5, 8], 'brenna': [5, 7], 'zombie_1': [5, 6]})
        t.spell('nyx', 'burning_hands', 'zombie_1')
        self.assertEqual([x['actor'] for x in t.fight['queue'] if x['s'] == 'save'], ['brenna'])

class Campaign(unittest.TestCase):
    def turn(self, flags=(), **over):
        st = S.initial(DATA, {'difficulty': 'normal', 'control': 'all', 'hero': None})
        st['flags'] = list(flags)
        st.update(over)
        return Turn(DATA, st, random.Random(1))

    def ending(self, *flags):
        t = self.turn(flags)
        t.finalize()
        return t.st['over']

    def test_every_ending_is_reachable(self):
        base = ('village_saved', 'crane_exposed')
        self.assertEqual(self.ending(*base, 'wheels_solved', 'names_read'), 'truth')
        self.assertEqual(self.ending(*base), 'saved')
        self.assertEqual(self.ending('village_saved'), 'bargain')
        self.assertEqual(self.ending(*base, 'village_evacuated'), 'flight')
        self.assertEqual(self.ending('bellringer_destroyed'), 'silence')
        self.assertEqual(self.ending(), 'too_late')

    def test_story_moves_on_and_party_levels_up(self):
        t = self.turn()
        for _ in range(4): t.dawn()
        self.assertEqual((t.st['day'], t.st['level'], rules.act(t.st)), (5, 3, 3))
        self.assertEqual((S.pc(t.st, 'aldric')['slots_left'], S.pc(t.st, 'tamsin')['sneak']), (4, '2d6'))

    def test_night_out_costs_spells(self):
        t = self.turn()
        t.emit('resource_used', what='slot', actor='nyx')
        t.dawn(short=True)
        self.assertEqual(S.pc(t.st, 'nyx')['slots_left'], 1)
        t.dawn()
        nyx = S.pc(t.st, 'nyx')
        self.assertEqual(nyx['slots_left'], nyx['slots'])

    def test_short_rest_spends_hit_dice(self):
        t = self.turn()
        t.emit('damage', side='pc', target='brenna', source='x', amount=10)
        t.short_rest()
        self.assertGreater(S.pc(t.st, 'brenna')['cur'], 2)
        self.assertEqual(S.pc(t.st, 'brenna')['dice_left'], 0)

    def test_stock_and_rumors_are_fixed_and_hidden(self):
        with tempfile.TemporaryDirectory() as d:
            store = Store(str(pathlib.Path(d) / 'p.db'), DATA)
            st = store.load(store.create('normal', rng=random.Random(3)))
            self.assertEqual(set(st['stock']), set(DATA['script']['stocking']))
            self.assertEqual(sorted(st['rumors']), sorted(DATA['script']['rumors']['pool']))
            self.assertNotIn('stock', S.player_view(st))
            store.db.close()

    def test_reading_the_names_stops_the_bellringer(self):
        t = self.turn(('all_names',), place='old_harrow')
        t.start_fight('FINALE', 'visit')
        boss = t.fight['foes'][0]['id']
        t.who(boss)['cur'] = 10
        for _ in range(400):
            if not t.fight: break
            if t.st['phase'] == 'roll': t.resolve(t.st['pending']['id'])
            elif t.st['phase'] == 'reaction': t.emit('reaction_answered', actor='nyx', use=False); t.run()
            else:
                for c in t.st['party']: c['cur'] = c['max']
                names = [a for a in actions(DATA, t.st) if a['type'] == 'read_names']
                if names:
                    t.st = handle(DATA, t.st, names[0], random.Random(t.st['seq']))[0]
                else: t.advance()
        self.assertIn('names_read', t.st['flags'])
        self.assertNotIn('bellringer_destroyed', t.st['flags'])

if __name__ == '__main__':
    unittest.main()
