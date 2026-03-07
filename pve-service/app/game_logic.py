import random
from typing import Dict, List, Optional, Tuple
from app.models import HeroStats, EnemyUnit, HeroClass



BASE_ATTACK = 5
BASE_DEFENSE = 5
BASE_HP = 100
BASE_MANA = 50
MAX_LEVEL = 20
MAX_PARTY_SIZE = 5

CLASS_BONUSES: Dict[str, Dict[str, int]] = {
    "order":   {"mana": 5, "defense": 2},
    "chaos":   {"attack": 3, "max_hp": 5},
    "warrior": {"attack": 2, "defense": 3},
    "mage":    {"mana": 5, "attack": 1},
}

BASE_LEVEL_BONUS = {"attack": 1, "defense": 1, "max_hp": 5, "mana": 2}

HYBRID_TABLE: Dict[Tuple[str, str], str] = {
    ("order", "order"):      "priest",
    ("order", "chaos"):      "heretic",
    ("order", "warrior"):    "paladin",
    ("order", "mage"):       "prophet",
    ("chaos", "order"):      "heretic",
    ("chaos", "chaos"):      "invoker",
    ("chaos", "warrior"):    "rogue",
    ("chaos", "mage"):       "sorcerer",
    ("warrior", "order"):    "paladin",
    ("warrior", "chaos"):    "rogue",
    ("warrior", "warrior"):  "knight",
    ("warrior", "mage"):     "warlock",
    ("mage", "order"):       "prophet",
    ("mage", "chaos"):       "sorcerer",
    ("mage", "warrior"):     "warlock",
    ("mage", "mage"):        "wizard",
}

INN_ITEMS = {
    "bread":  {"cost": 200,  "hp": 20,   "mana": 0,    "effect": "+20 HP"},
    "cheese": {"cost": 500,  "hp": 50,   "mana": 0,    "effect": "+50 HP"},
    "steak":  {"cost": 1000, "hp": 200,  "mana": 0,    "effect": "+200 HP"},
    "water":  {"cost": 150,  "hp": 0,    "mana": 10,   "effect": "+10 mana"},
    "juice":  {"cost": 400,  "hp": 0,    "mana": 30,   "effect": "+30 mana"},
    "wine":   {"cost": 750,  "hp": 0,    "mana": 100,  "effect": "+100 mana"},
    "elixir": {"cost": 2000, "hp": 9999, "mana": 9999, "effect": "Revive + Full HP + Full mana"},
}



def exp_to_level_up(current_level: int) -> int:
    total = 0
    for lvl in range(1, current_level + 1):
        total += 500 + 75 * lvl + 20 * (lvl ** 2)
    return total


def exp_per_enemy(enemy_level: int) -> int:
    return 50 * enemy_level


def gold_per_enemy(enemy_level: int) -> int:
    return 75 * enemy_level



def create_hero(hero_id: str, name: str, hero_class: str) -> dict:
    from app.builders import HeroBuilder
    return (
        HeroBuilder()
        .set_id(hero_id)
        .set_name(name)
        .set_class(hero_class)
        .build()
    )



def apply_level_up(hero: dict, class_to_level: str) -> Tuple[dict, Dict[str, int]]:
    if hero["level"] >= MAX_LEVEL:
        return hero, {}

    class_levels = hero.get("class_levels", {})
    current_class_level = class_levels.get(class_to_level, 0)
    gained = {"attack": 0, "defense": 0, "max_hp": 0, "mana": 0}

    for stat, val in BASE_LEVEL_BONUS.items():
        gained[stat] += val

    for stat, val in CLASS_BONUSES.get(class_to_level, {}).items():
        gained[stat] += val

    new_class_level = current_class_level + 1
    class_levels[class_to_level] = new_class_level
    hero["class_levels"] = class_levels

    classes_at_5 = [c for c, lvl in class_levels.items() if lvl >= 5]

    if len(classes_at_5) == 1 and new_class_level == 5:
        for stat in gained:
            gained[stat] *= 2
        hero["hero_class"] = class_to_level

    elif len(classes_at_5) == 2 and not hero.get("is_hybrid"):
        sorted_classes = sorted(classes_at_5)
        hybrid_name = HYBRID_TABLE.get(tuple(sorted_classes), "hybrid")
        hero["is_hybrid"] = True
        hero["hybrid_class"] = hybrid_name
        hero["hero_class"] = hybrid_name

    hero["level"] += 1
    hero["attack"] += gained["attack"]
    hero["defense"] += gained["defense"]
    hero["max_hp"] += gained["max_hp"]
    hero["hp"] = min(hero["hp"] + gained["max_hp"], hero["max_hp"])
    hero["max_mana"] += gained["mana"]
    hero["mana"] = min(hero["mana"] + gained["mana"], hero["max_mana"])
    hero["exp_to_next_level"] = exp_to_level_up(hero["level"])
    hero["experience"] = 0

    return hero, gained



def generate_enemy_party(player_cumulative_level: int) -> List[dict]:
    from app.builders import EnemyBuilder

    num_enemies = random.randint(1, 5)
    min_cum = max(1, player_cumulative_level - 10)
    max_cum = max(1, player_cumulative_level)
    target_cumulative = random.randint(min_cum, max_cum)

    enemies = []
    remaining = target_cumulative
    for i in range(num_enemies):
        if i == num_enemies - 1:
            level = max(1, min(10, remaining))
        else:
            level = max(1, min(10, random.randint(1, max(1, remaining - (num_enemies - i - 1)))))
        remaining = max(0, remaining - level)
        enemy = EnemyBuilder().set_id(f"enemy_{i}").set_level(level).build()
        enemies.append(enemy)

    return enemies


def generate_inn_heroes(room_number: int) -> List[dict]:
    if room_number > 10:
        return []
    classes = ["order", "chaos", "warrior", "mage"]
    heroes = []
    for i in range(random.randint(1, 3)):
        hero_class = random.choice(classes)
        level = random.randint(1, 4)
        hero = create_hero(
            hero_id=f"recruit_{i}_{random.randint(1000, 9999)}",
            name=f"Hero_{random.randint(100, 999)}",
            hero_class=hero_class
        )
        for _ in range(1, level):
            hero, _ = apply_level_up(hero, hero_class)
        heroes.append(hero)
    return heroes



def calculate_damage(attacker_attack: int, defender_defense: int) -> int:
    return max(0, attacker_attack - defender_defense)


def apply_damage_to_unit(unit: dict, damage: int) -> Tuple[dict, int]:
    if unit.get("shield", 0) > 0:
        absorbed = min(unit["shield"], damage)
        unit["shield"] -= absorbed
        damage -= absorbed
    unit["hp"] = max(0, unit["hp"] - damage)
    if unit["hp"] <= 0:
        unit["is_alive"] = False
    return unit, damage


def get_turn_order(party: List[dict], enemies: List[dict]) -> List[str]:
    all_units = []
    for h in party:
        if h.get("is_alive", True):
            all_units.append(("player", h["hero_id"], h["level"], h["attack"]))
    for e in enemies:
        if e.get("is_alive", True):
            all_units.append(("enemy", e["enemy_id"], e["level"], e["attack"]))

    all_units.sort(key=lambda x: (x[2], x[3]), reverse=True)
    if not all_units:
        return []

    first_team = all_units[0][0]
    player_units = [u[1] for u in all_units if u[0] == "player"]
    enemy_units = [u[1] for u in all_units if u[0] == "enemy"]

    order = []
    p_idx, e_idx = 0, 0
    while p_idx < len(player_units) or e_idx < len(enemy_units):
        if first_team == "player":
            if p_idx < len(player_units):
                order.append(player_units[p_idx]); p_idx += 1
            if e_idx < len(enemy_units):
                order.append(enemy_units[e_idx]); e_idx += 1
        else:
            if e_idx < len(enemy_units):
                order.append(enemy_units[e_idx]); e_idx += 1
            if p_idx < len(player_units):
                order.append(player_units[p_idx]); p_idx += 1
    return order


def calculate_room_encounter(cumulative_level: int) -> str:
    shift = (cumulative_level // 10) * 3
    battle_chance = min(90, 60 + shift)
    return "battle" if random.randint(1, 100) <= battle_chance else "inn"


def calculate_final_score(party: List[dict], gold: int, items_bought: List[dict]) -> int:
    score = sum(h["level"] * 100 for h in party)
    score += gold * 10
    for item in items_bought:
        cost = INN_ITEMS.get(item.get("item_name", ""), {}).get("cost", 0)
        score += (cost // 2) * 10
    return score


def apply_special_ability(
    caster: dict,
    ability: str,
    target_id: Optional[str],
    party: List[dict],
    enemies: List[dict]
) -> Tuple[List[dict], List[dict], Dict[str, int], Dict[str, int], Dict[str, str], str]:
    from app.abilities import get_ability
    strategy = get_ability(ability)
    if not strategy:
        return party, enemies, {}, {}, {}, f"Unknown ability: {ability}"
    return strategy.execute(caster, target_id, party, enemies)
