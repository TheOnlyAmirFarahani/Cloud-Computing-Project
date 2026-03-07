from abc import ABC, abstractmethod
from typing import List, Dict, Tuple, Optional
import random


class AbilityStrategy(ABC):
    

    @abstractmethod
    def execute(
        self,
        caster: dict,
        target_id: Optional[str],
        party: List[dict],
        enemies: List[dict]
    ) -> Tuple[List[dict], List[dict], Dict[str, int], Dict[str, int], Dict[str, str], str]:
        pass

    def _calc_damage(self, attacker_attack: int, defender_defense: int) -> int:
        return max(0, attacker_attack - defender_defense)

    def _apply_damage(self, unit: dict, damage: int) -> Tuple[dict, int]:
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
        hp_changes, mana_changes, status_effects = {}, {}, {}
        caster["mana"] -= self.MANA_COST
        mana_changes[caster["hero_id"]] = -self.MANA_COST
        for hero in party:
            shield = int(hero["max_hp"] * 0.10)
            hero["shield"] = hero.get("shield", 0) + shield
        log = "Protect: shielded all party members for 10% of their HP."
        return party, enemies, hp_changes, mana_changes, status_effects, log


class HealAbility(AbilityStrategy):
    
    MANA_COST = 35

    def execute(self, caster, target_id, party, enemies):
        hp_changes, mana_changes, status_effects = {}, {}, {}
        caster["mana"] -= self.MANA_COST
        mana_changes[caster["hero_id"]] = -self.MANA_COST
        alive = [h for h in party if h.get("is_alive", True)]
        if alive:
            target = min(alive, key=lambda h: h["hp"])
            heal = int(target["max_hp"] * 0.25)
            old_hp = target["hp"]
            target["hp"] = min(target["max_hp"], target["hp"] + heal)
            hp_changes[target["hero_id"]] = target["hp"] - old_hp
            log = f"Heal: restored {target['hp'] - old_hp} HP to {target['name']}."
        else:
            log = "Heal: no valid targets."
        return party, enemies, hp_changes, mana_changes, status_effects, log


class FireballAbility(AbilityStrategy):
    
    MANA_COST = 30

    def execute(self, caster, target_id, party, enemies):
        hp_changes, mana_changes, status_effects = {}, {}, {}
        caster["mana"] -= self.MANA_COST
        mana_changes[caster["hero_id"]] = -self.MANA_COST
        alive_enemies = [e for e in enemies if e.get("is_alive", True)]
        targets = random.sample(alive_enemies, min(3, len(alive_enemies)))
        for enemy in targets:
            dmg = self._calc_damage(caster["attack"], enemy["defense"])
            enemy, _ = self._apply_damage(enemy, dmg)
            hp_changes[enemy["enemy_id"]] = -dmg
        log = f"Fireball: hit {len(targets)} enemies."
        return party, enemies, hp_changes, mana_changes, status_effects, log


class ChainLightningAbility(AbilityStrategy):
    
    MANA_COST = 40

    def execute(self, caster, target_id, party, enemies):
        hp_changes, mana_changes, status_effects = {}, {}, {}
        caster["mana"] -= self.MANA_COST
        mana_changes[caster["hero_id"]] = -self.MANA_COST
        alive_enemies = [e for e in enemies if e.get("is_alive", True)]
        if alive_enemies:
            random.shuffle(alive_enemies)
            damage = self._calc_damage(caster["attack"], alive_enemies[0]["defense"])
            for i, enemy in enumerate(alive_enemies):
                if i > 0:
                    damage = int(damage * 0.25)
                if damage <= 0:
                    break
                enemy, _ = self._apply_damage(enemy, damage)
                hp_changes[enemy["enemy_id"]] = -damage
        log = "Chain Lightning: chained through all enemies."
        return party, enemies, hp_changes, mana_changes, status_effects, log


class BerserkerAttackAbility(AbilityStrategy):
    
    MANA_COST = 60

    def execute(self, caster, target_id, party, enemies):
        hp_changes, mana_changes, status_effects = {}, {}, {}
        caster["mana"] -= self.MANA_COST
        mana_changes[caster["hero_id"]] = -self.MANA_COST
        alive_enemies = [e for e in enemies if e.get("is_alive", True)]
        if alive_enemies:
            primary = next(
                (e for e in alive_enemies if e["enemy_id"] == target_id),
                alive_enemies[0]
            )
            dmg = self._calc_damage(caster["attack"], primary["defense"])
            primary, _ = self._apply_damage(primary, dmg)
            hp_changes[primary["enemy_id"]] = -dmg
            others = [e for e in alive_enemies if e["enemy_id"] != primary["enemy_id"]]
            splash_targets = random.sample(others, min(2, len(others)))
            for e in splash_targets:
                splash = int(dmg * 0.25)
                e, _ = self._apply_damage(e, splash)
                hp_changes[e["enemy_id"]] = -splash
        log = "Berserker Attack: primary hit + 2 splash targets."
        return party, enemies, hp_changes, mana_changes, status_effects, log


class ReplenishAbility(AbilityStrategy):

    MANA_COST = 80

    def execute(self, caster, target_id, party, enemies):
        hp_changes, mana_changes, status_effects = {}, {}, {}
        caster["mana"] -= self.MANA_COST
        mana_changes[caster["hero_id"]] = -self.MANA_COST
        for hero in party:
            gain = 30
            hero["mana"] = min(hero["max_mana"], hero["mana"] + gain)
            mana_changes[hero["hero_id"]] = mana_changes.get(hero["hero_id"], 0) + gain
        caster["mana"] = min(caster["max_mana"], caster["mana"] + 60)
        mana_changes[caster["hero_id"]] = mana_changes.get(caster["hero_id"], 0) + 60
        log = "Replenish: restored mana to all allies (+60 to self)."
        return party, enemies, hp_changes, mana_changes, status_effects, log


ABILITY_REGISTRY: Dict[str, AbilityStrategy] = {
    "protect":          ProtectAbility(),
    "heal":             HealAbility(),
    "fireball":         FireballAbility(),
    "chain_lightning":  ChainLightningAbility(),
    "berserker_attack": BerserkerAttackAbility(),
    "replenish":        ReplenishAbility(),
}

MANA_COSTS = {name: cls.MANA_COST for name, cls in ABILITY_REGISTRY.items()}


def get_ability(name: str) -> Optional[AbilityStrategy]:
    return ABILITY_REGISTRY.get(name)