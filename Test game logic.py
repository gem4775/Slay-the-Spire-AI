from GameLogic import GameLogic
from EnemyFactory import EnemyFactory
from train import ACTION_DIM, DIMENSIONS, DQNAgent, get_early_deck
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
        state = GameLogic.start_combat(deck, [attacker()], player_hp=50)
        eq(len(state["hand"]), 5)
        eq(sorted(names(state["hand"] + state["draw_pile"])), sorted(names(deck)))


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


def cards(*card_names):
    return [{"name": n} for n in card_names]


def start(hand, enemies=None, **state):
    """A full state with the given hand (names or card dicts) and enemies."""
    hand = [{"name": c} if isinstance(c, str) else c for c in hand]
    vector = GameLogic.new_state({"player_hp": 50, "block": 0, "energy": 3, "hand": hand, **state})
    return vector, enemies or [attacker()]


def act(state, action):
    vector, enemies = state
    assert action in GameLogic.get_legal_actions(vector, enemies), f"{action} is not legal"
    return GameLogic.step(vector, enemies, action)[:2]


def hp(state):
    return [e["hp"] for e in state[1]]


SELF, END = 50, 60  # untargeted card / choice in slot 0, and end turn


def test_generated_cards():
    v, _ = act(start(["Anger"]), 0)
    eq(names(v["discard_pile"]), ["Anger", "Anger"])
    v, _ = act(start(["Wild Strike"], draw_pile=cards("Bash")), 0)
    eq(sorted(names(v["draw_pile"])), ["Bash", "Wound"])
    v, _ = act(start(["Reckless Charge"]), 0)
    eq(names(v["draw_pile"]), ["Dazed"])
    v, _ = act(start(["Power Through"]), SELF)
    eq((names(v["hand"]), v["block"]), (["Wound", "Wound"], 15))
    v, _ = act(start(["Immolate"]), SELF)
    eq(sorted(names(v["discard_pile"])), ["Burn", "Immolate"])


def test_status_cards():
    s = start(["Wound", "Dazed", "Burn"])
    eq(GameLogic.get_legal_actions(*s), [END])
    v, _ = act(start(["Wound", "Dazed", "Burn"], [EnemyFactory.create("Cultist")]), END)
    eq((v["player_hp"], names(v["exhaust_pile"])), (48, ["Dazed"]))


def test_state_dependent_damage():
    eq(hp(act(start(["Body Slam"], block=12), 0)), [48])
    eq(hp(act(start(["Perfected Strike", "Strike_R"], draw_pile=cards("Twin Strike", "Bash")), 0)),
       [60 - 6 - 2 * 3])
    s = act(start(["Whirlwind"], [attacker(), attacker()]), SELF)
    eq((hp(s), s[0]["energy"]), ([45, 45], 0))
    s = act(start([{"name": "Rampage"}]), 0)
    eq((hp(s), GameLogic.resolve_card(s[0]["discard_pile"][0], s[0])["damage"]), ([52], 13))
    s = start(["Blood for Blood"], energy=3)
    eq(GameLogic.get_legal_actions(*s), [END])
    s = act(start(["Bloodletting", "Blood for Blood"], energy=1), SELF)
    eq((hp(act(s, 0)), act(s, 0)[0]["energy"]), ([42], 0))


def test_clash():
    eq(GameLogic.get_legal_actions(*start(["Clash", "Defend_R"], energy=0)), [END])
    eq(hp(act(start(["Clash", "Strike_R"], energy=0), 0)), [46])


def test_sword_boomerang():
    s = act(start(["Sword Boomerang"], [attacker(), attacker()]), SELF)
    eq(sum(hp(s)), 120 - 9)


def test_exhaust_from_hand():
    s = act(start(["Fiend Fire", "Strike_R", "Defend_R"]), 0)
    eq((hp(s), names(s[0]["exhaust_pile"])), ([46], ["Strike_R", "Defend_R", "Fiend Fire"]))
    s = act(start(["Second Wind", "Strike_R", "Defend_R", "Wound"]), SELF)
    eq((s[0]["block"], names(s[0]["hand"])), (10, ["Strike_R"]))
    s = act(start(["Sever Soul", "Strike_R", "Defend_R"]), 0)
    eq((hp(s), names(s[0]["exhaust_pile"])), ([44], ["Defend_R"]))
    s = act(start(["True Grit", "Defend_R"]), SELF)
    eq((s[0]["block"], names(s[0]["exhaust_pile"])), (7, ["Defend_R"]))


def test_exhaust_powers():
    s = start(["Dark Embrace", "Feel No Pain", "Seeing Red"], energy=4, draw_pile=cards("Bash", "Anger"))
    s = act(act(act(s, SELF), SELF), SELF)
    eq((s[0]["block"], names(s[0]["hand"])), (3, ["Bash"]))
    s = act(start(["Second Wind", "Sentinel"]), SELF)
    eq(s[0]["energy"], 4)
    # Cards drawn from ethereal cards at end of turn are kept
    v, _ = act(start(["Dazed"], powers={"draw_on_exhaust": 1}, draw_pile=cards(*["Bash"] * 9)), END)
    eq(len(v["hand"]), 6)


def test_corruption():
    s = act(start(["Corruption", "Impervious", "Defend_R"]), SELF)
    s = act(s, SELF + 1)
    eq((s[0]["energy"], s[0]["block"], names(s[0]["exhaust_pile"])), (0, 5, ["Defend_R"]))


def test_draw_effects():
    s = act(start(["Battle Trance", "Pommel Strike"], draw_pile=cards(*["Bash"] * 6)), SELF)
    eq(len(s[0]["hand"]), 4)
    s = act(s, 0)
    eq(len(s[0]["hand"]), 3)                                   # no more draw this turn
    eq(len(act(s, END)[0]["hand"]), 5)                         # but next turn is normal
    s = start(["Shrug It Off"], powers={"draw_on_status": 1, "damage_all_on_status_or_curse": 6},
              draw_pile=cards("Wound", "Burn", "Bash", "Anger"))
    s = act(s, SELF)
    eq((names(s[0]["hand"]), hp(s)), (["Wound", "Burn", "Bash"], [48]))


def test_block_effects():
    eq(act(start(["Entrench"], block=7), SELF)[0]["block"], 14)
    eq(act(start(["Entrench"], block=600), SELF)[0]["block"], 999)
    s = act(act(start(["Rage", "Twin Strike", "Defend_R"]), SELF), 0)
    eq(s[0]["block"], 3)
    eq(act(s, END)[0]["this_turn"], {})
    s = act(start(["Barricade"], [attacker(damage=4)], block=20), SELF)
    eq(act(s, END)[0]["block"], 16)
    s = act(act(start(["Metallicize"]), SELF), END)
    eq(s[0]["player_hp"], 43)
    eq(hp(act(act(start(["Juggernaut", "Defend_R"]), SELF), SELF)), [55])


def test_flame_barrier():
    s = act(start(["Flame Barrier"], [attacker(damage=5, intentHits=3, block_gain=6)]), SELF)
    s = act(s, END)
    eq((hp(s), s[0]["player_hp"], s[1][0]["block"]), ([48], 47, 6))
    s = act(act(start(["Flame Barrier"], [attacker(damage=20, intentHits=3, hp=4)]), SELF), END)
    eq((hp(s), s[0]["player_hp"]), ([0], 42))                  # dies on the first hit


def test_turn_powers():
    s = act(act(start(["Combust"], [attacker(), attacker()]), SELF), END)
    eq((hp(s), s[0]["player_hp"]), ([55, 55], 29))
    s = start(["Brutality"], [EnemyFactory.create("Cultist")], draw_pile=cards(*["Bash"] * 9))
    s = act(act(s, SELF), END)
    eq((s[0]["player_hp"], len(s[0]["hand"])), (49, 6))
    s = act(act(start(["Combust"], [attacker(hp=5)]), SELF), END)
    eq((hp(s), s[0]["player_hp"]), ([0], 49))                  # enemy dies before attacking


def test_healing():
    s = act(start(["Feed"], [attacker(hp=10), attacker()]), 0)
    eq((s[0]["player_hp"], s[0]["max_hp"]), (53, 83))
    eq(act(start(["Feed"]), 0)[0]["max_hp"], 80)
    s = act(start(["Reaper"], [attacker(hp=2), attacker(block=1)]), SELF)
    eq(s[0]["player_hp"], 55)                                  # 2 HP left + 3 unblocked
    eq(act(start(["Reaper"], player_hp=79), SELF)[0]["player_hp"], 80)


def test_double_tap():
    s = act(act(start(["Double Tap", "Strike_R", "Strike_R"]), SELF), 0)
    eq((hp(s), names(s[0]["discard_pile"])), ([48], ["Double Tap", "Strike_R"]))
    eq(hp(act(s, 0)), [42])                                    # only the next attack
    s = act(act(start(["Double Tap", "Rampage"]), SELF), 0)
    eq((hp(s), s[0]["discard_pile"][1]["bonus_damage"]), ([60 - 8 - 13], 10))
    s = act(act(start(["Double Tap", "Whirlwind"]), SELF), SELF)
    eq((hp(s), s[0]["energy"]), ([60 - 4 * 5], 0))             # both plays use X = 2
    s = act(act(start(["Double Tap", "Pummel"], powers={"block_on_exhaust": 3}), SELF), 0)
    eq((s[0]["block"], names(s[0]["exhaust_pile"])), (6, ["Pummel"]))


def test_havoc():
    s = act(start(["Havoc"], draw_pile=cards("Bash", "Anger")), SELF)
    eq((hp(s), s[0]["energy"], names(s[0]["exhaust_pile"])), ([52], 2, ["Bash"]))
    s = act(start(["Havoc"], draw_pile=cards("Wound")), SELF)
    eq(names(s[0]["exhaust_pile"]), ["Wound"])
    s = act(start(["Havoc"], draw_pile=cards("Whirlwind")), SELF)
    eq((hp(s), s[0]["energy"]), ([50], 2))
    s = act(start(["Havoc"], draw_pile=cards("Inflame")), SELF)
    eq((s[0]["strength"], s[0]["exhaust_pile"]), (2, []))


def test_infernal_blade():
    for _ in range(50):
        s = act(start(["Infernal Blade", "Wound"], energy=1), SELF)
        card = s[0]["hand"][1]
        assert card["name"] not in ("Feed", "Reaper", "Strike_R", "Bash")
        eq(GameLogic.resolve_card(card, s[0])["cost"], 0)
        v = act(s, END)[0]
        assert not any("free_this_turn" in c for c in v["hand"] + v["discard_pile"])


def test_choices():
    # Armaments: pick one of the different upgradable cards
    s = act(start(["Armaments", "Strike_R", "Strike_R", "Bash", "Wound"]), SELF)
    eq(GameLogic.get_legal_actions(*s), [50, 51])
    s = act(s, 51)
    eq((s[0]["queue"], s[0]["hand"][2]), ([], {"name": "Bash", "upgraded": 1}))
    eq(act(s, 2 * 5)[1][0]["vulnerable"], 3)
    # A single option is picked automatically
    s = act(start(["Burning Pact", "Wound"], draw_pile=cards("Bash", "Anger", "Clash")), SELF)
    eq((names(s[0]["exhaust_pile"]), names(s[0]["hand"])), (["Wound"], ["Bash", "Anger"]))
    # No options: the rest of the card still works
    s = act(start(["Burning Pact"], draw_pile=cards("Bash", "Anger")), SELF)
    eq(names(s[0]["hand"]), ["Bash", "Anger"])
    s = act(start(["Warcry", "Strike_R"], draw_pile=cards("Bash", "Anger")), SELF)
    s = act(s, 50)
    eq((names(s[0]["draw_pile"]), names(s[0]["hand"])), (["Strike_R", "Anger"], ["Bash"]))
    s = act(act(start(["Headbutt"], discard_pile=cards("Bash", "Anger")), 0), 51)
    eq((names(s[0]["draw_pile"]), names(s[0]["discard_pile"])), (["Anger"], ["Bash", "Headbutt"]))
    s = act(act(start(["Dual Wield", "Bash", "Inflame", "Defend_R"]), SELF), 51)
    eq(names(s[0]["hand"]), ["Bash", "Inflame", "Defend_R", "Inflame"])
    s = act(act(start(["Exhume"], exhaust_pile=cards("Bash", "Exhume", "Anger")), SELF), 50)
    eq((names(s[0]["hand"]), names(s[0]["exhaust_pile"])), (["Bash"], ["Exhume", "Anger", "Exhume"]))


def test_double_tap_headbutt():
    s = act(start(["Double Tap", "Headbutt"], discard_pile=cards("Bash", "Anger")), SELF)
    s = act(s, 0)
    eq(hp(s), [51])                                            # second play waits for the choice
    s = act(s, 50)
    eq((hp(s), names(GameLogic.pending_options(s[0]))), ([42], ["Anger", "Double Tap", "Headbutt"]))


def test_upgrades():
    card = lambda name, level=1: GameLogic.resolve_card({"name": name, "upgraded": level}, start([])[0])
    eq((card("Bash")["damage"], card("Bash", 5)["damage"]), (10, 10))
    eq([card("Searing Blow", n)["damage"] for n in range(5)], [12, 16, 21, 27, 34])
    eq(card("Limit Break")["special"]["exhaust"], False)
    s = act(start([{"name": "Armaments", "upgraded": 1}, "Bash", "Strike_R", "Wound"]), SELF)
    eq([c.get("upgraded", 0) for c in s[0]["hand"]], [1, 1, 0])
    s = act(start([{"name": "True Grit", "upgraded": 1}, "Bash", "Strike_R"]), SELF)
    eq((s[0]["block"], len(GameLogic.pending_options(s[0]))), (9, 2))
    s = act(start([{"name": "Dual Wield", "upgraded": 1}, "Bash"]), SELF)
    eq(names(s[0]["hand"]), ["Bash"] * 3)
    for _ in range(20):
        hand = GameLogic.start_combat(cards(*["Bash"] * 9) + [{"name": "Brutality", "upgraded": 1}],
                                      [attacker()], player_hp=50)["hand"]
        assert "Brutality" in names(hand)


def test_encoding():
    s = start(["Body Slam"], block=12)
    encode = lambda st: GameLogic.encode_state(st[0], st[1], st[0]["hand"])
    eq(len(encode(s)), DIMENSIONS)
    choosing = act(start(["Armaments", "Strike_R", "Bash"]), SELF)
    chosen = {**choosing[0], "queue": []}
    assert not np.array_equal(encode(choosing), encode((chosen, choosing[1])))
    eq(len(encode(choosing)), DIMENSIONS)


def test_every_card_is_supported():
    import ironclad_dict
    for name, card in ironclad_dict.CARD_LIBRARY.items():
        for level in (0, 1):
            special = GameLogic.upgraded_card(name, level)["special"]
            eq([f for f in special if f not in ironclad_dict.IMPLEMENTED_SPECIALS], [])
    source = open("GameLogic.py", encoding="utf-8").read()
    eq([f for f in ironclad_dict.IMPLEMENTED_SPECIALS
        if f"'{f}'" not in source and f'"{f}"' not in source and f != "innate"], [])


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
