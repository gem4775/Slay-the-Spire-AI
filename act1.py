"""
Simulates the first floors of a run: a series of fights where HP carries over and a
card reward is offered after each one.

Two networks work together:
  - the fight agent (DQN in train.py) plays the cards
  - the CardPicker decides which reward card to take, or to skip

Not simulated: the map, gold, shops, events, rest sites, potions, and relics other
than Burning Blood.
"""
import random
from collections import deque

import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim

import ironclad_dict
from EnemyFactory import sample_encounter
from train import ACTION_DIM, DIMENSIONS, DQNAgent, play_fight

STARTER_DECK = ['Strike_R'] * 5 + ['Defend_R'] * 4 + ['Bash']
STARTING_HP = 80
BURNING_BLOOD_HEAL = 6  # Ironclad's starting relic heals after every won fight

# Which pool each floor's fight comes from
FLOORS = ['easy', 'easy', 'easy', 'hard', 'hard', 'elite']

FIGHT_MODEL = "run_fight_model.pth"
PICKER_MODEL = "card_picker.pth"

CARD_NAMES = list(ironclad_dict.CARD_LIBRARY)
CARD_INDEX = {name: i for i, name in enumerate(CARD_NAMES)}


class CardRewards:
    """
    Rolls card rewards with the game's rarity odds. Rares start out less likely, and
    every common card offered raises the odds until a rare shows up.
    """
    def __init__(self):
        self.offset = 5

    def roll_rarity(self, elite=False):
        rare, uncommon = (10, 40) if elite else (3, 37)
        roll = random.randrange(100) + self.offset
        if roll < rare:
            self.offset = 5
            return "Rare"
        if roll < rare + uncommon:
            return "Uncommon"
        self.offset = max(-40, self.offset - 1)
        return "Common"

    def roll(self, elite=False, count=3):
        """Different cards to choose from."""
        cards = []
        for _ in range(count):
            pool = ironclad_dict.CARD_RARITIES[self.roll_rarity(elite)]
            cards.append(random.choice([c for c in pool if c not in cards]))
        return cards


class CardPicker:
    """
    Learns how well a run goes from here with a given deck, HP and floor. To pick a
    reward it imagines adding each card (or none) and takes the best-valued deck.
    """
    INPUT_DIM = len(CARD_NAMES) + 3 + len(FLOORS) + 1

    def __init__(self, lr=0.0005):
        self.net = nn.Sequential(
            nn.Linear(self.INPUT_DIM, 128),
            nn.ReLU(),
            nn.Linear(128, 64),
            nn.ReLU(),
            nn.Linear(64, 1),
        )
        self.optimizer = optim.Adam(self.net.parameters(), lr=lr, weight_decay=1e-4)
        self.memory = deque(maxlen=30000)
        self.batch_size = 128

    @staticmethod
    def encode(deck, hp, max_hp, floors_cleared):
        counts = np.zeros(len(CARD_NAMES), dtype=np.float32)
        for name in deck:
            counts[CARD_INDEX[name]] += 1
        floor = np.zeros(len(FLOORS) + 1, dtype=np.float32)
        floor[floors_cleared] = 1
        return np.concatenate([counts / 2, [hp / 80, max_hp / 80, len(deck) / 20], floor]).astype(np.float32)

    def values(self, deck, options, hp, max_hp, floors_cleared):
        """Predicted value of skipping (first) and of taking each option."""
        decks = [deck] + [deck + [card] for card in options]
        states = np.stack([self.encode(d, hp, max_hp, floors_cleared) for d in decks])
        with torch.no_grad():
            return self.net(torch.from_numpy(states)).squeeze(1).numpy()

    def choose(self, deck, options, hp, max_hp, floors_cleared, epsilon=0.0):
        """Returns the chosen card name, or None to skip."""
        if random.random() < epsilon:
            return random.choice([None] + options)
        best = int(self.values(deck, options, hp, max_hp, floors_cleared).argmax())
        return None if best == 0 else options[best - 1]

    def remember(self, state, result):
        self.memory.append((state, result))

    def train_step(self):
        if len(self.memory) < self.batch_size:
            return None
        states, results = zip(*random.sample(self.memory, self.batch_size))
        predicted = self.net(torch.from_numpy(np.stack(states))).squeeze(1)
        loss = nn.MSELoss()(predicted, torch.tensor(results, dtype=torch.float32))
        self.optimizer.zero_grad()
        loss.backward()
        self.optimizer.step()
        return loss.item()


def play_run(fight_agent, choose_card, learn=False, think=False):
    """
    Play through FLOORS until the player dies or clears them all.
    choose_card(deck, options, hp, max_hp, floors_cleared) returns a card name or None.
    """
    deck = list(STARTER_DECK)
    hp = max_hp = STARTING_HP
    rewards = CardRewards()
    recent = []       # the game never repeats either of the last two encounters
    decisions = []    # (floors cleared at the time, encoded deck after choosing)
    picks = []
    floors_cleared = 0

    for pool in FLOORS:
        name, enemies = sample_encounter(pool, exclude=recent[-2:])
        recent.append(name)
        won, state, _ = play_fight(fight_agent, [{'name': c} for c in deck], enemies, hp, max_hp, learn)
        if think:
            print(f"Floor {floors_cleared + 1} ({pool}): {name} - "
                  f"{'won' if won else 'LOST'}, HP {hp} -> {max(0, state['player_hp'])}")
        if not won:
            hp = 0
            break
        floors_cleared += 1
        max_hp = state['max_hp']  # Feed raises it for the rest of the run
        hp = min(max_hp, state['player_hp'] + BURNING_BLOOD_HEAL)

        if floors_cleared < len(FLOORS):
            options = rewards.roll(elite=(pool == 'elite'))
            card = choose_card(deck, options, hp, max_hp, floors_cleared)
            if card is not None:
                deck.append(card)
            picks.append((options, card))
            decisions.append((floors_cleared, CardPicker.encode(deck, hp, max_hp, floors_cleared)))
            if think:
                print(f"    offered {options} -> {card or 'skip'}")

    # Result: 0 to 1 for floors cleared, plus up to 0.5 for the HP left after a full clear
    cleared_all = floors_cleared == len(FLOORS)
    result = floors_cleared / len(FLOORS) + (0.5 * hp / max_hp if cleared_all else 0)
    return {
        'floors': floors_cleared, 'cleared': cleared_all, 'hp': hp, 'deck': deck,
        'picks': picks, 'decisions': decisions, 'result': result,
        'died_to': None if cleared_all else recent[-1],
    }


def skip_policy(deck, options, hp, max_hp, floors_cleared):
    return None


def random_policy(deck, options, hp, max_hp, floors_cleared):
    return random.choice(options)


def load_fight_agent(path):
    agent = DQNAgent(state_dim=DIMENSIONS, action_dim=ACTION_DIM)
    agent.policy_net.load_state_dict(torch.load(path))
    agent.target_net.load_state_dict(agent.policy_net.state_dict())
    agent.epsilon = 0.0
    return agent


def load_picker(path=PICKER_MODEL):
    picker = CardPicker()
    picker.net.load_state_dict(torch.load(path))
    return picker


def train_runs(num_runs=5000, fight_model="trained_model.pth", fight_epsilon=0.03):
    """
    Train the card picker on whole runs. The fight agent starts from fight_model
    (made by train.train()) and keeps learning on the decks the picker builds.
    """
    agent = load_fight_agent(fight_model)
    agent.epsilon = fight_epsilon
    picker = CardPicker()
    recent = deque(maxlen=200)

    for run in range(num_runs):
        # Explore card choices a lot early on, then settle
        epsilon = max(0.05, 1.0 - run / (num_runs * 0.6))
        choose = lambda *args: picker.choose(*args, epsilon=epsilon)
        outcome = play_run(agent, choose, learn=True)
        for _, state in outcome['decisions']:
            picker.remember(state, outcome['result'])
        for _ in range(8):
            picker.train_step()
        recent.append(outcome)

        if run % 60 == 0:
            agent.update_target_network()
        if run % 200 == 0:
            print(f"Run {run:5d} | Floors: {np.mean([o['floors'] for o in recent]):.2f}/{len(FLOORS)} | "
                  f"Cleared: {np.mean([o['cleared'] for o in recent]):.1%} | "
                  f"Skipped: {np.mean([c is None for o in recent for _, c in o['picks']] or [0]):.1%} | "
                  f"Pick epsilon: {epsilon:.2f}")
        if (run % 1000 == 0 and run > 0) or run == num_runs - 1:
            torch.save(agent.policy_net.state_dict(), FIGHT_MODEL)
            torch.save(picker.net.state_dict(), PICKER_MODEL)

    print("Run models saved!")


def evaluate_policies(num_runs=500, fight_model=FIGHT_MODEL):
    """Compare the card picker with always skipping and with picking at random."""
    agent = load_fight_agent(fight_model)
    policies = {'Card picker': load_picker().choose, 'Random pick': random_policy, 'Always skip': skip_policy}
    print(f"\n{'Policy':<14} {'Floors':<10} {'Cleared':<10} {'HP after a clear'}")
    for name, policy in policies.items():
        outcomes = []
        for seed in range(num_runs):
            random.seed(seed)
            outcomes.append(play_run(agent, policy))
        clear_hp = [o['hp'] for o in outcomes if o['cleared']]
        print(f"{name:<14} {np.mean([o['floors'] for o in outcomes]):<10.2f} "
              f"{np.mean([o['cleared'] for o in outcomes]):<10.1%} "
              f"{np.mean(clear_hp) if clear_hp else 0:.1f}", flush=True)


if __name__ == "__main__":
    # First train the fight agent with train.train(), then:
    # train_runs()
    evaluate_policies()
    play_run(load_fight_agent(FIGHT_MODEL), load_picker().choose, think=True)
