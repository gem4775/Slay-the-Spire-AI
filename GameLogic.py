import json
import os
import random
import ironclad_dict
import numpy as np
import copy
from functools import lru_cache
from EnemyFactory import EnemyFactory, ENEMY_NAMES
from relics import COMBAT_RELICS, COUNTERS

SAVE_DIR = "received_json"

MAX_HAND_SIZE = 10
STARTING_MAX_HP = 80
MAX_STACK = 999  # the game caps block and strength here

# Special effects that stay on the player for the rest of combat once played
POWER_EFFECTS = [
    "start_turn_strength",
    "start_turn_energy",
    "strength_on_card_hp_loss",
    "start_turn_self_damage",
    "start_turn_draw",
    "end_turn_block",
    "end_turn_self_damage",
    "end_turn_damage_all",
    "draw_on_exhaust",
    "draw_on_status",
    "block_on_exhaust",
    "damage_all_on_status_or_curse",
    "random_damage_on_block",
    "keep_block",
    "skills_free_and_exhaust",
]

# Special effects that only last for the current turn
TURN_EFFECTS = [
    "block_on_attack",
    "damage_when_attacked",
    "copy_next_attack",
    "no_more_draw",
]

# Special effects where the player picks a card, and the pile they pick from.
# While a choice is waiting, the options replace the hand in the encoded state and
# are picked with the same actions as untargeted cards (10 * max_enemies + slot).
CHOICE_PILES = {
    "upgrade_in_hand": "hand",
    "selective_exhaust": "hand",
    "hand_to_draw_top": "hand",
    "copy_attack_or_power": "hand",
    "discard_to_draw_top": "discard_pile",
    "return_from_exhaust": "exhaust_pile",
}

class GameLogic:
    @staticmethod
    def vectorize_state(filename):
        path = os.path.join(SAVE_DIR, filename)

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        player_hp = data.get("player_hp", 0)
        block = data.get("block", 0)
        energy = data.get("energy", 0)

        raw_hand = data.get("hand", [])
        hand = [
            {
                "name": card.get("id"),
                "upgraded": card.get("upgraded", False)
            }
            for card in raw_hand
        ]

        enemies = data.get("enemies", [])
        for i in range(len(enemies)):
            enemies[i].update({'pos': i})
        draw_pile = data.get("draw_pile", [])
        vector = {
            "player_hp": player_hp,
            "block": block,
            "energy": energy,
            "hand": hand,
            "draw_pile": draw_pile
        }

        return vector, enemies

    @staticmethod
    def vectorize_card(cardName):
        library = ironclad_dict.CARD_LIBRARY
        if cardName not in library:
            library = ironclad_dict.STATUS_LIBRARY
        if cardName not in library:
            library = ironclad_dict.CURSE_LIBRARY
        delta = copy.deepcopy(library[cardName])
        return delta

    @staticmethod
    @lru_cache(maxsize=None)
    def upgraded_card(card_name, level):
        """Card data after upgrades. Cached and shared, so callers must not modify it."""
        data = GameLogic.vectorize_card(card_name)
        upgrade = ironclad_dict.UPGRADES.get(card_name)
        if upgrade is None:
            return data
        if not data['special'].get('unlimited_upgrades'):
            level = min(level, 1)
        for i in range(level):
            for field, change in upgrade.items():
                if field == 'special':
                    for effect, value in change.items():
                        if isinstance(value, bool):
                            data['special'][effect] = value
                        else:
                            data['special'][effect] = data['special'].get(effect, 0) + value
                else:
                    data[field] += change
            data['damage'] += i if data['special'].get('unlimited_upgrades') else 0  # +4, +5, +6...
        return data

    @staticmethod
    def resolve_card(card, state, in_hand=True, in_pile=True, x_energy=None):
        """
        Card data as it would play right now: upgrades, cost changes, and damage or
        hits that depend on the state. in_pile=False means the card is mid-play and
        not in any pile. x_energy overrides the energy an X-cost card uses.
        """
        data = dict(GameLogic.upgraded_card(card['name'], int(card.get('upgraded', 0))))
        data['card'] = card
        special = data['special']
        energy = state.get('energy', 0)

        if data['block'] > 0:
            data['block'] = GameLogic.card_block(state, data['block'])
        data['damage'] += card.get('bonus_damage', 0)
        if special.get('damage_equals_block'):
            data['damage'] = state.get('block', 0)
        if special.get('scales_with_strikes'):
            strikes = sum('Strike' in c['name']
                          for pile in ('hand', 'draw_pile', 'discard_pile')
                          for c in state.get(pile, []))
            data['damage'] += special['scales_with_strikes'] * (strikes + (0 if in_pile else 1))
        if special.get('hits_per_exhaust'):
            data['attack_num'] = max(0, len(state.get('hand', [])) - (1 if in_hand else 0))

        if data['type'] == ironclad_dict.TYPE_ATTACK:
            data['damage'] += state.get('vigor', 0)
            if 'Strike' in card['name'] and 'Strike Dummy' in state.get('relics', ()):
                data['damage'] += 3

        if special.get('x_cost'):
            data['cost'] = energy
            data['attack_num'] = energy if x_energy is None else x_energy
        else:
            if special.get('cost_less_per_hp_loss'):
                data['cost'] = max(0, data['cost'] - state.get('hp_losses', 0))
            skills_free = state.get('powers', {}).get('skills_free_and_exhaust')
            if card.get('free_this_turn') or (skills_free and data['type'] == ironclad_dict.TYPE_SKILL):
                data['cost'] = 0
        return data

    @staticmethod
    def new_state(vector):
        """
        Independent copy of a state vector with every combat field filled in.
        Cards are never modified in place, so copying the lists is enough.
        """
        return {
            'player_hp': vector['player_hp'],
            'max_hp': vector.get('max_hp', STARTING_MAX_HP),
            'block': vector['block'],
            'energy': vector['energy'],
            'strength': vector.get('strength', 0),
            'temp_strength': vector.get('temp_strength', 0),
            'dexterity': vector.get('dexterity', 0),
            'vulnerable': vector.get('vulnerable', 0),
            'weak': vector.get('weak', 0),
            'frail': vector.get('frail', 0),
            'entangled': vector.get('entangled', 0),        # no Attacks this turn
            'hp_losses': vector.get('hp_losses', 0),        # times HP was lost this combat
            'powers': dict(vector.get('powers', {})),       # last the whole combat
            'this_turn': dict(vector.get('this_turn', {})), # expire after the turn
            'hand': list(vector.get('hand', [])),
            'draw_pile': list(vector.get('draw_pile', [])),
            'discard_pile': list(vector.get('discard_pile', [])),
            'exhaust_pile': list(vector.get('exhaust_pile', [])),
            'queue': list(vector.get('queue', [])),         # choices and plays still to resolve
            'owed_draws': vector.get('owed_draws', 0),      # draws paid after the card or enemy turn
            # Relics, and the effects they give
            'relics': dict(vector.get('relics', {})),       # relic name: counter
            'turn': vector.get('turn', 1),
            'puzzle_used': vector.get('puzzle_used', 0),    # Centennial Puzzle already triggered
            'skull_active': vector.get('skull_active', 0),  # Red Skull's strength is on
            'vigor': vector.get('vigor', 0),                # extra damage for the next attack
            'thorns': vector.get('thorns', 0),              # damage dealt back to attackers
            'plated_armor': vector.get('plated_armor', 0),  # block every turn, wears off when hit
            'buffer': vector.get('buffer', 0),              # HP losses that will be prevented
            'intangible': vector.get('intangible', 0),      # turns in which all damage is 1
            'next_turn_block': vector.get('next_turn_block', 0),
            'tail_used': vector.get('tail_used', 0),        # Lizard Tail saved the player
            'gold_stolen': vector.get('gold_stolen', 0),    # by a Looter that got away
        }

    # -- Relics --------------------------------------------------------------

    @staticmethod
    def relic_counter(state, name):
        """Count one more for a relic. True each time it reaches its target."""
        if name not in state['relics']:
            return False
        state['relics'][name] += 1
        if state['relics'][name] >= COUNTERS[name]:
            state['relics'][name] = 0
            return True
        return False

    @staticmethod
    def start_combat(deck, enemies, player_hp, max_hp=STARTING_MAX_HP, relics=None, room='normal'):
        """
        Shuffle the deck, deal the opening hand and trigger start-of-fight relics.
        room is 'normal', 'elite' or 'boss'. Changes the enemies in place and returns the state.
        """
        state = GameLogic.new_state({'player_hp': player_hp, 'max_hp': max_hp, 'block': 0,
                                     'energy': 3, 'relics': relics or {}})
        relics = state['relics']
        living = [e for e in enemies if e['hp'] > 0]

        if 'Preserved Insect' in relics and room == 'elite':
            for e in living:
                e['hp'] = int(e['hp'] * 0.75)
        GameLogic.heal(state, 2 if 'Blood Vial' in relics else 0)
        GameLogic.heal(state, 25 if 'Pantograph' in relics and room == 'boss' else 0)
        state['strength'] += 1 if 'Vajra' in relics else 0
        if 'Du-Vu Doll' in relics:
            state['strength'] += sum(c['name'] in ironclad_dict.CURSE_LIBRARY for c in deck)
        state['dexterity'] += 1 if 'Oddly Smooth Stone' in relics else 0
        state['vigor'] = 8 if 'Akabeko' in relics else 0
        state['thorns'] = 3 if 'Bronze Scales' in relics else 0
        state['plated_armor'] = 4 if 'Thread and Needle' in relics else 0
        state['buffer'] = 1 if 'Fossilized Helix' in relics else 0
        if 'Gremlin Visage' in relics and 'Ginger' not in relics:
            state['weak'] = 1
        if 'Bag of Marbles' in relics:
            for e in living:
                GameLogic.debuff_enemy(state, e, 'vulnerable', 1)
        GameLogic.check_red_skull(state)

        # Innate cards always start in hand (sort is stable, so the rest stays shuffled)
        shuffled = random.sample(deck, len(deck))
        innate = lambda c: bool(c.get('innate') or GameLogic.upgraded_card(
            c['name'], int(c.get('upgraded', 0)))['special'].get('innate', False))
        shuffled.sort(key=lambda c: not innate(c))
        state['draw_pile'] = shuffled
        hand_size = max(5, min(MAX_HAND_SIZE, sum(map(innate, shuffled))))

        state['block'] = 10 if 'Anchor' in relics else 0
        state['energy'] += 1 if 'Lantern' in relics else 0
        GameLogic.start_turn_relics(state, enemies)
        GameLogic.draw_cards(state, enemies, hand_size + (2 if 'Bag of Preparation' in relics else 0))
        GameLogic.after_draw_relics(state, enemies)
        GameLogic.settle_enemies(enemies)
        return state

    @staticmethod
    def start_turn_relics(state, enemies):
        relics = state['relics']
        if GameLogic.relic_counter(state, 'Happy Flower'):
            state['energy'] += 1
        if GameLogic.relic_counter(state, 'Incense Burner'):
            state['intangible'] += 1
        if 'Horn Cleat' in relics and state['turn'] == 2:
            GameLogic.gain_block(state, enemies, 14)
        if "Captain's Wheel" in relics and state['turn'] == 3:
            GameLogic.gain_block(state, enemies, 18)
        if 'Mercury Hourglass' in relics:
            GameLogic.damage_all(state, enemies, 3)

    @staticmethod
    def after_draw_relics(state, enemies):
        if 'Warped Tongs' in state['relics']:
            upgradable = [i for i, c in enumerate(state['hand']) if GameLogic.can_upgrade(c)]
            if upgradable:
                i = random.choice(upgradable)
                state['hand'][i] = GameLogic.upgrade(state['hand'][i])
        GameLogic.pay_owed_draws(state, enemies)

    @staticmethod
    def card_played_relics(state, enemies, card_type):
        """Relics that react to a card, after its own effects."""
        relics, this_turn = state['relics'], state['this_turn']
        this_turn['cards'] = this_turn.get('cards', 0) + 1
        if card_type == ironclad_dict.TYPE_ATTACK:
            this_turn['attacks'] = this_turn.get('attacks', 0) + 1
            if this_turn['attacks'] % 3 == 0:
                state['dexterity'] += 1 if 'Kunai' in relics else 0
                state['strength'] += 1 if 'Shuriken' in relics else 0
                GameLogic.gain_block(state, enemies, 4 if 'Ornamental Fan' in relics else 0)
            if GameLogic.relic_counter(state, 'Nunchaku'):
                state['energy'] += 1
        elif card_type == ironclad_dict.TYPE_SKILL:
            this_turn['skills'] = this_turn.get('skills', 0) + 1
            if this_turn['skills'] % 3 == 0 and 'Letter Opener' in relics:
                GameLogic.damage_all(state, enemies, 5)
        elif card_type == ironclad_dict.TYPE_POWER:
            GameLogic.heal(state, 2 if 'Bird-Faced Urn' in relics else 0)
            if 'Mummified Hand' in relics:
                costly = [i for i, c in enumerate(state['hand'])
                          if GameLogic.resolve_card(c, state)['cost'] > 0
                          and not GameLogic.resolve_card(c, state)['special'].get('unplayable')]
                if costly:
                    i = random.choice(costly)
                    state['hand'][i] = {**state['hand'][i], 'free_this_turn': True}
        if GameLogic.relic_counter(state, 'Ink Bottle'):
            state['owed_draws'] += 1

    @staticmethod
    def check_red_skull(state):
        if 'Red Skull' not in state['relics']:
            return
        active = int(0 < state['player_hp'] <= state['max_hp'] / 2)
        state['strength'] += 3 * (active - state['skull_active'])
        state['skull_active'] = active

    @staticmethod
    def heal(state, amount):
        if amount <= 0:
            return
        if 'Magic Flower' in state['relics']:
            amount = int(amount * 1.5 + 0.5)
        state['player_hp'] = max(state['player_hp'], min(state['max_hp'], state['player_hp'] + amount))
        GameLogic.check_red_skull(state)

    @staticmethod
    def debuff_player(state, debuff, amount):
        immune = {'weak': 'Ginger', 'frail': 'Turnip'}.get(debuff)
        if amount > 0 and immune not in state['relics']:
            state[debuff] += amount

    @staticmethod
    def pay_owed_draws(state, enemies):
        owed, state['owed_draws'] = state['owed_draws'], 0
        GameLogic.draw_cards(state, enemies, owed)

    # -- Basic combat events -------------------------------------------------

    @staticmethod
    def fight_over(state, enemies):
        return state['player_hp'] <= 0 or all(e['hp'] <= 0 for e in enemies)

    @staticmethod
    def damage_enemy(state, enemy, damage, attack=False):
        """
        Damage from any source, including how the enemy reacts to losing HP.
        attack=True for Attack cards. Returns the HP actually lost.
        """
        blocked = min(enemy.get('block', 0), damage)
        enemy['block'] = enemy.get('block', 0) - blocked
        unblocked = damage - blocked
        if attack and 0 < unblocked < 5 and 'The Boot' in state['relics']:
            unblocked = 5
        lost = min(enemy['hp'], unblocked)
        if lost <= 0:
            return 0
        enemy['hp'] -= lost

        if enemy['hp'] <= 0:
            state['vulnerable'] += enemy.get('spore_cloud', 0)
            if 'Gremlin Horn' in state['relics']:
                state['energy'] += 1
                state['owed_draws'] += 1
            return lost

        if attack and enemy.get('angry', 0) > 0:
            enemy['strength'] += enemy['angry']
            EnemyFactory.refresh_intent_damage(enemy, enemy['angry'])
        if enemy.get('asleep'):
            EnemyFactory.wake_up(enemy)
            EnemyFactory.interrupt(enemy, 'Stunned')
        if enemy.get('mode_shift', 0) > 0:
            enemy['mode_shift'] = max(0, enemy['mode_shift'] - lost)
            if enemy['mode_shift'] == 0:
                # The block arrives once the current card or effect is finished
                enemy['pending_block'] = 20
                EnemyFactory.interrupt(enemy, 'Defensive Mode')
        if enemy.get('split_into') and enemy['hp'] <= enemy['max_hp'] / 2 and not enemy.get('will_split'):
            enemy['will_split'] = True
            EnemyFactory.interrupt(enemy, 'Split')
        return lost

    @staticmethod
    def settle_enemies(enemies):
        """Grant block that enemies earned while a card or effect was resolving."""
        for e in enemies:
            if e.get('pending_block') and e['hp'] > 0:
                e['block'] += e.pop('pending_block')

    @staticmethod
    def damage_player(state, damage, attack=False):
        """Damage that block can absorb. attack=True for an enemy's attack."""
        if state['intangible'] > 0:
            damage = min(damage, 1)
        blocked = min(state['block'], damage)
        state['block'] -= blocked
        damage -= blocked
        if attack and 0 < damage <= 5 and 'Torii' in state['relics']:
            damage = 1
        if GameLogic.lose_hp(state, damage, own_card=False) and attack and state['plated_armor'] > 0:
            state['plated_armor'] -= 1

    @staticmethod
    def card_block(state, amount):
        """Block from a card after Dexterity and Frail."""
        amount += state.get('dexterity', 0)
        if state.get('frail', 0) > 0:
            amount = int(amount * 0.75)
        return max(0, amount)

    @staticmethod
    def damage_all(state, enemies, damage):
        for e in enemies:
            if e['hp'] > 0:
                GameLogic.damage_enemy(state, e, damage)

    @staticmethod
    def gain_block(state, enemies, amount):
        if amount <= 0:
            return
        state['block'] = min(MAX_STACK, state['block'] + amount)
        living = [e for e in enemies if e['hp'] > 0]
        if state['powers'].get('random_damage_on_block') and living:  # Juggernaut
            GameLogic.damage_enemy(state, random.choice(living), state['powers']['random_damage_on_block'])

    @staticmethod
    def lose_hp(state, amount, own_card=True):
        """
        Lose HP. Rupture reacts when one of the player's own cards caused it.
        Returns the HP actually lost.
        """
        relics = state['relics']
        if amount > 0 and state['intangible'] > 0:
            amount = 1
        if amount > 0 and state['buffer'] > 0:
            state['buffer'] -= 1
            return 0
        if 'Tungsten Rod' in relics:
            amount -= 1
        if amount <= 0:
            return 0
        state['player_hp'] -= amount
        state['hp_losses'] += 1
        if own_card:
            state['strength'] += state['powers'].get('strength_on_card_hp_loss', 0)
        if state['player_hp'] <= 0 and relics.get('Lizard Tail', 0) > 0:
            relics['Lizard Tail'] = 0
            state['tail_used'] = 1
            state['player_hp'] = max(1, state['max_hp'] // 2)
        if 'Centennial Puzzle' in relics and not state['puzzle_used']:
            state['puzzle_used'] = 1
            state['owed_draws'] += 3
        if 'Self-Forming Clay' in relics:
            state['next_turn_block'] += 3
        GameLogic.check_red_skull(state)
        return amount

    @staticmethod
    def draw_cards(state, enemies, count):
        """Draw up to count cards, reshuffling the discard pile when the draw pile is empty."""
        powers = state['powers']
        for _ in range(count):
            if state['this_turn'].get('no_more_draw') or len(state['hand']) >= MAX_HAND_SIZE:
                break
            GameLogic.reshuffle_if_empty(state)
            if not state['draw_pile']:
                break
            card = state['draw_pile'].pop(0)
            state['hand'].append(card)
            if GameLogic.upgraded_card(card['name'], 0)['type'] in (
                    ironclad_dict.TYPE_STATUS, ironclad_dict.TYPE_CURSE):
                GameLogic.damage_all(state, enemies, powers.get('damage_all_on_status_or_curse', 0))
                if GameLogic.upgraded_card(card['name'], 0)['type'] == ironclad_dict.TYPE_STATUS:
                    GameLogic.draw_cards(state, enemies, powers.get('draw_on_status', 0))

    @staticmethod
    def reshuffle_if_empty(state):
        if not state['draw_pile'] and state['discard_pile']:
            state['draw_pile'] = state['discard_pile']
            random.shuffle(state['draw_pile'])
            state['discard_pile'] = []
            if GameLogic.relic_counter(state, 'Sundial'):
                state['energy'] += 2

    @staticmethod
    def exhaust_card(state, enemies, card, add_to_pile=True):
        """Exhaust a card that was already taken out of its pile."""
        if add_to_pile:
            state['exhaust_pile'].append(card)
        data = GameLogic.upgraded_card(card['name'], int(card.get('upgraded', 0)))
        state['energy'] += data['special'].get('energy_when_exhausted', 0)
        GameLogic.gain_block(state, enemies, state['powers'].get('block_on_exhaust', 0))
        state['owed_draws'] += state['powers'].get('draw_on_exhaust', 0)
        if "Charon's Ashes" in state['relics']:
            GameLogic.damage_all(state, enemies, 3)
        if 'Dead Branch' in state['relics'] and not GameLogic.fight_over(state, enemies):
            GameLogic.add_to_hand(state, {'name': random.choice(GameLogic.random_card_pool())})

    @staticmethod
    def add_to_hand(state, card):
        """Cards created with a full hand go to the discard pile."""
        pile = 'hand' if len(state['hand']) < MAX_HAND_SIZE else 'discard_pile'
        state[pile].append(card)

    # -- Playing cards -------------------------------------------------------

    @staticmethod
    def play_card(state, enemies, card, target_idx=None, mode='normal', x_energy=None):
        """
        Play a card that was already taken out of its pile.
          mode 'normal' : pays energy
          mode 'havoc'  : free, and exhausts the card
          mode 'replay' : free second play from Double Tap; the original stays where it went
        """
        data = GameLogic.resolve_card(card, state, in_hand=False, in_pile=(mode == 'replay'),
                                      x_energy=x_energy)
        special = data['special']
        x_energy = state['energy'] if x_energy is None else x_energy
        if mode == 'normal':
            state['energy'] -= data['cost']
        if mode != 'replay':
            for held in state['hand']:  # Pain
                GameLogic.lose_hp(state, GameLogic.upgraded_card(
                    held['name'], 0)['special'].get('hp_loss_per_card_played', 0))
            if state['player_hp'] <= 0:
                return
        if data['type'] == ironclad_dict.TYPE_CURSE:  # only playable with Blue Candle
            GameLogic.lose_hp(state, 1)
            GameLogic.exhaust_card(state, enemies, card)
            GameLogic.card_played_relics(state, enemies, data['type'])
            return

        repeat = False
        if data['type'] == ironclad_dict.TYPE_ATTACK:
            GameLogic.gain_block(state, enemies, state['this_turn'].get('block_on_attack', 0))
            if mode != 'replay' and state['this_turn'].get('copy_next_attack', 0) > 0:
                state['this_turn']['copy_next_attack'] -= 1
                repeat = True
        elif data['type'] == ironclad_dict.TYPE_SKILL:
            GameLogic.apply_enrage(enemies)
        data['double_damage'] = (data['type'] == ironclad_dict.TYPE_ATTACK
                                 and GameLogic.relic_counter(state, 'Pen Nib'))

        GameLogic.apply_card_effects(state, enemies, data, target_idx)
        if data['type'] == ironclad_dict.TYPE_ATTACK:
            state['vigor'] = 0
        GameLogic.settle_enemies(enemies)
        if data['type'] == ironclad_dict.TYPE_ATTACK:
            for e in enemies:
                if e['hp'] > 0 and e.get('sharp_hide', 0) > 0:
                    GameLogic.damage_player(state, e['sharp_hide'])

        # Rampage: this copy keeps the extra damage for the rest of combat
        played = card
        if special.get('damage_growth'):
            played = {**card, 'bonus_damage': card.get('bonus_damage', 0) + special['damage_growth']}

        exhausts = (special.get('exhaust') or mode == 'havoc' or
                    (data['type'] == ironclad_dict.TYPE_SKILL and
                     state['powers'].get('skills_free_and_exhaust')))
        if data['type'] == ironclad_dict.TYPE_POWER:
            pass  # powers leave the deck without being exhausted
        elif mode == 'replay':
            if special.get('exhaust'):
                GameLogic.exhaust_card(state, enemies, played, add_to_pile=False)
            for pile in ('discard_pile', 'exhaust_pile'):
                if card in state[pile]:
                    state[pile][state[pile].index(card)] = played
                    break
        elif exhausts:
            GameLogic.exhaust_card(state, enemies, played)
        else:
            state['discard_pile'].append(played)

        if not GameLogic.fight_over(state, enemies):
            GameLogic.card_played_relics(state, enemies, data['type'])

        if repeat:
            state['queue'].append({'kind': 'play', 'card': played, 'target': target_idx,
                                   'mode': 'replay', 'x_energy': x_energy})

    @staticmethod
    def apply_card_effects(state, enemies, data, target_idx):
        special = data['special']
        this_turn = state['this_turn']
        strength = state['strength']  # a card never boosts its own hits
        target = None
        if data['target_single'] and target_idx is not None and enemies[target_idx]['hp'] > 0:
            target = enemies[target_idx]
        target_was_vulnerable = target is not None and target.get('vulnerable', 0) > 0

        hp_change = data['self_hp_change']
        if hp_change < 0:
            GameLogic.lose_hp(state, -hp_change)
            if state['player_hp'] <= 0:
                return

        # Block
        GameLogic.gain_block(state, enemies, data['block'])
        if special.get('block_multiplier'):
            GameLogic.gain_block(state, enemies, state['block'] * (special['block_multiplier'] - 1))

        # Exhausting from hand
        exhausted = []
        if special.get('exhaust_hand'):
            exhausted, state['hand'] = state['hand'], []
        elif special.get('exhaust_non_attacks'):
            is_attack = lambda c: (GameLogic.upgraded_card(c['name'], 0)['type']
                                   == ironclad_dict.TYPE_ATTACK)
            exhausted = [c for c in state['hand'] if not is_attack(c)]
            state['hand'] = [c for c in state['hand'] if is_attack(c)]
        elif special.get('random_exhaust') and state['hand']:
            exhausted = [state['hand'].pop(random.randrange(len(state['hand'])))]
        for c in exhausted:
            GameLogic.exhaust_card(state, enemies, c)
            if special.get('block_per_exhaust'):
                GameLogic.gain_block(state, enemies,
                                     GameLogic.card_block(state, special['block_per_exhaust']))

        # Damage, then debuffs
        if special.get('random_target'):
            single_hit = {**data, 'attack_num': 1}
            for _ in range(data['attack_num']):
                living = [e for e in enemies if e['hp'] > 0]
                if living:
                    GameLogic.apply_card_monster(state, strength, random.choice(living), single_hit)
        else:
            targets = [e for e in enemies if e['hp'] > 0] if data['target_all'] else [target]
            hp_dealt = 0
            for e in targets:
                if e is None:
                    continue
                hp_dealt += GameLogic.apply_card_monster(state, strength, e, data)
                if e['hp'] <= 0 and special.get('gain_max_hp_on_kill'):
                    state['max_hp'] += special['gain_max_hp_on_kill']
                    state['player_hp'] += special['gain_max_hp_on_kill']
            if special.get('heal_unblocked_damage'):
                GameLogic.heal(state, hp_dealt)

        # Player strength and energy
        state['energy'] += special.get('energy_gain', 0)
        state['vulnerable'] += special.get('self_vulnerable', 0)
        state['strength'] += special.get('strength_gain', 0) + special.get('temp_strength', 0)
        state['temp_strength'] += special.get('temp_strength', 0)
        if special.get('double_strength'):
            state['strength'] = min(MAX_STACK, state['strength'] * 2)
        if target is not None and target.get('intent') == 'ATTACK':
            state['strength'] += special.get('strength_if_enemy_attacking', 0)

        # Lasting and this-turn effects
        for effect in POWER_EFFECTS:
            if special.get(effect):
                state['powers'][effect] = state['powers'].get(effect, 0) + int(special[effect])
        for effect in ('block_on_attack', 'damage_when_attacked', 'copy_next_attack'):
            if special.get(effect):
                this_turn[effect] = this_turn.get(effect, 0) + special[effect]

        # New cards
        for effect, name in (('wound_to_draw', 'Wound'), ('dazed_to_draw', 'Dazed')):
            for _ in range(special.get(effect, 0)):
                position = random.randint(0, len(state['draw_pile']))
                state['draw_pile'].insert(position, {'name': name})
        for _ in range(special.get('wound_to_hand', 0)):
            GameLogic.add_to_hand(state, {'name': 'Wound'})
        for _ in range(special.get('burn_to_discard', 0)):
            state['discard_pile'].append({'name': 'Burn'})
        for _ in range(special.get('copy_to_discard', 0)):
            state['discard_pile'].append(dict(data['card']))
        for _ in range(special.get('random_free_attack', 0)):
            GameLogic.add_to_hand(state, {'name': random.choice(GameLogic.random_attack_pool()),
                                          'free_this_turn': True})
        if special.get('upgrade_all_in_hand'):
            state['hand'] = [GameLogic.upgrade(c) if GameLogic.can_upgrade(c) else c
                             for c in state['hand']]

        # Choosing a card happens after a plain draw (Warcry) but before Burning Pact's
        draw = data['draw']
        if target_was_vulnerable:
            state['energy'] += special.get('if_vulnerable_energy', 0)
            draw += special.get('if_vulnerable_draw', 0)
        choices = [e for e in CHOICE_PILES if special.get(e, 0) > 0]
        if special.get('upgrade_all_in_hand'):
            choices.remove('upgrade_in_hand')
        draw_later = 'selective_exhaust' in choices
        if not draw_later:
            GameLogic.draw_cards(state, enemies, draw)
        for effect in choices:
            state['queue'].append({
                'kind': 'choice', 'effect': effect, 'amount': special[effect],
                'options': GameLogic.choice_options(state, effect),
                'then_draw': draw if draw_later else 0,
            })
        if special.get('no_more_draw'):
            this_turn['no_more_draw'] = 1

        # Havoc
        for _ in range(special.get('play_top_of_draw', 0)):
            GameLogic.reshuffle_if_empty(state)
            if state['draw_pile']:
                state['queue'].append({'kind': 'play', 'card': state['draw_pile'].pop(0),
                                       'target': None, 'mode': 'havoc', 'x_energy': None})

    @staticmethod
    @lru_cache(maxsize=None)
    def random_attack_pool():
        """Attacks Infernal Blade can create: no basic cards and no healing cards."""
        excluded = ('Strike_R', 'Bash', 'Feed', 'Reaper')
        return [name for name, c in ironclad_dict.CARD_LIBRARY.items()
                if c['type'] == ironclad_dict.TYPE_ATTACK and name not in excluded]

    @staticmethod
    @lru_cache(maxsize=None)
    def random_card_pool():
        """Cards Dead Branch can create: no basic cards and no healing cards."""
        return [name for name in ironclad_dict.CARD_LIBRARY
                if name not in ('Strike_R', 'Defend_R', 'Bash', 'Feed', 'Reaper')]

    # -- Choosing cards ------------------------------------------------------

    @staticmethod
    def can_upgrade(card):
        data = GameLogic.upgraded_card(card['name'], 0)
        if data['type'] in (ironclad_dict.TYPE_STATUS, ironclad_dict.TYPE_CURSE):
            return False
        return bool(data['special'].get('unlimited_upgrades')) or not card.get('upgraded', 0)

    @staticmethod
    def upgrade(card):
        return {**card, 'upgraded': int(card.get('upgraded', 0)) + 1}

    @staticmethod
    def choice_options(state, effect):
        """Different cards that can be picked for an effect. Identical copies count once."""
        options = []
        for card in state[CHOICE_PILES[effect]]:
            if effect == 'upgrade_in_hand' and not GameLogic.can_upgrade(card):
                continue
            if effect == 'return_from_exhaust' and card['name'] == 'Exhume':
                continue
            if effect == 'copy_attack_or_power' and GameLogic.upgraded_card(card['name'], 0)['type'] not in (
                    ironclad_dict.TYPE_ATTACK, ironclad_dict.TYPE_POWER):
                continue
            if card not in options:
                options.append(card)
        return options[:MAX_HAND_SIZE]  # one action per hand slot

    @staticmethod
    def pending_options(state):
        """Cards the player must choose between right now, or None if no choice is waiting."""
        queue = state.get('queue')
        return queue[0]['options'] if queue else None

    @staticmethod
    def apply_choice(state, enemies, choice, card):
        effect = choice['effect']
        pile = state[CHOICE_PILES[effect]]
        if effect == 'upgrade_in_hand':
            pile[pile.index(card)] = GameLogic.upgrade(card)
        elif effect == 'copy_attack_or_power':
            for _ in range(choice['amount']):
                GameLogic.add_to_hand(state, dict(card))
        elif effect == 'return_from_exhaust':
            if len(state['hand']) < MAX_HAND_SIZE:
                pile.remove(card)
                state['hand'].append(card)
        else:
            pile.remove(card)
            if effect == 'selective_exhaust':
                GameLogic.exhaust_card(state, enemies, card)
            else:  # hand_to_draw_top, discard_to_draw_top
                state['draw_pile'].insert(0, card)
        GameLogic.draw_cards(state, enemies, choice['then_draw'])

    @staticmethod
    def run_queue(state, enemies):
        """Resolve everything a card started, stopping if the player has to choose a card."""
        while state['queue'] and not GameLogic.fight_over(state, enemies):
            item = state['queue'].pop(0)
            if item['kind'] == 'choice':
                pile = state[CHOICE_PILES[item['effect']]]
                options = [c for c in item['options'] if c in pile]
                if len(options) > 1:
                    state['queue'].insert(0, {**item, 'options': options})
                    return
                if options:
                    GameLogic.apply_choice(state, enemies, item, options[0])
                else:
                    GameLogic.draw_cards(state, enemies, item['then_draw'])
            else:
                target = item['target']
                if item['mode'] == 'havoc':
                    target = random.choice([i for i, e in enumerate(enemies) if e['hp'] > 0])
                    if not GameLogic.is_card_playable(item['card'], state, ignore_cost=True):
                        GameLogic.exhaust_card(state, enemies, item['card'])
                        continue
                GameLogic.play_card(state, enemies, item['card'], target, item['mode'], item['x_energy'])

        if GameLogic.fight_over(state, enemies):
            state['queue'] = []
        GameLogic.pay_owed_draws(state, enemies)
        if 'Unceasing Top' in state['relics'] and not state['hand'] and not state['queue']:
            GameLogic.draw_cards(state, enemies, 1)

    @staticmethod
    def apply_card_monster(state, strength, monster_state, vector):
        """Hit one enemy with a card and apply its debuffs. Returns the HP it lost."""
        special = vector.get('special', {})
        hp_lost = 0

        if vector['type'] == ironclad_dict.TYPE_ATTACK and vector['attack_num'] > 0:
            # Calculate damage first, THEN apply weak and vulnerable modifiers
            damage = max(0, vector['damage'] + strength * special.get('strength_multiplier', 1))
            if vector.get('double_damage'):  # Pen Nib
                damage *= 2
            if state.get('weak', 0) > 0:
                damage *= 0.75
            if monster_state.get('vulnerable', 0) > 0:
                damage *= 1.75 if 'Paper Phrog' in state['relics'] else 1.5
            damage = int(damage)
            for _ in range(vector['attack_num']):
                hp_lost += GameLogic.damage_enemy(state, monster_state, damage, attack=True)

            # Curl: taking an attack triggers block gain (e.g. Red Louse)
            if monster_state.get('curl', 0) > 0:
                monster_state['block'] = monster_state['curl']
                monster_state['curl'] = 0

        if monster_state['hp'] <= 0:
            return hp_lost

        # Debuffs land after the damage, so a card does not benefit from its own vulnerable
        for debuff, amount in (('vulnerable', vector.get('vulnerable', 0)),
                               ('weak', vector.get('weak', 0)),
                               ('strength', special.get('enemy_strength_loss', 0))):
            GameLogic.debuff_enemy(state, monster_state, debuff, amount)

        return hp_lost

    @staticmethod
    def debuff_enemy(state, enemy, debuff, amount):
        """Weaken an enemy. Each point of Artifact cancels one debuff."""
        if amount <= 0:
            return
        if enemy.get('artifact', 0) > 0:
            enemy['artifact'] -= 1
        elif debuff == 'strength':
            enemy['strength'] = enemy.get('strength', 0) - amount
            EnemyFactory.refresh_intent_damage(enemy, -amount)
        else:
            enemy[debuff] = enemy.get(debuff, 0) + amount
            enemy['is_' + debuff] = 1
            EnemyFactory.refresh_intent_damage(enemy)
        if debuff == 'vulnerable' and 'Champion Belt' in state['relics']:
            GameLogic.debuff_enemy(state, enemy, 'weak', 1)

    @staticmethod
    def apply_enrage(enemies):
        """Enraged enemies (Gremlin Nob) gain strength whenever any skill is played."""
        for e in enemies:
            if e['hp'] > 0 and e.get('enrage', 0) > 0:
                e['strength'] = e.get('strength', 0) + e['enrage']
                EnemyFactory.refresh_intent_damage(e, e['enrage'])

    @staticmethod
    def vulnerable_multiplier(state):
        """How much more attack damage the player takes right now."""
        if state.get('vulnerable', 0) <= 0:
            return 1
        return 1.25 if 'Odd Mushroom' in state.get('relics', ()) else 1.5

    @staticmethod
    def incoming_damage(enemies, player_state):
        """Total damage living enemies intend to deal this turn, before block."""
        total = 0
        for e in enemies:
            if e['hp'] > 0 and e['intent'] == 'ATTACK':
                hit = int(e['intentDamage'] * GameLogic.vulnerable_multiplier(player_state))
                if player_state.get('intangible', 0) > 0:
                    hit = min(hit, 1)
                total += hit * e['intentHits']
        return total

    @staticmethod
    def free_block(state):
        """Block that will arrive by itself at the end of the turn."""
        free = state['powers'].get('end_turn_block', 0) + state.get('plated_armor', 0)
        if state['block'] == 0 and 'Orichalcum' in state.get('relics', ()):
            free += 6
        return free

    @staticmethod
    def monster_action(enemies, player_state):
        """Every living enemy carries out its intent, in order."""
        # Debuffs an enemy applies this turn must not tick down until next turn
        ticking = [d for d in ('vulnerable', 'weak', 'frail') if player_state.get(d, 0) > 0]

        # Block from last turn expires now; block gained below lasts through the player's turn
        for e in enemies:
            if e['hp'] > 0:
                e['block'] = 0

        for e in list(enemies):  # slimes that appear mid-turn do not act
            if e['hp'] <= 0:
                continue
            if player_state['player_hp'] <= 0:
                break
            e['acting'] = True
            GameLogic.enemy_turn(e, enemies, player_state)
            e['acting'] = False
        GameLogic.settle_enemies(enemies)

        for debuff in ticking:
            player_state[debuff] -= 1

        return player_state

    @staticmethod
    def enemy_turn(e, enemies, player_state):
        had_ritual = e.get('ritual', 0) > 0

        if e['intent'] == 'ATTACK':
            hit_damage = int(e['intentDamage'] * GameLogic.vulnerable_multiplier(player_state))
            for _ in range(e['intentHits']):
                GameLogic.damage_player(player_state, hit_damage, attack=True)
                if player_state['player_hp'] <= 0:
                    return
                # Flame Barrier and Bronze Scales
                for thorns in (player_state['this_turn'].get('damage_when_attacked', 0), player_state['thorns']):
                    if e['hp'] > 0:
                        GameLogic.damage_enemy(player_state, e, thorns)
                if e['hp'] <= 0:
                    return
            e['stolen_gold'] = e.get('stolen_gold', 0) + e.get('thievery', 0)

        # Effects on the player
        for debuff in ('vulnerable', 'weak', 'frail', 'entangled'):
            GameLogic.debuff_player(player_state, debuff, e.get('applies_' + debuff, 0))
        player_state['strength'] -= e.get('lowers_strength', 0)
        player_state['dexterity'] -= e.get('lowers_dexterity', 0)
        if e.get('upgrades_burns'):
            e['burns_upgraded'] = True
            for pile in ('hand', 'draw_pile', 'discard_pile', 'exhaust_pile'):
                player_state[pile] = [{**c, 'upgraded': 1} if c['name'] == 'Burn' else c
                                      for c in player_state[pile]]
        for effect, card in (('adds_slimed', {'name': 'Slimed'}), ('adds_dazed', {'name': 'Dazed'}),
                             ('adds_burn', {'name': 'Burn', 'upgraded': 1} if e.get('burns_upgraded')
                              else {'name': 'Burn'})):
            player_state['discard_pile'].extend(dict(card) for _ in range(e.get(effect, 0)))

        # Effects on the enemy itself
        if e.get('escapes'):
            e['hp'] = 0
            e['escaped'] = True
            player_state['gold_stolen'] += e.get('stolen_gold', 0)
            return
        if e.get('splits'):
            GameLogic.split_enemy(e, enemies)
            return
        if e['name'] == 'Hexaghost' and e['history'][-1] == 'Activate':
            e['divider_damage'] = player_state['player_hp'] // 12 + 1
        e['strength'] += e.get('strength_gain', 0)
        e['ritual'] += e.get('ritual_gain', 0)
        e['enrage'] += e.get('enrage_gain', 0)
        e['sharp_hide'] = e.get('sharp_hide', 0) + e.get('sharp_hide_gain', 0)
        if e.get('ends_defensive_mode'):
            e['sharp_hide'] = 0
            e['mode_shift'] = e['mode_shift_next']
            e['mode_shift_next'] += 10
        e['block'] += e.get('block_gain', 0) + e.get('metallicize', 0)
        if e.get('ally_block'):
            allies = [a for a in enemies if a['hp'] > 0 and a is not e]
            random.choice(allies or [e])['block'] += e['ally_block']
        e['alone'] = not any(a['hp'] > 0 and a is not e for a in enemies)

        # Ritual starts working the turn after it is gained
        if had_ritual:
            e['strength'] += e['ritual']

        for debuff in ('vulnerable', 'weak'):
            if e.get(debuff, 0) > 0:
                e[debuff] -= 1
                e['is_' + debuff] = 1 if e[debuff] > 0 else 0

    @staticmethod
    def split_enemy(e, enemies):
        """Replace a slime with two smaller ones that each have its current HP."""
        first, second = [EnemyFactory.create(name, hp=e['hp']) for name in e['split_into']]
        first['new'] = second['new'] = True
        enemies[next(i for i, x in enumerate(enemies) if x is e)] = first
        empty = [i for i, x in enumerate(enemies) if x['hp'] <= 0]
        if empty:
            enemies[empty[0]] = second
        else:
            enemies.append(second)

    @staticmethod
    def is_card_playable(card, state, ignore_cost=False):
        data = GameLogic.resolve_card(card, state)
        limits = [GameLogic.upgraded_card(c['name'], 0)['special'].get('card_limit_in_hand', 99)
                  for c in state.get('hand', [])]
        if state.get('this_turn', {}).get('cards', 0) >= min(limits, default=99):
            return False  # Normality
        if data['type'] == ironclad_dict.TYPE_CURSE and 'Blue Candle' in state.get('relics', ()):
            return True
        if data['special'].get('unplayable'):
            return False
        if data['type'] == ironclad_dict.TYPE_ATTACK and state.get('entangled', 0) > 0:
            return False
        if data['special'].get('requires_all_attacks'):
            if any(GameLogic.upgraded_card(c['name'], 0)['type'] != ironclad_dict.TYPE_ATTACK
                   for c in state.get('hand', [])):
                return False
        return ignore_cost or state['energy'] >= data['cost']

    @staticmethod
    def encode_card(card_dict):
        """Convert card dict to fixed-size feature vector."""
        features = [
            card_dict.get("cost", 0),
            card_dict.get("damage", 0),
            card_dict.get("block", 0),
            card_dict.get("self_hp_change", 0),
            card_dict.get("vulnerable", 0),
            card_dict.get("weak", 0),
            card_dict.get("draw", 0),
            card_dict.get("attack_num", 0),
            card_dict.get("target_single", 0),
            card_dict.get("target_all", 0),
            card_dict.get("target_self", 0),
        ]
        card_type = card_dict.get("type")
        features.extend(float(card_type == t) for t in (
            ironclad_dict.TYPE_ATTACK, ironclad_dict.TYPE_SKILL,
            ironclad_dict.TYPE_POWER, ironclad_dict.TYPE_STATUS))
        special = card_dict.get("special", {})
        features.extend(float(special.get(name, 0)) for name in ironclad_dict.IMPLEMENTED_SPECIALS)
        features.append(float(card_type == ironclad_dict.TYPE_CURSE))
        return np.array(features, dtype=np.float32)

    @staticmethod
    def encode_enemy(enemy):
        """Encode a single enemy into a fixed-size feature vector."""
        alive = enemy.get('hp', 0) > 0
        features = [
            enemy.get('hp', 0) / (enemy.get('max_hp', 40) + 1),
            enemy.get('hp', 0) / 100,
            enemy.get('max_hp', 40) / 100,
            enemy.get('strength', 0) / 10,
            enemy.get('intentDamage', 0) / 15,
            enemy.get('intentHits', 0),
            enemy.get('intentDamage', 0) * enemy.get('intentHits', 0) / 30,
            1.0 if enemy.get('intent') == 'ATTACK' else 0.0,
            enemy.get('block', 0) / 10,
            # Statuses
            enemy.get('vulnerable', 0) / 5,
            enemy.get('is_vulnerable', 0),
            enemy.get('weak', 0) / 5,
            enemy.get('is_weak', 0),
            enemy.get('ritual', 0) / 3,
            enemy.get('curl', 0) / 4,
            enemy.get('enrage', 0) / 2,
            enemy.get('angry', 0),
            enemy.get('spore_cloud', 0) / 2,
            enemy.get('artifact', 0),
            enemy.get('metallicize', 0) / 8,
            enemy.get('asleep', 0),
            enemy.get('mode_shift', 0) / 30,
            enemy.get('sharp_hide', 0) / 3,
            1.0 if enemy.get('split_into') else 0.0,
            len(enemy.get('history', [])) / 10,
            # Other things its intent will do
            enemy.get('block_gain', 0) / 10,
            enemy.get('strength_gain', 0) / 5,
            enemy.get('ritual_gain', 0) / 3,
            enemy.get('enrage_gain', 0) / 2,
            enemy.get('ally_block', 0) / 10,
            enemy.get('applies_vulnerable', 0) / 2,
            enemy.get('applies_weak', 0) / 2,
            enemy.get('applies_frail', 0) / 2,
            enemy.get('applies_entangled', 0),
            enemy.get('lowers_strength', 0),
            (enemy.get('adds_slimed', 0) + enemy.get('adds_dazed', 0) + enemy.get('adds_burn', 0)) / 3,
            enemy.get('splits', 0),
            enemy.get('escapes', 0),
        ] + [float(enemy.get('name') == name) for name in ENEMY_NAMES]
        return features if alive else [0.0] * len(features)

    @staticmethod
    def encode_pile(pile):
        """Summary of a pile the player cannot see the order of."""
        cards = [GameLogic.upgraded_card(c['name'], int(c.get('upgraded', 0))) for c in pile]
        count = max(1, len(cards))
        return [
            len(cards) / 20,
            sum(c['type'] == ironclad_dict.TYPE_ATTACK for c in cards) / count,
            sum(c['type'] == ironclad_dict.TYPE_SKILL for c in cards) / count,
            sum(c['type'] == ironclad_dict.TYPE_POWER for c in cards) / count,
            sum(c['type'] in (ironclad_dict.TYPE_STATUS, ironclad_dict.TYPE_CURSE) for c in cards) / count,
            sum(c['damage'] * c['attack_num'] for c in cards) / count / 10,
            sum(c['block'] for c in cards) / count / 10,
            sum(c['vulnerable'] for c in cards) / count,
        ]

    @staticmethod
    def encode_player(player_state):
        """Encode the player into a fixed-size feature vector."""
        powers = player_state.get('powers', {})
        this_turn = player_state.get('this_turn', {})
        queue = player_state.get('queue')
        choosing = queue[0]['effect'] if queue else None
        relics = player_state.get('relics', {})
        return [
            player_state.get('player_hp', 0) / 80,
            player_state.get('block', 0) / 20,
            player_state.get('energy', 0) / 3,
            player_state.get('strength', 0) / 10,
            player_state.get('temp_strength', 0) / 10,
            player_state.get('vulnerable', 0) / 5,
            player_state.get('weak', 0) / 5,
            player_state.get('frail', 0) / 5,
            player_state.get('dexterity', 0) / 5,
            player_state.get('entangled', 0),
            *GameLogic.encode_pile(player_state.get('draw_pile', [])),
            *GameLogic.encode_pile(player_state.get('discard_pile', [])),
            len(player_state.get('exhaust_pile', [])) / 20,
        ] + [powers.get(effect, 0) / 3 for effect in POWER_EFFECTS
        ] + [this_turn.get(effect, 0) / 3 for effect in TURN_EFFECTS
        ] + [float(choosing == effect) for effect in CHOICE_PILES
        ] + [
            player_state.get('max_hp', STARTING_MAX_HP) / 80,
            player_state.get('player_hp', 0) / player_state.get('max_hp', STARTING_MAX_HP),
            player_state.get('turn', 1) / 10,
            player_state.get('vigor', 0) / 8,
            player_state.get('thorns', 0) / 3,
            player_state.get('plated_armor', 0) / 4,
            player_state.get('buffer', 0),
            player_state.get('intangible', 0),
            player_state.get('next_turn_block', 0) / 10,
            this_turn.get('attacks', 0) % 3 / 2,
            this_turn.get('skills', 0) % 3 / 2,
            this_turn.get('cards', 0) / 5,
        ] + [float(name in relics) for name in COMBAT_RELICS
        ] + [relics.get(name, 0) / target for name, target in COUNTERS.items()
        ] + [relics.get('Lizard Tail', 0)]

    @staticmethod
    def encode_state(player_state, enemies, hand, max_enemies=5):
        player_features = GameLogic.encode_player(player_state)

        # Enemies: pad to max_enemies slots; dead/missing = zeros
        _dummy = [0.0] * len(GameLogic.encode_enemy(EnemyFactory.dummy_monster()))
        enemy_features = []
        for i in range(max_enemies):
            if i < len(enemies) and enemies[i].get('hp', 0) > 0:
                enemy_features.extend(GameLogic.encode_enemy(enemies[i]))
            else:
                enemy_features.extend(_dummy)

        # Hand: up to 10 card slots (or the cards to choose from, if a choice is waiting)
        options = GameLogic.pending_options(player_state)
        if options is not None:
            hand = options
        hand_features = []
        dummy_card_size = len(GameLogic.encode_card({}))
        for i in range(10):
            if i < len(hand):
                card = hand[i]
                card_vec = GameLogic.encode_card(GameLogic.resolve_card(card, player_state))
                hand_features.extend(card_vec)
            else:
                hand_features.extend([0] * dummy_card_size)

        return np.array(player_features + enemy_features + hand_features, dtype=np.float32)

    @staticmethod
    def get_legal_actions(vector, enemies, max_enemies=5):
        """
        Action encoding:
          - Single-target cards: action = card_index * max_enemies + target_index
          - AoE / self-target cards: action = 10 * max_enemies + card_index
          - End turn: action = 10 * max_enemies + 10  (always legal)
          - Choosing a card for an effect: action = 10 * max_enemies + option_index
            (nothing else is legal until the choice is made)
        """
        options = GameLogic.pending_options(vector)
        if options is not None:
            return [10 * max_enemies + i for i in range(len(options))]

        legal_actions = []
        hand = vector['hand']
        live_enemy_indices = [i for i, e in enumerate(enemies) if e['hp'] > 0]

        for card_idx, card in enumerate(hand):
            if not GameLogic.is_card_playable(card, vector):
                continue
            card_data = GameLogic.upgraded_card(card['name'], int(card.get('upgraded', 0)))

            if card_data.get('target_single', 0) == 1:
                for enemy_idx in live_enemy_indices:
                    legal_actions.append(card_idx * max_enemies + enemy_idx)
            else:
                legal_actions.append(10 * max_enemies + card_idx)

        legal_actions.append(10 * max_enemies + 10)

        return legal_actions

    @staticmethod
    def decode_action(action, max_enemies=5):
        """
        Decode a flat action index back into (type, card_idx, enemy_idx).
          ('end_turn', None, None)
          ('single',   card_idx, enemy_idx)
          ('multi',    card_idx, None)
        """
        end_turn_action = 10 * max_enemies + 10
        aoe_base = 10 * max_enemies

        if action == end_turn_action:
            return ('end_turn', None, None)
        elif action >= aoe_base:
            card_idx = action - aoe_base
            return ('multi', card_idx, None)
        else:
            card_idx = action // max_enemies
            enemy_idx = action % max_enemies
            return ('single', card_idx, enemy_idx)

    @staticmethod
    def effect_reward(card_data, player_before, player_after, enemies_before, enemies_after,
                      hand_after, cards_drawn):
        """
        Reward for playing a card's special effects (strength, energy, draw, powers).
        Based on what actually changed, so an effect that did nothing earns nothing.
        """
        STRENGTH_REWARD = 2.0           # per point of lasting strength
        TEMP_STRENGTH_REWARD = 1.0      # per point, only with an attack left to use it
        ENEMY_STRENGTH_REWARD = 2.0     # per point removed; negative when Nob enrages
        ENERGY_REWARD = 1.5             # per energy the hand can still spend
        DRAW_REWARD = 0.5               # per card drawn with energy left
        NO_EFFECT_PENALTY = 3.0
        POWER_REWARDS = {
            "start_turn_strength": 4.0,
            "start_turn_energy": 4.0,
            "strength_on_card_hp_loss": 1.0,
            "start_turn_draw": 2.0,
            "end_turn_block": 1.0,
            "end_turn_damage_all": 0.8,
            "draw_on_exhaust": 1.5,
            "draw_on_status": 0.5,
            "block_on_exhaust": 0.5,
            "damage_all_on_status_or_curse": 0.2,
            "random_damage_on_block": 0.8,
            "keep_block": 3.0,
            "skills_free_and_exhaust": 4.0,
        }
        HEAL_REWARD = 2.0               # per HP, same as the penalty for losing it
        MAX_HP_REWARD = 2.0             # per point, on top of the HP that comes with it
        DEXTERITY_REWARD = 2.0          # per point gained (Kunai)
        CLEANUP_REWARD = 2.0            # for getting a status or curse out of the deck

        special = card_data.get('special', {})
        live_after = [e for e in enemies_after if e['hp'] > 0]
        # Max HP (Feed) lasts for the rest of the run, so it counts even if the fight is over
        max_hp_reward = (player_after['max_hp'] - player_before['max_hp']) * MAX_HP_REWARD
        if not live_after:
            return max_hp_reward  # nothing left to set up

        # Lasting effects are worth less when the fight is nearly over
        fight_left = min(1.0, sum(e['hp'] for e in live_after) / 40)
        reward = max_hp_reward

        # Player strength (lasting and until end of turn are valued separately)
        temp_gain = player_after['temp_strength'] - player_before['temp_strength']
        strength_gain = player_after['strength'] - player_before['strength'] - temp_gain
        reward += strength_gain * STRENGTH_REWARD * fight_left
        hand_data = [GameLogic.resolve_card(c, player_after) for c in hand_after]
        can_attack = any(c['type'] == ironclad_dict.TYPE_ATTACK and c['cost'] <= player_after['energy']
                         for c in hand_data)
        if can_attack:
            reward += temp_gain * TEMP_STRENGTH_REWARD

        # Strength cards played when they could not do anything
        gives_strength = special.get('double_strength') or special.get('strength_if_enemy_attacking')
        if (gives_strength and strength_gain <= 0) or (temp_gain > 0 and not can_attack):
            reward -= NO_EFFECT_PENALTY

        # Enemy strength: rewards Disarm, penalizes feeding an enraged Nob
        for eb, ea in zip(enemies_before, enemies_after):
            if ea['hp'] > 0:
                change = ea.get('strength', 0) - eb.get('strength', 0)
                reward -= change * ENEMY_STRENGTH_REWARD * fight_left

        # Energy only counts if the hand has cards to spend it on
        energy_gain = player_after['energy'] - (player_before['energy'] - card_data['cost'])
        if energy_gain > 0:
            hand_cost = sum(c['cost'] for c in hand_data)
            usable = (min(player_after['energy'], hand_cost)
                      - min(player_after['energy'] - energy_gain, hand_cost))
            reward += usable * ENERGY_REWARD
            if usable == 0:
                reward -= NO_EFFECT_PENALTY

        if player_after['energy'] > 0:
            reward += cards_drawn * DRAW_REWARD

        reward += max(0, player_after['player_hp'] - player_before['player_hp']) * HEAL_REWARD
        reward += (player_after['dexterity'] - player_before['dexterity']) * DEXTERITY_REWARD * fight_left
        if card_data['type'] in (ironclad_dict.TYPE_STATUS, ironclad_dict.TYPE_CURSE):
            reward += CLEANUP_REWARD * fight_left

        for effect, weight in POWER_REWARDS.items():
            reward += special.get(effect, 0) * weight * fight_left

        return reward

    @staticmethod
    def calculate_reward(action, card_data, player_state_before, player_state_after,
                         enemies_before, enemies_after, done, max_enemies=5, vector=None,
                         hand_after=(), cards_drawn=0):
        """
        Calculate reward for a single step.
        Tune all reward weights here.
        """
        reward = 0

        DAMAGE_REWARD = 1.0
        BLOCK_REWARD = 0.4
        VULNERABLE_REWARD = 2.0
        DAMAGE_TAKEN_PENALTY = 2.0
        WASTED_ENERGY_PENALTY = 3.0
        VULNERABLE_WASTE_PENALTY = 3.0
        WASTED_BLOCK_PENALTY = 15.0
        WIN_REWARD = 50
        LOSS_PENALTY = 50
        ENEMY_SURVIVED_TURN_PENALTY = 1.0
        WEAK_REWARD = 2.0
        WEAK_WASTE_PENALTY = 1.0
        LIZARD_TAIL_PENALTY = 40        # nearly dying uses up the relic
        STOLEN_GOLD_PENALTY = 0.2       # per gold a Looter gets away with

        end_turn_action = 10 * max_enemies + 10

        # Penalty for targeting a dead/invalid enemy
        action_type, decoded_card_idx, target_idx = GameLogic.decode_action(action, max_enemies)
        if action_type == 'single':
            if target_idx >= len(enemies_before) or enemies_before[target_idx].get('hp', 0) <= 0:
                reward -= 50

        # Aggregate damage dealt to all enemies
        total_damage_dealt = 0
        enemy_killed = False
        for eb, ea in zip(enemies_before, enemies_after):
            if ea.get('escaped'):
                continue  # a fleeing Looter is not a kill
            hp_before = eb['hp']
            hp_after = ea['hp']
            damage = max(0, hp_before - hp_after)
            # Damage is worth more on an enemy that is close to dying
            weight = DAMAGE_REWARD
            if hp_before <= 20:
                weight += 3.0
            if hp_before <= 10:
                weight += 3.0
            total_damage_dealt += damage * weight

            if hp_before > 0 and hp_after <= 0:
                enemy_killed = True
                reward += 50  # kill bonus per enemy

        # Aggregate live enemy info for reward shaping
        live_enemies_before = [e for e in enemies_before if e['hp'] > 0]
        any_attacking = any(e.get('intent') == 'ATTACK' for e in live_enemies_before)
        all_buffing = all(e.get('intent') == 'OTHER' for e in live_enemies_before) and len(live_enemies_before) > 0
        all_killable = all(e['hp'] <= 10 for e in live_enemies_before)

        damage_multiplier = 1.0
        if all_buffing:
            damage_multiplier = 3.0

        reward += total_damage_dealt * damage_multiplier

        # Debuffs are scored on every enemy the card hit and left alive
        if card_data and card_data.get('target_all', 0) == 1:
            debuffed = [i for i, e in enumerate(enemies_before) if e['hp'] > 0]
        elif action_type == 'single' and target_idx < len(enemies_before):
            debuffed = [target_idx]
        else:
            debuffed = []
        debuffed = [enemies_before[i] for i in debuffed if enemies_after[i]['hp'] > 0]

        # Vulnerable handling
        if card_data and card_data.get('vulnerable', 0) > 0:
            for target_before in debuffed:
                vuln_before = target_before.get('vulnerable', 0)
                hp_scaling = target_before['hp'] / target_before.get('max_hp', 44)

                if vuln_before == 0:
                    reward += VULNERABLE_REWARD * card_data['vulnerable'] * (1.0 + hp_scaling)
                elif vuln_before >= 2:
                    reward -= VULNERABLE_WASTE_PENALTY
                elif vuln_before == 1:
                    reward += 1.0

        # Weak handling
        if card_data and card_data.get('weak', 0) > 0:
            for target_before in debuffed:
                weak_before = target_before.get('weak', 0)

                if weak_before == 0:
                    reward += WEAK_REWARD * card_data['weak']
                elif weak_before >= 2:
                    reward -= WEAK_WASTE_PENALTY
                elif weak_before == 1:
                    reward += 1.0

        # Strength, energy, draw and powers
        if card_data:
            reward += GameLogic.effect_reward(
                card_data, player_state_before, player_state_after,
                enemies_before, enemies_after, hand_after, cards_drawn
            )

        # Block handling — penalize harder when enemy is in kill range
        if card_data and not enemy_killed:
            special = card_data.get('special', {})
            is_block_card = (card_data.get('block', 0) > 0 or special.get('block_multiplier')
                             or special.get('block_per_exhaust'))
            pure_block = is_block_card and card_data.get('damage', 0) == 0
            if all_killable:
                if pure_block:
                    reward -= WASTED_BLOCK_PENALTY * 3.0
            elif any_attacking:
                # Only block that stops incoming damage counts, whatever effect it came from
                # and block that would have come by itself (Metallicize, Orichalcum) does not
                incoming = GameLogic.incoming_damage(enemies_after, player_state_after)
                useful_block = (min(player_state_after['block'] + GameLogic.free_block(player_state_after), incoming)
                                - min(player_state_before['block'] + GameLogic.free_block(player_state_before), incoming))
                reward += max(0, useful_block) * BLOCK_REWARD
            elif pure_block:
                reward -= WASTED_BLOCK_PENALTY

        # Damage taken
        hp_before = player_state_before['player_hp']
        hp_after = player_state_after['player_hp']
        damage_taken = max(0, hp_before - hp_after)
        reward -= damage_taken * DAMAGE_TAKEN_PENALTY
        if player_state_after['tail_used'] > player_state_before['tail_used']:
            reward -= hp_before * DAMAGE_TAKEN_PENALTY - damage_taken * DAMAGE_TAKEN_PENALTY + LIZARD_TAIL_PENALTY
        reward -= STOLEN_GOLD_PENALTY * (player_state_after['gold_stolen'] - player_state_before['gold_stolen'])

        # End turn penalties
        if action == end_turn_action:
            # Capped so boss-sized HP totals do not drown out everything else
            total_hp = sum(e['hp'] for e in enemies_before if e['hp'] > 0)
            reward -= min(total_hp, 100) * ENEMY_SURVIVED_TURN_PENALTY
            for e in enemies_before:
                if e['hp'] <= 0:
                    continue
                if e['hp'] <= 10:
                    reward -= e['hp'] * ENEMY_SURVIVED_TURN_PENALTY * 3.0

            wasted_energy = player_state_before.get('energy', 0)
            if wasted_energy > 0 and 'Ice Cream' not in player_state_before['relics']:
                playable = vector is not None and any(
                    GameLogic.is_card_playable(c, vector) for c in vector.get('hand', [])
                )
                if playable:
                    reward -= wasted_energy * WASTED_ENERGY_PENALTY * 3.0
                # no penalty if nothing was playable — end turn was forced

        # Terminal rewards
        if done:
            if player_state_after['player_hp'] <= 0:
                reward -= LOSS_PENALTY
            elif all(e['hp'] <= 0 for e in enemies_after):
                reward += WIN_REWARD

        return reward

    @staticmethod
    def end_turn(state, enemies):
        """End the player's turn, let the enemies act, and start the next turn."""
        powers = state['powers']

        # End of turn: block, then Burns and curses in hand, then Combust
        relics = state['relics']
        if state['block'] == 0 and 'Orichalcum' in relics:
            GameLogic.gain_block(state, enemies, 6)
        GameLogic.gain_block(state, enemies, powers.get('end_turn_block', 0))
        GameLogic.gain_block(state, enemies, state['plated_armor'])
        for card in state['hand']:
            burn = GameLogic.upgraded_card(card['name'], int(card.get('upgraded', 0)))['special'].get('end_turn_damage_in_hand', 0)
            if state['intangible'] > 0:
                burn = min(burn, 1)
            blocked = min(state['block'], burn)
            state['block'] -= blocked
            GameLogic.lose_hp(state, burn - blocked)
        held = [GameLogic.upgraded_card(c['name'], 0)['special'] for c in state['hand']]
        for special in held:  # Regret
            GameLogic.lose_hp(state, special.get('end_turn_loss_per_card', 0) * len(held))
        curse_weak = sum(special.get('end_turn_weak_in_hand', 0) for special in held)
        curse_frail = sum(special.get('end_turn_frail_in_hand', 0) for special in held)
        GameLogic.lose_hp(state, powers.get('end_turn_self_damage', 0))
        GameLogic.damage_all(state, enemies, powers.get('end_turn_damage_all', 0))
        if 'Stone Calendar' in relics and state['turn'] == 7:
            GameLogic.damage_all(state, enemies, 52)
        GameLogic.settle_enemies(enemies)
        if GameLogic.fight_over(state, enemies):
            return

        old_hand, state['hand'] = state['hand'], []
        for card in old_hand:
            if GameLogic.upgraded_card(card['name'], int(card.get('upgraded', 0)))['special'].get('ethereal'):
                GameLogic.exhaust_card(state, enemies, card)
            else:
                state['discard_pile'].append(card)
        # Cards drawn by Dark Embrace here are kept for next turn
        GameLogic.pay_owed_draws(state, enemies)

        for pile in ('hand', 'draw_pile', 'discard_pile', 'exhaust_pile'):
            state[pile] = [{k: v for k, v in c.items() if k != 'free_this_turn'}
                           if 'free_this_turn' in c else c for c in state[pile]]
        state['strength'] -= state['temp_strength']
        state['temp_strength'] = 0

        was_entangled = state['entangled']
        GameLogic.monster_action(enemies, state)
        state['entangled'] -= was_entangled
        state['intangible'] = max(0, state['intangible'] - 1)
        # Doubt and Shame last through the next turn
        GameLogic.debuff_player(state, 'weak', curse_weak)
        GameLogic.debuff_player(state, 'frail', curse_frail)
        for enemy in enemies:
            if enemy['hp'] > 0 and not enemy.pop('new', False):  # new slimes already have an intent
                EnemyFactory.update_intent(enemy)

        # Start of the next turn
        last_turn, state['this_turn'] = state['this_turn'], {}
        if GameLogic.fight_over(state, enemies):
            return
        state['turn'] += 1
        if not powers.get('keep_block'):
            state['block'] = max(0, state['block'] - 15) if 'Calipers' in relics else 0
        leftover = state['energy'] if 'Ice Cream' in relics else 0
        state['energy'] = 3 + powers.get('start_turn_energy', 0) + leftover
        if 'Art of War' in relics and not last_turn.get('attacks'):
            state['energy'] += 1
        GameLogic.pay_owed_draws(state, enemies)  # HP lost or enemies killed during the enemy turn
        GameLogic.gain_block(state, enemies, state['next_turn_block'])
        state['next_turn_block'] = 0
        GameLogic.start_turn_relics(state, enemies)
        state['strength'] += powers.get('start_turn_strength', 0)
        GameLogic.lose_hp(state, powers.get('start_turn_self_damage', 0))
        draw = 5 + powers.get('start_turn_draw', 0)
        if 'Pocketwatch' in relics and last_turn.get('cards', 0) <= 3:
            draw += 3
        GameLogic.draw_cards(state, enemies, draw)
        GameLogic.after_draw_relics(state, enemies)
        GameLogic.settle_enemies(enemies)

    @staticmethod
    def step(vector, enemies, action, max_enemies=5):
        """
        Apply one action (card play, card choice or end turn).
        Returns: (next_vector, next_enemies, reward, done)
        """
        state_before = GameLogic.new_state(vector)
        state = GameLogic.new_state(vector)
        enemies_before = copy.deepcopy(enemies)
        enemies = copy.deepcopy(enemies)

        card_data = None
        cards_drawn = 0
        options = GameLogic.pending_options(state)
        action_type, card_idx, target_idx = GameLogic.decode_action(action, max_enemies)

        if options is not None:
            # A card effect is waiting for the player to pick one of the options
            if action_type != 'multi' or card_idx >= len(options):
                raise ValueError(f"Action {action} is not a valid card choice")
            choice = state['queue'].pop(0)
            GameLogic.apply_choice(state, enemies, choice, options[card_idx])
            GameLogic.run_queue(state, enemies)

        elif action_type == 'end_turn':
            GameLogic.end_turn(state, enemies)

        elif card_idx < len(state['hand']):
            card_data = GameLogic.resolve_card(state['hand'][card_idx], state)
            # The card leaves the hand before its effects happen
            card = state['hand'].pop(card_idx)
            hand_size = len(state['hand'])
            GameLogic.play_card(state, enemies, card, target_idx)
            GameLogic.run_queue(state, enemies)
            cards_drawn = max(0, len(state['hand']) - hand_size)

        done = GameLogic.fight_over(state, enemies)

        reward = GameLogic.calculate_reward(
            action=action,
            card_data=card_data,
            player_state_before=state_before,
            player_state_after=state,
            enemies_before=enemies_before,
            enemies_after=enemies,
            done=done,
            vector=vector,
            hand_after=state['hand'],
            cards_drawn=cards_drawn,
        )

        return state, enemies, reward, done