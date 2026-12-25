import collections
import random

import numpy as np
import torch

import act1
import ironclad_dict
from EnemyFactory import ENCOUNTER_POOLS, ENEMY_NAMES, EnemyFactory, sample_encounter
from GameLogic import GameLogic
from events import Option, RunState
from train import DIMENSIONS, DQNAgent, ACTION_DIM, shuffle_enemies

SELF, END = 50, 60  # untargeted card in slot 0, and end turn


def eq(actual, expected):
    assert actual == expected, f"expected {expected}, got {actual}"


def names(pile):
    return [c["name"] for c in pile]


def start(hand, enemies, **state):
    vector = {"player_hp": 80, "block": 0, "energy": 3, "hand": [{"name": c} for c in hand],
              "draw_pile": [], "discard_pile": [], **state}
    return GameLogic.new_state(vector), enemies


def act(state, action):
    vector, enemies = state
    assert action in GameLogic.get_legal_actions(vector, enemies), f"{action} is not legal"
    return GameLogic.step(vector, enemies, action)[:2]


def with_move(name, move, **stats):
    """An enemy about to use a particular move."""
    e = EnemyFactory.create(name)
    e["history"] = []
    EnemyFactory.set_move(e, move)
    e.update(stats)
    return e


def moves_used(name, turns, **overrides):
    e = EnemyFactory.create(name)
    e.update(overrides)
    for _ in range(turns - 1):
        EnemyFactory.update_intent(e)
    return e["history"]


def test_fixed_patterns():
    eq(moves_used("Cultist", 4), ["Incantation"] + ["Dark Strike"] * 3)
    eq(moves_used("Gremlin Wizard", 8), ["Charging"] * 2 + ["Ultimate Blast"] + ["Charging"] * 3
       + ["Ultimate Blast", "Charging"])
    eq(moves_used("Lagavulin", 7), ["Sleep"] * 3 + ["Attack", "Attack", "Siphon Soul", "Attack"])
    eq(moves_used("Slime Boss", 4), ["Goop Spray", "Preparing", "Slam", "Goop Spray"])
    eq(moves_used("The Guardian", 5), ["Charging Up", "Fierce Bash", "Vent Steam", "Whirlwind", "Charging Up"])
    eq(moves_used("Hexaghost", 10, divider_damage=5),
       ["Activate", "Divider", "Sear", "Tackle", "Sear", "Inflame", "Tackle", "Sear", "Inferno", "Sear"])


def test_random_patterns():
    limits = {("Jaw Worm", "Chomp"): 1, ("Jaw Worm", "Bellow"): 1, ("Jaw Worm", "Thrash"): 2,
              ("Gremlin Nob", "Bull Rush"): 2, ("Red Louse", "Bite"): 2, ("Red Louse", "Grow"): 2,
              ("Fungi Beast", "Bite"): 2, ("Fungi Beast", "Grow"): 1, ("Blue Slaver", "Stab"): 2,
              ("Acid Slime (M)", "Tackle"): 1, ("Spike Slime (L)", "Lick"): 2}
    for (name, move), limit in limits.items():
        history = moves_used(name, 600)
        longest = max(len(run) for run in "".join("x" if m == move else " " for m in history).split())
        eq((name, move, longest), (name, move, limit))
    eq(moves_used("Red Slaver", 300).count("Entangle"), 1)
    eq(moves_used("Looter", 3)[:2], ["Mug", "Mug"])


def test_player_debuffs():
    # Weak lowers attacks, Frail lowers card block, and both wear off
    s = start(["Strike_R", "Defend_R"], [with_move("Fat Gremlin", "Smash", hp=40)], weak=1, frail=1)
    s = act(act(s, 0), SELF)
    eq((s[1][0]["hp"], s[0]["block"]), (36, 3))
    s = act(s, END)
    eq((s[0]["weak"], s[0]["frail"], s[0]["player_hp"]), (1, 0, 79))   # Smash applied new Weak
    s = act(start(["Strike_R"], [with_move("Red Slaver", "Entangle")]), END)
    eq(GameLogic.get_legal_actions(*s), [END])                         # entangled: no attacks
    eq(act(s, END)[0]["entangled"], 0)


def test_siphon_soul():
    s = act(start(["Defend_R", "Strike_R"], [with_move("Lagavulin", "Siphon Soul", asleep=0)]), END)
    eq((s[0]["strength"], s[0]["dexterity"]), (-1, -1))
    i = names(s[0]["hand"]).index("Defend_R")
    eq(act(s, SELF + i)[0]["block"], 4)


def test_status_cards_from_enemies():
    s = act(start([], [with_move("Sentry", "Bolt")]), END)
    eq(names(s[0]["hand"]), ["Dazed", "Dazed"])
    s = act(start([], [with_move("Slime Boss", "Goop Spray")]), END)
    s = act(s, SELF)                                                   # Slimed costs 1 and exhausts
    eq((s[0]["energy"], names(s[0]["exhaust_pile"])), (2, ["Slimed"]))
    ghost = with_move("Hexaghost", "Inferno")
    ghost["history"] = ["Activate", "Divider"] + ["Sear"] * 6 + ["Inferno"]
    s = act(start([], [ghost], discard_pile=[{"name": "Burn"}]), END)
    eq([c["upgraded"] for c in s[0]["hand"]], [1] * 4)
    eq(act(s, END)[0]["player_hp"], 80 - 12 - 4 * 4 - 6)               # upgraded Burns, then Sear


def test_lagavulin():
    s = start(["Strike_R"], [EnemyFactory.create("Lagavulin")])
    s = act(act(s, 0), END)                                            # block absorbs the hit
    eq((s[1][0]["asleep"], s[1][0]["block"]), (1, 8))
    s = act(start(["Bash", "Strike_R"], [EnemyFactory.create("Lagavulin")]), 0)
    s = act(s, 0)
    eq((s[1][0]["asleep"], s[1][0]["metallicize"], s[1][0]["history"][-1]), (0, 0, "Stunned"))
    eq(act(s, END)[1][0]["history"][-1], "Attack")


def test_sentries():
    s = act(start(["Bash", "Clothesline"], [with_move("Sentry", "Beam")], energy=4), 0)
    eq((s[1][0]["artifact"], s[1][0]["vulnerable"]), (0, 0))
    eq(act(s, 0)[1][0]["weak"], 2)
    trio = sample_encounter("elite", exclude=["Gremlin Nob", "Lagavulin"])[1]
    eq([e["history"][0] for e in trio], ["Bolt", "Beam", "Bolt"])


def test_louse_curl_varies():
    assert len({EnemyFactory.create("Red Louse")["curl"] for _ in range(100)}) == 5
    s = act(start(["Strike_R"], [with_move("Green Louse", "Spit Web", hp=15, curl=5)]), 0)
    eq((s[1][0]["block"], s[1][0]["curl"]), (5, 0))


def test_angry_and_spore_cloud():
    s = act(start(["Twin Strike"], [with_move("Mad Gremlin", "Scratch")]), 0)
    eq((s[1][0]["strength"], s[1][0]["intentDamage"]), (2, 6))
    s = act(start(["Strike_R"], [with_move("Fungi Beast", "Bite", hp=3), with_move("Fungi Beast", "Bite")]), 0)
    eq(s[0]["vulnerable"], 2)
    eq(act(s, END)[0]["player_hp"], 80 - 9)


def test_slime_split():
    slime = with_move("Acid Slime (L)", "Tackle", hp=40, max_hp=68)
    s = start(["Strike_R"], [slime] + [EnemyFactory.dummy_monster()] * 4)
    s = act(s, 0)
    eq(s[1][0]["history"][-1], "Split")                                # 34 of 68 is half
    s = act(s, END)
    living = [e for e in s[1] if e["hp"] > 0]
    eq([(e["name"], e["hp"], len(e["history"])) for e in living], [("Acid Slime (M)", 34, 1)] * 2)
    eq((s[0]["player_hp"], len(s[1])), (80, 5))
    boss = with_move("Slime Boss", "Slam", hp=71)
    s = act(act(start(["Strike_R"], [boss]), 0), END)
    eq([(e["name"], e["hp"]) for e in s[1]], [("Spike Slime (L)", 65), ("Acid Slime (L)", 65)])


def test_guardian():
    s = start(["Bludgeon", "Strike_R"], [with_move("The Guardian", "Fierce Bash")], energy=9)
    s = act(s, 0)
    eq((s[1][0]["hp"], s[1][0]["block"], s[1][0]["history"][-1]), (208, 20, "Defensive Mode"))
    s = act(s, END)
    eq((s[0]["player_hp"], s[1][0]["sharp_hide"], s[1][0]["history"][-1]), (80, 3, "Roll Attack"))
    i = names(s[0]["hand"]).index("Strike_R")
    s = act(s, i * 5)
    eq(s[0]["player_hp"], 77)                                          # Sharp Hide
    s = act(act(s, END), END)
    eq((s[1][0]["sharp_hide"], s[1][0]["mode_shift"], s[1][0]["history"][-1]), (0, 40, "Whirlwind"))


def test_hexaghost_divider():
    s = act(start([], [EnemyFactory.create("Hexaghost")]), END)
    eq((s[1][0]["intentDamage"], s[1][0]["intentHits"]), (7, 6))       # 80 // 12 + 1


def test_shield_gremlin():
    s = act(start([], [with_move("Shield Gremlin", "Protect"), with_move("Sneaky Gremlin", "Puncture")]), END)
    eq([e["block"] for e in s[1]], [0, 7])
    s = act(start([], [with_move("Shield Gremlin", "Protect")]), END)
    eq((s[1][0]["block"], s[1][0]["history"][-1]), (7, "Shield Bash"))


def test_looter_escapes():
    v, e = start([], [with_move("Looter", "Escape")])
    _, e2, reward, done = GameLogic.step(v, e, END)
    eq((done, e2[0]["escaped"]), (True, True))
    _, _, kill_reward, _ = GameLogic.step(*start(["Bludgeon"], [with_move("Looter", "Mug", hp=5)]), 0)
    assert reward < kill_reward


def test_network_sees_mechanics():
    encode = lambda e: GameLogic.encode_enemy(e)
    nob = EnemyFactory.create("Gremlin Nob")
    assert encode(nob) != encode({**nob, "enrage": 2})
    empty, _ = start([], [])
    full = {**empty, "draw_pile": [{"name": "Bash"}]}
    assert GameLogic.encode_player(empty) != GameLogic.encode_player(full)
    for name in ENEMY_NAMES:
        s = start(["Strike_R"], shuffle_enemies([EnemyFactory.create(name)]))
        eq(len(GameLogic.encode_state(s[0], s[1], s[0]["hand"])), DIMENSIONS)


def test_encounters():
    for pool, options in ENCOUNTER_POOLS.items():
        for _, name, make in options:
            for _ in range(20):
                assert 1 <= len(make()) <= 5, name
    for _ in range(100):
        assert sample_encounter("easy", exclude=["Cultist", "Jaw Worm"])[0] in ("2 Louses", "Small Slimes")


def test_card_rewards():
    counts = collections.Counter()
    for _ in range(3000):
        rewards = act1.CardRewards()
        cards = rewards.roll()
        eq(len(set(cards)), 3)
        counts.update("Rare" if c in ironclad_dict.CARD_RARITIES["Rare"] else "other" for c in cards)
    eq(counts["Rare"], 0)                                              # impossible in the first reward
    rewards = act1.CardRewards()
    rarities = collections.Counter(rewards.roll_rarity() for _ in range(20000))
    assert 0.02 < rarities["Rare"] / 20000 < 0.08, rarities
    offered = {c for v in ironclad_dict.CARD_RARITIES.values() for c in v}
    eq(offered, set(ironclad_dict.CARD_LIBRARY) - {"Strike_R", "Defend_R", "Bash"})


def test_run():
    agent = DQNAgent(DIMENSIONS, ACTION_DIM)
    agent.epsilon = 1.0
    seen = set()
    for _ in range(60):
        run = act1.play_run(agent, act1.random_policy)
        seen.add(run["fights_won"])
        eq(run["cleared"], run["hp"] > 0)
        eq(run["cleared"], run["died_to"] is None)
        assert 0 <= run["result"] <= 2 and run["hp"] <= run["max_hp"]
        if run["cleared"]:
            eq(run["fights_won"], 6)
    assert len(seen) > 1
    # With everything else switched off, a skipping player keeps the starter deck
    eq(len(act1.play_run(agent, act1.skip_policy, features=frozenset())["deck"]), 10)


def test_planner_learns():
    random.seed(0), np.random.seed(0), torch.manual_seed(0)
    planner = act1.RunPlanner(lr=0.002)
    states, results = [], []
    for _ in range(400):                                               # Bludgeon good, Clash bad
        run = RunState()
        card = random.choice(["Bludgeon", "Clash", None])
        if card:
            run.add_card(card)
        states.append(planner.encode(run))
        results.append({"Bludgeon": 1.0, "Clash": 0.0, None: 0.5}[card])
    planner.fit(np.stack(states), np.array(results, dtype=np.float32), steps=300)
    take = lambda c: Option(f"Take {c}", lambda run, d: run.add_card(c))
    run = RunState()
    eq(planner.choose(run, [take("Clash"), take("Bludgeon"), Option("Skip")]), 1)
    eq(planner.choose(run, [take("Clash"), Option("Skip")]), 1)
    eq(len(run.deck), 10)                                              # planning leaves the run alone
    eq(planner.decide(run, [take("Clash"), take("Bludgeon")]), "Take Bludgeon")
    eq(len(run.deck), 11)


if __name__ == "__main__":
    tests = [(n, f) for n, f in list(globals().items()) if n.startswith("test_")]
    passed = 0
    for name, fn in tests:
        try:
            fn()
            passed += 1
            print(f"  PASS  {name}")
        except AssertionError as err:
            print(f"  FAIL  {name}: {err}")
    print(f"\n{passed}/{len(tests)} passed")
