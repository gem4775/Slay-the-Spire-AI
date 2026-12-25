"""
Relics that Ironclad can find in Act 1.

In a run (and in the fight state) relics are a dict: {relic name: counter}. The counter
is only used by relics that count something, and it carries over between fights.
What a relic does during a fight is implemented in GameLogic; what it does outside of
fights is implemented in events.RunState.
"""
import random

# name: (tier, does something during fights, what it does)
RELICS = {
    # Starter
    'Burning Blood': ('Starter', False, 'Heal 6 HP after a fight'),

    # Common
    'Akabeko': ('Common', True, 'First attack each fight deals 8 more damage'),
    'Anchor': ('Common', True, 'Start each fight with 10 block'),
    'Art of War': ('Common', True, 'No attacks played: 1 more energy next turn'),
    'Bag of Marbles': ('Common', True, 'Enemies start with 1 Vulnerable'),
    'Bag of Preparation': ('Common', True, 'Draw 2 more cards on turn 1'),
    'Blood Vial': ('Common', False, 'Heal 2 HP at the start of a fight'),
    'Bronze Scales': ('Common', True, 'Deal 3 damage back when attacked'),
    'Centennial Puzzle': ('Common', True, 'Draw 3 cards the first time HP is lost in a fight'),
    'Ceramic Fish': ('Common', False, 'Gain 9 gold when a card is added to the deck'),
    'Happy Flower': ('Common', True, '1 more energy every 3 turns'),
    'Lantern': ('Common', True, '1 more energy on turn 1'),
    'Maw Bank': ('Common', False, 'Gain 12 gold every floor'),
    'Nunchaku': ('Common', True, 'Every 10 attacks: 1 energy'),
    'Oddly Smooth Stone': ('Common', True, 'Start each fight with 1 Dexterity'),
    'Omamori': ('Common', False, 'Negates the next 2 curses'),
    'Orichalcum': ('Common', True, 'End a turn without block: gain 6 block'),
    'Pen Nib': ('Common', True, 'Every 10th attack deals double damage'),
    'Preserved Insect': ('Common', False, 'Elites have 25% less HP'),
    'Red Skull': ('Common', True, '3 Strength while at half HP or less'),
    'Strawberry': ('Common', False, '7 max HP'),
    'The Boot': ('Common', True, 'Unblocked attack damage below 5 becomes 5'),
    'Vajra': ('Common', True, 'Start each fight with 1 Strength'),
    'War Paint': ('Common', False, 'Upgrades 2 random skills'),
    'Whetstone': ('Common', False, 'Upgrades 2 random attacks'),

    # Uncommon
    'Blue Candle': ('Uncommon', True, 'Curses can be played: lose 1 HP and exhaust'),
    'Bottled Flame': ('Uncommon', False, 'A chosen attack is always in the opening hand'),
    'Bottled Lightning': ('Uncommon', False, 'A chosen skill is always in the opening hand'),
    'Bottled Tornado': ('Uncommon', False, 'A chosen power is always in the opening hand'),
    'Darkstone Periapt': ('Uncommon', False, '6 max HP whenever a curse is obtained'),
    'Frozen Egg': ('Uncommon', False, 'Powers are upgraded when added to the deck'),
    'Gremlin Horn': ('Uncommon', True, 'Enemy dies: 1 energy and draw 1 card'),
    'Horn Cleat': ('Uncommon', True, '14 block on turn 2'),
    'Ink Bottle': ('Uncommon', True, 'Every 10 cards played: draw 1 card'),
    'Kunai': ('Uncommon', True, '3 attacks in a turn: 1 Dexterity'),
    'Letter Opener': ('Uncommon', True, '3 skills in a turn: 5 damage to all enemies'),
    'Matryoshka': ('Uncommon', False, 'The next 2 chests hold 2 relics'),
    'Meat on the Bone': ('Uncommon', False, 'Heal 12 HP after a fight ending at half HP or less'),
    'Mercury Hourglass': ('Uncommon', True, '3 damage to all enemies every turn'),
    'Molten Egg': ('Uncommon', False, 'Attacks are upgraded when added to the deck'),
    'Mummified Hand': ('Uncommon', True, 'Power played: a random card in hand is free this turn'),
    'Ornamental Fan': ('Uncommon', True, '3 attacks in a turn: 4 block'),
    'Pantograph': ('Uncommon', False, 'Heal 25 HP at the start of a boss fight'),
    'Paper Phrog': ('Uncommon', True, 'Vulnerable enemies take 75% more damage'),
    'Pear': ('Uncommon', False, '10 max HP'),
    'Question Card': ('Uncommon', False, '1 more card to choose from in rewards'),
    'Self-Forming Clay': ('Uncommon', True, 'HP lost: 3 block next turn'),
    'Shuriken': ('Uncommon', True, '3 attacks in a turn: 1 Strength'),
    'Singing Bowl': ('Uncommon', False, 'Can take 2 max HP instead of a reward card'),
    'Strike Dummy': ('Uncommon', True, 'Strike cards deal 3 more damage'),
    'Sundial': ('Uncommon', True, 'Every 3 reshuffles: 2 energy'),
    'Toxic Egg': ('Uncommon', False, 'Skills are upgraded when added to the deck'),

    # Rare
    'Bird-Faced Urn': ('Rare', True, 'Power played: heal 2 HP'),
    'Calipers': ('Rare', True, 'Lose only 15 block at the start of a turn'),
    "Captain's Wheel": ('Rare', True, '18 block on turn 3'),
    'Champion Belt': ('Rare', True, 'Applying Vulnerable also applies 1 Weak'),
    "Charon's Ashes": ('Rare', True, 'Card exhausted: 3 damage to all enemies'),
    'Dead Branch': ('Rare', True, 'Card exhausted: add a random card to the hand'),
    'Du-Vu Doll': ('Rare', True, '1 Strength per curse in the deck'),
    'Fossilized Helix': ('Rare', True, 'Prevents the first HP loss each fight'),
    'Ginger': ('Rare', True, 'Immune to Weak'),
    'Ice Cream': ('Rare', True, 'Unused energy is kept'),
    'Incense Burner': ('Rare', True, 'Every 6 turns: damage taken becomes 1 for a turn'),
    'Lizard Tail': ('Rare', True, 'Once: heal to half HP instead of dying'),
    'Magic Flower': ('Rare', True, 'Healing in fights is 50% stronger'),
    'Mango': ('Rare', False, '14 max HP'),
    'Old Coin': ('Rare', False, '300 gold'),
    'Pocketwatch': ('Rare', True, '3 or fewer cards played: draw 3 more next turn'),
    'Prayer Wheel': ('Rare', False, 'Normal fights give 2 card rewards'),
    'Stone Calendar': ('Rare', True, '52 damage to all enemies at the end of turn 7'),
    'Thread and Needle': ('Rare', True, 'Start each fight with 4 Plated Armor'),
    'Torii': ('Rare', True, 'Unblocked attack damage of 5 or less becomes 1'),
    'Tungsten Rod': ('Rare', True, 'Lose 1 less HP every time'),
    'Turnip': ('Rare', True, 'Immune to Frail'),
    'Unceasing Top': ('Rare', True, 'Draw a card whenever the hand is empty'),

    # Only from events
    'Golden Idol': ('Event', False, 'Enemies drop 25% more gold'),
    'Odd Mushroom': ('Event', True, 'Vulnerable makes you take 25% more damage, not 50%'),
    'Warped Tongs': ('Event', True, 'Upgrades a random card in hand every turn'),
    'Spirit Poop': ('Event', False, 'Nothing'),
    'Cultist Headpiece': ('Event', False, 'Nothing'),
    'Face of Cleric': ('Event', False, '1 max HP after every fight'),
    'Gremlin Visage': ('Event', True, 'Start each fight with 1 Weak'),
    "N'loth's Hungry Face": ('Event', False, 'The next chest is empty'),
    'Ssserpent Head': ('Event', False, '50 gold when entering an event'),
}

FACES = ['Cultist Headpiece', 'Face of Cleric', 'Gremlin Visage', "N'loth's Hungry Face", 'Ssserpent Head']

# Left out of the relic pools, because what they affect is not simulated
NOT_SIMULATED = {
    'shops': ['Meal Ticket', 'Smiling Mask', 'The Courier'],
    'rest sites': ['Ancient Tea Set', 'Dream Catcher', 'Eternal Feather', 'Girya', 'Peace Pipe',
                   'Regal Pillow', 'Shovel'],
    'potions': ['Potion Belt', 'Toy Ornithopter', 'White Beast Statue'],
    'the map': ['Juzu Bracelet', 'Tiny Chest', 'Wing Boots'],
    'discarding an opening hand': ['Gambling Chip'],
}

RELIC_NAMES = list(RELICS)
COMBAT_RELICS = [name for name, (_, in_fights, _) in RELICS.items() if in_fights]

# Relics that count towards something during fights, and what they count to
COUNTERS = {'Happy Flower': 3, 'Nunchaku': 10, 'Pen Nib': 10, 'Ink Bottle': 10, 'Sundial': 3,
            'Incense Burner': 6}

# Charges a relic starts with
STARTING_COUNTER = {'Lizard Tail': 1, 'Omamori': 2, 'Matryoshka': 2, "N'loth's Hungry Face": 1}

# Obtaining these opens a card choice or upgrades cards, so events never give them
NOT_FROM_EVENTS = ('Bottled Flame', 'Bottled Lightning', 'Bottled Tornado', 'Whetstone')

# (chance, chance of gold, amount of gold, common %, uncommon %) - the rest is rare
CHESTS = {'Small': (50, 50, 25, 75, 25), 'Medium': (33, 35, 50, 35, 50), 'Large': (17, 50, 75, 0, 75)}


def tier_pool(tier):
    return [name for name, (t, _, _) in RELICS.items() if t == tier]


def roll_tier(common=50, uncommon=33):
    roll = random.randrange(100)
    return 'Common' if roll < common else 'Uncommon' if roll < common + uncommon else 'Rare'


def roll_relic(owned, tier=None, exclude=()):
    """A random relic the player does not have yet, or None if every one is taken."""
    tier = tier or roll_tier()
    order = ['Common', 'Uncommon', 'Rare']
    for t in order[order.index(tier):] + order[:order.index(tier)]:
        pool = [r for r in tier_pool(t) if r not in owned and r not in exclude]
        if pool:
            return random.choice(pool)
    return None
