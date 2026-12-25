from GameLogic import GameLogic
from EnemyFactory import EnemyFactory
from train import ACTION_DIM, DIMENSIONS, DQNAgent, deal_opening_hand, get_early_deck
import numpy as np
import torch


def play(names, enemies=None, end_turn=False, draw_pile=(), **player):
    """Play the named cards in order against enemy 0, optionally ending the turn after."""
    vector = {"player_hp": 50, "block": 0, "energy": 3, "discard_pile": [],
              "hand": [{"name": n} for n in names],
              "draw_pile": [{"name": n} for n in draw_pile], **player}
    enemies = enemies or [EnemyFactory.create("Cultist")]
    for name in names:
        single = GameLogic.vectorize_card(name)["target_single"] == 1
        vector, enemies, _, _ = GameLogic.step(vector, enemies, 0 if single else 50)
    if end_turn:
        vector, enemies, _, _ = GameLogic.step(vector, enemies, 60)
    return vector, enemies


def attacker(name="Cultist", hp=60, damage=10, **stats):
    e = EnemyFactory.create(name)
    e.update(EnemyFactory.empty_intent())
    e.update({"hp": hp, "max_hp": hp, "intent": "ATTACK", "intentDamage": damage,
              "base_damage": damage, "intentHits": 1, **stats})
    return e


def eq(actual, expected):
    assert actual == expected, f"expected {expected}, got {actual}"


def names(pile):
    return [c["name"] for c in pile]


def test_vulnerable():
    _, e = play(["Bash", "Strike_R"], [attacker()])
    eq((e[0]["hp"], e[0]["vulnerable"]), (60 - 8 - 9, 2))      # Bash itself is not boosted
    _, e = play(["Bash"], [attacker()], end_turn=True)
    eq((e[0]["vulnerable"], e[0]["is_vulnerable"]), (1, 1))    # survives the new intent
    _, e = play(["Thunderclap"], [attacker(), attacker()], end_turn=True)
    eq([x["vulnerable"] for x in e], [0, 0])


def test_weak():
    v, e = play(["Clothesline"], [attacker()], end_turn=True)
    eq((v["player_hp"], e[0]["weak"]), (50 - 7, 1))
    eq(e[0]["intentDamage"], 4)                                # Dark Strike 6 -> 4
    v, _ = play(["Intimidate"], [attacker(), attacker()], end_turn=True)
    eq((v["player_hp"], names(v["exhaust_pile"])), (50 - 14, ["Intimidate"]))


def test_nob():
    nob = EnemyFactory.create("Gremlin Nob")
    _, e = play(["Defend_R"], [nob], end_turn=True)
    eq((e[0]["strength"], e[0]["enrage"]), (0, 2))             # not enraged until he acts
    damage = e[0]["intentDamage"]
    _, e = play(["Defend_R", "Strike_R"], e)
    eq((e[0]["strength"], e[0]["intentDamage"]), (2, damage + 2))
    v, e = play([], [attacker("Gremlin Nob", applies_vulnerable=2)], end_turn=True)
    eq((v["player_hp"], v["vulnerable"], e[0]["vulnerable"]), (40, 2, 0))
    v, _ = play([], [attacker()], end_turn=True, vulnerable=2)
    eq((v["player_hp"], v["vulnerable"]), (35, 1))


def test_exhaust_and_powers_leave_deck():
    v, _ = play(["Pummel", "Inflame", "Strike_R"], [attacker()])
    eq((names(v["exhaust_pile"]), names(v["discard_pile"])), (["Pummel"], ["Strike_R"]))


def test_ethereal():
    vector = {"player_hp": 50, "block": 0, "energy": 3, "draw_pile": [], "discard_pile": [],
              "hand": [{"name": "Carnage"}, {"name": "Strike_R"}]}
    v, _, _, _ = GameLogic.step(vector, [attacker()], 60)
    eq((names(v["exhaust_pile"]), names(v["hand"])), (["Carnage"], ["Strike_R"]))
    v, _ = play(["Carnage"], [attacker()])
    eq((names(v["exhaust_pile"]), names(v["discard_pile"])), ([], ["Carnage"]))


def test_strength():
    _, e = play(["Inflame", "Twin Strike"], [attacker()])
    eq(e[0]["hp"], 60 - 14)
    _, e = play(["Inflame", "Heavy Blade"], [attacker()])
    eq(e[0]["hp"], 60 - 20)
    v, e = play(["Flex", "Limit Break", "Strike_R"], [attacker()], end_turn=True)
    eq((e[0]["hp"], v["strength"], v["temp_strength"]), (60 - 10, 2, 0))
    v, _ = play(["Demon Form"], [attacker()], end_turn=True)
    eq(v["strength"], 2)


def test_targeted_skills():
    v, _ = play(["Spot Weakness"], [attacker()])
    eq(v["strength"], 3)
    v, _ = play(["Spot Weakness"], [EnemyFactory.test_buffer()])
    eq(v["strength"], 0)
    v, e = play(["Disarm"], [attacker()], end_turn=True)
    eq((v["player_hp"], e[0]["strength"], e[0]["intentDamage"]), (42, -2, 4))


def test_rupture():
    v, e = play(["Rupture", "Hemokinesis", "Strike_R"], [attacker()])
    eq((v["player_hp"], v["strength"], e[0]["hp"]), (48, 1, 60 - 15 - 7))


def test_energy():
    v, _ = play(["Bloodletting"], [attacker()])
    eq((v["energy"], v["player_hp"]), (5, 47))
    v, _ = play(["Seeing Red"], [attacker()])
    eq((v["energy"], names(v["exhaust_pile"])), (4, ["Seeing Red"]))
    v, _ = play(["Offering"], [attacker()], draw_pile=["Strike_R"] * 4)
    eq((v["energy"], v["player_hp"], len(v["hand"])), (5, 44, 3))
    v, _ = play(["Berserk"], [attacker()], end_turn=True)
    eq((v["energy"], v["vulnerable"], v["player_hp"]), (4, 1, 35))


def test_dropkick():
    v, _ = play(["Dropkick"], [attacker(vulnerable=1)], draw_pile=["Defend_R"])
    eq((v["energy"], names(v["hand"])), (3, ["Defend_R"]))
    v, _ = play(["Dropkick"], [attacker()], draw_pile=["Defend_R"])
    eq((v["energy"], names(v["hand"])), (2, []))


def test_hand_limit():
    vector = {"player_hp": 50, "block": 0, "energy": 3, "discard_pile": [],
              "hand": [{"name": "Offering"}] + [{"name": "Strike_R"}] * 9,
              "draw_pile": [{"name": "Defend_R"}] * 5}
    v, _, _, _ = GameLogic.step(vector, [attacker()], 50)
    eq((len(v["hand"]), len(v["draw_pile"])), (10, 4))


def test_enemy_block():
    for intent in ("ATTACK", "OTHER"):                         # Thrash and Bellow both block
        v, e = play([], [attacker(intent=intent, block=9, block_gain=5)], end_turn=True)
        eq(e[0]["block"], 5)                                   # old block expired, new block kept
        v, e, _, _ = GameLogic.step({**v, "hand": [{"name": "Strike_R"}]}, e, 0)
        eq((e[0]["hp"], e[0]["block"]), (59, 0))
    e[0]["block"], e[0]["block_gain"] = 5, 0
    _, e = play([], e, end_turn=True)
    eq(e[0]["block"], 0)


def test_opening_hand_keeps_whole_deck():
    for _ in range(100):
        deck = get_early_deck()
        hand, draw = deal_opening_hand(deck)
        eq(len(hand), 5)
        eq(sorted(names(hand + draw)), sorted(names(deck)))


def reward_for(card, hand=("Strike_R", "Strike_R"), enemies=None, **player):
    """Reward for playing one card with the given other cards in hand."""
    vector = {"player_hp": 50, "block": 0, "energy": 3, "draw_pile": [], "discard_pile": [],
              "hand": [{"name": n} for n in (card, *hand)], **player}
    single = GameLogic.vectorize_card(card)["target_single"] == 1
    return GameLogic.step(vector, enemies or [attacker()], 0 if single else 50)[2]


def test_reward_strength():
    eq(reward_for("Inflame"), 4.0)
    eq(reward_for("Inflame", enemies=[attacker(hp=20)]), 2.0)  # worth less late in a fight
    eq(reward_for("Demon Form"), 8.0)
    eq(reward_for("Flex"), 2.0)
    eq(reward_for("Flex", hand=["Defend_R"]), -3.0)            # no attack to use it on
    eq(reward_for("Limit Break", strength=3), 6.0)
    eq(reward_for("Limit Break"), -3.0)
    eq(reward_for("Spot Weakness"), 6.0)
    eq(reward_for("Spot Weakness", enemies=[attacker(intent="OTHER")]), -3.0)
    eq(reward_for("Disarm"), 4.0)


def test_reward_energy():
    eq(reward_for("Seeing Red", hand=["Bash", "Bash"]), 3.0)
    eq(reward_for("Seeing Red", hand=["Strike_R"]), -3.0)      # energy with nothing to buy


def test_reward_block_and_enrage():
    eq(reward_for("Defend_R"), 2.0)
    eq(reward_for("Impervious"), 4.0)                          # 10 incoming, not 30 block
    eq(reward_for("Defend_R", block=10), 0)
    eq(reward_for("Defend_R", enemies=[attacker(enrage=2)]), 2.0 - 4.0)


def test_reward_debuffs_every_target():
    one = reward_for("Intimidate")
    eq((one, reward_for("Intimidate", enemies=[attacker(), attacker()])), (2.0, 4.0))


def test_training_target_ignores_illegal_actions():
    agent = DQNAgent(DIMENSIONS, ACTION_DIM)
    agent.batch_size = 4
    # Target network that values every action at 1, except illegal action 7 at 1000
    last = agent.target_net.net[-1]
    torch.nn.init.zeros_(last.weight)
    torch.nn.init.ones_(last.bias)
    last.bias.data[7] = 1000
    # Policy network that predicts 0 for everything
    for p in agent.policy_net.net[-1].parameters():
        torch.nn.init.zeros_(p)

    state = np.zeros(DIMENSIONS, dtype=np.float32)
    for _ in range(4):
        agent.memory.push(state, 0, 0.0, state, False, [3, 60])
    # Target is 0.95 * 1, so smooth L1 loss is 0.95^2 / 2
    eq(round(agent.train_step(), 4), round(0.95 ** 2 / 2, 4))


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
