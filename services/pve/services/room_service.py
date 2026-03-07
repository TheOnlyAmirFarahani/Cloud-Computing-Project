from __future__ import annotations
import random
import uuid

from config import INN_MAX_ROOM, INN_HERO_CLASSES, MAX_PARTY_SIZE

_ENEMY_NAMES = ["Skeleton", "Goblin", "Orc", "Troll", "Bandit", "Wraith", "Demon"]


def is_battle_room(cumulative_level: int) -> bool:
    """
    Probability of a battle room per spec:
      Base 60 %, shifts +3 % per 10 cumulative hero levels, capped at 90 %.
    """
    shift       = (cumulative_level // 10) * 3
    battle_prob = min(60 + shift, 90) / 100.0
    return random.random() < battle_prob


def generate_enemies(cumulative_player_level: int) -> list[dict]:
    """
    Generate 1-5 enemies scaled to the player's cumulative level.
    Each enemy is level 1-10. Cumulative enemy level targets ± player level.
    Enemies have no class abilities — attack, defend, or wait only.
    """
    count        = random.randint(1, 5)
    low          = max(count, cumulative_player_level - 10)
    high         = max(count, cumulative_player_level + 5)
    target_total = random.randint(low, high)

    enemies: list[dict] = []
    for i in range(count):
        slots_left = count - i
        remaining  = target_total - sum(e["level"] for e in enemies)
        avg        = max(1, remaining // slots_left)
        level      = max(1, min(10, random.randint(max(1, avg - 2), min(10, avg + 2))))
        name_base  = random.choice(_ENEMY_NAMES)
        enemies.append({
            "hero_id":        str(uuid.uuid4()),
            "name":           f"{name_base} {i + 1}" if count > 1 else name_base,
            "level":          level,
            "hp":             100 + (level - 1) * 5,
            "max_hp":         100 + (level - 1) * 5,
            "attack":         5   + (level - 1) * 2,
            "defense":        5   + (level - 1) * 1,
            "mana":           0,
            "max_mana":       0,
            "alive":          True,
            "class_levels":   {"order": 0, "chaos": 0, "warrior": 0, "mage": 0},
            "specialization": None,
            "hybrid_class":   None,
        })
    return enemies


def inn_hero_cost(level: int) -> int:
    """Level 1 heroes join for free; others cost 200g × level."""
    return 0 if level == 1 else 200 * level


def generate_inn_heroes(current_room: int, party_size: int) -> list[dict]:
    """
    Return 1-3 recruitable hero previews (level, class, cost).
    Only generated in rooms 1-10 when the party has room.
    """
    if current_room > INN_MAX_ROOM or party_size >= MAX_PARTY_SIZE:
        return []
    previews = []
    for _ in range(random.randint(1, 3)):
        level = random.randint(1, 4)
        previews.append({
            "hero_class":   random.choice(INN_HERO_CLASSES),
            "level":        level,
            "recruit_cost": inn_hero_cost(level),
        })
    return previews
