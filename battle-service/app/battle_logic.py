"""
Core battle logic for the Battle System microservice.
Handles turn order, damage calculation, actions, and win/loss detection.
"""

import random
from typing import List, Dict, Tuple, Optional


def get_turn_order(player_party: List[dict], enemy_party: List[dict]) -> List[str]:
    all_units = []
    for h in player_party:
        if h.get("is_alive", True):
            all_units.append(("player", h["hero_id"], h["level"], h["attack"]))
    for e in enemy_party:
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


def calculate_damage(attacker_attack: int, defender_defense: int) -> int:
    return max(0, attacker_attack - defender_defense)


def apply_damage(unit: dict, damage: int) -> Tuple[dict, int]:
    if unit.get("shield", 0) > 0:
        absorbed = min(unit["shield"], damage)
        unit["shield"] -= absorbed
        damage -= absorbed
    unit["hp"] = max(0, unit["hp"] - damage)
    if unit["hp"] <= 0:
        unit["is_alive"] = False
    return unit, damage


def is_battle_over(player_party: List[dict], enemy_party: List[dict]) -> bool:
    player_alive = any(h.get("is_alive", True) for h in player_party)
    enemy_alive = any(e.get("is_alive", True) for e in enemy_party)
    return not player_alive or not enemy_alive


def get_battle_result(player_party: List[dict], enemy_party: List[dict]) -> dict:
    player_alive = any(h.get("is_alive", True) for h in player_party)
    player_won = player_alive

    surviving_heroes = [h["hero_id"] for h in player_party if h.get("is_alive", True)]
    enemies_defeated = sum(1 for e in enemy_party if not e.get("is_alive", True))

    exp_gained = 0
    gold_gained = 0
    gold_lost = 0

    if player_won:
        for e in enemy_party:
            exp_gained += 50 * e["level"]
            gold_gained += 75 * e["level"]
    else:
        total_gold = sum(h.get("gold", 0) for h in player_party)
        gold_lost = int(total_gold * 0.10)

    return {
        "player_won": player_won,
        "surviving_heroes": surviving_heroes,
        "enemies_defeated": enemies_defeated,
        "exp_gained": exp_gained,
        "gold_gained": gold_gained,
        "gold_lost": gold_lost
    }


def execute_action(
    unit_id: str,
    action: str,
    target_id: Optional[str],
    ability: Optional[str],
    player_party: List[dict],
    enemy_party: List[dict]
) -> Tuple[List[dict], List[dict], Dict[str, int], Dict[str, int], Dict[str, str], str]:

    hp_changes = {}
    mana_changes = {}
    status_effects = {}
    log = ""

    # find the acting unit
    acting_unit = None
    is_player_unit = False
    for h in player_party:
        if h["hero_id"] == unit_id:
            acting_unit = h
            is_player_unit = True
            break
    if not acting_unit:
        for e in enemy_party:
            if e["enemy_id"] == unit_id:
                acting_unit = e
                break

    if not acting_unit:
        return player_party, enemy_party, hp_changes, mana_changes, status_effects, "Unit not found."

    if acting_unit.get("stunned", False):
        acting_unit["stunned"] = False
        log = f"{unit_id} is stunned and skips their turn."
        return player_party, enemy_party, hp_changes, mana_changes, status_effects, log

    if action == "attack":
        if is_player_unit:
            targets = [e for e in enemy_party if e.get("is_alive", True)]
            target = next((e for e in targets if e["enemy_id"] == target_id), targets[0] if targets else None)
        else:
            targets = [h for h in player_party if h.get("is_alive", True)]
            target = next((h for h in targets if h["hero_id"] == target_id), targets[0] if targets else None)

        if target:
            dmg = calculate_damage(acting_unit["attack"], target["defense"])
            target, actual_dmg = apply_damage(target, dmg)
            target_id_key = target.get("hero_id") or target.get("enemy_id")
            hp_changes[target_id_key] = -actual_dmg
            log = f"{unit_id} attacked {target_id_key} for {actual_dmg} damage."

    elif action == "defend":
        heal = 10
        mana_gain = 5
        acting_unit["hp"] = min(acting_unit["max_hp"], acting_unit["hp"] + heal)
        acting_unit["mana"] = min(acting_unit["max_mana"], acting_unit["mana"] + mana_gain)
        hp_changes[unit_id] = heal
        mana_changes[unit_id] = mana_gain
        log = f"{unit_id} defended. +{heal} HP, +{mana_gain} mana."

    elif action == "wait":
        log = f"{unit_id} waited."

    elif action == "cast" and ability:
        from app.abilities import get_ability
        strategy = get_ability(ability)
        if strategy and is_player_unit:
            player_party, enemy_party, hp_changes, mana_changes, status_effects, log = \
                strategy.execute(acting_unit, target_id, player_party, enemy_party)
        else:
            log = f"Unknown ability: {ability}"

    else:
        # enemy auto attacks
        if not is_player_unit:
            targets = [h for h in player_party if h.get("is_alive", True)]
            if targets:
                target = random.choice(targets)
                dmg = calculate_damage(acting_unit["attack"], target["defense"])
                target, actual_dmg = apply_damage(target, dmg)
                hp_changes[target["hero_id"]] = -actual_dmg
                log = f"Enemy {unit_id} attacked {target['hero_id']} for {actual_dmg} damage."

    return player_party, enemy_party, hp_changes, mana_changes, status_effects, log
