"""
Strategy Pattern for special abilities.
Each ability is its own class implementing AbilityStrategy.
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Tuple, Optional
import random


class AbilityStrategy(ABC):
    @abstractmethod
    def execute(self, caster, target_id, party, enemies):
        pass

    def _calc_damage(self, atk, def_):
        return max(0, atk - def_)

    def _apply_damage(self, unit, damage):
        if unit.get("shield", 0) > 0:
            absorbed = min(unit["shield"], damage)
            unit["shield"] -= absorbed
            damage -= absorbed
        unit["hp"] = max(0, unit["hp"] - damage)
        if unit["hp"] <= 0:
            unit["is_alive"] = False
        return unit, damage


class ProtectAbility(AbilityStrategy):
    MANA_COST = 25
    def execute(self, caster, target_id, party, enemies):
        caster["mana"] -= self.MANA_COST
        for hero in party:
            hero["shield"] = hero.get("shield", 0) + int(hero["max_hp"] * 0.10)
        return party, enemies, {}, {caster["hero_id"]: -self.MANA_COST}, {}, "Protect: shielded all party members."


class HealAbility(AbilityStrategy):
    MANA_COST = 35
    def execute(self, caster, target_id, party, enemies):
        caster["mana"] -= self.MANA_COST
        alive = [h for h in party if h.get("is_alive", True)]
        hp_changes = {}
        if alive:
            target = min(alive, key=lambda h: h["hp"])
            heal = int(target["max_hp"] * 0.25)
            old_hp = target["hp"]
            target["hp"] = min(target["max_hp"], target["hp"] + heal)
            hp_changes[target["hero_id"]] = target["hp"] - old_hp
        return party, enemies, hp_changes, {caster["hero_id"]: -self.MANA_COST}, {}, "Heal: restored HP to lowest HP hero."


class FireballAbility(AbilityStrategy):
    MANA_COST = 30
    def execute(self, caster, target_id, party, enemies):
        caster["mana"] -= self.MANA_COST
        hp_changes = {}
        alive = [e for e in enemies if e.get("is_alive", True)]
        targets = random.sample(alive, min(3, len(alive)))
        for e in targets:
            dmg = self._calc_damage(caster["attack"], e["defense"])
            e, _ = self._apply_damage(e, dmg)
            hp_changes[e["enemy_id"]] = -dmg
        return party, enemies, hp_changes, {caster["hero_id"]: -self.MANA_COST}, {}, f"Fireball: hit {len(targets)} enemies."


class ChainLightningAbility(AbilityStrategy):
    MANA_COST = 40
    def execute(self, caster, target_id, party, enemies):
        caster["mana"] -= self.MANA_COST
        hp_changes = {}
        alive = [e for e in enemies if e.get("is_alive", True)]
        if alive:
            random.shuffle(alive)
            damage = self._calc_damage(caster["attack"], alive[0]["defense"])
            for i, e in enumerate(alive):
                if i > 0:
                    damage = int(damage * 0.25)
                if damage <= 0:
                    break
                e, _ = self._apply_damage(e, damage)
                hp_changes[e["enemy_id"]] = -damage
        return party, enemies, hp_changes, {caster["hero_id"]: -self.MANA_COST}, {}, "Chain Lightning: chained through enemies."


class BerserkerAttackAbility(AbilityStrategy):
    MANA_COST = 60
    def execute(self, caster, target_id, party, enemies):
        caster["mana"] -= self.MANA_COST
        hp_changes = {}
        alive = [e for e in enemies if e.get("is_alive", True)]
        if alive:
            primary = next((e for e in alive if e["enemy_id"] == target_id), alive[0])
            dmg = self._calc_damage(caster["attack"], primary["defense"])
            primary, _ = self._apply_damage(primary, dmg)
            hp_changes[primary["enemy_id"]] = -dmg
            others = [e for e in alive if e["enemy_id"] != primary["enemy_id"]]
            for e in random.sample(others, min(2, len(others))):
                splash = int(dmg * 0.25)
                e, _ = self._apply_damage(e, splash)
                hp_changes[e["enemy_id"]] = -splash
        return party, enemies, hp_changes, {caster["hero_id"]: -self.MANA_COST}, {}, "Berserker Attack: primary + splash."


class ReplenishAbility(AbilityStrategy):
    MANA_COST = 80
    def execute(self, caster, target_id, party, enemies):
        caster["mana"] -= self.MANA_COST
        mana_changes = {caster["hero_id"]: -self.MANA_COST}
        for hero in party:
            hero["mana"] = min(hero["max_mana"], hero["mana"] + 30)
            mana_changes[hero["hero_id"]] = mana_changes.get(hero["hero_id"], 0) + 30
        caster["mana"] = min(caster["max_mana"], caster["mana"] + 60)
        mana_changes[caster["hero_id"]] = mana_changes.get(caster["hero_id"], 0) + 60
        return party, enemies, {}, mana_changes, {}, "Replenish: restored mana to all allies."


ABILITY_REGISTRY = {
    "protect":          ProtectAbility(),
    "heal":             HealAbility(),
    "fireball":         FireballAbility(),
    "chain_lightning":  ChainLightningAbility(),
    "berserker_attack": BerserkerAttackAbility(),
    "replenish":        ReplenishAbility(),
}


def get_ability(name: str):
    return ABILITY_REGISTRY.get(name)
