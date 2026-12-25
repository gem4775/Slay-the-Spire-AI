import torch
import torch.nn as nn
import torch.optim as optim
import random
from collections import deque
import numpy as np
from numpy.ma.extras import average
import ironclad_dict
import relics as relic_data
from GameLogic import GameLogic
from EnemyFactory import EnemyFactory, sample_encounter as sample_from_pool

MAX_MONSTERS = 5
CARD_LENGTH = len(GameLogic.encode_card({}))
PLAYER_LENGTH = len(GameLogic.encode_player({}))
ENEMY_FEATURES = len(GameLogic.encode_enemy(EnemyFactory.dummy_monster()))

# State: player + (MAX_MONSTERS * ENEMY_FEATURES) + (10 cards * CARD_LENGTH)
DIMENSIONS = PLAYER_LENGTH + MAX_MONSTERS * ENEMY_FEATURES + CARD_LENGTH * 10

# 10 card hand * # of targets + self/AoE + end turn
ACTION_DIM = 10 * MAX_MONSTERS + 11  # = 61 for MAX_MONSTERS=5

# How often each pool of Act 1 encounters comes up when training on single fights
POOL_WEIGHTS = {'easy': 25, 'hard': 40, 'elite': 28, 'boss': 7}

# Stops a fight that neither side can finish (e.g. endless block); it counts as a loss
MAX_FIGHT_STEPS = 500

def sample_room():
    """Random Act 1 fight. Returns (room, enemies)."""
    pool = random.choices(list(POOL_WEIGHTS), weights=list(POOL_WEIGHTS.values()), k=1)[0]
    return pool if pool in ('elite', 'boss') else 'normal', sample_from_pool(pool)[1]

def sample_encounter():
    return sample_room()[1]

def shuffle_enemies(enemies):
    """
    Pad enemies list to MAX_MONSTERS with dead placeholders, then shuffle.
    Forces the agent to learn targeting by slot position rather than always
    assuming slot 0 is the only live enemy.
    """
    dead = EnemyFactory.dummy_monster()  # hp=0, all zeros when encoded
    padded = enemies + [dead] * (MAX_MONSTERS - len(enemies))
    random.shuffle(padded)
    return padded

def get_early_deck(max_extra_cards=6):
    starter_deck = [
        {'name': 'Strike_R'}, {'name': 'Strike_R'}, {'name': 'Strike_R'},
        {'name': 'Strike_R'}, {'name': 'Strike_R'},
        {'name': 'Defend_R'}, {'name': 'Defend_R'}, {'name': 'Defend_R'},
        {'name': 'Defend_R'}, {'name': 'Bash'}
    ]
    # Skip cards with a "special" effect that GameLogic does not implement yet
    eligible_keys = [
        key for key in list(ironclad_dict.CARD_LIBRARY.keys())[3:]
        if all(effect in ironclad_dict.IMPLEMENTED_SPECIALS
               for effect in ironclad_dict.CARD_LIBRARY[key]["special"])
    ]
    num_cards = random.randint(0, max_extra_cards)
    selected_keys = random.sample(eligible_keys, min(num_cards, len(eligible_keys)))
    starter_deck.extend([{'name': key} for key in selected_keys])
    # Events can upgrade cards and add curses
    for i in random.sample(range(len(starter_deck)), random.choice([0, 0, 1, 2, 3])):
        starter_deck[i] = GameLogic.upgrade(starter_deck[i])
    if random.random() < 0.2:
        starter_deck.append({'name': random.choice(list(ironclad_dict.CURSE_LIBRARY))})
    return starter_deck

def get_random_relics(max_relics=3):
    """Burning Blood plus a few random relics, with their counters somewhere in the middle."""
    owned = {'Burning Blood': 0}
    for _ in range(random.randint(0, max_relics)):
        name = relic_data.roll_relic(owned)
        owned[name] = relic_data.STARTING_COUNTER.get(name, 0)
        if name in relic_data.COUNTERS:
            owned[name] = random.randrange(relic_data.COUNTERS[name])
    return owned


# 1. Neural Network
class DQN(nn.Module):
    def __init__(self, state_dim=36, action_dim=11):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(state_dim, 256),
            nn.LayerNorm(256),
            nn.ReLU(),
            nn.Linear(256, 256),
            nn.LayerNorm(256),
            nn.ReLU(),
            nn.Linear(256, 128),
            nn.ReLU(),
            nn.Linear(128, action_dim)
        )

    def forward(self, x):
        return self.net(x)


# 2. Replay Buffer
class ReplayBuffer:
    def __init__(self, capacity=50000):
        self.buffer = deque(maxlen=capacity)

    def push(self, state, action, reward, next_state, done, next_legal_actions, is_aoe=False):
        # Remember which actions are legal next, so the target never uses an illegal one
        next_legal = np.zeros(ACTION_DIM, dtype=bool)
        next_legal[next_legal_actions] = True
        transition = (state, action, reward, next_state, done, next_legal)
        for _ in range(5 if is_aoe else 1):
            self.buffer.append(transition)

    def sample(self, batch_size):
        batch = random.sample(self.buffer, batch_size)
        states, actions, rewards, next_states, dones, next_legal = zip(*batch)
        return (np.array(states), np.array(actions), np.array(rewards),
                np.array(next_states), np.array(dones), np.array(next_legal))

    def __len__(self):
        return len(self.buffer)


# 3. Agent
class DQNAgent:
    def __init__(self, state_dim=36, action_dim=11, lr=0.0001):
        self.policy_net = DQN(state_dim, action_dim)
        self.target_net = DQN(state_dim, action_dim)
        self.target_net.load_state_dict(self.policy_net.state_dict())

        self.optimizer = optim.Adam(self.policy_net.parameters(), lr=lr)
        self.memory = ReplayBuffer()

        self.epsilon = 1.0
        self.epsilon_decay = 0.9998
        self.epsilon_min = 0.01
        self.gamma = 0.95
        self.batch_size = 256
        self.warmup = 0     # steps to collect before learning starts

    def select_action(self, state, legal_actions):
        if random.random() < self.epsilon:
            return random.choice(legal_actions)

        with torch.no_grad():
            state_t = torch.FloatTensor(state).unsqueeze(0)
            q_values = self.policy_net(state_t).squeeze()
            mask = torch.full_like(q_values, float('-inf'))
            mask[legal_actions] = q_values[legal_actions]
            return mask.argmax().item()

    def train_step(self):
        if len(self.memory) < max(self.batch_size, self.warmup):
            return

        states, actions, rewards, next_states, dones, next_legal = self.memory.sample(self.batch_size)

        states = torch.FloatTensor(states)
        actions = torch.LongTensor(actions)
        rewards = torch.FloatTensor(rewards)
        next_states = torch.FloatTensor(next_states)
        dones = torch.FloatTensor(dones)
        next_legal = torch.BoolTensor(next_legal)

        current_q = self.policy_net(states).gather(1, actions.unsqueeze(1)).squeeze()

        with torch.no_grad():
            next_q = self.target_net(next_states).masked_fill(~next_legal, float('-inf'))
            max_next_q = next_q.max(1)[0]
            target_q = rewards + (1 - dones) * self.gamma * max_next_q

        loss = nn.SmoothL1Loss()(current_q, target_q)
        self.optimizer.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(self.policy_net.parameters(), max_norm=10)
        self.optimizer.step()

        return loss.item()

    def update_target_network(self):
        self.target_net.load_state_dict(self.policy_net.state_dict())


def play_fight(agent, deck, enemies, player_hp, max_hp=80, learn=True, relics=None, room='normal'):
    """
    Play one fight to the end. With learn=True every step is stored and trained on.
    relics is {name: counter}; room is 'normal', 'elite' or 'boss'.
    Returns (won, final state vector, total reward).
    """
    enemies = shuffle_enemies(enemies)
    vector = GameLogic.start_combat(deck, enemies, player_hp, max_hp, relics, room)
    state = GameLogic.encode_state(vector, enemies, vector['hand'])
    total_reward = 0
    done = False

    for _ in range(MAX_FIGHT_STEPS):
        action = agent.select_action(state, GameLogic.get_legal_actions(vector, enemies))
        vector, enemies, reward, done = GameLogic.step(vector, enemies, action)
        next_state = GameLogic.encode_state(vector, enemies, vector['hand'])
        total_reward += reward

        if learn:
            action_type, _, _ = GameLogic.decode_action(action, MAX_MONSTERS)
            agent.memory.push(state, action, reward, next_state, done,
                              GameLogic.get_legal_actions(vector, enemies),
                              is_aoe=(action_type == 'multi'))
            agent.train_step()

        state = next_state
        if done:
            break

    return done and vector['player_hp'] > 0, vector, total_reward


# 4. Training Loop
def train(num_episodes=10000):
    agent = DQNAgent(state_dim=DIMENSIONS, action_dim=ACTION_DIM)
    recent_rewards = deque(maxlen=100)
    recent_wins = deque(maxlen=100)
    recent_nob_results = deque(maxlen=100)  # only populated on Nob fights
    total_wins = 0

    for episode in range(num_episodes):
        room, enemies = sample_room()
        is_nob = any(e['name'] == 'Gremlin Nob' for e in enemies)
        # Fights in a run start at any HP, not just full
        won, _, total_reward = play_fight(agent, get_early_deck(), enemies,
                                          player_hp=random.randint(30, 80),
                                          relics=get_random_relics(), room=room)

        # Update epsilon
        agent.epsilon = max(agent.epsilon_min, agent.epsilon * agent.epsilon_decay)

        # Track results
        if won:
            total_wins += 1
        recent_wins.append(1 if won else 0)
        recent_rewards.append(total_reward)

        if is_nob:
            recent_nob_results.append(1 if won else 0)

        # Target network update
        if episode % 300 == 0:
            agent.update_target_network()

        # Checkpoint
        if episode % 1000 == 0 and episode > 0:
            torch.save(agent.policy_net.state_dict(), f"checkpoint_{episode}.pth")
            print(f"  >>> Checkpoint saved: checkpoint_{episode}.pth")

        # Logging
        if episode % 100 == 0:
            avg_reward = sum(recent_rewards) / len(recent_rewards)
            win_rate = sum(recent_wins) / len(recent_wins)
            nob_rate = sum(recent_nob_results) / len(recent_nob_results) if recent_nob_results else 0.0
            overall_win_rate = total_wins / (episode + 1)

            print(
                f"Ep {episode:5d} | "
                f"Avg Reward: {avg_reward:7.2f} | "
                f"Win Rate (100): {win_rate:.2%} | "
                f"Nob Win Rate (100): {nob_rate:.2%} | "
                f"Overall Win: {overall_win_rate:.2%} | "
                f"Epsilon: {agent.epsilon:.3f}"
            )

    torch.save(agent.policy_net.state_dict(), "trained_model.pth")
    print("Model saved!")


def _describe_action(action, vector, enemies):
    action_type, card_idx, enemy_idx = GameLogic.decode_action(action, MAX_MONSTERS)

    options = GameLogic.pending_options(vector)
    if options is not None:
        return f"Choose {options[card_idx]['name']} for {vector['queue'][0]['effect']} (action {action})"

    if action_type == 'end_turn':
        return f"END TURN (action {action})"
    elif action_type == 'single':
        card_name = vector['hand'][card_idx]['name'] if card_idx < len(vector['hand']) else '?'
        target_name = enemies[enemy_idx]['name'] if enemy_idx < len(enemies) else '?'
        return f"Play {card_name} → {target_name} [card={card_idx}, enemy={enemy_idx}] (action {action})"
    else:
        card_name = vector['hand'][card_idx]['name'] if card_idx < len(vector['hand']) else '?'
        return f"Play {card_name} (AoE/self) [card={card_idx}] (action {action})"


def play_trained_agent(think=False, agent=None, preset_enemies=None):
    if agent is None:
        agent = DQNAgent(state_dim=DIMENSIONS, action_dim=ACTION_DIM)
        agent.policy_net.load_state_dict(torch.load("trained_model.pth"))
        agent.policy_net.eval()
        agent.epsilon = 0.0

    if preset_enemies is None:
        enemies = sample_encounter()
    else:
        enemies = preset_enemies.copy()
    enemies = shuffle_enemies(enemies)
    vector = GameLogic.start_combat(get_early_deck(), enemies, player_hp=50)
    state = GameLogic.encode_state(vector, enemies, vector['hand'])

    done = False
    step_num = 0

    if think:
        print("=" * 60)
        print("GAME START")
        print("=" * 60)
        print(f"Player HP: {vector['player_hp']}")
        for i, e in enumerate(enemies):
            print(f"Enemy {i} ({e['name']}): HP={e['hp']}")
        print(f"Starting hand: {[c['name'] for c in vector['hand']]}")
        print()

    while not done:
        if think:
            print(f"\n--- Step {step_num} ---")
            print(f"Player: HP={vector['player_hp']}, Block={vector['block']}, Energy={vector['energy']}")
            for i, e in enumerate(enemies):
                if e['name'] != 'ERR':
                    print(f"Enemy {i} ({e['name']}): HP={e['hp']}, Intent={e.get('intent')}, Damage={e.get('intentDamage', 0)}")
            print(f"Hand: {[c['name'] for c in vector['hand']]}")

        legal_actions = GameLogic.get_legal_actions(vector, enemies)

        if think:
            with torch.no_grad():
                state_t = torch.FloatTensor(state).unsqueeze(0)
                q_values = agent.policy_net(state_t).squeeze().numpy()

            print("Q-values for legal actions:")
            for a in legal_actions:
                desc = _describe_action(a, vector, enemies)
                print(f"  {desc}: {q_values[a]:.3f}")
            best = legal_actions[np.argmax(q_values[legal_actions])]
            print(f"  → Best: {q_values[best]:.3f}")

        action = agent.select_action(state, legal_actions)

        if think:
            print(f">>> Agent chose: {_describe_action(action, vector, enemies)}")
            action_type, card_idx, enemy_idx = GameLogic.decode_action(action, MAX_MONSTERS)
            if (GameLogic.pending_options(vector) is None and action_type in ('single', 'multi')
                    and card_idx < len(vector['hand'])):
                card_data = GameLogic.resolve_card(vector['hand'][card_idx], vector)
                print(f"    Cost: {card_data['cost']}, Damage: {card_data['damage']}, Block: {card_data['block']}")

        next_vector, next_enemies, reward, done = GameLogic.step(vector, enemies, action)
        next_state = GameLogic.encode_state(next_vector, next_enemies, next_vector['hand'])

        if think:
            print(f"Reward: {reward:.2f}")

        state = next_state
        vector = next_vector
        enemies = next_enemies
        step_num += 1

    if think:
        print("\n" + "=" * 60)
        if vector['player_hp'] > 0:
            print("AGENT WON!")
        else:
            print("AGENT LOST!")
        print(f"Final Player HP: {vector['player_hp']}")
        for i, e in enumerate(enemies):
            if e['name'] != 'ERR':
                print(f"Final Enemy {i} ({e['name']}) HP: {e['hp']}")
        print("=" * 60)

    return vector['player_hp']

def eval_all_checkpoints(num_rounds=100):
    import os
    checkpoints = ["checkpoint_1000.pth", "checkpoint_2000.pth", "checkpoint_3000.pth",
                   "checkpoint_4000.pth", "checkpoint_5000.pth", "checkpoint_6000.pth",
                   "checkpoint_7000.pth", "checkpoint_8000.pth", "checkpoint_9000.pth",
                   "trained_model.pth"]

    # Pre-generate fixed encounters for fair comparison across all checkpoints
    fixed_encounters = [sample_encounter() for _ in range(num_rounds)]

    agent = DQNAgent(state_dim=DIMENSIONS, action_dim=ACTION_DIM)
    agent.epsilon = 0.0

    print(f"\n{'Checkpoint':<25} {'Win Rate':<15} {'Avg Damage Taken'}")
    print("-" * 55)

    for ckpt in checkpoints:
        if not os.path.exists(ckpt):
            print(f"{ckpt:<25} not found, skipping")
            continue

        agent.policy_net.load_state_dict(torch.load(ckpt))
        agent.policy_net.eval()

        hp_results = []
        for enemies in fixed_encounters:
            hp_results.append(play_trained_agent(think=False, agent=agent, preset_enemies=enemies))

        wins = sum(1 for h in hp_results if h > 0)
        avg_damage = 50 - average(hp_results)
        print(f"{ckpt:<25} {wins}/{num_rounds} ({wins/num_rounds:.2%})    {avg_damage:.2f}")



if __name__ == "__main__":
    #train()
    # Backup trained model before eval
    import shutil
    shutil.copy("trained_model.pth", "trained_model_backup.pth")

    play_trained_agent(think=True)
    #eval_all_checkpoints(100)