"""Incantesimi di 1o livello e trucchetti (SRD 5.2.1). gittate in caselle."""
SPELLS = {
    'sacred_flame':  {'level': 0, 'range': 12, 'target': 'foe', 'save': 'dex', 'dmg': '1d8', 'type': 'radiant'},
    'fire_bolt':     {'level': 0, 'range': 24, 'target': 'foe', 'attack': True, 'dmg': '1d10', 'type': 'fire'},
    'guiding_bolt':  {'level': 1, 'range': 24, 'target': 'foe', 'attack': True, 'dmg': '4d6', 'type': 'radiant', 'mark': True},
    'magic_missile': {'level': 1, 'range': 24, 'target': 'foe', 'darts': 3, 'dmg': '1d4+1', 'type': 'force'},
    'burning_hands': {'level': 1, 'range': 3, 'target': 'foe', 'cone': 3, 'save': 'dex', 'half': True, 'dmg': '3d6', 'type': 'fire'},
    'sleep':         {'level': 1, 'range': 12, 'target': 'foe', 'save': 'wis', 'condition': 'incapacitated', 'radius': 1, 'concentration': True},
    'cure_wounds':   {'level': 1, 'range': 1, 'target': 'ally', 'heal': '2d8'},
    'healing_word':  {'level': 1, 'range': 12, 'target': 'ally', 'heal': '2d4', 'bonus': True},
    'bless':         {'level': 1, 'range': 6, 'target': 'party', 'concentration': True, 'targets': 3},
    'shield':        {'level': 1, 'target': 'self', 'reaction': True},
}
