import json
import os
import random
import ironclad_dict
import numpy as np
import copy
from EnemyFactory import EnemyFactory

SAVE_DIR = "received_json"

MAX_HAND_SIZE = 10

# Special effects that stay on the player for the rest of combat once played
POWER_EFFECTS = [
    "start_turn_strength",
    "start_turn_energy",
    "strength_on_card_hp_loss",
]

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
        delta = copy.deepcopy(ironclad_dict.CARD_LIBRARY[cardName])
        return delta

    @staticmethod
    def new_player_state(vector):
        """Player part of the state vector. Effect fields are optional and default to 0."""
        return {
            'player_hp': vector['player_hp'],
            'block': vector['block'],
            'energy': vector['energy'],
            'strength': vector.get('strength', 0),
            'temp_strength': vector.get('temp_strength', 0),
            'vulnerable': vector.get('vulnerable', 0),
            'powers': dict(vector.get('powers', {})),
        }

    @staticmethod
    def apply_card_player(player_state, vector):
        player_state['energy'] = player_state['energy'] - vector['cost']
        player_state['block'] = player_state['block'] + vector['block']
        player_state['player_hp'] = player_state['player_hp'] + vector['self_hp_change']
        return player_state

    @staticmethod
    def apply_special_player(player_state, vector, target=None, target_was_vulnerable=False):
        """
        Apply the card's special effects on the player (strength, energy, powers).
        Runs after damage, so a card never boosts its own hit.
        """
        special = vector.get('special', {})

        # Rupture: only powers already in play react to this card's HP loss
        if vector['self_hp_change'] < 0:
            player_state['strength'] += player_state['powers'].get('strength_on_card_hp_loss', 0)

        player_state['energy'] += special.get('energy_gain', 0)
        player_state['vulnerable'] += special.get('self_vulnerable', 0)
        player_state['strength'] += special.get('strength_gain', 0)

        temp_strength = special.get('temp_strength', 0)
        player_state['strength'] += temp_strength
        player_state['temp_strength'] += temp_strength

        if special.get('double_strength'):
            player_state['strength'] *= 2

        if target is not None and target.get('intent') == 'ATTACK':
            player_state['strength'] += special.get('strength_if_enemy_attacking', 0)

        if target_was_vulnerable:
            player_state['energy'] += special.get('if_vulnerable_energy', 0)

        for effect in POWER_EFFECTS:
            if special.get(effect, 0):
                player_state['powers'][effect] = player_state['powers'].get(effect, 0) + special[effect]

        return player_state

    @staticmethod
    def draw_cards(hand, draw_pile, discard_pile, count):
        """Draw up to count cards, reshuffling the discard pile when the draw pile is empty."""
        for _ in range(count):
            if len(hand) >= MAX_HAND_SIZE:
                break
            if not draw_pile:
                draw_pile = discard_pile.copy()
                random.shuffle(draw_pile)
                discard_pile = []
            if draw_pile:
                hand.append(draw_pile.pop(0))
        return hand, draw_pile, discard_pile

    @staticmethod
    def apply_card_monster(player_state, monster_state, vector):
        special = vector.get('special', {})

        # Calculate damage first, THEN apply vulnerable modifier
        hits = vector.get('attack_num', 1)
        strength = player_state.get('strength', 0) * special.get('strength_multiplier', 1)
        for _ in range(hits):
            damage = max(0, vector['damage'] + strength)
            if monster_state.get('vulnerable', 0) > 0:
                damage = int(damage * 1.5)

            monster_state['block'] = monster_state.get('block', 0) - damage
            if monster_state['block'] < 0:
                damage = abs(monster_state['block'])
                monster_state['block'] = 0
            else:
                damage = 0
            monster_state['hp'] = monster_state['hp'] - damage
            monster_state['hp'] = max(0, monster_state['hp'])

        # Curl: taking an attack triggers block gain (e.g. Red Louse)
        if vector.get('type') == 0 and monster_state.get('curl', 0) > 0:
            monster_state['block'] = monster_state['curl']
            monster_state['curl'] = 0

        # Debuffs land after the damage, so a card does not benefit from its own vulnerable
        if vector.get('vulnerable', 0) > 0:
            monster_state['vulnerable'] = monster_state.get('vulnerable', 0) + vector['vulnerable']
            monster_state['is_vulnerable'] = 1
        if vector.get('weak', 0) > 0:
            monster_state['weak'] = monster_state.get('weak', 0) + vector['weak']
            monster_state['is_weak'] = 1
            EnemyFactory.refresh_intent_damage(monster_state)

        strength_loss = special.get('enemy_strength_loss', 0)
        if strength_loss:
            monster_state['strength'] = monster_state.get('strength', 0) - strength_loss
            EnemyFactory.refresh_intent_damage(monster_state, -strength_loss)

        return monster_state

    @staticmethod
    def apply_enrage(enemies):
        """Enraged enemies (Gremlin Nob) gain strength whenever any skill is played."""
        for e in enemies:
            if e['hp'] > 0 and e.get('enrage', 0) > 0:
                e['strength'] = e.get('strength', 0) + e['enrage']
                EnemyFactory.refresh_intent_damage(e, e['enrage'])

    @staticmethod
    def incoming_damage(enemies, player_state):
        """Total damage living enemies intend to deal this turn, before block."""
        total = 0
        for e in enemies:
            if e['hp'] > 0 and e['intent'] == 'ATTACK':
                hit = e['intentDamage']
                if player_state.get('vulnerable', 0) > 0:
                    hit = int(hit * 1.5)
                total += hit * e['intentHits']
        return total

    @staticmethod
    def monster_action(enemies, player_state):
        # Vulnerable applied by an enemy this turn must not tick down until next turn
        was_vulnerable = player_state.get('vulnerable', 0) > 0

        for e in enemies:
            r_flag = e.get('ritual')
            if e['hp'] <= 0:
                continue

            # Block from last turn expires now; block gained below lasts through the player's turn
            e['block'] = e.get('block_gain', 0)

            if e['intent'] == 'ATTACK':
                hit_damage = e['intentDamage']
                if player_state.get('vulnerable', 0) > 0:
                    hit_damage = int(hit_damage * 1.5)
                total_damage = hit_damage * e['intentHits']

                if player_state['block'] >= total_damage:
                    player_state['block'] -= total_damage
                else:
                    remaining_damage = total_damage - player_state['block']
                    player_state['block'] = 0
                    player_state['player_hp'] -= remaining_damage

                if e.get('applies_vulnerable', 0) > 0:
                    player_state['vulnerable'] = player_state.get('vulnerable', 0) + e['applies_vulnerable']

            elif e['intent'] == 'OTHER':
                if e.get('strength_gain', 0) > 0:
                    e['strength'] = e.get('strength', 0) + e['strength_gain']
                if e.get('ritual_gain', 0) > 0:
                    e['ritual'] += e['ritual_gain']
                if e.get('enrage_gain', 0) > 0:
                    e['enrage'] = e.get('enrage', 0) + e['enrage_gain']

            # Ritual applies every turn regardless of intent
            if e.get('ritual', 0) > 0 and r_flag:
                e['strength'] = e.get('strength', 0) + e['ritual']

            if e.get('vulnerable', 0) > 0:
                e['vulnerable'] -= 1
                e['is_vulnerable'] = 1 if e['vulnerable'] > 0 else 0
            if e.get('weak', 0) > 0:
                e['weak'] -= 1
                e['is_weak'] = 1 if e['weak'] > 0 else 0

        if was_vulnerable:
            player_state['vulnerable'] -= 1

        return player_state

    @staticmethod
    def is_card_playable(player_state, vector):
        return player_state['energy'] >= vector['cost']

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
        special = card_dict.get("special", {})
        features.extend(float(special.get(name, 0)) for name in ironclad_dict.IMPLEMENTED_SPECIALS)
        return np.array(features, dtype=np.float32)

    @staticmethod
    def encode_enemy(enemy):
        """Encode a single enemy into a fixed-size feature vector."""
        if enemy.get('hp', 0) <= 0:
            return [0.0] * 16  # dead enemy — all zeros

        return [
            enemy.get('hp', 0) / (enemy.get('max_hp', 40) + 1),
            enemy.get('max_hp', 40) / 100,
            enemy.get('strength', 0) / 10,
            enemy.get('intentDamage', 0) / 15,
            enemy.get('vulnerable', 0) / 5,
            enemy.get('intentHits', 0) / 1,
            enemy.get('is_vulnerable', 0),
            enemy.get('weak', 0) / 5,
            enemy.get('is_weak', 0),
            1.0 if enemy.get('intent') == 'ATTACK' else 0.0,
            enemy.get('block_gain', 0) / 10,
            enemy.get('strength_gain', 0) / 5,
            enemy.get('block', 0) / 10,
            enemy.get('ritual_gain', 0) / 3,
            enemy.get('ritual', 0) / 3,
            enemy.get('curl', 0) / 4,
        ]

    @staticmethod
    def encode_player(player_state):
        """Encode the player into a fixed-size feature vector."""
        powers = player_state.get('powers', {})
        return [
            player_state.get('player_hp', 0) / 80,
            player_state.get('block', 0) / 20,
            player_state.get('energy', 0) / 3,
            player_state.get('strength', 0) / 10,
            player_state.get('temp_strength', 0) / 10,
            player_state.get('vulnerable', 0) / 5,
        ] + [powers.get(effect, 0) / 3 for effect in POWER_EFFECTS]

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

        # Hand: up to 10 card slots
        hand_features = []
        dummy_card_size = len(GameLogic.encode_card({}))
        for i in range(10):
            if i < len(hand):
                card = hand[i]
                card_vec = GameLogic.encode_card(GameLogic.vectorize_card(card['name']))
                hand_features.extend(card_vec)
            else:
                hand_features.extend([0] * dummy_card_size)

        return np.array(player_features + enemy_features + hand_features, dtype=np.float32)

    def get_legal_actions(vector, enemies, max_enemies=5):
        """
        Action encoding:
          - Single-target cards: action = card_index * max_enemies + target_index
          - AoE / self-target cards: action = 10 * max_enemies + card_index
          - End turn: action = 10 * max_enemies + 10  (always legal)
        """
        legal_actions = []
        hand = vector['hand']
        energy = vector['energy']
        live_enemy_indices = [i for i, e in enumerate(enemies) if e['hp'] > 0]

        for card_idx, card in enumerate(hand):
            card_data = GameLogic.vectorize_card(card['name'])
            if energy < card_data['cost']:
                continue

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
        }

        special = card_data.get('special', {})
        live_after = [e for e in enemies_after if e['hp'] > 0]
        if not live_after:
            return 0  # fight is over, nothing left to set up

        # Lasting effects are worth less when the fight is nearly over
        fight_left = min(1.0, sum(e['hp'] for e in live_after) / 40)
        reward = 0

        # Player strength (lasting and until end of turn are valued separately)
        temp_gain = player_after['temp_strength'] - player_before['temp_strength']
        strength_gain = player_after['strength'] - player_before['strength'] - temp_gain
        reward += strength_gain * STRENGTH_REWARD * fight_left
        hand_data = [GameLogic.vectorize_card(c['name']) for c in hand_after]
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
            hp_before = eb['hp']
            hp_after = ea['hp']
            damage = max(0, hp_before - hp_after)
            total_damage_dealt += damage

            if hp_before > 0 and hp_after <= 0:
                enemy_killed = True
                reward += 50  # kill bonus per enemy

        # Aggregate live enemy info for reward shaping
        live_enemies_before = [e for e in enemies_before if e['hp'] > 0]
        any_attacking = any(e.get('intent') == 'ATTACK' for e in live_enemies_before)
        all_buffing = all(e.get('intent') == 'OTHER' for e in live_enemies_before) and len(live_enemies_before) > 0
        any_killable = any(e['hp'] <= 10 for e in live_enemies_before)
        any_low = any(e['hp'] <= 20 for e in live_enemies_before)

        # Scale damage reward
        if any_low:
            DAMAGE_REWARD += 3.0
        if any_killable:
            DAMAGE_REWARD += 3.0
        if all_buffing:
            DAMAGE_REWARD *= 3.0

        reward += total_damage_dealt * DAMAGE_REWARD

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
            block_gained = card_data.get('block', 0)
            if block_gained > 0:
                if any_killable:
                    if card_data.get('damage', 0) == 0:
                        reward -= WASTED_BLOCK_PENALTY * 3.0
                elif any_attacking:
                    # Only block that stops incoming damage counts
                    incoming = GameLogic.incoming_damage(enemies_after, player_state_after)
                    useful_block = (min(player_state_after['block'], incoming)
                                    - min(player_state_before['block'], incoming))
                    reward += useful_block * BLOCK_REWARD
                else:
                    if card_data.get('damage', 0) == 0:
                        reward -= WASTED_BLOCK_PENALTY

        # Damage taken
        hp_before = player_state_before['player_hp']
        hp_after = player_state_after['player_hp']
        damage_taken = max(0, hp_before - hp_after)
        reward -= damage_taken * DAMAGE_TAKEN_PENALTY

        # End turn penalties
        if action == end_turn_action:
            for e in enemies_before:
                if e['hp'] <= 0:
                    continue
                reward -= e['hp'] * ENEMY_SURVIVED_TURN_PENALTY
                if e['hp'] <= 10:
                    reward -= e['hp'] * ENEMY_SURVIVED_TURN_PENALTY * 3.0

            wasted_energy = player_state_before.get('energy', 0)
            if wasted_energy > 0:
                playable = vector is not None and any(
                    player_state_before['energy'] >= GameLogic.vectorize_card(c['name'])['cost']
                    for c in vector.get('hand', [])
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
    def step(vector, enemies, action, max_enemies=5):
        """
        Apply one action (card play or end turn).
        Returns: (next_vector, next_enemies, reward, done)
        """
        player_state_before = GameLogic.new_player_state(vector)
        enemies_before = copy.deepcopy(enemies)

        player_state = copy.deepcopy(player_state_before)
        enemies = copy.deepcopy(enemies_before)
        hand = copy.copy(vector['hand'])
        draw_pile = copy.copy(vector.get('draw_pile', []))
        discard_pile = copy.copy(vector.get('discard_pile', []))
        exhaust_pile = copy.copy(vector.get('exhaust_pile', []))

        done = False
        turn_ended = False
        card_data = None
        card_idx = None
        cards_drawn = 0

        action_type, decoded_card_idx, target_enemy_idx = GameLogic.decode_action(action, max_enemies)

        if action_type == 'end_turn':
            turn_ended = True

        elif action_type in ('single', 'multi') and decoded_card_idx < len(hand):
            card_idx = decoded_card_idx
            card = hand[card_idx]
            card_data = GameLogic.vectorize_card(card['name'])
            special = card_data['special']
            target = None
            target_was_vulnerable = False

            # The card leaves the hand before its effects happen
            played_card = hand.pop(card_idx)
            player_state = GameLogic.apply_card_player(player_state, card_data)

            if action_type == 'single':
                if (target_enemy_idx < len(enemies) and
                        enemies[target_enemy_idx]['hp'] > 0):
                    target = enemies[target_enemy_idx]
                    target_was_vulnerable = target.get('vulnerable', 0) > 0
                    enemies[target_enemy_idx] = GameLogic.apply_card_monster(
                        player_state, target, card_data
                    )
            else:
                # AoE: apply to all living enemies
                if card_data['target_all'] == 1:
                    for i, e in enumerate(enemies):
                        if e['hp'] > 0:
                            enemies[i] = GameLogic.apply_card_monster(
                                player_state, enemies[i], card_data
                            )

            player_state = GameLogic.apply_special_player(
                player_state, card_data, target, target_was_vulnerable
            )
            if card_data['type'] == ironclad_dict.TYPE_SKILL:
                GameLogic.apply_enrage(enemies)

            cards_to_draw = card_data.get('draw', 0)
            if target_was_vulnerable:
                cards_to_draw += special.get('if_vulnerable_draw', 0)
            hand_size = len(hand)
            hand, draw_pile, discard_pile = GameLogic.draw_cards(
                hand, draw_pile, discard_pile, cards_to_draw
            )
            cards_drawn = len(hand) - hand_size

            # Powers leave the deck for the rest of combat without being exhausted
            if special.get('exhaust'):
                exhaust_pile.append(played_card)
            elif card_data['type'] != ironclad_dict.TYPE_POWER:
                discard_pile.append(played_card)

        if turn_ended:
            for card in hand:
                if GameLogic.vectorize_card(card['name'])['special'].get('ethereal'):
                    exhaust_pile.append(card)
                else:
                    discard_pile.append(card)
            hand = []

            player_state['strength'] -= player_state['temp_strength']
            player_state['temp_strength'] = 0

            player_state = GameLogic.monster_action(enemies, player_state)
            for enemy in enemies:
                if enemy['hp'] > 0:
                    EnemyFactory.update_intent(enemy)

            player_state['block'] = 0
            player_state['energy'] = 3 + player_state['powers'].get('start_turn_energy', 0)
            player_state['strength'] += player_state['powers'].get('start_turn_strength', 0)

            hand, draw_pile, discard_pile = GameLogic.draw_cards(hand, draw_pile, discard_pile, 5)

        if player_state['player_hp'] <= 0:
            done = True
        elif all(e['hp'] <= 0 for e in enemies):
            done = True

        next_vector = {
            **player_state,
            'hand': hand,
            'draw_pile': draw_pile,
            'discard_pile': discard_pile,
            'exhaust_pile': exhaust_pile
        }

        reward = GameLogic.calculate_reward(
            action=action,
            card_data=card_data,
            player_state_before=player_state_before,
            player_state_after=player_state,
            enemies_before=enemies_before,
            enemies_after=enemies,
            done=done,
            vector=vector,
            hand_after=hand,
            cards_drawn=cards_drawn,
        )

        return next_vector, enemies, reward, done