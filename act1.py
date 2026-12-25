"""
Simulates runs through the first floors of Act 1: fights, events, a treasure chest,
relics, gold and card rewards, with HP carrying over.

Two networks work together:
  - the fight agent (DQN in train.py) plays the cards
  - the RunPlanner makes every choice outside of fights: which reward card to take or
    skip, what to do in events, and which card to remove, upgrade or transform

There are two kinds of run (RUN_TYPES):
  'act1'    : six fights up to the first elite, three events and a chest
  'opening' : the first three combats and an event. Made for learning card rewards: the
              finished deck is then tested in a few harder fights

Not simulated: the map, shops, rest sites, potions, and what is listed under
NOT_SIMULATED in relics.py and events.py.
"""
import functools
import multiprocessing
import random
from collections import Counter

import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim

import events
import ironclad_dict
import relics as relic_data
from EnemyFactory import sample_encounter
from events import ALL_FEATURES, Option, RunState
from train import ACTION_DIM, DIMENSIONS, DQNAgent, play_fight

BURNING_BLOOD_HEAL = 6

RUN_TYPES = {
    'act1': ['easy', 'event', 'easy', 'easy', 'event', 'hard', 'event', 'hard', 'treasure', 'elite'],
    'opening': ['easy', 'event', 'easy', 'easy'],
}
FIGHTS = ('easy', 'hard', 'elite', 'boss')
MAX_FLOORS = max(len(path) for path in RUN_TYPES.values())
EXAM_FIGHTS = ('hard', 'elite', 'elite')  # what a finished 'opening' deck is tested on

FIGHT_MODEL = "run_fight_model.pth"
PLANNER_MODELS = {'act1': "act1_planner.pth", 'opening': "opening_planner.pth"}

CARD_NAMES = list(ironclad_dict.CARD_LIBRARY) + list(ironclad_dict.CURSE_LIBRARY)
CARD_INDEX = {name: i for i, name in enumerate(CARD_NAMES)}
RELIC_INDEX = {name: i for i, name in enumerate(relic_data.RELIC_NAMES)}
EVENT_FIGHTS = ['Mushrooms', 'Gremlin Nob', 'Lagavulin', '3 Sentries']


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


# ---------------------------------------------------------------------------
# Reward for a run
# ---------------------------------------------------------------------------

def act1_result(run, survived):
    """
    0 to 1 for the fights won. Clearing every floor adds up to about 0.5 for the HP left
    and up to 0.05 for gold, which would buy something in a shop later on.
    """
    result = run.fights_won / sum(node in FIGHTS for node in RUN_TYPES['act1'])
    if survived:
        result += 0.5 * run.hp / 80 + 0.05 * min(1, run.gold / 300)
    return result


def exam_result(run, survived, fight_agent):
    """
    How good the deck, HP and relics are after the opening: the average over separate
    test fights, each worth 0.5 for winning plus up to about 0.5 for the HP left.
    Returns (result, share of test fights won).
    """
    if not survived:
        return 0.0, 0.0
    scores, wins = [], 0
    for pool in EXAM_FIGHTS:
        won, state, _ = play_fight(fight_agent, run.deck, sample_encounter(pool)[1], run.hp, run.max_hp,
                                   learn=False, relics=run.relics, room='elite' if pool == 'elite' else 'normal')
        wins += won
        scores.append(0.5 + 0.5 * state['player_hp'] / 80 if won else 0.0)
    return float(np.mean(scores)), wins / len(EXAM_FIGHTS)


# ---------------------------------------------------------------------------
# Choices outside of fights
# ---------------------------------------------------------------------------

class RunPlanner:
    """
    Learns how well a run turns out from any point. To make a choice it tries every
    option on a copy of the run and takes the one whose outcome looks best. Options
    with a random outcome are tried several times and averaged.
    """
    INPUT_DIM = 2 * len(CARD_NAMES) + len(RELIC_INDEX) + 7 + (MAX_FLOORS + 1) + len(EVENT_FIGHTS)
    RANDOM_SAMPLES = 8

    def __init__(self, lr=0.0005):
        self.net = nn.Sequential(
            nn.Linear(self.INPUT_DIM, 256),
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(256, 64),
            nn.ReLU(),
            nn.Linear(64, 1),
        )
        self.optimizer = optim.Adam(self.net.parameters(), lr=lr, weight_decay=1e-4)
        self.net.eval()

    @staticmethod
    def encode(run):
        counts = np.zeros(len(CARD_NAMES), dtype=np.float32)
        upgrades = np.zeros(len(CARD_NAMES), dtype=np.float32)
        for card in run.deck:
            counts[CARD_INDEX[card['name']]] += 1
            upgrades[CARD_INDEX[card['name']]] += min(3, int(card.get('upgraded', 0)))
        owned = np.zeros(len(RELIC_INDEX), dtype=np.float32)
        for name in run.relics:
            owned[RELIC_INDEX[name]] = 1
        numbers = [run.hp / 80, run.max_hp / 80, run.hp / run.max_hp, min(2, run.gold / 300),
                   len(run.deck) / 20, run.fights_won / 6, sum(bool(c.get('innate')) for c in run.deck)]
        floor = np.zeros(MAX_FLOORS + 1, dtype=np.float32)
        floor[run.floor] = 1
        pending = run.pending_fight
        waiting = pending and (pending['encounter'] or pending['name'])
        return np.concatenate([counts / 2, upgrades / 2, owned, numbers, floor,
                               [float(waiting == name) for name in EVENT_FIGHTS]]).astype(np.float32)

    def values(self, runs):
        """Predicted result of each run. A run that just died is worth what it already won."""
        with torch.no_grad():
            predicted = self.net(torch.from_numpy(np.stack([self.encode(r) for r in runs]))).squeeze(1).numpy()
        return np.array([p if r.hp > 0 else r.fights_won / 6 for p, r in zip(predicted, runs)])

    def option_values(self, run, options):
        outcomes, owner = [], []
        for i, option in enumerate(options):
            for _ in range(self.RANDOM_SAMPLES if option.is_random else 1):
                trial = run.copy()
                if option.effect:
                    option.effect(trial, self.decide)
                outcomes.append(trial)
                owner.append(i)
        values = self.values(outcomes)
        return np.bincount(owner, weights=values) / np.bincount(owner)

    def choose(self, run, options, kind=None):
        """Index of the best option."""
        return 0 if len(options) == 1 else int(self.option_values(run, options).argmax())

    def decide(self, run, options, kind=None):
        option = options[self.choose(run, options)]
        if option.effect:
            option.effect(run, self.decide)
        return option.label

    def fit(self, states, results, steps, batch_size=256):
        self.net.train()
        losses = []
        for _ in range(steps):
            batch = np.random.randint(len(states), size=batch_size)
            predicted = self.net(torch.from_numpy(states[batch])).squeeze(1)
            loss = nn.MSELoss()(predicted, torch.from_numpy(results[batch]))
            self.optimizer.zero_grad()
            loss.backward()
            self.optimizer.step()
            losses.append(loss.item())
        self.net.eval()
        return float(np.mean(losses[-100:]))


def random_policy(run, options, kind=None):
    return random.randrange(len(options))


def random_card_policy(run, options, kind=None):
    """Always takes a random card (never skips)."""
    return random.choice([i for i, o in enumerate(options) if o.label.startswith('Take')])


def skip_policy(run, options, kind=None):
    return next(i for i, o in enumerate(options) if o.label == 'Skip')


# ---------------------------------------------------------------------------
# Playing a run
# ---------------------------------------------------------------------------

def play_run(fight_agent, card_policy, event_policy=None, run_type='act1', features=ALL_FEATURES,
             learn=False, think=False, epsilon=0.0):
    """
    Play one run until the player dies or reaches the end of the path.
    card_policy chooses card rewards and event_policy everything else (card_policy if
    not given). Both are functions (run, options, kind) -> index of the option.
    """
    run = RunState(features)
    rewards = CardRewards()
    recent = []     # the game never repeats either of the last two encounters
    states = []     # encoded run after every choice, for training the planner
    picks = []      # (offered cards, choice)
    log = []        # (kind, options, choice)
    say = print if think else (lambda *args: None)

    def decide(run, options, kind='event'):
        policy = card_policy if kind == 'card reward' else (event_policy or card_policy)
        if epsilon and random.random() < epsilon:
            index = random.randrange(len(options))
        else:
            index = policy(run, options, kind)
        option = options[index]
        say(f"    {kind}: {[o.label for o in options]} -> {option.label}")
        log.append((kind, [o.label for o in options], option.label))
        if option.effect:
            option.effect(run, decide)
        if run.hp > 0:
            states.append(RunPlanner.encode(run))
        return option.label

    def fight(name, enemies, room):
        hp = run.hp
        won, state, _ = play_fight(fight_agent, run.deck, enemies, run.hp, run.max_hp, learn,
                                   relics=run.relics, room=room)
        say(f"Floor {run.floor}: {name} ({room}) - {'won' if won else 'LOST'}, HP {hp} -> {max(0, state['player_hp'])}")
        if not won:
            run.hp = 0
            run.died_to = name
            return False
        run.hp, run.max_hp, run.relics = state['player_hp'], state['max_hp'], state['relics']
        run.gold -= min(run.gold, state['gold_stolen'])
        if 'Meat on the Bone' in run.relics and run.hp <= run.max_hp / 2:
            run.heal(12)
        if 'Burning Blood' in run.relics:
            run.heal(BURNING_BLOOD_HEAL)
        if 'Face of Cleric' in run.relics:
            run.gain_max_hp(1)
        return True

    def card_reward(room):
        cards = rewards.roll(elite=(room == 'elite'), count=4 if 'Question Card' in run.relics else 3)
        options = [Option(f'Take {c}', lambda run, d, c=c: run.add_card(c)) for c in cards]
        if 'Singing Bowl' in run.relics:
            options.append(Option('2 max HP', lambda run, d: run.gain_max_hp(2)))
        options.append(Option('Skip'))
        choice = decide(run, options, 'card reward')
        picks.append((cards, choice[5:] if choice.startswith('Take ') else None))

    def gain_relic(name):
        if name:
            say(f"    relic: {name} ({relic_data.RELICS[name][2]})")
            run.gain_relic(name, decide)

    path = RUN_TYPES[run_type]
    for node in path:
        run.floor += 1
        if 'Maw Bank' in run.relics:
            run.gain_gold(12)

        if node == 'event':
            if 'events' not in features:
                continue
            name = events.pick_event(run)
            say(f"Floor {run.floor}: event {name}")
            events.play_event(run, decide, name)
            if run.hp <= 0:
                run.died_to = name
                break
            pending, run.pending_fight = run.pending_fight, None
            if pending:
                if not fight(pending['name'], events.fight_enemies(pending), pending['room']):
                    break
                run.gain_gold(pending['gold'], from_fight=True)
                gain_relic(pending['relic'])
                card_reward(pending['room'])

        elif node == 'treasure':
            open_chest(run, gain_relic)

        else:
            room = node if node in ('elite', 'boss') else 'normal'
            name, enemies = sample_encounter(node, exclude=recent[-2:])
            recent.append(name)
            if not fight(name, enemies, room):
                break
            run.fights_won += 1
            run.gain_gold(random.randint(25, 35) if room == 'elite' else random.randint(10, 20), from_fight=True)
            if run_type == 'act1' and run.floor == len(path):
                break  # the run ends here, so more rewards would not change anything
            if room == 'elite' and 'relics' in features:
                gain_relic(run.roll_relic())
            card_reward(room)
            if 'Prayer Wheel' in run.relics and room == 'normal':
                card_reward(room)

    survived = run.hp > 0
    exam_wins = None
    if run_type == 'opening':
        result, exam_wins = exam_result(run, survived, fight_agent)
    else:
        result = act1_result(run, survived)
    say(f"Result: {result:.2f}, HP {max(0, run.hp)}/{run.max_hp}, {run.gold} gold, relics {list(run.relics)}")
    return {
        'fights_won': run.fights_won, 'cleared': survived, 'hp': max(0, run.hp), 'max_hp': run.max_hp,
        'gold': run.gold, 'deck': run.deck, 'relics': list(run.relics), 'events': run.seen_events,
        'picks': picks, 'log': log, 'states': states, 'result': result, 'exam_wins': exam_wins,
        'died_to': run.died_to,
    }


def open_chest(run, gain_relic):
    if run.relics.get("N'loth's Hungry Face", 0) > 0:
        run.relics["N'loth's Hungry Face"] = 0
        return
    chest = random.choices(list(relic_data.CHESTS.values()), weights=[c[0] for c in relic_data.CHESTS.values()])[0]
    _, gold_chance, gold, common, uncommon = chest
    if random.randrange(100) < gold_chance:
        run.gain_gold(int(gold * random.uniform(0.9, 1.1) + 0.5))
    if 'relics' in run.features:
        if run.relics.get('Matryoshka', 0) > 0:
            run.relics['Matryoshka'] -= 1
            gain_relic(run.roll_relic(relic_data.roll_tier(75, 25)))
        gain_relic(run.roll_relic(relic_data.roll_tier(common, uncommon)))


# ---------------------------------------------------------------------------
# Saving, loading, and playing many runs at once
# ---------------------------------------------------------------------------

def load_fight_agent(path=FIGHT_MODEL):
    agent = DQNAgent(state_dim=DIMENSIONS, action_dim=ACTION_DIM)
    agent.policy_net.load_state_dict(torch.load(path))
    agent.target_net.load_state_dict(agent.policy_net.state_dict())
    agent.epsilon = 0.0
    return agent


def load_planner(path=PLANNER_MODELS['act1']):
    planner = RunPlanner()
    planner.net.load_state_dict(torch.load(path))
    return planner


_worker = {}


def _start_worker(fight_model):
    torch.set_num_threads(1)
    _worker['agent'] = load_fight_agent(fight_model)


def _play_seeds(seeds, cards, choices, weights, settings, keep_states):
    """Play one run per seed. cards and choices are 'planner', 'random', 'random card' or 'skip'."""
    planner = RunPlanner()
    if weights is not None:
        planner.net.load_state_dict({k: torch.from_numpy(v) for k, v in weights.items()})
    policies = {'planner': planner.choose, 'random': random_policy, 'random card': random_card_policy,
                'skip': skip_policy}
    outcomes = []
    for seed in seeds:
        random.seed(seed)
        outcome = play_run(_worker['agent'], policies[cards], policies[choices], **settings)
        if not keep_states:
            outcome['states'] = []
        outcomes.append(outcome)
    return outcomes


def worker_pool(fight_model=FIGHT_MODEL, workers=10):
    return multiprocessing.get_context('spawn').Pool(workers, _start_worker, (fight_model,))


def play_many(pool, num_runs, cards='planner', choices='planner', planner=None, first_seed=0,
              keep_states=False, **settings):
    weights = None if planner is None else {k: v.numpy() for k, v in planner.net.state_dict().items()}
    chunks = [range(s, min(s + 20, first_seed + num_runs)) for s in range(first_seed, first_seed + num_runs, 20)]
    job = functools.partial(_play_seeds, cards=cards, choices=choices, weights=weights, settings=settings,
                            keep_states=keep_states)
    return [outcome for chunk in pool.map(job, chunks, chunksize=1) for outcome in chunk]


# ---------------------------------------------------------------------------
# Training
# ---------------------------------------------------------------------------

def train_planner(run_type='act1', rounds=12, runs_per_round=1000, fight_model=FIGHT_MODEL,
                  features=ALL_FEATURES, save_as=None, workers=10):
    """
    Train the planner on whole runs played by a fixed fight agent. It starts by choosing
    at random and explores less every round.
    """
    planner = RunPlanner()
    history = []
    with worker_pool(fight_model, workers) as pool:
        for i in range(rounds):
            epsilon = max(0.1, 1.0 - i / (rounds * 0.6))
            outcomes = play_many(pool, runs_per_round, planner=planner, first_seed=10**6 * (i + 1),
                                 keep_states=True, run_type=run_type, features=features, epsilon=epsilon)
            history.append(([s for o in outcomes for s in o['states']],
                            [o['result'] for o in outcomes for _ in o['states']]))
            recent = history[-8:]
            states = np.stack([s for part, _ in recent for s in part])
            results = np.array([r for _, part in recent for r in part], dtype=np.float32)
            loss = planner.fit(states, results, steps=1200)
            print(f"Round {i + 1:2d}/{rounds} | {describe(outcomes)} | explore {epsilon:.2f} | loss {loss:.4f}",
                  flush=True)
            torch.save(planner.net.state_dict(), save_as or PLANNER_MODELS[run_type])
    return planner


def train_fighter(num_runs=2000, fight_model=FIGHT_MODEL, planner_model=None, features=ALL_FEATURES,
                  save_as=FIGHT_MODEL, epsilon=0.03, planner_epsilon=0.3, lr=0.00001,
                  gamma=0.95, warmup=20000):
    """
    Keep training the fight agent on the decks, relics and HP it meets in real runs.
    Without a planner model every choice is random, which gives the most varied decks.
    What gets saved is an average over recent weights, which is steadier than the latest ones.
    Compare the result with the old model before using it: more training can also make it worse.
    """
    agent = load_fight_agent(fight_model)
    agent.epsilon = epsilon
    agent.gamma = gamma
    agent.warmup = warmup
    average = {k: v.clone() for k, v in agent.policy_net.state_dict().items()}
    for group in agent.optimizer.param_groups:
        group['lr'] = lr
    planner = load_planner(planner_model) if planner_model else None
    policy = planner.choose if planner else random_policy
    recent = []
    for i in range(num_runs):
        recent.append(play_run(agent, policy, features=features, learn=True, epsilon=planner_epsilon))
        for name, value in agent.policy_net.state_dict().items():
            average[name].lerp_(value, 0.005)
        if i % 60 == 0:
            agent.update_target_network()
        if i % 200 == 199 or i == num_runs - 1:
            print(f"Run {i + 1:5d}/{num_runs} | {describe(recent[-200:])}", flush=True)
            torch.save(average, save_as)


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------

def describe(outcomes):
    text = (f"score {np.mean([o['result'] for o in outcomes]):.3f} | "
            f"fights won {np.mean([o['fights_won'] for o in outcomes]):.2f} | "
            f"cleared {np.mean([o['cleared'] for o in outcomes]):.1%} | "
            f"HP left {np.mean([o['hp'] for o in outcomes if o['cleared']] or [0]):.1f}")
    exams = [o['exam_wins'] for o in outcomes if o['exam_wins'] is not None]
    if exams:
        text += f" | test fights won {np.mean(exams):.1%}"
    return text


def pick_rates(outcomes, minimum=30):
    """How often each card is taken when offered: [(rate, times offered, card)], best first."""
    offered, taken = Counter(), Counter()
    for outcome in outcomes:
        for cards, choice in outcome['picks']:
            offered.update(cards)
            taken[choice] += 1
    return sorted(((taken[c] / n, n, c) for c, n in offered.items() if n >= minimum), reverse=True)


def evaluate(run_type='act1', num_runs=1000, fight_model=FIGHT_MODEL, planner_model=None,
             features=ALL_FEATURES, workers=10):
    """Compare the planner's card rewards with picking at random and always skipping."""
    planner = load_planner(planner_model or PLANNER_MODELS[run_type])
    results = {}
    with worker_pool(fight_model, workers) as pool:
        for cards in ('planner', 'random card', 'skip'):
            results[cards] = play_many(pool, num_runs, cards=cards, planner=planner,
                                       run_type=run_type, features=features)
            print(f"{cards:<12} {describe(results[cards])}", flush=True)
    return results


if __name__ == "__main__":
    # To train from scratch: train.train(), then train_fighter(), train_planner('act1')
    # and train_planner('opening')
    evaluate('opening')
    evaluate('act1')
    play_run(load_fight_agent(), load_planner().choose, think=True)
