import random


# ---------------------------------------------------------------------------
# Move definitions
# A move is a plain dict describing one action an enemy can take. It is merged
# onto the monster as its current intent, so intent keys must never share a name
# with a monster status (vulnerable, enrage, block, ...) or they would overwrite it.
# ---------------------------------------------------------------------------

EMPTY_INTENT = {
    'intent': 'OTHER',
    'intentDamage': 0,
    'intentHits': 0,
    # Effects on the enemy itself
    'block_gain': 0,
    'strength_gain': 0,
    'ritual_gain': 0,
    'enrage_gain': 0,
    'sharp_hide_gain': 0,
    'ends_defensive_mode': 0,
    'ally_block': 0,            # block for a random other enemy (itself if alone)
    'splits': 0,
    'escapes': 0,
    # Effects on the player
    'applies_vulnerable': 0,
    'applies_weak': 0,
    'applies_frail': 0,
    'applies_entangled': 0,
    'lowers_strength': 0,
    'lowers_dexterity': 0,
    # Status cards shuffled into the player's discard pile
    'adds_slimed': 0,
    'adds_dazed': 0,
    'adds_burn': 0,
    'upgrades_burns': 0,
}


def attack(damage, hits=1, **effects):
    """An attack. Strength is added automatically when the move is chosen."""
    return {**EMPTY_INTENT, 'intent': 'ATTACK', 'intentDamage': damage, 'intentHits': hits, **effects}


def buff(**effects):
    """Any move that does not attack (buffs, debuffs, sleeping, ...)."""
    return {**EMPTY_INTENT, **effects}


# ---------------------------------------------------------------------------
# Move pickers: each takes the enemy and returns the name of its next move.
# e['history'] holds the names of the moves it already used, oldest first.
# ---------------------------------------------------------------------------

def used_last(e, move, times=1):
    """True if the enemy's last `times` moves were all this move."""
    return e['history'][-times:] == [move] * times


def chance(probability):
    return random.random() < probability


def cycle(first, *loop):
    """Fixed order: the `first` moves once, then `loop` forever."""
    def pick(e):
        turn = len(e['history'])
        return first[turn] if turn < len(first) else loop[(turn - len(first)) % len(loop)]
    return pick


def pick_jaw_worm(e):
    if not e['history']:
        return 'Chomp'
    roll = random.randrange(100)
    if roll < 25:
        if used_last(e, 'Chomp'):
            return 'Bellow' if chance(0.5625) else 'Thrash'
        return 'Chomp'
    if roll < 55:
        if used_last(e, 'Thrash', 2):
            return 'Chomp' if chance(0.357) else 'Bellow'
        return 'Thrash'
    if used_last(e, 'Bellow'):
        return 'Chomp' if chance(0.416) else 'Thrash'
    return 'Bellow'


def pick_louse(other):
    def pick(e):
        if random.randrange(100) < 25:
            return 'Bite' if used_last(e, other, 2) else other
        return other if used_last(e, 'Bite', 2) else 'Bite'
    return pick


def pick_fungi_beast(e):
    if random.randrange(100) < 60:
        return 'Grow' if used_last(e, 'Bite', 2) else 'Bite'
    return 'Bite' if used_last(e, 'Grow') else 'Grow'


def pick_acid_slime(e):
    roll = random.randrange(100)
    if roll < 30:
        if used_last(e, 'Corrosive Spit', 2):
            return 'Tackle' if chance(0.5) else 'Lick'
        return 'Corrosive Spit'
    if roll < 70:
        if used_last(e, 'Tackle'):
            return 'Corrosive Spit' if chance(0.4) else 'Lick'
        return 'Tackle'
    if used_last(e, 'Lick', 2):
        return 'Corrosive Spit' if chance(0.4) else 'Tackle'
    return 'Lick'


def pick_acid_slime_small(e):
    if not e['history']:
        return random.choice(['Lick', 'Tackle'])
    return 'Tackle' if used_last(e, 'Lick') else 'Lick'


def pick_spike_slime(e):
    if random.randrange(100) < 30:
        return 'Lick' if used_last(e, 'Flame Tackle', 2) else 'Flame Tackle'
    return 'Flame Tackle' if used_last(e, 'Lick', 2) else 'Lick'


def pick_blue_slaver(e):
    if random.randrange(100) >= 40 and not used_last(e, 'Stab', 2):
        return 'Stab'
    return 'Stab' if used_last(e, 'Rake', 2) else 'Rake'


def pick_red_slaver(e):
    if not e['history']:
        return 'Stab'
    roll = random.randrange(100)
    entangled_before = 'Entangle' in e['history']
    if roll >= 75 and not entangled_before:
        return 'Entangle'
    if roll >= 50 and entangled_before and not used_last(e, 'Stab', 2):
        return 'Stab'
    return 'Stab' if used_last(e, 'Scrape', 2) else 'Scrape'


def pick_looter(e):
    turn = len(e['history'])
    if turn < 2:
        return 'Mug'
    if turn == 2:
        return 'Smoke Bomb' if chance(0.5) else 'Lunge'
    return 'Escape' if used_last(e, 'Smoke Bomb') else 'Smoke Bomb'


def pick_shield_gremlin(e):
    return 'Shield Bash' if e.get('alone') else 'Protect'


def pick_nob(e):
    if not e['history']:
        return 'Bellow'
    if random.randrange(100) < 33 or used_last(e, 'Bull Rush', 2):
        return 'Skull Bash'
    return 'Bull Rush'


def pick_lagavulin(e):
    if e['asleep']:
        if len(e['history']) < 3:
            return 'Sleep'
        EnemyFactory.wake_up(e)
    return 'Siphon Soul' if used_last(e, 'Attack', 2) else 'Attack'


GUARDIAN_ORDER = {
    'Charging Up': 'Fierce Bash',
    'Fierce Bash': 'Vent Steam',
    'Vent Steam': 'Whirlwind',
    'Whirlwind': 'Charging Up',
    'Defensive Mode': 'Roll Attack',
    'Roll Attack': 'Twin Slam',
    'Twin Slam': 'Whirlwind',
}


# ---------------------------------------------------------------------------
# Enemy registry (Act 1, Ascension 0)
#
# 'hp'    : int or (min, max) tuple
# 'stats' : optional function returning extra fields for a new monster
# 'moves' : name -> move dict, or a function of the enemy returning one
# 'pick'  : function of the enemy returning the name of its next move
#
# Statuses with special rules (see GameLogic):
#   curl         block gained the first time it is attacked
#   angry        strength gained each time an attack damages it
#   spore_cloud  Vulnerable applied to the player when it dies
#   artifact     debuffs it ignores
#   metallicize  block gained at the end of each of its turns
#   asleep       wakes up (stunned for a turn) when it loses HP
#   mode_shift   HP it can lose before switching to Defensive Mode
#   sharp_hide   damage to the player for each Attack played
#   split_into   names it turns into once at half HP or less
# ---------------------------------------------------------------------------

def louse_stats():
    return {'curl': random.randint(3, 7), 'bite_damage': random.randint(5, 7)}


ENEMY_REGISTRY = {
    # -- Normal enemies --
    'Jaw Worm': {
        'hp': (40, 44),
        'moves': {
            'Chomp': attack(11),
            'Thrash': attack(7, block_gain=5),
            'Bellow': buff(strength_gain=3, block_gain=6),
        },
        'pick': pick_jaw_worm,
    },
    'Cultist': {
        'hp': (48, 54),
        'moves': {'Incantation': buff(ritual_gain=3), 'Dark Strike': attack(6)},
        'pick': cycle(['Incantation'], 'Dark Strike'),
    },
    'Red Louse': {
        'hp': (10, 15),
        'stats': louse_stats,
        'moves': {'Bite': lambda e: attack(e['bite_damage']), 'Grow': buff(strength_gain=3)},
        'pick': pick_louse('Grow'),
    },
    'Green Louse': {
        'hp': (11, 17),
        'stats': louse_stats,
        'moves': {'Bite': lambda e: attack(e['bite_damage']), 'Spit Web': buff(applies_weak=2)},
        'pick': pick_louse('Spit Web'),
    },
    'Fungi Beast': {
        'hp': (22, 28),
        'stats': lambda: {'spore_cloud': 2},
        'moves': {'Bite': attack(6), 'Grow': buff(strength_gain=3)},
        'pick': pick_fungi_beast,
    },
    'Acid Slime (S)': {
        'hp': (8, 12),
        'moves': {'Lick': buff(applies_weak=1), 'Tackle': attack(3)},
        'pick': pick_acid_slime_small,
    },
    'Acid Slime (M)': {
        'hp': (28, 32),
        'moves': {
            'Corrosive Spit': attack(7, adds_slimed=1),
            'Lick': buff(applies_weak=1),
            'Tackle': attack(10),
        },
        'pick': pick_acid_slime,
    },
    'Acid Slime (L)': {
        'hp': (65, 69),
        'stats': lambda: {'split_into': ['Acid Slime (M)', 'Acid Slime (M)']},
        'moves': {
            'Corrosive Spit': attack(11, adds_slimed=2),
            'Lick': buff(applies_weak=2),
            'Tackle': attack(16),
            'Split': buff(splits=1),
        },
        'pick': pick_acid_slime,
    },
    'Spike Slime (S)': {
        'hp': (10, 14),
        'moves': {'Tackle': attack(5)},
        'pick': cycle([], 'Tackle'),
    },
    'Spike Slime (M)': {
        'hp': (28, 32),
        'moves': {'Flame Tackle': attack(8, adds_slimed=1), 'Lick': buff(applies_frail=1)},
        'pick': pick_spike_slime,
    },
    'Spike Slime (L)': {
        'hp': (64, 70),
        'stats': lambda: {'split_into': ['Spike Slime (M)', 'Spike Slime (M)']},
        'moves': {
            'Flame Tackle': attack(16, adds_slimed=2),
            'Lick': buff(applies_frail=2),
            'Split': buff(splits=1),
        },
        'pick': pick_spike_slime,
    },
    'Blue Slaver': {
        'hp': (46, 50),
        'moves': {'Stab': attack(12), 'Rake': attack(7, applies_weak=1)},
        'pick': pick_blue_slaver,
    },
    'Red Slaver': {
        'hp': (46, 50),
        'moves': {
            'Stab': attack(13),
            'Scrape': attack(8, applies_vulnerable=1),
            'Entangle': buff(applies_entangled=1),
        },
        'pick': pick_red_slaver,
    },
    'Looter': {
        'hp': (44, 48),
        'stats': lambda: {'thievery': 15},      # gold stolen with every attack
        'moves': {
            'Mug': attack(10),
            'Lunge': attack(12),
            'Smoke Bomb': buff(block_gain=6),
            'Escape': buff(escapes=1),
        },
        'pick': pick_looter,
    },
    'Fat Gremlin': {
        'hp': (13, 17),
        'moves': {'Smash': attack(4, applies_weak=1)},
        'pick': cycle([], 'Smash'),
    },
    'Mad Gremlin': {
        'hp': (20, 24),
        'stats': lambda: {'angry': 1},
        'moves': {'Scratch': attack(4)},
        'pick': cycle([], 'Scratch'),
    },
    'Sneaky Gremlin': {
        'hp': (10, 14),
        'moves': {'Puncture': attack(9)},
        'pick': cycle([], 'Puncture'),
    },
    'Shield Gremlin': {
        'hp': (12, 15),
        'moves': {'Protect': buff(ally_block=7), 'Shield Bash': attack(6)},
        'pick': pick_shield_gremlin,
    },
    'Gremlin Wizard': {
        'hp': (21, 25),
        'moves': {'Charging': buff(), 'Ultimate Blast': attack(25)},
        'pick': cycle(['Charging', 'Charging', 'Ultimate Blast'],
                      'Charging', 'Charging', 'Charging', 'Ultimate Blast'),
    },

    # -- Elites --
    'Gremlin Nob': {
        'hp': (82, 86),
        'moves': {
            'Bellow': buff(enrage_gain=2),
            'Bull Rush': attack(14),
            'Skull Bash': attack(6, applies_vulnerable=2),
        },
        'pick': pick_nob,
    },
    'Lagavulin': {
        'hp': (109, 111),
        'stats': lambda: {'asleep': 1, 'metallicize': 8, 'block': 8},
        'moves': {
            'Sleep': buff(),
            'Stunned': buff(),
            'Attack': attack(18),
            'Siphon Soul': buff(lowers_strength=1, lowers_dexterity=1),
        },
        'pick': pick_lagavulin,
    },
    'Sentry': {
        'hp': (38, 42),
        'stats': lambda: {'artifact': 1},
        'moves': {'Bolt': buff(adds_dazed=2), 'Beam': attack(9)},
        'pick': lambda e: 'Beam' if used_last(e, 'Bolt') else 'Bolt',
    },

    # -- Bosses --
    'Slime Boss': {
        'hp': 140,
        'stats': lambda: {'split_into': ['Spike Slime (L)', 'Acid Slime (L)']},
        'moves': {
            'Goop Spray': buff(adds_slimed=3),
            'Preparing': buff(),
            'Slam': attack(35),
            'Split': buff(splits=1),
        },
        'pick': cycle([], 'Goop Spray', 'Preparing', 'Slam'),
    },
    'The Guardian': {
        'hp': 240,
        'stats': lambda: {'mode_shift': 30, 'mode_shift_next': 40},
        'moves': {
            'Charging Up': buff(block_gain=9),
            'Fierce Bash': attack(32),
            'Vent Steam': buff(applies_weak=2, applies_vulnerable=2),
            'Whirlwind': attack(5, hits=4),
            'Defensive Mode': buff(sharp_hide_gain=3),
            'Roll Attack': attack(9),
            'Twin Slam': attack(8, hits=2, ends_defensive_mode=1),
        },
        'pick': lambda e: GUARDIAN_ORDER[e['history'][-1]] if e['history'] else 'Charging Up',
    },
    'Hexaghost': {
        'hp': 250,
        'moves': {
            'Activate': buff(),
            'Divider': lambda e: attack(e['divider_damage'], hits=6),
            'Sear': attack(6, adds_burn=1),
            'Tackle': attack(5, hits=2),
            'Inflame': buff(block_gain=12, strength_gain=2),
            'Inferno': attack(2, hits=6, adds_burn=3, upgrades_burns=1),
        },
        'pick': cycle(['Activate', 'Divider'],
                      'Sear', 'Tackle', 'Sear', 'Inflame', 'Tackle', 'Sear', 'Inferno'),
    },
}

# Fixed order, used to tell the network which enemy is in each slot
ENEMY_NAMES = list(ENEMY_REGISTRY)


# ---------------------------------------------------------------------------
# EnemyFactory
# ---------------------------------------------------------------------------

class EnemyFactory:

    # -- Base constructors ---------------------------------------------------

    @staticmethod
    def empty_intent():
        return dict(EMPTY_INTENT)

    @staticmethod
    def empty_monster():
        return {
            'name': 'ERR',
            'hp': 0,
            'max_hp': 0,
            'strength': 0,
            'block': 0,
            'vulnerable': 0,
            'is_vulnerable': 0,
            'weak': 0,
            'is_weak': 0,
            'ritual': 0,
            'curl': 0,
            'enrage': 0,
            'angry': 0,
            'spore_cloud': 0,
            'artifact': 0,
            'metallicize': 0,
            'asleep': 0,
            'mode_shift': 0,
            'sharp_hide': 0,
            'history': [],
        }

    @staticmethod
    def dummy_monster():
        monster = EnemyFactory.empty_monster()
        monster.update(EnemyFactory.empty_intent())
        return monster

    # -- Generic create / update --------------------------------------------

    @staticmethod
    def create(name: str, hp=None, first_move=None) -> dict:
        """
        Create any registered enemy by name. 'Louse' picks a random colour.
        hp is given for slimes created by a split; first_move overrides the opening move.
        """
        if name == 'Louse':
            name = random.choice(['Red Louse', 'Green Louse'])
        profile = ENEMY_REGISTRY[name]

        monster = EnemyFactory.dummy_monster()
        monster['name'] = name
        if hp is None:
            hp = profile['hp']
            if isinstance(hp, tuple):
                hp = random.randint(*hp)
        monster['hp'] = hp
        monster['max_hp'] = hp
        monster['thievery'] = 0
        if 'stats' in profile:
            monster.update(profile['stats']())

        EnemyFactory.set_move(monster, first_move or profile['pick'](monster))
        return monster

    @staticmethod
    def set_move(enemy: dict, move_name: str):
        """Make this the enemy's current intent."""
        move = ENEMY_REGISTRY[enemy['name']]['moves'][move_name]
        enemy.update(move(enemy) if callable(move) else move)
        enemy['history'] = enemy['history'] + [move_name]
        enemy['base_damage'] = enemy['intentDamage']
        EnemyFactory.refresh_intent_damage(enemy, enemy['strength'])

    @staticmethod
    def update_intent(enemy: dict):
        """Advance an enemy to its next intent. Works for any registered enemy."""
        forced = enemy.pop('forced_move', None)
        EnemyFactory.set_move(enemy, forced or ENEMY_REGISTRY[enemy['name']]['pick'](enemy))

    @staticmethod
    def interrupt(enemy: dict, move_name: str):
        """Replace the current intent, or the next one if the enemy is mid-turn."""
        if enemy.get('acting'):
            enemy['forced_move'] = move_name
        else:
            EnemyFactory.set_move(enemy, move_name)

    @staticmethod
    def wake_up(enemy: dict):
        enemy['asleep'] = 0
        enemy['metallicize'] = 0

    @staticmethod
    def refresh_intent_damage(enemy: dict, strength_change=0):
        """Recalculate the current attack after the enemy's strength or weak changes."""
        if enemy.get('intent') != 'ATTACK':
            return
        base = enemy.get('base_damage', enemy.get('intentDamage', 0)) + strength_change
        enemy['base_damage'] = base
        multiplier = .75 if enemy.get('weak', 0) > 0 else 1
        enemy['intentDamage'] = max(0, int(base * multiplier))

    # -- Test helpers ---------------------------------------------------------

    @staticmethod
    def test_monster(hp=20, max_hp=20, intent='ATTACK', damage=8,
                     strength=0, block=0, name='TestEnemy'):
        """Generic test monster with fully specified state."""
        m = EnemyFactory.empty_monster()
        m.update(EnemyFactory.empty_intent())
        m['name'] = name
        m['hp'] = hp
        m['max_hp'] = max_hp
        m['strength'] = strength
        m['block'] = block
        m['intent'] = intent
        m['intentDamage'] = damage if intent == 'ATTACK' else 0
        m['base_damage'] = m['intentDamage']
        m['intentHits'] = 1 if intent == 'ATTACK' else 0
        return m

    @staticmethod
    def test_attacker(hp=20, damage=8, strength=0):
        """Enemy that is about to attack."""
        return EnemyFactory.test_monster(hp=hp, max_hp=hp, intent='ATTACK',
                                         damage=damage, strength=strength,
                                         name='TestAttacker')

    @staticmethod
    def test_buffer(hp=20, strength_gain=3):
        """Enemy with OTHER intent (buffing, not attacking)."""
        m = EnemyFactory.test_monster(hp=hp, max_hp=hp, intent='OTHER',
                                      damage=0, name='TestBuffer')
        m['strength_gain'] = strength_gain
        return m

    @staticmethod
    def test_dying(hp=3, damage=8):
        """Low-HP enemy that is about to attack — should be finished off."""
        return EnemyFactory.test_monster(hp=hp, max_hp=20, intent='ATTACK',
                                         damage=damage, name='TestDying')
    # -- Convenience shorthands (keep old call sites working) ----------------

    @staticmethod
    def create_jaw_worm():
        return EnemyFactory.create('Jaw Worm')

    @staticmethod
    def create_cultist():
        return EnemyFactory.create('Cultist')

    @staticmethod
    def update_jaw_worm_intent(enemy):
        EnemyFactory.update_intent(enemy)

    @staticmethod
    def update_cultist_intent(enemy):
        EnemyFactory.update_intent(enemy)


# ---------------------------------------------------------------------------
# Act 1 encounters: pool -> list of (weight, name, function returning the enemies)
# The first three fights of a run use the easy pool, later ones the hard pool.
# ---------------------------------------------------------------------------

def _create(*names):
    return lambda: [EnemyFactory.create(n) for n in names]


def _one_of(*groups):
    return lambda: [EnemyFactory.create(n) for n in random.choice(groups)]


def _gremlin_gang():
    gang = ['Fat Gremlin'] * 2 + ['Sneaky Gremlin'] * 2 + ['Mad Gremlin'] * 2 + ['Shield Gremlin', 'Gremlin Wizard']
    return [EnemyFactory.create(n) for n in random.sample(gang, 4)]


def _weak_wildlife():
    return random.choice(['Louse', random.choice(['Acid Slime (M)', 'Spike Slime (M)'])])


def _thugs():
    second = random.choice([random.choice(['Blue Slaver', 'Red Slaver']), 'Cultist', 'Looter'])
    return [EnemyFactory.create(_weak_wildlife()), EnemyFactory.create(second)]


def _wildlife():
    return [EnemyFactory.create(random.choice(['Fungi Beast', 'Jaw Worm'])), EnemyFactory.create(_weak_wildlife())]


def _sentries():
    return [EnemyFactory.create('Sentry', first_move=m) for m in ('Bolt', 'Beam', 'Bolt')]


ENCOUNTER_POOLS = {
    'easy': [
        (2, 'Cultist', _create('Cultist')),
        (2, 'Jaw Worm', _create('Jaw Worm')),
        (2, '2 Louses', _create('Louse', 'Louse')),
        (2, 'Small Slimes', _one_of(('Spike Slime (M)', 'Acid Slime (S)'), ('Acid Slime (M)', 'Spike Slime (S)'))),
    ],
    'hard': [
        (1, 'Gremlin Gang', _gremlin_gang),
        (2, 'Large Slime', _one_of(('Spike Slime (L)',), ('Acid Slime (L)',))),
        (1, 'Swarm of Slimes', _create(*['Spike Slime (S)'] * 3, *['Acid Slime (S)'] * 2)),
        (2, 'Blue Slaver', _create('Blue Slaver')),
        (1, 'Red Slaver', _create('Red Slaver')),
        (2, '3 Louses', _create('Louse', 'Louse', 'Louse')),
        (2, '2 Fungi Beasts', _create('Fungi Beast', 'Fungi Beast')),
        (1.5, 'Exordium Thugs', _thugs),
        (1.5, 'Exordium Wildlife', _wildlife),
        (2, 'Looter', _create('Looter')),
    ],
    'elite': [
        (1, 'Gremlin Nob', _create('Gremlin Nob')),
        (1, 'Lagavulin', _create('Lagavulin')),
        (1, '3 Sentries', _sentries),
    ],
    'boss': [
        (1, 'Slime Boss', _create('Slime Boss')),
        (1, 'The Guardian', _create('The Guardian')),
        (1, 'Hexaghost', _create('Hexaghost')),
    ],
}


def sample_encounter(pool, exclude=(), only=None):
    """Random encounter from a pool, skipping recently fought ones. Returns (name, enemies)."""
    options = [x for x in ENCOUNTER_POOLS[pool] if x[1] not in exclude and only in (None, x[1])]
    _, name, make = random.choices(options, weights=[x[0] for x in options], k=1)[0]
    return name, make()
