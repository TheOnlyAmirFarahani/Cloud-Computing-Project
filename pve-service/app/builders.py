import uuid
from app.game_logic import (
    BASE_ATTACK, BASE_DEFENSE, BASE_HP, BASE_MANA,
    exp_to_level_up, apply_level_up
)


class HeroBuilder:
    
    def __init__(self):
        self._hero_id = str(uuid.uuid4())
        self._name = "Hero"
        self._hero_class = "warrior"
        self._level = 1

    def set_id(self, hero_id: str) -> "HeroBuilder":
        self._hero_id = hero_id
        return self

    def set_name(self, name: str) -> "HeroBuilder":
        self._name = name
        return self

    def set_class(self, hero_class: str) -> "HeroBuilder":
        self._hero_class = hero_class
        return self

    def set_level(self, level: int) -> "HeroBuilder":
        self._level = max(1, level)
        return self

    def build(self) -> dict:
        hero = {
            "hero_id": self._hero_id,
            "name": self._name,
            "hero_class": self._hero_class,
            "level": 1,
            "attack": BASE_ATTACK,
            "defense": BASE_DEFENSE,
            "hp": BASE_HP,
            "max_hp": BASE_HP,
            "mana": BASE_MANA,
            "max_mana": BASE_MANA,
            "shield": 0,
            "stunned": False,
            "experience": 0,
            "exp_to_next_level": exp_to_level_up(1),
            "class_levels": {self._hero_class: 1},
            "is_hybrid": False,
            "hybrid_class": None,
            "is_alive": True,
        }
        for _ in range(1, self._level):
            hero, _ = apply_level_up(hero, self._hero_class)
        return hero


class EnemyBuilder:
    
    def __init__(self):
        self._enemy_id = f"enemy_{uuid.uuid4().hex[:6]}"
        self._level = 1

    def set_id(self, enemy_id: str) -> "EnemyBuilder":
        self._enemy_id = enemy_id
        return self

    def set_level(self, level: int) -> "EnemyBuilder":
        self._level = max(1, min(10, level))
        return self

    def build(self) -> dict:
        attack = BASE_ATTACK + self._level * 2
        defense = BASE_DEFENSE + self._level * 1
        hp = BASE_HP + self._level * 10
        return {
            "enemy_id": self._enemy_id,
            "level": self._level,
            "attack": attack,
            "defense": defense,
            "hp": hp,
            "max_hp": hp,
            "shield": 0,
            "stunned": False,
            "is_alive": True,
        }