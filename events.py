"""
The state of a run (deck, HP, gold, relics) and the Act 1 events that change it.

Every choice goes through decide(run, options), which picks one of the options and
applies it. Card selection (which card to remove, upgrade, transform, ...) is just
another decision with one option per different card in the deck.
"""
import copy
import random
from collections import namedtuple

import ironclad_dict
import relics as relic_data
from EnemyFactory import EnemyFactory, sample_encounter
from GameLogic import GameLogic

# effect(run, decide) changes the run. is_random means it can turn out in different ways.
Option = namedtuple('Option', 'label effect is_random', defaults=(None, False))
LEAVE = Option('Leave')

CURSES = list(ironclad_dict.CURSE_LIBRARY)
REWARD_CARDS = [c for cards in ironclad_dict.CARD_RARITIES.values() for c in cards]
RARITY = {c: rarity for rarity, cards in ironclad_dict.CARD_RARITIES.items() for c in cards}
TYPE_NAMES = {'Attack': ironclad_dict.TYPE_ATTACK, 'Skill': ironclad_dict.TYPE_SKILL,
              'Power': ironclad_dict.TYPE_POWER}

STARTER_DECK = ['Strike_R'] * 5 + ['Defend_R'] * 4 + ['Bash']
STARTING_HP = 80
STARTING_GOLD = 99

# The systems a run can use. Switching one off shows how much it matters.
ALL_FEATURES = frozenset(['events', 'card_selection', 'relics'])


def card_data(card):
    return GameLogic.upgraded_card(card['name'], int(card.get('upgraded', 0)))


def is_type(card, type_name):
    return card_data(card)['type'] == TYPE_NAMES[type_name]


class RunState:
    def __init__(self, features=ALL_FEATURES):
        self.features = features
        self.deck = [{'name': c} for c in STARTER_DECK]
        self.hp = self.max_hp = STARTING_HP
        self.gold = STARTING_GOLD
        self.relics = {'Burning Blood': 0}
        self.floor = 0              # rooms entered so far
        self.fights_won = 0         # only the fights on the path, not those in events
        self.seen_events = []
        self.pending_fight = None   # a fight started by an event, with its rewards
        self.event_progress = 0     # searches so far (Scrap Ooze, Dead Adventurer)
        self.died_to = None

    def copy(self):
        new = copy.copy(self)
        new.deck = list(self.deck)      # cards are never modified in place
        new.relics = dict(self.relics)
        new.seen_events = list(self.seen_events)
        return new

    # -- HP and gold ---------------------------------------------------------

    def heal(self, amount):
        self.hp = min(self.max_hp, self.hp + amount)

    def gain_max_hp(self, amount):
        self.max_hp += amount
        self.hp += amount

    def lose_max_hp(self, amount):
        self.max_hp = max(1, self.max_hp - amount)
        self.hp = min(self.hp, self.max_hp)

    def lose_hp(self, amount):
        if 'Tungsten Rod' in self.relics:
            amount -= 1
        self.hp -= max(0, amount)
        if self.hp <= 0 and self.relics.get('Lizard Tail', 0) > 0:
            self.relics['Lizard Tail'] = 0
            self.hp = self.max_hp // 2

    def gain_gold(self, amount, from_fight=False):
        if from_fight and 'Golden Idol' in self.relics:
            amount += int(amount * 0.25 + 0.5)
        self.gold += amount

    # -- Deck ----------------------------------------------------------------

    def add_card(self, name, upgraded=0):
        if name in CURSES:
            if self.relics.get('Omamori', 0) > 0:
                self.relics['Omamori'] -= 1
                return
            if 'Darkstone Periapt' in self.relics:
                self.gain_max_hp(6)
        card = {'name': name}
        eggs = {'Molten Egg': 'Attack', 'Toxic Egg': 'Skill', 'Frozen Egg': 'Power'}
        if upgraded or any(egg in self.relics and is_type(card, kind) for egg, kind in eggs.items()):
            card['upgraded'] = max(1, upgraded)
        self.deck.append(card)
        if 'Ceramic Fish' in self.relics:
            self.gain_gold(9)

    def remove_card(self, card):
        self.deck.remove(card)
        if card['name'] == 'Parasite':
            self.lose_max_hp(3)

    def upgrade_card(self, card):
        self.deck[self.deck.index(card)] = GameLogic.upgrade(card)

    def transform_card(self, card):
        """Replace a card with a random other one. Curses become other curses."""
        self.remove_card(card)
        pool = CURSES if card['name'] in CURSES else REWARD_CARDS
        self.add_card(random.choice([c for c in pool if c != card['name']]))

    def upgradable(self, type_name=None):
        return [c for c in self.deck if GameLogic.can_upgrade(c)
                and (type_name is None or is_type(c, type_name))]

    def removable(self):
        return [c for c in self.deck if not c.get('innate')]  # bottled cards stay

    def upgrade_random(self, count, type_name=None):
        cards = self.upgradable(type_name)
        for card in random.sample(cards, min(count, len(cards))):
            self.upgrade_card(card)

    def has_curse(self):
        return any(c['name'] in CURSES for c in self.deck)

    # -- Relics --------------------------------------------------------------

    def gain_relic(self, name, decide):
        if name is None:
            return
        self.relics[name] = relic_data.STARTING_COUNTER.get(name, 0)
        self.gain_max_hp({'Strawberry': 7, 'Pear': 10, 'Mango': 14}.get(name, 0))
        if name == 'Old Coin':
            self.gain_gold(300)
        elif name == 'War Paint':
            self.upgrade_random(2, 'Skill')
        elif name == 'Whetstone':
            self.upgrade_random(2, 'Attack')
        elif name.startswith('Bottled'):
            kind = {'Bottled Flame': 'Attack', 'Bottled Lightning': 'Skill', 'Bottled Tornado': 'Power'}[name]
            select_card(self, decide, 'Bottle', [c for c in self.deck if is_type(c, kind)],
                        lambda run, card: run.bottle(card))

    def bottle(self, card):
        self.deck[self.deck.index(card)] = {**card, 'innate': True}

    def roll_relic(self, tier=None, from_event=False):
        """A relic that is new to the player and can do something."""
        exclude = list(relic_data.NOT_FROM_EVENTS) if from_event else []
        for name, kind in (('Bottled Flame', 'Attack'), ('Bottled Lightning', 'Skill'), ('Bottled Tornado', 'Power')):
            if not any(is_type(c, kind) and c['name'] not in ('Strike_R', 'Defend_R') for c in self.deck):
                exclude.append(name)
        return relic_data.roll_relic(self.relics, tier, exclude)

    def gain_random_relic(self, decide):
        self.gain_relic(self.roll_relic(from_event=True), decide)


def select_card(run, decide, verb, cards, effect):
    """
    Let the player choose one of these deck cards, then apply effect(run, card).
    Identical copies are one option. Without card selection the card is random.
    """
    different = [c for i, c in enumerate(cards) if c not in cards[:i]]
    if not different:
        return
    if 'card_selection' not in run.features:
        effect(run, random.choice(cards))
        return
    decide(run, [Option(f"{verb} {c['name']}{'+' if c.get('upgraded') else ''}",
                        lambda run, decide, c=c: effect(run, c), is_random=(verb == 'Transform'))
                 for c in different])


def remove(run, decide):
    select_card(run, decide, 'Remove', run.removable(), RunState.remove_card)


def upgrade(run, decide):
    select_card(run, decide, 'Upgrade', run.upgradable(), RunState.upgrade_card)


def transform(run, decide):
    select_card(run, decide, 'Transform', run.removable(), RunState.transform_card)


# ---------------------------------------------------------------------------
# Events. Each function offers its options until the event is over.
# ---------------------------------------------------------------------------

def big_fish(run, decide):
    def box(run, decide):
        run.gain_random_relic(decide)
        run.add_card('Regret')
    options = [Option('Banana: heal a third', lambda run, d: run.heal(run.max_hp // 3)),
               Option('Donut: 5 max HP', lambda run, d: run.gain_max_hp(5))]
    if 'relics' in run.features:
        options.append(Option('Box: relic and Regret', box, True))
    decide(run, options)


def cleric(run, decide):
    def heal(run, decide):
        run.gold -= 35
        run.heal(int(run.max_hp * 0.25))

    def purify(run, decide):
        run.gold -= 50
        remove(run, decide)
    options = [Option('Pay 35: heal a quarter', heal)]
    if run.gold >= 50:
        options.append(Option('Pay 50: remove a card', purify))
    decide(run, options + [LEAVE])


def golden_idol(run, decide):
    def take(run, decide):
        run.gain_relic('Golden Idol', decide)
        decide(run, [Option('Outrun: Injury', lambda run, d: run.add_card('Injury')),
                     Option('Smash: lose a quarter of max HP as HP', lambda run, d: run.lose_hp(int(run.max_hp * 0.25))),
                     Option('Hide: lose 8% max HP', lambda run, d: run.lose_max_hp(max(1, int(run.max_hp * 0.08))))])
    decide(run, [Option('Take the idol', take), LEAVE])


def wing_statue(run, decide):
    def pray(run, decide):
        run.lose_hp(7)
        if run.hp > 0:
            remove(run, decide)
    options = [Option('Pray: lose 7 HP, remove a card', pray)]
    if any(is_type(c, 'Attack') and card_data(c)['damage'] >= 10 for c in run.deck):
        options.append(Option('Destroy: 50-80 gold', lambda run, d: run.gain_gold(random.randint(50, 80)), True))
    decide(run, options + [LEAVE])


def world_of_goop(run, decide):
    def gather(run, decide):
        run.lose_hp(11)
        run.gain_gold(75)

    def leave_it(run, decide):
        run.gold -= min(run.gold, random.randint(20, 50))
    decide(run, [Option('Gather: 75 gold, lose 11 HP', gather), Option('Leave it: lose 20-50 gold', leave_it, True)])


def ssssserpent(run, decide):
    def agree(run, decide):
        run.gain_gold(175)
        run.add_card('Doubt')
    decide(run, [Option('Agree: 175 gold and Doubt', agree), LEAVE])


def living_wall(run, decide):
    decide(run, [Option('Forget: remove a card', remove, 'card_selection' not in run.features),
                 Option('Change: transform a card', transform, True),
                 Option('Grow: upgrade a card', upgrade, 'card_selection' not in run.features)])


def mushrooms(run, decide):
    def stomp(run, decide):
        run.pending_fight = {'name': 'Mushrooms', 'room': 'normal', 'encounter': None,
                             'gold': random.randint(20, 30),
                             'relic': 'Odd Mushroom' if 'relics' in run.features else None}

    def eat(run, decide):
        run.gain_gold(99)
    decide(run, [Option('Stomp: fight 3 Fungi Beasts', stomp), Option('Take 99 gold', eat)])


def scrap_ooze(run, decide):
    def reach(run, decide):
        run.lose_hp(3)
        if run.hp > 0 and random.randrange(100) >= 74 - 10 * run.event_progress:
            run.gain_random_relic(decide)
            run.event_progress = -1
        else:
            run.event_progress += 1
    while run.hp > 0 and run.event_progress >= 0:
        choice = decide(run, [Option('Reach in: lose 3 HP, maybe a relic', reach, True), LEAVE])
        if choice == 'Leave':
            break


def shining_light(run, decide):
    def enter(run, decide):
        run.lose_hp(int(run.max_hp * 0.2 + 0.5))
        run.upgrade_random(2)
    decide(run, [Option('Enter: lose 20% HP, upgrade 2 random cards', enter, True), LEAVE])


def dead_adventurer(run, decide):
    loot = random.sample(['gold', 'nothing', 'relic'], 3)  # hidden from the player
    elite = sample_encounter('elite')[0]

    def search(run, decide):
        # When planning, the order of the loot is unknown, so it is shuffled again
        order = loot if decide is real_decide else random.sample(loot, 3)
        if random.randrange(100) < 25 + 25 * run.event_progress:
            left = order[run.event_progress:]
            run.pending_fight = {'name': 'Dead Adventurer', 'room': 'elite', 'encounter': elite,
                                 'gold': random.randint(25, 35) + (30 if 'gold' in left else 0),
                                 'relic': run.roll_relic() if 'relic' in left else None}
        elif order[run.event_progress] == 'gold':
            run.gain_gold(30)
        elif order[run.event_progress] == 'relic':
            run.gain_random_relic(decide)
        run.event_progress += 1

    real_decide = decide
    while run.event_progress < 3 and run.pending_fight is None:
        if decide(run, [Option('Search: loot, but maybe an elite', search, True), LEAVE]) == 'Leave':
            break


def golden_shrine(run, decide):
    def desecrate(run, decide):
        run.gain_gold(275)
        run.add_card('Regret')
    decide(run, [Option('Pray: 100 gold', lambda run, d: run.gain_gold(100)),
                 Option('Desecrate: 275 gold and Regret', desecrate), LEAVE])


def transmogrifier(run, decide):
    decide(run, [Option('Transform a card', transform, True), LEAVE])


def purifier(run, decide):
    decide(run, [Option('Remove a card', remove, 'card_selection' not in run.features), LEAVE])


def upgrade_shrine(run, decide):
    decide(run, [Option('Upgrade a card', upgrade, 'card_selection' not in run.features), LEAVE])


def wheel_of_change(run, decide):
    prizes = ['gold', 'heal', 'Decay', 'remove', 'damage'] + (['relic'] if 'relics' in run.features else [])
    prize = random.choice(prizes)
    if prize == 'gold':
        run.gain_gold(100)
    elif prize == 'relic':
        run.gain_random_relic(decide)
    elif prize == 'heal':
        run.heal(run.max_hp)
    elif prize == 'Decay':
        run.add_card('Decay')
    elif prize == 'remove':
        remove(run, decide)
    else:
        run.lose_hp(int(run.max_hp * 0.1))


def ominous_forge(run, decide):
    def rummage(run, decide):
        run.gain_relic('Warped Tongs', decide)
        run.add_card('Pain')
    options = [Option('Forge: upgrade a card', upgrade, 'card_selection' not in run.features)]
    if 'relics' in run.features:
        options.append(Option('Rummage: Warped Tongs and Pain', rummage))
    decide(run, options + [LEAVE])


def bonfire_spirits(run, decide):
    def offer(run, card):
        run.remove_card(card)
        rarity = 'Curse' if card['name'] in CURSES else RARITY.get(card['name'], 'Basic')
        if rarity == 'Curse' and 'relics' in run.features:
            run.gain_relic('Spirit Poop', decide)
        elif rarity == 'Common':
            run.heal(5)
        elif rarity == 'Uncommon':
            run.heal(10)
        elif rarity == 'Rare':
            run.gain_max_hp(10)
            run.heal(run.max_hp)
    select_card(run, decide, 'Offer', run.removable(), offer)


def face_trader(run, decide):
    def touch(run, decide):
        run.lose_hp(max(1, int(run.max_hp * 0.1)))
        run.gain_gold(75)

    def trade(run, decide):
        run.gain_relic(random.choice([f for f in relic_data.FACES if f not in run.relics]), decide)
    options = [Option('Touch: lose 10% HP, 75 gold', touch)]
    if 'relics' in run.features:
        options.append(Option('Trade: a random face', trade, True))
    decide(run, options + [LEAVE])


def divine_fountain(run, decide):
    def drink(run, decide):
        for card in [c for c in run.deck if c['name'] in CURSES]:
            run.remove_card(card)
    decide(run, [Option('Drink: remove all curses', drink), LEAVE])


def we_meet_again(run, decide):
    price = random.randint(50, min(150, run.gold)) if run.gold >= 50 else None
    cards = [c for c in run.removable() if c['name'] in RARITY]
    card = random.choice(cards) if cards else None

    def pay(run, decide):
        run.gold -= price
        run.gain_random_relic(decide)

    def give(run, decide):
        run.remove_card(card)
        run.gain_random_relic(decide)
    options = []
    if price:
        options.append(Option(f'Give {price} gold: relic', pay, True))
    if card:
        options.append(Option(f"Give {card['name']}: relic", give, True))
    decide(run, options + [LEAVE])


# name: (function, condition). The game picks a shrine 25% of the time.
ACT1_EVENTS = {
    'Big Fish': (big_fish, None),
    'The Cleric': (cleric, lambda run: run.gold >= 35),
    'Dead Adventurer': (dead_adventurer, lambda run: run.floor > 6 and 'relics' in run.features),
    'Golden Idol': (golden_idol, lambda run: 'relics' in run.features),
    'Wing Statue': (wing_statue, None),
    'World of Goop': (world_of_goop, None),
    'The Ssssserpent': (ssssserpent, None),
    'Living Wall': (living_wall, None),
    'Mushrooms': (mushrooms, lambda run: run.floor > 6),
    'Scrap Ooze': (scrap_ooze, lambda run: 'relics' in run.features),
    'Shining Light': (shining_light, None),
}
SHRINES = {
    'Golden Shrine': (golden_shrine, None),
    'Transmogrifier': (transmogrifier, None),
    'Purifier': (purifier, None),
    'Upgrade Shrine': (upgrade_shrine, None),
    'Wheel of Change': (wheel_of_change, None),
    'Ominous Forge': (ominous_forge, None),
    'Bonfire Spirits': (bonfire_spirits, None),
    'Face Trader': (face_trader, None),
    'The Divine Fountain': (divine_fountain, RunState.has_curse),
    'We Meet Again': (we_meet_again, lambda run: 'relics' in run.features),
}
ALL_EVENTS = {**ACT1_EVENTS, **SHRINES}

NOT_SIMULATED = {'Match and Keep': 'needs colorless cards', 'Lab': 'potions',
                 'The Woman in Blue': 'potions', 'Note For Yourself': 'needs an earlier run'}


def pick_event(run):
    pools = [SHRINES, ACT1_EVENTS] if random.random() < 0.25 else [ACT1_EVENTS, SHRINES]
    for pool in pools:
        names = [n for n, (_, condition) in pool.items()
                 if n not in run.seen_events and (condition is None or condition(run))]
        if names:
            return random.choice(names)


def play_event(run, decide, name=None):
    """Play one event (random unless named). Returns its name."""
    name = name or pick_event(run)
    run.seen_events.append(name)
    run.event_progress = 0
    if 'Ssserpent Head' in run.relics:
        run.gain_gold(50)
    ALL_EVENTS[name][0](run, decide)
    run.event_progress = 0
    return name


def fight_enemies(pending):
    """The enemies of a fight that an event started."""
    if pending['encounter'] is None:
        return [EnemyFactory.create('Fungi Beast') for _ in range(3)]
    enemies = sample_encounter('elite', only=pending['encounter'])[1]
    for enemy in enemies:
        if enemy.get('asleep'):  # this Lagavulin is already awake
            EnemyFactory.wake_up(enemy)
            enemy['block'] = 0
            EnemyFactory.set_move(enemy, 'Attack')
    return enemies
