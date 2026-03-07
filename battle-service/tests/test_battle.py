# Test Cases made with AI
"""
Unit tests for the Battle System microservice.
"""

import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.battle_logic import (
    get_turn_order, calculate_damage, apply_damage,
    is_battle_over, get_battle_result, execute_action
)

client = TestClient(app)


def make_hero(hero_id="hero_1", level=3, attack=15, defense=8, hp=100):
    return {
        "hero_id": hero_id,
        "name": "Aragorn",
        "hero_class": "warrior",
        "level": level,
        "attack": attack,
        "defense": defense,
        "hp": hp,
        "max_hp": hp,
        "mana": 100,
        "max_mana": 100,
        "shield": 0,
        "stunned": False,
        "is_alive": True
    }


def make_enemy(enemy_id="enemy_0", level=2, attack=10, defense=5, hp=80):
    return {
        "enemy_id": enemy_id,
        "level": level,
        "attack": attack,
        "defense": defense,
        "hp": hp,
        "max_hp": hp,
        "shield": 0,
        "stunned": False,
        "is_alive": True
    }


# ─── Health ───────────────────────────────────────────────────────────────

class TestHealth:

    def test_root(self):
        """TC-001: Root endpoint returns ok."""
        r = client.get("/")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

    def test_health(self):
        """TC-002: Health endpoint returns healthy."""
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "healthy"


# ─── Battle Logic ─────────────────────────────────────────────────────────

class TestBattleLogic:

    def test_calculate_damage_basic(self):
        """TC-003: Damage = attack - defense."""
        assert calculate_damage(10, 4) == 6

    def test_calculate_damage_no_negative(self):
        """TC-004: Damage cannot go below 0."""
        assert calculate_damage(3, 10) == 0

    def test_apply_damage_reduces_hp(self):
        """TC-005: Applying damage reduces HP correctly."""
        unit = make_hero()
        unit, dmg = apply_damage(unit, 20)
        assert unit["hp"] == 80
        assert dmg == 20

    def test_apply_damage_shield_absorbs_first(self):
        """TC-006: Shield absorbs damage before HP."""
        unit = make_hero()
        unit["shield"] = 15
        unit, dmg = apply_damage(unit, 20)
        assert unit["shield"] == 0
        assert unit["hp"] == 95

    def test_apply_damage_kills_unit(self):
        """TC-007: Unit is marked dead when HP reaches 0."""
        unit = make_hero(hp=10)
        unit, _ = apply_damage(unit, 50)
        assert unit["hp"] == 0
        assert unit["is_alive"] is False

    def test_turn_order_returns_all_units(self):
        """TC-008: Turn order includes all alive units."""
        party = [make_hero("hero_1"), make_hero("hero_2")]
        enemies = [make_enemy("enemy_0")]
        order = get_turn_order(party, enemies)
        assert len(order) == 3

    def test_turn_order_excludes_dead(self):
        """TC-009: Dead units are excluded from turn order."""
        party = [make_hero("hero_1")]
        dead = make_hero("hero_2")
        dead["is_alive"] = False
        enemies = [make_enemy()]
        order = get_turn_order([party[0], dead], enemies)
        assert "hero_2" not in order

    def test_battle_not_over_when_both_alive(self):
        """TC-010: Battle is not over when both sides have alive units."""
        party = [make_hero()]
        enemies = [make_enemy()]
        assert is_battle_over(party, enemies) is False

    def test_battle_over_when_enemies_dead(self):
        """TC-011: Battle is over when all enemies are dead."""
        party = [make_hero()]
        enemy = make_enemy()
        enemy["is_alive"] = False
        assert is_battle_over(party, [enemy]) is True

    def test_battle_over_when_heroes_dead(self):
        """TC-012: Battle is over when all heroes are dead."""
        hero = make_hero()
        hero["is_alive"] = False
        enemies = [make_enemy()]
        assert is_battle_over([hero], enemies) is True

    def test_result_player_wins(self):
        """TC-013: Result shows player won when heroes survive."""
        party = [make_hero()]
        enemy = make_enemy(level=2)
        enemy["is_alive"] = False
        result = get_battle_result(party, [enemy])
        assert result["player_won"] is True
        assert result["exp_gained"] > 0
        assert result["gold_gained"] > 0

    def test_result_player_loses(self):
        """TC-014: Result shows player lost when all heroes are dead."""
        hero = make_hero()
        hero["is_alive"] = False
        enemies = [make_enemy()]
        result = get_battle_result([hero], enemies)
        assert result["player_won"] is False

    def test_execute_attack_action(self):
        """TC-015: Attack action deals damage to target enemy."""
        party = [make_hero()]
        enemies = [make_enemy()]
        party, enemies, hp_ch, _, _, log = execute_action(
            "hero_1", "attack", "enemy_0", None, party, enemies
        )
        assert "enemy_0" in hp_ch
        assert hp_ch["enemy_0"] < 0

    def test_execute_defend_action(self):
        """TC-016: Defend action restores HP and mana."""
        party = [make_hero(hp=80)]
        party[0]["hp"] = 80
        enemies = [make_enemy()]
        party, enemies, hp_ch, mana_ch, _, log = execute_action(
            "hero_1", "defend", None, None, party, enemies
        )
        assert hp_ch.get("hero_1", 0) > 0

    def test_execute_wait_action(self):
        """TC-017: Wait action does nothing but returns a log."""
        party = [make_hero()]
        enemies = [make_enemy()]
        party, enemies, hp_ch, mana_ch, _, log = execute_action(
            "hero_1", "wait", None, None, party, enemies
        )
        assert hp_ch == {}
        assert "waited" in log


# ─── API Endpoints ────────────────────────────────────────────────────────

class TestBattleAPI:

    def _start_battle(self):
        return client.post("/battle/start", json={
            "player_party": [make_hero()],
            "enemy_party": [make_enemy()]
        })

    def test_start_battle(self):
        """TC-018: Starting a battle returns a battle ID and turn order."""
        r = self._start_battle()
        assert r.status_code == 200
        data = r.json()
        assert "battle_id" in data
        assert len(data["turn_order"]) == 2

    def test_get_battle_state(self):
        """TC-019: Getting battle state returns correct data."""
        battle_id = self._start_battle().json()["battle_id"]
        r = client.get(f"/battle/{battle_id}")
        assert r.status_code == 200
        assert r.json()["battle_id"] == battle_id

    def test_get_battle_state_not_found(self):
        """TC-020: Getting state of nonexistent battle returns 404."""
        r = client.get("/battle/nonexistent-id")
        assert r.status_code == 404

    def test_battle_action_attack(self):
        """TC-021: Submitting an attack action succeeds."""
        data = self._start_battle().json()
        battle_id = data["battle_id"]
        current_turn = data["current_turn"]
        r = client.post(f"/battle/{battle_id}/action", json={
            "unit_id": current_turn,
            "action": "attack",
            "target_id": data["enemy_party"][0]["enemy_id"]
        })
        assert r.status_code == 200

    def test_wrong_turn_rejected(self):
        """TC-022: Acting out of turn returns 400."""
        data = self._start_battle().json()
        battle_id = data["battle_id"]
        wrong_unit = data["turn_order"][-1]
        r = client.post(f"/battle/{battle_id}/action", json={
            "unit_id": wrong_unit,
            "action": "attack",
            "target_id": "enemy_0"
        })
        assert r.status_code == 400

    def test_available_actions(self):
        """TC-023: Available actions endpoint returns actions list."""
        data = self._start_battle().json()
        battle_id = data["battle_id"]
        hero_id = data["player_party"][0]["hero_id"]
        r = client.get(f"/battle/{battle_id}/available-actions?unit_id={hero_id}")
        assert r.status_code == 200
        assert "actions" in r.json()

    def test_end_battle(self):
        """TC-024: Ending a battle removes it from memory."""
        battle_id = self._start_battle().json()["battle_id"]
        r = client.delete(f"/battle/{battle_id}")
        assert r.status_code == 200
        r2 = client.get(f"/battle/{battle_id}")
        assert r2.status_code == 404

    def test_result_before_finish_returns_400(self):
        """TC-025: Getting result before battle ends returns 400."""
        battle_id = self._start_battle().json()["battle_id"]
        r = client.get(f"/battle/{battle_id}/result")
        assert r.status_code == 400

    def test_start_battle_empty_party_returns_400(self):
        """TC-026: Starting a battle with empty parties returns 400."""
        r = client.post("/battle/start", json={
            "player_party": [],
            "enemy_party": []
        })
        assert r.status_code == 400


# ─── Ability Strategies ───────────────────────────────────────────────────

class TestAbilities:

    def _hero(self, mana=200):
        h = make_hero()
        h["mana"] = mana
        h["max_mana"] = mana
        return h

    def test_protect_adds_shield(self):
        """TC-027: Protect ability adds shield to all party members."""
        from app.abilities import ProtectAbility
        hero = self._hero()
        party, _, _, _, _, _ = ProtectAbility().execute(hero, None, [hero], [make_enemy()])
        assert party[0]["shield"] > 0

    def test_heal_restores_hp(self):
        """TC-028: Heal restores HP to lowest HP hero."""
        from app.abilities import HealAbility
        hero = self._hero()
        hero["hp"] = 50
        party, _, hp_ch, _, _, _ = HealAbility().execute(hero, None, [hero], [])
        assert hero["hp"] > 50

    def test_fireball_hits_enemies(self):
        """TC-029: Fireball hits up to 3 enemies."""
        from app.abilities import FireballAbility
        hero = self._hero()
        hero["attack"] = 50
        enemies = [make_enemy(f"enemy_{i}") for i in range(4)]
        _, _, hp_ch, _, _, _ = FireballAbility().execute(hero, None, [hero], enemies)
        assert len(hp_ch) <= 3

    def test_unknown_ability_returns_none(self):
        """TC-030: Unknown ability name returns None from registry."""
        from app.abilities import get_ability
        assert get_ability("nonexistent") is None
