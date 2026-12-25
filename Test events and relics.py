import collections
import random

import numpy as np

import act1
import events
import ironclad_dict
import relics
from EnemyFactory import EnemyFactory
from GameLogic import GameLogic
from events import RunState
from train import ACTION_DIM, DIMENSIONS, DQNAgent, play_fight, shuffle_enemies

SELF, END = 50, 60  # untargeted card in slot 0, and end turn


def eq(actual, expected):
    assert actual == expected, f"expected {expected}, got {actual}"


def cards(*names):
    return [{"name": n} for n in names]


def names(pile):
    return [c["name"] for c in pile]


def dummy(hp=100, damage=0, hits=1, **stats):
    """A Cultist that attacks for this much, or does nothing."""
    e = EnemyFactory.create("Cultist")
    e.update(EnemyFactory.empty_intent())
    e.update({"hp": hp, "max_hp": hp, "base_damage": damage, **stats})
    if damage:
        e.update({"intent": "ATTACK", "intentDamage": damage, "intentHits": hits})
    return e


def start(hand=(), relic=None, enemies=None, **state):
    """Mid-fight state. relic is a name, or a dict with counters."""
    owned = relic if isinstance(relic, dict) else {relic: 0} if relic else {}
    vector = {"player_hp": 60, "block": 0, "energy": 3, "hand": cards(*hand), "relics": owned,
              "turn": 4, **state}
    return GameLogic.new_state(vector), enemies or [dummy()]


def combat(relic, enemies=None, deck=None, hp=60, room="normal", **more):
    """State at the start of a fight."""
    enemies = enemies or [dummy()]
    owned = {relic: relics.STARTING_COUNTER.get(relic, 0), **more}
    return GameLogic.start_combat(deck or cards(*["Strike_R"] * 10), enemies, hp, relics=owned, room=room), enemies


def act(state, *actions):
    for action in actions:
        vector, enemies = state
        assert action in GameLogic.get_legal_actions(vector, enemies), f"{action} is not legal"
        state = GameLogic.step(vector, enemies, action)[:2]
    return state


# -- Curses ------------------------------------------------------------------

def test_curses():
    eq(GameLogic.get_legal_actions(*start(["Injury"])), [END])
    eq(act(start(["Decay"]), END)[0]["player_hp"], 58)
    eq(act(start(["Decay"], block=5), END)[0]["player_hp"], 60)
    eq(act(start(["Regret", "Strike_R", "Strike_R"], block=5), END)[0]["player_hp"], 57)
    eq(act(start(["Doubt"]), END)[0]["weak"], 1)                       # still there on the next turn
    eq(act(start(["Shame"]), END)[0]["frail"], 1)
    eq(act(start(["Strike_R", "Pain", "Pain"]), 0)[0]["player_hp"], 58)
    eq(names(act(start(["Clumsy"]), END)[0]["exhaust_pile"]), ["Clumsy"])
    normality = start(["Strike_R"] * 4 + ["Normality"], energy=9)
    eq(GameLogic.get_legal_actions(*act(normality, 0, 0, 0)), [END])
    hand = combat("Anchor", deck=cards(*["Strike_R"] * 12, "Writhe"))[0]["hand"]
    assert "Writhe" in names(hand)
    assert not GameLogic.can_upgrade({"name": "Regret"})


# -- Relics at the start of a fight --------------------------------------------

def test_start_relics():
    eq(combat("Anchor")[0]["block"], 10)
    eq(combat("Bag of Marbles")[1][0]["vulnerable"], 1)
    eq(len(combat("Bag of Preparation")[0]["hand"]), 7)
    eq(combat("Blood Vial")[0]["player_hp"], 62)
    eq(combat("Blood Vial", **{"Magic Flower": 0})[0]["player_hp"], 63)
    eq(combat("Lantern")[0]["energy"], 4)
    eq(combat("Oddly Smooth Stone")[0]["dexterity"], 1)
    eq(combat("Vajra")[0]["strength"], 1)
    eq(combat("Gremlin Visage")[0]["weak"], 1)
    eq(combat("Du-Vu Doll", deck=cards(*["Strike_R"] * 8, "Injury", "Pain"))[0]["strength"], 2)
    eq(combat("Preserved Insect", [dummy(80)], room="elite")[1][0]["hp"], 60)
    eq(combat("Preserved Insect", [dummy(80)])[1][0]["hp"], 80)
    eq(combat("Pantograph", room="boss")[0]["player_hp"], 80)
    eq(combat("Mercury Hourglass")[1][0]["hp"], 97)
    eq(sum(c.get("upgraded", 0) for c in combat("Warped Tongs")[0]["hand"]), 1)
    bottled = cards(*["Strike_R"] * 15) + [{"name": "Bash", "innate": True}]
    assert all("Bash" in names(combat("Bottled Flame", deck=bottled)[0]["hand"]) for _ in range(20))


def test_akabeko():
    s = act(start(["Twin Strike", "Strike_R"], vigor=8), 0)
    eq(s[1][0]["hp"], 100 - 26)                                        # both hits
    eq(act(s, 0)[1][0]["hp"], 74 - 6)
    eq(combat("Akabeko")[0]["vigor"], 8)


def test_red_skull():
    s = combat("Red Skull", hp=40)
    eq(s[0]["strength"], 3)
    s = act(start([], "Red Skull", [dummy(damage=25)]), END)
    eq((s[0]["player_hp"], s[0]["strength"]), (35, 3))
    GameLogic.heal(s[0], 20)
    eq(s[0]["strength"], 0)


# -- Relics that need turns to pass ----------------------------------------------

def test_turn_relics():
    eq(act(start([], {"Happy Flower": 2}), END)[0]["energy"], 4)
    eq(act(start([], {"Happy Flower": 1}), END)[0]["energy"], 3)
    eq(act(start([], "Horn Cleat", turn=1), END)[0]["block"], 14)
    eq(act(start([], "Captain's Wheel", turn=2), END)[0]["block"], 18)
    eq(act(start([], "Art of War"), END)[0]["energy"], 4)
    eq(act(start(["Strike_R"], "Art of War"), 0, END)[0]["energy"], 3)
    eq(act(start(["Strike_R"], "Ice Cream"), 0, END)[0]["energy"], 5)
    eq(act(start([], "Calipers", block=40), END)[0]["block"], 25)
    eq(act(start([], "Stone Calendar", turn=7), END)[1][0]["hp"], 48)
    eq(act(start([], "Mercury Hourglass"), END)[1][0]["hp"], 97)
    pile = cards(*["Strike_R"] * 20)
    eq(len(act(start([], "Pocketwatch", draw_pile=pile), END)[0]["hand"]), 8)
    eq(len(act(start(["Anger"] * 4, "Pocketwatch", draw_pile=pile), 0, 0, 0, 0, END)[0]["hand"]), 5)
    s = act(start([], {"Incense Burner": 5}), END)
    eq(s[0]["intangible"], 1)
    s[1][0].update(dummy(damage=30, hits=2))
    s = act(s, END)
    eq((s[0]["player_hp"], s[0]["intangible"]), (58, 0))


# -- Relics that react to cards ----------------------------------------------------

def test_card_count_relics():
    attacks = ["Strike_R"] * 3
    eq(act(start(attacks, "Kunai"), 0, 0, 0)[0]["dexterity"], 1)
    eq(act(start(attacks, "Shuriken"), 0, 0, 0)[0]["strength"], 1)
    eq(act(start(attacks, "Ornamental Fan"), 0, 0, 0)[0]["block"], 4)
    eq(act(start(attacks, "Shuriken"), 0, 0)[0]["strength"], 0)
    eq(act(start(["Defend_R"] * 3, "Letter Opener"), SELF, SELF, SELF)[1][0]["hp"], 95)
    eq(act(start(attacks, {"Nunchaku": 9}), 0)[0]["energy"], 3)
    eq(act(start(attacks, {"Nunchaku": 9}), 0)[0]["relics"], {"Nunchaku": 0})
    eq(act(start(attacks, {"Pen Nib": 9}), 0)[1][0]["hp"], 88)
    eq(act(start(attacks, {"Pen Nib": 8}), 0, 0)[1][0]["hp"], 82)
    eq(len(act(start(["Strike_R"], {"Ink Bottle": 9}, draw_pile=cards("Bash")), 0)[0]["hand"]), 1)
    eq(act(start(["Inflame"], "Bird-Faced Urn"), SELF)[0]["player_hp"], 62)
    s = act(start(["Inflame", "Bash"], "Mummified Hand"), SELF)
    eq(GameLogic.resolve_card(s[0]["hand"][0], s[0])["cost"], 0)
    eq(names(act(start(["Strike_R"], "Unceasing Top", draw_pile=cards("Bash", "Bash")), 0)[0]["hand"]), ["Bash"])


def test_attack_relics():
    eq(act(start(["Strike_R"], "Strike Dummy"), 0)[1][0]["hp"], 91)
    eq(act(start(["Bash"], "Strike Dummy"), 0)[1][0]["hp"], 92)
    eq(act(start(["Strike_R"], "Paper Phrog", [dummy(vulnerable=1)]), 0)[1][0]["hp"], 90)
    eq(act(start(["Strike_R"], "The Boot", [dummy(block=4)]), 0)[1][0]["hp"], 95)
    eq(act(start(["Strike_R"], "The Boot", [dummy(block=6)]), 0)[1][0]["hp"], 100)
    s = act(start(["Bash"], "Champion Belt"), 0)
    eq((s[1][0]["vulnerable"], s[1][0]["weak"]), (2, 1))
    s = act(start(["Strike_R"], "Gremlin Horn", [dummy(hp=5), dummy()], draw_pile=cards("Bash")), 0)
    eq((s[0]["energy"], names(s[0]["hand"])), (3, ["Bash"]))


def test_exhaust_relics():
    eq(act(start(["Slimed"], "Charon's Ashes"), SELF)[1][0]["hp"], 97)
    s = act(start(["Slimed"], "Dead Branch"), SELF)
    eq(len(s[0]["hand"]), 1)
    s = act(start(["Injury"], "Blue Candle"), SELF)
    eq((s[0]["player_hp"], names(s[0]["exhaust_pile"])), (59, ["Injury"]))
    s = start(["Strike_R"], {"Sundial": 2}, discard_pile=cards(*["Bash"] * 5))
    eq(act(s, END)[0]["relics"], {"Sundial": 0})
    eq(act(start([], "Sundial"), END)[0]["relics"], {"Sundial": 0})    # nothing to shuffle


# -- Relics that react to damage ----------------------------------------------------

def test_defensive_relics():
    hit = lambda relic, damage=10, hits=1, **state: act(start([], relic, [dummy(damage=damage, hits=hits)], **state), END)
    eq(hit(None)[0]["player_hp"], 50)
    eq(hit("Orichalcum")[0]["player_hp"], 56)
    eq(hit("Orichalcum", block=1)[0]["player_hp"], 51)
    eq(hit("Torii", 5, 3)[0]["player_hp"], 57)
    eq(hit("Torii", 6)[0]["player_hp"], 54)
    eq(hit("Tungsten Rod", 5, 2)[0]["player_hp"], 52)
    eq(hit("Odd Mushroom", vulnerable=2)[0]["player_hp"], 48)
    eq(hit(None, vulnerable=2)[0]["player_hp"], 45)
    eq(hit("Self-Forming Clay", 5, 2)[0]["block"], 6)
    eq(hit(None, thorns=3, hits=2)[1][0]["hp"], 94)
    eq(hit(None, buffer=1, hits=2)[0]["player_hp"], 50)
    s = hit(None, plated_armor=4)
    eq((s[0]["player_hp"], s[0]["plated_armor"]), (54, 3))
    s = hit("Centennial Puzzle", draw_pile=cards(*["Strike_R"] * 20), hits=2)
    eq((len(s[0]["hand"]), s[0]["puzzle_used"]), (8, 1))
    s = hit({"Lizard Tail": 1}, 70)
    eq((s[0]["player_hp"], s[0]["relics"]), (40, {"Lizard Tail": 0}))
    assert hit({"Lizard Tail": 0}, 70)[0]["player_hp"] <= 0
    weak = [dummy(applies_weak=2, applies_frail=2)]
    eq(act(start([], "Ginger", weak), END)[0]["weak"], 0)
    eq(act(start([], "Turnip", weak), END)[0]["frail"], 0)
    eq(act(start([], None, weak), END)[0]["weak"], 2)


def test_every_combat_relic_is_used():
    source = open("GameLogic.py", encoding="utf-8").read()
    eq([r for r in relics.COMBAT_RELICS if f"'{r}'" not in source and f'"{r}"' not in source], [])
    other = open("events.py", encoding="utf-8").read() + open("act1.py", encoding="utf-8").read() + source
    skip = ("Spirit Poop", "Cultist Headpiece")                        # these do nothing in the game either
    eq([r for r in relics.RELICS if r not in relics.COMBAT_RELICS + list(skip)
        and f"'{r}'" not in other and f'"{r}"' not in other], [])


# -- Rewards --------------------------------------------------------------------------

def reward(state, action):
    return GameLogic.step(*state, action)[2]


def test_rewards():
    base = lambda relic=None, **s: start(["Defend_R"], relic, [dummy(damage=5)], **s)
    assert reward(base(), SELF) > 0
    eq(reward(base("Orichalcum"), SELF), 0)                            # Orichalcum blocks it anyway
    eq(reward(base(plated_armor=5), SELF), 0)
    # Unused energy only hurts without Ice Cream
    eq(reward(start(["Strike_R"], "Ice Cream"), END) - reward(start(["Strike_R"]), END), 27)
    # Using up Lizard Tail costs more than the HP
    killer = [dummy(damage=70)]
    assert reward(start([], {"Lizard Tail": 1}, killer), END) < -150
    # Max HP from Feed counts even when it ends the fight
    feed, strike = (reward(start([c], None, [dummy(hp=5)]), 0) for c in ("Feed", "Strike_R"))
    eq(feed - strike, 6)
    assert reward(start(["Injury"], "Blue Candle"), SELF) == 0         # 2 for cleaning up, 1 HP lost
    looter = EnemyFactory.create("Looter")
    EnemyFactory.set_move(looter, "Escape")
    rich, poor = {**looter, "stolen_gold": 30}, {**looter, "stolen_gold": 0}
    eq(reward(start([], None, [rich]), END) - reward(start([], None, [poor]), END), -6)


def test_looter_steals():
    looter = EnemyFactory.create("Looter")
    s = act(start([], None, [looter]), END, END)
    eq((s[1][0]["stolen_gold"], s[0]["gold_stolen"]), (30, 0))
    EnemyFactory.set_move(s[1][0], "Escape")
    eq(act(s, END)[0]["gold_stolen"], 30)


# -- The run: deck, HP and relics outside of fights ---------------------------------------

def first(run, options, kind="event"):
    """Decider that always takes the first option."""
    return pick(0)(run, options, kind)


def pick(*wanted):
    """Decider that takes options by position or by the start of their label, then the first."""
    queue = list(wanted)

    def decide(run, options, kind="event"):
        want = queue.pop(0) if queue else 0
        option = options[want] if isinstance(want, int) else next(o for o in options if o.label.startswith(want))
        if option.effect:
            option.effect(run, decide)
        return option.label
    return decide


def new_run(relic=None, **values):
    run = RunState()
    if relic:
        run.gain_relic(relic, first)
    for name, value in values.items():
        setattr(run, name, value)
    return run


def test_deck_relics():
    eq(new_run("Strawberry").max_hp, 87)
    eq(new_run("Old Coin").gold, 399)
    eq(sum(c.get("upgraded", 0) for c in new_run("War Paint").deck if c["name"] == "Defend_R"), 2)
    eq(sum(c.get("upgraded", 0) for c in new_run("Whetstone").deck if c["name"] != "Defend_R"), 2)
    for egg, card in (("Molten Egg", "Anger"), ("Toxic Egg", "Havoc"), ("Frozen Egg", "Inflame")):
        run = new_run(egg)
        run.add_card(card)
        run.add_card("Regret")
        eq([c.get("upgraded", 0) for c in run.deck[-2:]], [1, 0])
    run = new_run("Omamori")
    for _ in range(3):
        run.add_card("Regret")
    eq(len(run.deck), 11)
    run = new_run("Darkstone Periapt")
    run.add_card("Regret")
    eq(run.max_hp, 86)
    run = new_run("Ceramic Fish")
    run.add_card("Anger")
    eq(run.gold, 108)
    run = new_run("Tungsten Rod")
    run.lose_hp(5)
    eq(run.hp, 76)
    run = new_run("Bottled Flame")
    eq([c["name"] for c in run.deck if c.get("innate")], ["Strike_R"])
    assert all(not c.get("innate") for c in run.removable())
    run = new_run()
    run.add_card("Parasite")
    run.remove_card(run.deck[-1])
    eq(run.max_hp, 77)


def test_relic_rolls():
    owned = {}
    for _ in range(74):
        owned[relics.roll_relic(owned)] = 0
    eq(len(owned), 74)
    eq(relics.roll_relic(owned), None)
    tiers = collections.Counter(relics.roll_tier() for _ in range(20000))
    assert abs(tiers["Common"] / 20000 - .5) < .02 and abs(tiers["Rare"] / 20000 - .17) < .02
    assert all(RunState().roll_relic() != "Bottled Tornado" for _ in range(500))


# -- Events -----------------------------------------------------------------------------------

def event(name, *choices, relic=None, **values):
    run = new_run(relic, **values)
    events.play_event(run, pick(*choices), name)
    return run


def test_events():
    eq(event("Big Fish", "Banana", hp=20).hp, 46)
    eq(event("Big Fish", "Donut", hp=20).max_hp, 85)
    run = event("Big Fish", "Box")
    eq((names(run.deck).count("Regret"), len(run.relics)), (1, 2))
    run = event("The Cleric", "Pay 35", hp=20)
    eq((run.hp, run.gold), (40, 64))
    run = event("The Cleric", "Pay 50", "Remove Strike_R")
    eq((len(run.deck), run.gold), (9, 49))
    eq(event("Golden Idol", "Take", "Outrun").deck[-1]["name"], "Injury")
    eq(event("Golden Idol", "Take", "Smash").hp, 60)
    eq(event("Golden Idol", "Take", "Hide").max_hp, 74)
    eq(event("Golden Idol", "Leave").relics, {"Burning Blood": 0})
    run = event("Wing Statue", "Pray", "Remove Bash")
    eq((run.hp, "Bash" in names(run.deck)), (73, False))
    run = event("World of Goop", "Gather")
    eq((run.hp, run.gold), (69, 174))
    assert 49 <= event("World of Goop", "Leave").gold <= 79
    run = event("The Ssssserpent", "Agree")
    eq((run.gold, run.deck[-1]["name"]), (274, "Doubt"))
    eq(event("Living Wall", "Grow", "Upgrade Bash").deck[-1], {"name": "Bash", "upgraded": 1})
    run = event("Living Wall", "Change", "Transform Bash")
    assert len(run.deck) == 10 and "Bash" not in names(run.deck)
    run = event("Shining Light", "Enter")
    eq((run.hp, sum(c.get("upgraded", 0) for c in run.deck)), (64, 2))
    eq(event("Golden Shrine", "Desecrate").gold, 374)
    run = event("Ominous Forge", "Rummage")
    eq((run.deck[-1]["name"], "Warped Tongs" in run.relics), ("Pain", True))
    run = event("Face Trader", "Touch")
    eq((run.hp, run.gold), (72, 174))
    assert set(event("Face Trader", "Trade").relics) & set(relics.FACES)
    eq(event("Golden Shrine", "Leave", relic="Ssserpent Head").gold, 149)


def test_card_events():
    run = new_run(hp=30)
    run.add_card("Feed")
    events.play_event(run, pick("Offer Feed"), "Bonfire Spirits")
    eq((run.hp, run.max_hp, len(run.deck)), (90, 90, 10))
    run = new_run()
    for curse in ("Regret", "Pain"):
        run.add_card(curse)
    events.play_event(run, first, "The Divine Fountain")
    eq(names(run.deck), events.STARTER_DECK)
    run = new_run()
    run.add_card("Regret")
    events.play_event(run, pick("Transform a", "Transform Regret"), "Transmogrifier")
    assert run.deck[-1]["name"] in set(events.CURSES) - {"Regret"}
    run = event("We Meet Again", "Give")
    assert len(run.relics) == 2 and run.gold <= 49


def test_event_fights():
    run = event("Mushrooms", "Stomp", floor=7)
    eq((len(events.fight_enemies(run.pending_fight)), run.pending_fight["relic"]), (3, "Odd Mushroom"))
    fights = found = 0
    for _ in range(300):
        run = event("Dead Adventurer", floor=7)
        if run.pending_fight:
            fights += 1
            enemies = events.fight_enemies(run.pending_fight)
            assert not any(e.get("asleep") for e in enemies)
        found += len(run.relics) - 1
    assert 240 < fights < 300, fights                                  # 1 - .75 * .5 * .25 = 91%
    assert found > 0


def test_scrap_ooze():
    costs = []
    for _ in range(300):
        run = event("Scrap Ooze", hp=80)
        eq(len(run.relics), 2)
        costs.append(run.hp <= 80)
    run = new_run(hp=3)
    events.play_event(run, first, "Scrap Ooze")                       # may die, but always ends
    assert run.hp <= 0


def test_event_picks():
    run = RunState()
    seen = {events.pick_event(run) for _ in range(3000)}
    assert not seen & {"Mushrooms", "Dead Adventurer", "The Divine Fountain"}, seen
    run.floor = 7
    run.add_card("Regret")
    eq({events.pick_event(run) for _ in range(3000)}, set(events.ALL_EVENTS))
    run.features = frozenset(["events"])                               # no relics
    for name in {events.pick_event(run) for _ in range(3000)}:
        for _ in range(20):
            trial = run.copy()
            events.play_event(trial, lambda r, o, k="": pick(random.randrange(len(o)))(r, o), name)
            eq(trial.relics, {"Burning Blood": 0})


def test_random_runs():
    """Random play through everything: no crashes and nothing impossible."""
    agent = DQNAgent(DIMENSIONS, ACTION_DIM)
    agent.epsilon = 1.0
    met, owned = set(), set()
    for i in range(150):
        random.seed(i)
        for run_type in act1.RUN_TYPES:
            run = act1.play_run(agent, act1.random_policy, run_type=run_type)
            met.update(run["events"])
            owned.update(run["relics"])
            assert run["gold"] >= 0 and 0 <= run["hp"] <= run["max_hp"]
            assert all(np.isfinite(s).all() and len(s) == act1.RunPlanner.INPUT_DIM for s in run["states"])
    assert len(met) > 15 and len(owned) > 25, (len(met), len(owned))


def test_fights_with_every_relic():
    agent = DQNAgent(DIMENSIONS, ACTION_DIM)
    agent.epsilon = 1.0
    deck = cards(*events.STARTER_DECK, *random.sample(events.REWARD_CARDS, 10), "Regret", "Pain", "Normality")
    everything = {r: relics.STARTING_COUNTER.get(r, 0) for r in relics.RELICS}
    for owned in [{r: relics.STARTING_COUNTER.get(r, 0)} for r in relics.COMBAT_RELICS] + [everything] * 20:
        _, state, _ = play_fight(agent, deck, [EnemyFactory.create("Jaw Worm"), EnemyFactory.create("Louse")],
                                 80, learn=False, relics=owned)
        eq(set(state["relics"]), set(owned))
        eq(len(GameLogic.encode_state(state, shuffle_enemies([dummy()]), state["hand"])), DIMENSIONS)


def test_planning_does_not_change_the_run():
    planner = act1.RunPlanner()
    for name in events.ALL_EVENTS:
        run = new_run(floor=7)
        run.add_card("Regret")
        before = (list(run.deck), run.hp, run.gold, dict(run.relics))

        def decide(run, options, kind="event"):
            if options[0].label != "checked":
                eq((run.deck, run.hp, run.gold, run.relics), before)
                planner.option_values(run, options)
                eq((run.deck, run.hp, run.gold, run.relics), before)
            return "Leave"
        if name != "Wheel of Change":                                  # has no choice up front
            events.play_event(run, decide, name)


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
