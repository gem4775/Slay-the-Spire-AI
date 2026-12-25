
# Card types
TYPE_ATTACK = 0
TYPE_SKILL  = 1
TYPE_POWER  = 2
TYPE_STATUS = 3
TYPE_CURSE  = 4

VECTOR_LENGTH = 13   #Change based on what we are testing




CARD_LIBRARY = {
    "Strike_R": {
        "type": TYPE_ATTACK,
        "cost": 1,
        "damage": 6,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {}
    },

    "Defend_R":{
        "type": TYPE_SKILL,
        "cost": 1,
        "damage": 0,
        "block": 5,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {}
    },

    "Bash": {
        "type": TYPE_ATTACK,
        "cost": 2,
        "damage": 8,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 2,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {}
    },

    "Iron_Wave": {
        "type": TYPE_ATTACK,
        "cost": 1,
        "damage": 5,
        "block": 5,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_single": 1,
        "target_all": 0,
        "target_self": 0,
        "special": {}
    },

    "Clothesline": {
        "type": TYPE_ATTACK,
        "cost": 2,
        "damage": 12,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 2,
        "draw": 0,
        "attack_num": 1,
        "target_single": 1,
        "target_all": 0,
        "target_self": 0,
        "special": {}
    },

    "Cleave": {
        "type": TYPE_ATTACK,
        "cost": 1,
        "damage": 8,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_single": 0,
        "target_all": 1,
        "target_self": 0,
        "special": {}
    },

    "Thunderclap": {
        "type": TYPE_ATTACK,
        "cost": 1,
        "damage": 4,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 1,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_single": 0,
        "target_all": 1,
        "target_self": 0,
        "special": {}
    },

    "Twin Strike": {
        "type": TYPE_ATTACK,
        "cost": 1,
        "damage": 5,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 2,
        "target_single": 1,
        "target_all": 0,
        "target_self": 0,
        "special": {}
    },

    # Common cards
    "Anger": {
        "type": TYPE_ATTACK,
        "cost": 0,
        "damage": 6,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {"copy_to_discard": 1}
    },

    "Armaments": {
        "type": TYPE_SKILL,
        "cost": 1,
        "damage": 0,
        "block": 5,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"upgrade_in_hand": 1}
    },

    "Body Slam": {
        "type": TYPE_ATTACK,
        "cost": 1,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {"damage_equals_block": True}
    },

    "Clash": {
        "type": TYPE_ATTACK,
        "cost": 0,
        "damage": 14,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {"requires_all_attacks": True}
    },

    "Flex": {
        "type": TYPE_SKILL,
        "cost": 0,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"temp_strength": 2}
    },

    "Havoc": {
        "type": TYPE_SKILL,
        "cost": 1,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"play_top_of_draw": 1}
    },

    "Headbutt": {
        "type": TYPE_ATTACK,
        "cost": 1,
        "damage": 9,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {"discard_to_draw_top": 1}
    },

    "Heavy Blade": {
        "type": TYPE_ATTACK,
        "cost": 2,
        "damage": 14,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {"strength_multiplier": 3}
    },

    "Perfected Strike": {
        "type": TYPE_ATTACK,
        "cost": 2,
        "damage": 6,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {"scales_with_strikes": 2}
    },

    "Pommel Strike": {
        "type": TYPE_ATTACK,
        "cost": 1,
        "damage": 9,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 1,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {}
    },

    "Shrug It Off": {
        "type": TYPE_SKILL,
        "cost": 1,
        "damage": 0,
        "block": 8,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 1,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {}
    },

    "Sword Boomerang": {
        "type": TYPE_ATTACK,
        "cost": 1,
        "damage": 3,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 3,
        "target_self": 0,
        "target_single": 0,
        "target_all": 0,
        "special": {"random_target": True}
    },

    "True Grit": {
        "type": TYPE_SKILL,
        "cost": 1,
        "damage": 0,
        "block": 7,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"random_exhaust": 1}
    },

    "Warcry": {
        "type": TYPE_SKILL,
        "cost": 0,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 1,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"hand_to_draw_top": 1, "exhaust": True}
    },

    "Wild Strike": {
        "type": TYPE_ATTACK,
        "cost": 1,
        "damage": 12,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {"wound_to_draw": 1}
    },

    # Uncommon cards
    "Battle Trance": {
        "type": TYPE_SKILL,
        "cost": 0,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 3,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"no_more_draw": True}
    },

    "Blood for Blood": {
        "type": TYPE_ATTACK,
        "cost": 4,
        "damage": 18,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {"cost_less_per_hp_loss": 1}
    },

    "Bloodletting": {
        "type": TYPE_SKILL,
        "cost": 0,
        "damage": 0,
        "block": 0,
        "self_hp_change": -3,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"energy_gain": 2}
    },

    "Burning Pact": {
        "type": TYPE_SKILL,
        "cost": 1,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 2,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"selective_exhaust": 1}
    },

    "Carnage": {
        "type": TYPE_ATTACK,
        "cost": 2,
        "damage": 20,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {"ethereal": True}
    },

    "Combust": {
        "type": TYPE_POWER,
        "cost": 1,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"end_turn_self_damage": 1, "end_turn_damage_all": 5}
    },

    "Dark Embrace": {
        "type": TYPE_POWER,
        "cost": 2,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"draw_on_exhaust": 1}
    },

    "Disarm": {
        "type": TYPE_SKILL,
        "cost": 1,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {"enemy_strength_loss": 2, "exhaust": True}
    },

    "Dropkick": {
        "type": TYPE_ATTACK,
        "cost": 1,
        "damage": 5,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {"if_vulnerable_energy": 1, "if_vulnerable_draw": 1}
    },

    "Dual Wield": {
        "type": TYPE_SKILL,
        "cost": 1,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"copy_attack_or_power": 1}
    },

    "Entrench": {
        "type": TYPE_SKILL,
        "cost": 2,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"block_multiplier": 2}
    },

    "Evolve": {
        "type": TYPE_POWER,
        "cost": 1,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"draw_on_status": 1}
    },

    "Feel No Pain": {
        "type": TYPE_POWER,
        "cost": 1,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"block_on_exhaust": 3}
    },

    "Fire Breathing": {
        "type": TYPE_POWER,
        "cost": 1,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"damage_all_on_status_or_curse": 6}
    },

    "Flame Barrier": {
        "type": TYPE_SKILL,
        "cost": 2,
        "damage": 0,
        "block": 12,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"damage_when_attacked": 4}
    },

    "Ghostly Armor": {
        "type": TYPE_SKILL,
        "cost": 1,
        "damage": 0,
        "block": 10,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"ethereal": True}
    },

    "Hemokinesis": {
        "type": TYPE_ATTACK,
        "cost": 1,
        "damage": 15,
        "block": 0,
        "self_hp_change": -2,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {}
    },

    "Infernal Blade": {
        "type": TYPE_SKILL,
        "cost": 1,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"random_free_attack": 1, "exhaust": True}
    },

    "Inflame": {
        "type": TYPE_POWER,
        "cost": 1,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"strength_gain": 2}
    },

    "Intimidate": {
        "type": TYPE_SKILL,
        "cost": 0,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 1,
        "draw": 0,
        "attack_num": 0,
        "target_self": 0,
        "target_single": 0,
        "target_all": 1,
        "special": {"exhaust": True}
    },

    "Metallicize": {
        "type": TYPE_POWER,
        "cost": 1,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"end_turn_block": 3}
    },

    "Power Through": {
        "type": TYPE_SKILL,
        "cost": 1,
        "damage": 0,
        "block": 15,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"wound_to_hand": 2}
    },

    "Pummel": {
        "type": TYPE_ATTACK,
        "cost": 1,
        "damage": 2,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 4,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {"exhaust": True}
    },

    "Rage": {
        "type": TYPE_SKILL,
        "cost": 0,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"block_on_attack": 3}
    },

    "Rampage": {
        "type": TYPE_ATTACK,
        "cost": 1,
        "damage": 8,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {"damage_growth": 5}
    },

    "Reckless Charge": {
        "type": TYPE_ATTACK,
        "cost": 0,
        "damage": 7,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {"dazed_to_draw": 1}
    },

    "Rupture": {
        "type": TYPE_POWER,
        "cost": 1,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"strength_on_card_hp_loss": 1}
    },

    "Searing Blow": {
        "type": TYPE_ATTACK,
        "cost": 2,
        "damage": 12,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {"unlimited_upgrades": True}
    },

    "Second Wind": {
        "type": TYPE_SKILL,
        "cost": 1,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"exhaust_non_attacks": True, "block_per_exhaust": 5}
    },

    "Seeing Red": {
        "type": TYPE_SKILL,
        "cost": 1,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"energy_gain": 2, "exhaust": True}
    },

    "Sentinel": {
        "type": TYPE_SKILL,
        "cost": 1,
        "damage": 0,
        "block": 5,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"energy_when_exhausted": 2}
    },

    "Sever Soul": {
        "type": TYPE_ATTACK,
        "cost": 2,
        "damage": 16,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {"exhaust_non_attacks": True}
    },

    "Shockwave": {
        "type": TYPE_SKILL,
        "cost": 2,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 3,
        "weak": 3,
        "draw": 0,
        "attack_num": 0,
        "target_self": 0,
        "target_single": 0,
        "target_all": 1,
        "special": {"exhaust": True}
    },

    "Spot Weakness": {
        "type": TYPE_SKILL,
        "cost": 1,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {"strength_if_enemy_attacking": 3}
    },

    "Uppercut": {
        "type": TYPE_ATTACK,
        "cost": 2,
        "damage": 13,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 1,
        "weak": 1,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {}
    },

    "Whirlwind": {
        "type": TYPE_ATTACK,
        "cost": 0,
        "damage": 5,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 0,
        "target_all": 1,
        "special": {"x_cost": True}
    },

    # Rare cards
    "Barricade": {
        "type": TYPE_POWER,
        "cost": 3,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"keep_block": True}
    },

    "Berserk": {
        "type": TYPE_POWER,
        "cost": 0,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"self_vulnerable": 2, "start_turn_energy": 1}
    },

    "Bludgeon": {
        "type": TYPE_ATTACK,
        "cost": 3,
        "damage": 32,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {}
    },

    "Brutality": {
        "type": TYPE_POWER,
        "cost": 0,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"start_turn_self_damage": 1, "start_turn_draw": 1}
    },

    "Corruption": {
        "type": TYPE_POWER,
        "cost": 3,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"skills_free_and_exhaust": True}
    },

    "Demon Form": {
        "type": TYPE_POWER,
        "cost": 3,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"start_turn_strength": 2}
    },

    "Double Tap": {
        "type": TYPE_SKILL,
        "cost": 1,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"copy_next_attack": 1}
    },

    "Exhume": {
        "type": TYPE_SKILL,
        "cost": 1,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"return_from_exhaust": 1, "exhaust": True}
    },

    "Feed": {
        "type": TYPE_ATTACK,
        "cost": 1,
        "damage": 10,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {"gain_max_hp_on_kill": 3, "exhaust": True}
    },

    "Fiend Fire": {
        "type": TYPE_ATTACK,
        "cost": 2,
        "damage": 7,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 0,
        "target_single": 1,
        "target_all": 0,
        "special": {"exhaust_hand": True, "hits_per_exhaust": 1, "exhaust": True}
    },

    "Immolate": {
        "type": TYPE_ATTACK,
        "cost": 2,
        "damage": 21,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 0,
        "target_all": 1,
        "special": {"burn_to_discard": 1}
    },

    "Impervious": {
        "type": TYPE_SKILL,
        "cost": 2,
        "damage": 0,
        "block": 30,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"exhaust": True}
    },

    "Juggernaut": {
        "type": TYPE_POWER,
        "cost": 2,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"random_damage_on_block": 5}
    },

    "Limit Break": {
        "type": TYPE_SKILL,
        "cost": 1,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"double_strength": True, "exhaust": True}
    },

    "Offering": {
        "type": TYPE_SKILL,
        "cost": 0,
        "damage": 0,
        "block": 0,
        "self_hp_change": -6,
        "vulnerable": 0,
        "weak": 0,
        "draw": 3,
        "attack_num": 0,
        "target_self": 1,
        "target_single": 0,
        "target_all": 0,
        "special": {"energy_gain": 2, "exhaust": True}
    },

    "Reaper": {
        "type": TYPE_ATTACK,
        "cost": 2,
        "damage": 4,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 1,
        "target_self": 0,
        "target_single": 0,
        "target_all": 1,
        "special": {"heal_unblocked_damage": True, "exhaust": True}
    }
}

# Numbers are added to the base card (cost: -1 = one cheaper).
# True/False values inside "special" replace the base value.
UPGRADES = {
    "Strike_R": {
        "damage": 3
    },

    "Defend_R": {
        "block": 3
    },

    "Bash": {
        "damage": 2,
        "vulnerable": 1
    },

    "Iron_Wave": {
        "damage": 2,
        "block": 2
    },

    "Clothesline": {
        "damage": 2,
        "weak": 1
    },

    "Cleave": {
        "damage": 3
    },

    "Thunderclap": {
        "damage": 3
    },

    "Twin Strike": {
        "damage": 2
    },

    "Anger": {
        "damage": 2
    },

    "Armaments": {
        "special": {"upgrade_all_in_hand": True}
    },

    "Body Slam": {
        "cost": -1
    },

    "Clash": {
        "damage": 4
    },

    "Flex": {
        "special": {"temp_strength": 2}
    },

    "Havoc": {
        "cost": -1
    },

    "Headbutt": {
        "damage": 3
    },

    "Heavy Blade": {
        "special": {"strength_multiplier": 2}
    },

    "Perfected Strike": {
        "special": {"scales_with_strikes": 1}
    },

    "Pommel Strike": {
        "damage": 1,
        "draw": 1
    },

    "Shrug It Off": {
        "block": 3
    },

    "Sword Boomerang": {
        "attack_num": 1
    },

    "True Grit": {
        "block": 2,
        "special": {"random_exhaust": -1, "selective_exhaust": 1}
    },

    "Warcry": {
        "draw": 1
    },

    "Wild Strike": {
        "damage": 5
    },

    "Battle Trance": {
        "draw": 1
    },

    "Blood for Blood": {
        "cost": -1,
        "damage": 4
    },

    "Bloodletting": {
        "special": {"energy_gain": 1}
    },

    "Burning Pact": {
        "draw": 1
    },

    "Carnage": {
        "damage": 8
    },

    "Combust": {
        "special": {"end_turn_damage_all": 2}
    },

    "Dark Embrace": {
        "cost": -1
    },

    "Disarm": {
        "special": {"enemy_strength_loss": 1}
    },

    "Dropkick": {
        "damage": 3
    },

    "Dual Wield": {
        "special": {"copy_attack_or_power": 1}
    },

    "Entrench": {
        "cost": -1
    },

    "Evolve": {
        "special": {"draw_on_status": 1}
    },

    "Feel No Pain": {
        "special": {"block_on_exhaust": 1}
    },

    "Fire Breathing": {
        "special": {"damage_all_on_status_or_curse": 4}
    },

    "Flame Barrier": {
        "block": 4,
        "special": {"damage_when_attacked": 2}
    },

    "Ghostly Armor": {
        "block": 3
    },

    "Hemokinesis": {
        "damage": 5
    },

    "Infernal Blade": {
        "cost": -1
    },

    "Inflame": {
        "special": {"strength_gain": 1}
    },

    "Intimidate": {
        "weak": 1
    },

    "Metallicize": {
        "special": {"end_turn_block": 1}
    },

    "Power Through": {
        "block": 5
    },

    "Pummel": {
        "attack_num": 1
    },

    "Rage": {
        "special": {"block_on_attack": 2}
    },

    "Rampage": {
        "special": {"damage_growth": 3}
    },

    "Reckless Charge": {
        "damage": 3
    },

    "Rupture": {
        "special": {"strength_on_card_hp_loss": 1}
    },

    "Searing Blow": {
        "damage": 4
    },

    "Second Wind": {
        "special": {"block_per_exhaust": 2}
    },

    "Seeing Red": {
        "cost": -1
    },

    "Sentinel": {
        "block": 3,
        "special": {"energy_when_exhausted": 1}
    },

    "Sever Soul": {
        "damage": 6
    },

    "Shockwave": {
        "vulnerable": 2,
        "weak": 2
    },

    "Spot Weakness": {
        "special": {"strength_if_enemy_attacking": 1}
    },

    "Uppercut": {
        "vulnerable": 1,
        "weak": 1
    },

    "Whirlwind": {
        "damage": 3
    },

    "Barricade": {
        "cost": -1
    },

    "Berserk": {
        "special": {"self_vulnerable": -1}
    },

    "Bludgeon": {
        "damage": 10
    },

    "Brutality": {
        "special": {"innate": True}
    },

    "Corruption": {
        "cost": -1
    },

    "Demon Form": {
        "special": {"start_turn_strength": 1}
    },

    "Double Tap": {
        "special": {"copy_next_attack": 1}
    },

    "Exhume": {
        "cost": -1
    },

    "Feed": {
        "damage": 2,
        "special": {"gain_max_hp_on_kill": 1}
    },

    "Fiend Fire": {
        "damage": 3
    },

    "Immolate": {
        "damage": 7
    },

    "Impervious": {
        "block": 10
    },

    "Juggernaut": {
        "special": {"random_damage_on_block": 2}
    },

    "Limit Break": {
        "special": {"exhaust": False}
    },

    "Offering": {
        "draw": 2
    },

    "Reaper": {
        "damage": 1
    },

    # Hexaghost upgrades Burns; the player cannot
    "Burn": {
        "special": {"end_turn_damage_in_hand": 2}
    }
}

# Status cards that cards and enemies add to the deck. Kept out of CARD_LIBRARY so they
# are never offered as deck cards.
STATUS_LIBRARY = {
    "Wound": {
        "type": TYPE_STATUS,
        "cost": 0,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 0,
        "target_single": 0,
        "target_all": 0,
        "special": {"unplayable": True}
    },

    "Slimed": {
        "type": TYPE_STATUS,
        "cost": 1,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 0,
        "target_single": 0,
        "target_all": 0,
        "special": {"exhaust": True}
    },

    "Dazed": {
        "type": TYPE_STATUS,
        "cost": 0,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 0,
        "target_single": 0,
        "target_all": 0,
        "special": {"unplayable": True, "ethereal": True}
    },

    "Burn": {
        "type": TYPE_STATUS,
        "cost": 0,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 0,
        "target_single": 0,
        "target_all": 0,
        "special": {"unplayable": True, "end_turn_damage_in_hand": 2}
    }
}

# Curses are gained from events and stay in the deck until they are removed
CURSE_LIBRARY = {
    "Clumsy": {
        "type": TYPE_CURSE,
        "cost": 0,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 0,
        "target_single": 0,
        "target_all": 0,
        "special": {"unplayable": True, "ethereal": True}
    },

    "Decay": {
        "type": TYPE_CURSE,
        "cost": 0,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 0,
        "target_single": 0,
        "target_all": 0,
        "special": {"unplayable": True, "end_turn_damage_in_hand": 2}
    },

    "Doubt": {
        "type": TYPE_CURSE,
        "cost": 0,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 0,
        "target_single": 0,
        "target_all": 0,
        "special": {"unplayable": True, "end_turn_weak_in_hand": 1}
    },

    "Injury": {
        "type": TYPE_CURSE,
        "cost": 0,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 0,
        "target_single": 0,
        "target_all": 0,
        "special": {"unplayable": True}
    },

    "Normality": {
        "type": TYPE_CURSE,
        "cost": 0,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 0,
        "target_single": 0,
        "target_all": 0,
        "special": {"unplayable": True, "card_limit_in_hand": 3}
    },

    "Pain": {
        "type": TYPE_CURSE,
        "cost": 0,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 0,
        "target_single": 0,
        "target_all": 0,
        "special": {"unplayable": True, "hp_loss_per_card_played": 1}
    },

    "Parasite": {
        "type": TYPE_CURSE,
        "cost": 0,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 0,
        "target_single": 0,
        "target_all": 0,
        "special": {"unplayable": True}
    },

    "Regret": {
        "type": TYPE_CURSE,
        "cost": 0,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 0,
        "target_single": 0,
        "target_all": 0,
        "special": {"unplayable": True, "end_turn_loss_per_card": 1}
    },

    "Shame": {
        "type": TYPE_CURSE,
        "cost": 0,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 0,
        "target_single": 0,
        "target_all": 0,
        "special": {"unplayable": True, "end_turn_frail_in_hand": 1}
    },

    "Writhe": {
        "type": TYPE_CURSE,
        "cost": 0,
        "damage": 0,
        "block": 0,
        "self_hp_change": 0,
        "vulnerable": 0,
        "weak": 0,
        "draw": 0,
        "attack_num": 0,
        "target_self": 0,
        "target_single": 0,
        "target_all": 0,
        "special": {"unplayable": True, "innate": True}
    }
}

SPECIAL_FIELDS = [
    "requires_all_attacks",
    "gain_max_hp_on_kill",
    "scales_with_strikes",
    "copy_next_attack",
    "selective_exhaust",
    "ethereal",
    "exhaust",
    "unplayable",
    "copy_to_discard",
    "upgrade_in_hand",
    "upgrade_all_in_hand",
    "damage_equals_block",
    "temp_strength",
    "play_top_of_draw",
    "discard_to_draw_top",
    "strength_multiplier",
    "random_target",
    "random_exhaust",
    "hand_to_draw_top",
    "wound_to_draw",
    "no_more_draw",
    "cost_less_per_hp_loss",
    "energy_gain",
    "end_turn_self_damage",
    "end_turn_damage_all",
    "draw_on_exhaust",
    "enemy_strength_loss",
    "if_vulnerable_energy",
    "if_vulnerable_draw",
    "copy_attack_or_power",
    "block_multiplier",
    "draw_on_status",
    "block_on_exhaust",
    "damage_all_on_status_or_curse",
    "damage_when_attacked",
    "random_free_attack",
    "strength_gain",
    "end_turn_block",
    "wound_to_hand",
    "block_on_attack",
    "damage_growth",
    "dazed_to_draw",
    "strength_on_card_hp_loss",
    "unlimited_upgrades",
    "exhaust_non_attacks",
    "block_per_exhaust",
    "energy_when_exhausted",
    "strength_if_enemy_attacking",
    "x_cost",
    "keep_block",
    "self_vulnerable",
    "start_turn_energy",
    "start_turn_self_damage",
    "start_turn_draw",
    "innate",
    "skills_free_and_exhaust",
    "start_turn_strength",
    "return_from_exhaust",
    "exhaust_hand",
    "hits_per_exhaust",
    "burn_to_discard",
    "random_damage_on_block",
    "double_strength",
    "heal_unblocked_damage",
    "end_turn_damage_in_hand",
    "end_turn_weak_in_hand",
    "end_turn_frail_in_hand",
    "end_turn_loss_per_card",
    "hp_loss_per_card_played",
    "card_limit_in_hand",
]

# Special effects that GameLogic simulates. A card is only put in training decks when
# all of its effects are listed here. Each one is also a card feature in
# GameLogic.encode_card, so changing this list changes the network input size.
IMPLEMENTED_SPECIALS = list(SPECIAL_FIELDS)

# Cards offered as rewards after a fight, by rarity
CARD_RARITIES = {
    "Common": [
        "Anger", "Armaments", "Body Slam", "Clash", "Cleave",
        "Clothesline", "Flex", "Havoc", "Headbutt", "Heavy Blade",
        "Iron_Wave", "Perfected Strike", "Pommel Strike", "Shrug It Off", "Sword Boomerang",
        "Thunderclap", "True Grit", "Twin Strike", "Warcry", "Wild Strike",
    ],
    "Uncommon": [
        "Battle Trance", "Blood for Blood", "Bloodletting", "Burning Pact", "Carnage",
        "Combust", "Dark Embrace", "Disarm", "Dropkick", "Dual Wield",
        "Entrench", "Evolve", "Feel No Pain", "Fire Breathing", "Flame Barrier",
        "Ghostly Armor", "Hemokinesis", "Infernal Blade", "Inflame", "Intimidate",
        "Metallicize", "Power Through", "Pummel", "Rage", "Rampage",
        "Reckless Charge", "Rupture", "Searing Blow", "Second Wind", "Seeing Red",
        "Sentinel", "Sever Soul", "Shockwave", "Spot Weakness", "Uppercut",
        "Whirlwind",
    ],
    "Rare": [
        "Barricade", "Berserk", "Bludgeon", "Brutality", "Corruption",
        "Demon Form", "Double Tap", "Exhume", "Feed", "Fiend Fire",
        "Immolate", "Impervious", "Juggernaut", "Limit Break", "Offering",
        "Reaper",
    ],
}
