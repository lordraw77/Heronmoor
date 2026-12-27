"""Player-facing text: journal, command labels, current prompt, errors."""
from . import state as S

UI = {
 'it': dict(day='Giorno', actions='azioni', where='Dove andate?', press='premi Invio per tirare il d20', hit='colpito', miss='mancato',
    dmg='danni', night='Cala la notte.', attack='Attacca', heal='Cura', potion='Pozione', turn='Turno di',
    down='è a terra: tiro salvezza contro la morte', won='Scontro vinto.', lost='Lo scontro è perso.', clue='Indizio',
    act1='ATTO 1 COMPLETATO', late='Due giorni sono passati e il mistero resta aperto.', party_lost='Il gruppo è caduto.',
    quit='Salva ed esci', ok='Successo', ko='Fallimento', save='tiro salvezza contro la morte', stale="La partita è di un'altra versione: usa --new.", seen='già visitato', who='Chi prova?', trust='fiducia', need='serve', advice='Consiglio: curate chi ha pochi punti ferita.',
    opening='La campana suona durante la cena. Impronte bagnate arrivano fino al bancone.', resumed='Partita ripresa.',
    diff='Difficoltà', control='Chi comandi?', all='Tutto il gruppo', one='Solo il mio personaggio', hero='Il tuo personaggio',
    easy='Semplice', normal='Normale', hard='Difficile', expert='Esperto',
    second_wind='Recuperare energie', escape='Liberati', end_turn='Fine turno', cast='Incantesimo', slots='slot',
    react='Ti colpiscono con {total}. Lanciare Scudo (+5 CA)?', yes='Sì', no='No', initiative='Iniziativa', order='Ordine',
    r_initiative="tira l'iniziativa", r_save='tiro salvezza su {ab}', r_death_save='tiro salvezza contro la morte',
    r_escape='tira per liberarti', r_attack='tira per colpire', r_spell_attack='tira per colpire', r_check='tira la prova',
    saved='resiste', failed='non resiste', now='ora è', nomore='non è più', flees='fugge', surrenders='si arrende',
    alarm='Vi stavano aspettando.', dies='muore.', endured='non cade: si rialza con 1 punto ferita', splits='si divide in due',
    drain_hp='punti ferita massimi', back='Indietro', fight_opt='Combattere', leave='Andare via', rest='Dormire (recupero completo)', action_surge='Azione impetuosa',
    night_q='È notte: restare svegli (niente recupero di incantesimi) o dormire?', rumor='Ascoltare una voce', heard='Si dice:',
    what='Che fate?', wheels='Girare le ruote:', read_names='Leggere i nomi', name_read='Un nome risuona nel campanile.',
    calm='ascolta i nomi e si ferma.', level='Salite al livello', toll='Rintocco', r_choice='tira la prova ({sk})',
    r_challenge='tira la prova ({sk})', r_names='leggi i nomi con voce ferma', act='Atto', rest_short='Riposo breve: niente incantesimi.',
    surge_note='ha ancora un\'azione.', breather='Riprendete fiato (riposo breve).', won_c='Prova di gruppo superata.', lost_c='Prova di gruppo fallita.', ending='FINE', drain_str='Forza', adv='vantaggio', dis='svantaggio'),
 'en': dict(day='Day', actions='actions', where='Where do you go?', press='press Enter to roll the d20', hit='hit', miss='miss',
    dmg='damage', night='Night falls.', attack='Attack', heal='Heal', potion='Potion', turn='Turn of',
    down='is down: death saving throw', won='Fight won.', lost='The fight is lost.', clue='Clue',
    act1='ACT 1 COMPLETE', late='Two days have passed and the mystery remains.', party_lost='The party has fallen.',
    quit='Save and quit', ok='Success', ko='Failure', save='death save', stale='This save is from another version: use --new.', seen='already visited', who='Who tries?', trust='trust', need='needs', advice='Tip: heal whoever is low on hit points.',
    opening='The bell tolls over supper. Wet footprints lead up to the bar.', resumed='Game resumed.',
    diff='Difficulty', control='Who do you command?', all='The whole party', one='Only my character', hero='Your character',
    easy='Easy', normal='Normal', hard='Hard', expert='Expert',
    second_wind='Second Wind', escape='Break free', end_turn='End turn', cast='Spell', slots='slots',
    react='You are hit with {total}. Cast Shield (+5 AC)?', yes='Yes', no='No', initiative='Initiative', order='Order',
    r_initiative='roll initiative', r_save='{ab} saving throw', r_death_save='death saving throw',
    r_escape='roll to break free', r_attack='roll to hit', r_spell_attack='roll to hit', r_check='roll the check',
    saved='resists', failed='fails to resist', now='is now', nomore='is no longer', flees='flees', surrenders='surrenders',
    alarm='They were waiting for you.', dies='dies.', endured='does not fall: back up with 1 hit point', splits='splits in two',
    drain_hp='maximum hit points', back='Back', fight_opt='Fight', leave='Leave', rest='Sleep (full recovery)', action_surge='Action Surge',
    night_q='Night: stay up (no spell recovery) or sleep?', rumor='Listen for a rumour', heard='People say:',
    what='What do you do?', wheels='Turn the wheels:', read_names='Read the names', name_read='A name rings through the tower.',
    calm='hears the names and stops.', level='You reach level', toll='Toll', r_choice='roll the check ({sk})',
    r_challenge='roll the check ({sk})', r_names='read the names in a steady voice', act='Act', rest_short='Short rest: no spells back.',
    surge_note='has another action.', breather='You catch your breath (short rest).', won_c='Group challenge passed.', lost_c='Group challenge failed.', ending='THE END', drain_str='Strength', adv='advantage', dis='disadvantage')}

NAMES = {
 'it': dict(sacred_flame='Fiamma sacra', fire_bolt='Dardo di fuoco', guiding_bolt='Dardo guida', magic_missile='Dardo incantato',
    burning_hands='Mani brucianti', sleep='Sonno', cure_wounds='Cura ferite', healing_word='Parola guaritrice', bless='Benedizione',
    shield='Scudo', toll='Rintocco', web='Ragnatela', death_glare='Sguardo mortale', grappled='afferrato', restrained='trattenuto', prone='a terra',
    poisoned='avvelenato', paralyzed='paralizzato', frightened='spaventato', unconscious='privo di sensi', swallowed='ingoiato',
    blessed='benedetto', incapacitated='incapacitato', shielded='protetto dallo Scudo', marked='segnato', str='Forza', dex='Destrezza', con='Costituzione',
    wis='Saggezza', escape='liberarsi'),
 'en': dict(sacred_flame='Sacred Flame', fire_bolt='Fire Bolt', guiding_bolt='Guiding Bolt', magic_missile='Magic Missile',
    burning_hands='Burning Hands', sleep='Sleep', cure_wounds='Cure Wounds', healing_word='Healing Word', bless='Bless',
    shield='Shield', toll='Toll', web='Web', death_glare='Death Glare', grappled='grappled', restrained='restrained', prone='prone',
    poisoned='poisoned', paralyzed='paralyzed', frightened='frightened', unconscious='unconscious', swallowed='swallowed',
    blessed='blessed', incapacitated='incapacitated', shielded='shielded', marked='marked', str='Strength', dex='Dexterity', con='Constitution',
    wis='Wisdom', escape='escape')}


EXTRA = {
 'it': dict(move='Muovi', dash='Scatto', disengage='Disimpegno', shot='Tira', opportunity='Attacco di opportunità',
    stood='si rialza', plays='gioca', companion='ora è un compagno', area='area di effetto', ally='ferisce anche gli alleati', fight_on='Scontro', leg='caselle'),
 'en': dict(move='Move', dash='Dash', disengage='Disengage', shot='Shoot', opportunity='Opportunity attack',
    stood='stands up', plays='plays', companion='is now a companion', area='area of effect', ally='also hits allies', fight_on='Fight', leg='squares')}

# error messages are written in English in the code; player translations live here
ERRORS = {'it': {
    'roll not pending': 'tiro non in attesa',
    'stale state: reload': 'stato superato: ricaricare',
    'action not valid now': 'azione non valida ora',
    'game not found or from another version': "partita non trovata o di un'altra versione",
    'invalid difficulty': 'difficoltà non valida',
    'invalid control or character': 'controllo o personaggio non valido',
    'invalid character choices': 'scelte del personaggio non valide',
    'no model configured': 'nessun modello configurato',
    'sign in first': 'prima devi accedere',
    'this game takes no players': 'questa partita non accetta giocatori',
    'that character is taken': 'quel personaggio non è disponibile',
    'nobody plays that character': 'nessuno sta giocando quel personaggio',
    'someone has to keep playing': 'qualcuno deve continuare a giocare',
    'invitation not valid': 'invito non valido',
    'not your turn': 'non è il tuo turno',
    'online games need accounts': 'per giocare in più persone servono gli account',
    'only the host can do this': 'può farlo solo chi ha creato la partita',
    'wrong name or password': 'nome o password errati',
    'too many attempts: try again later': 'troppi tentativi: riprova più tardi',
    'name: 3 to 30 letters, digits, dots, dashes or underscores': 'nome: da 3 a 30 lettere, cifre, punti, trattini o sottolineature',
    'password: 10 to 200 characters': 'password: da 10 a 200 caratteri',
    'that name is taken': 'quel nome è già usato',
    'wrong invite code': 'codice di invito errato',
    'the model did not answer': 'il modello non ha risposto',
    'nobody by that name is here': 'qui non c\'è nessuno con quel nome',
    'write between 1 and 300 characters': 'scrivi tra 1 e 300 caratteri'}}

def error_text(message, lang): return ERRORS.get(lang, {}).get(message, message)

class Presenter:
    def __init__(self, data, st, lang, narrations=None):
        self.data, self.st, self.lang = data, st, lang
        self.narrations, self.wanted, self.seq = narrations or {}, {}, None
        self.u = dict(UI[lang], **EXTRA[lang])

    def t(self, key): return self.data['i18n'][self.lang][key]

    def word(self, key): return NAMES[self.lang].get(key, key)

    def name(self, cid):
        for c in self.st['party']:
            if c['id'] == cid: return c['name']
        kind, n = cid.rsplit('_', 1)
        return f"{self.data['bestiary'][kind][self.lang]} {n}"

    def say(self, facts):
        """Narrated text if already there; otherwise the plain facts, noted down as narratable."""
        self.wanted[self.seq] = facts
        return self.narrations.get(self.seq, facts)

    def line(self, ev):
        """Journal text for a public event; None if there is nothing to say."""
        u, t, p = self.u, ev['type'], ev['payload']
        self.seq = ev['seq']
        if t == 'action_taken' and p.get('place'): return f"— {self.t('loc.' + p['place'])} —"
        if t == 'encounter_started':
            count = {}
            for k, _ in p['foes']: count[k] = count.get(k, 0) + 1
            return self.say(f"{self.t('enc.' + p['encounter'])}: " + ', '.join(f"{n} {self.data['bestiary'][k][self.lang]}" for k, n in count.items()))
        if t == 'alarm_raised': return u['alarm']
        if t == 'seat_changed':
            if p['user'] is None: return f"{self.name(p['hero'])}: {u['companion']}"
            return f"{p['name']} {u['plays']} {self.name(p['hero'])}"
        if t == 'order_set': return f"{u['order']}: " + ', '.join(self.name(i) for _, i in p['order'])
        if t == 'roll_resolved':
            res = f" → {u['ok' if p['ok'] else 'ko']} ({p['total']})" if 'ok' in p else ''
            two = f" [{' / '.join(map(str, p['dice']))}]" if len(p.get('dice', [])) > 1 else ''
            label = f" ({u['initiative']})" if p['kind'] == 'initiative' else ''
            return f"{self.name(p['actor'])} d{p['die']}: {p['value']}{two}{label}{res}"
        if t == 'death_save': return f"{self.name(p['actor'])} {u['r_death_save']}: {p['d20']}"
        if t == 'save_result': return f"{self.name(p['target'])} ({self.word(p['ability'])}) {u['saved' if p['ok'] else 'failed']}"
        if t == 'spell_cast':
            target = f" → {self.name(p['target'])}" if p.get('target') else ''
            return f"{self.name(p['caster'])}: {self.word(p['spell'])}{target}"
        if t == 'opportunity': return f"{u['opportunity']}: {self.name(p['actor'])} → {self.name(p['target'])}"
        if t == 'damage':
            res = f"{u['hit']}, {p['amount']} {u['dmg']}" if p['amount'] else u['miss']
            return f"{self.name(p['source'])} → {self.name(p['target'])}: {res}"
        if t == 'healed': return f"{self.name(p['target'])} +{p['amount']}"
        if t == 'stood_up': return f"{self.name(p['actor'])} {u['stood']}"
        if t == 'condition_added' and p['condition']['name'] != 'marked' and p['condition'].get('fresh') is not False:
            return f"{self.name(p['target'])} {u['now']} {self.word(p['condition']['name'])}"
        if t == 'foe_left': return f"{self.name(p['target'])} {u[{'flee': 'flees', 'surrender': 'surrenders', 'calm': 'calm'}[p['how']]]}"
        if t == 'foe_endured': return f"{self.name(p['target'])} {u['endured']}"
        if t == 'foe_split': return f"{self.name(p['target'])} {u['splits']}"
        if t == 'drained': return f"{self.name(p['target'])} -{p['amount']} {u['drain_' + p['what']]}"
        if t == 'death_failed': return f"{self.name(p['actor'])}: {u['r_death_save']} - {u['ko']}"
        if t == 'died': return f"{self.name(p['actor'])} {u['dies']}"
        if t == 'clue_found': return self.say(f"{u['clue']}: {self.t('clue.' + p['clue'])}")
        if t == 'outcome':
            text = self.data['i18n'][self.lang].get(f"{'puz' if p['id'] == 'sluice_wheels' else 'ch'}.{p['id']}.{'ok' if p['ok'] else 'ko'}")
            return self.say(text) if text else None
        if t == 'rumor_heard': return self.say(f"{u['heard']} {self.t('rumor.' + p['rumor'])}")
        if t == 'approach_offered': return self.t('enc.' + p['encounter'])
        if t == 'challenge_ended': return u['won_c' if p['ok'] else 'lost_c']
        if t == 'level_up': return f"{u['level']} {p['level']}"
        if t == 'names_progress': return u['name_read']
        if t == 'rested' and p.get('short'): return u['rest_short']
        if t == 'short_rest': return u['breather']
        if t == 'encounter_ended': return u['won' if p['result'] == 'won' else 'lost']
        if t == 'night_started': return u['night']
        if t == 'night_event': return self.say(self.t(p['text']))
        if t == 'ending_reached':
            return u['party_lost'] if p['ending'] == 'lost' else self.t('end.' + p['ending'])

    def label(self, a):
        u, st, k = self.u, self.st, a['type']
        if k == 'visit': return self.t('loc.' + a['place'])
        if k == 'check':
            chk = next(x for x in self.data['locations']['locations'] if x['id'] == st['place'])['check']
            return f"{self.name(a['actor'])} ({chk['skill']} {S.pc(st, a['actor'])['skills'].get(chk['skill'], 0):+})"
        if k == 'react': return u['yes' if a['use'] else 'no']
        if k in ('escape', 'end_turn', 'second_wind', 'leave', 'rest', 'action_surge', 'dash', 'disengage', 'move', 'read_names'): return u[k]
        if k == 'choose':
            cid = a['id']
            if cid == 'fight': return u['fight_opt']
            if cid == 'rumor': return u['rumor']
            if cid.startswith('sluice_wheels:'):
                return f"{u['wheels']} " + ', '.join(self.t('wheel.' + w) for w in cid.split(':')[1].split(','))
            return self.t('ch.' + cid)
        if k == 'attack': return u['shot' if a.get('ranged') else 'attack']
        if k == 'cast': return self.word(a['spell'])
        return u['potion']

    def prompt(self):
        u, st = self.u, self.st
        phase = st['phase']
        if phase == 'explore': return u['where']
        if phase == 'who': return u['who']
        if phase == 'night': return u['night_q']
        if phase in ('approach', 'scene'):
            hint = ''
            if st['place'] == 'dam' and 'wheels_found' in st['flags'] and st['difficulty'] != 'expert' and 'wheels_solved' not in st['flags']:
                hint = self.t('puz.wheels') + ' '
            return hint + u['what']
        if phase == 'reaction':
            p = st['pending']
            return f"{self.name(p['actor'])}: {u['react'].format(total=p['hit_roll'])}"
        if phase == 'roll':
            p = st['pending']
            what = u['r_' + p['kind']].format(ab=self.word(p.get('ability', '')), sk=p.get('skill', ''))
            target = f" → {self.name(p['target'])}" if p.get('target') else ''
            extra = f" ({u['opportunity']})" if p.get('oa') else ''
            return f"{self.name(p['actor'])}: {what}{target}{extra}"
        if st['actor']: return f"{u['turn']} {self.name(st['actor'])}"
        return ''
