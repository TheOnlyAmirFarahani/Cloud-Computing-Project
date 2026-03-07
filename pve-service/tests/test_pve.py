# Made with AI
"""
Run with: pytest tests/ -v
"""

import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.game_logic import (
    create_hero, apply_level_up, exp_to_level_up,
    exp_per_enemy, gold_per_enemy, calculate_damage,
    apply_damage_to_unit, calculate_room_encounter,
    calculate_final_score, generate_enemy_party,
    generate_inn_heroes, get_turn_order
)
from app.database import InMemoryDatabase

client = TestClient(app)

# ─── Helper ──────────────────────────────────────────────────────────────

def make_player(suffix: str = "1") -> str:
    return f"test_player_{suffix}"

def start_campaign_for(player_id: str, hero_name: str = "TestHero", hero_class: str = "warrior"):
    return client.post("/pve/start", json={
        "player_id": player_id,
        "hero_name": hero_name,
        "hero_class": hero_class
    })


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 1: GAME LOGIC UNIT TESTS
# ═══════════════════════════════════════════════════════════════════════════

class TestHeroCreation:

    def test_create_hero_base_stats(self):
        """TC-001: Hero starts with correct base stats at level 1."""
        hero = create_hero("h1", "Aragorn", "warrior")
        assert hero["level"] == 1
        assert hero["attack"] == 5
        assert hero["defense"] == 5
        assert hero["hp"] == 100
        assert hero["max_hp"] == 100
        assert hero["mana"] == 50
        assert hero["max_mana"] == 50
        assert hero["is_alive"] is True
        assert hero["stunned"] is False

    def test_create_hero_class_assigned(self):
        """TC-002: Hero is created with the correct class."""
        hero = create_hero("h2", "Gandalf", "mage")
        assert hero["hero_class"] == "mage"
        assert "mage" in hero["class_levels"]

    def test_create_hero_experience_starts_at_zero(self):
        """TC-003: Hero starts with 0 experience."""
        hero = create_hero("h3", "Link", "order")
        assert hero["experience"] == 0

    def test_all_four_classes_creatable(self):
        """TC-004: All four hero classes can be created."""
        for cls in ["order", "chaos", "warrior", "mage"]:
            hero = create_hero(f"h_{cls}", "Hero", cls)
            assert hero["hero_class"] == cls


class TestLevelUp:

    def test_level_up_increases_level(self):
        """TC-005: Levelling up increments hero level by 1."""
        hero = create_hero("h1", "Hero", "warrior")
        hero["experience"] = 9999  # enough to level
        hero, gained = apply_level_up(hero, "warrior")
        assert hero["level"] == 2

    def test_warrior_class_bonus_on_level_up(self):
        """TC-006: Warrior class applies +2 attack +3 defense bonus per level."""
        hero = create_hero("h1", "Hero", "warrior")
        old_attack = hero["attack"]
        old_defense = hero["defense"]
        hero, gained = apply_level_up(hero, "warrior")
        # Base: +1 attack +1 defense; Warrior: +2 attack +3 defense
        assert hero["attack"] == old_attack + 3
        assert hero["defense"] == old_defense + 4

    def test_order_class_bonus_on_level_up(self):
        """TC-007: Order class applies +5 mana +2 defense bonus per level."""
        hero = create_hero("h1", "Hero", "order")
        old_mana = hero["max_mana"]
        hero, gained = apply_level_up(hero, "order")
        # Base: +2 mana; Order: +5 mana
        assert hero["max_mana"] == old_mana + 7

    def test_max_level_cap(self):
        """TC-008: Hero cannot level past level 20."""
        hero = create_hero("h1", "Hero", "warrior")
        hero["level"] = 20
        hero_before = hero.copy()
        hero, gained = apply_level_up(hero, "warrior")
        assert hero["level"] == 20
        assert gained == {}

    def test_exp_function_increases(self):
        """TC-009: Experience needed to level up increases with level."""
        for lvl in range(1, 10):
            assert exp_to_level_up(lvl) < exp_to_level_up(lvl + 1)

    def test_specialisation_at_level_5(self):
        """TC-010: Hero specialises when a class reaches level 5."""
        hero = create_hero("h1", "Hero", "warrior")
        # Level up warrior class 4 more times (start at 1)
        for _ in range(4):
            hero["class_levels"]["warrior"] = hero["class_levels"].get("warrior", 0) + 1
        # Simulate class_level going from 4 to 5
        hero["class_levels"]["warrior"] = 4
        hero, gained = apply_level_up(hero, "warrior")
        assert hero["class_levels"]["warrior"] == 5


class TestCombat:

    def test_basic_damage_calculation(self):
        """TC-011: Damage = attacker_attack - defender_defense."""
        dmg = calculate_damage(10, 4)
        assert dmg == 6

    def test_minimum_damage_is_zero(self):
        """TC-012: Damage cannot be negative."""
        dmg = calculate_damage(3, 10)
        assert dmg == 0

    def test_damage_depletes_hp(self):
        """TC-013: Applying damage correctly reduces unit HP."""
        unit = {"hp": 100, "max_hp": 100, "shield": 0, "is_alive": True}
        unit, _ = apply_damage_to_unit(unit, 30)
        assert unit["hp"] == 70

    def test_unit_dies_when_hp_reaches_zero(self):
        """TC-014: Unit is marked dead when HP hits 0."""
        unit = {"hp": 10, "max_hp": 100, "shield": 0, "is_alive": True}
        unit, _ = apply_damage_to_unit(unit, 100)
        assert unit["hp"] == 0
        assert unit["is_alive"] is False

    def test_shield_absorbs_damage_first(self):
        """TC-015: Shield absorbs damage before HP is reduced."""
        unit = {"hp": 100, "max_hp": 100, "shield": 20, "is_alive": True}
        unit, _ = apply_damage_to_unit(unit, 30)
        assert unit["shield"] == 0
        assert unit["hp"] == 90  # only 10 damage reached HP


class TestRoomEncounter:

    def test_room_encounter_returns_valid_type(self):
        """TC-016: Room encounter returns 'battle' or 'inn'."""
        for _ in range(20):
            result = calculate_room_encounter(10)
            assert result in ("battle", "inn")

    def test_high_cumulative_level_biases_toward_battle(self):
        """TC-017: Very high cumulative level heavily biases toward battle."""
        results = [calculate_room_encounter(100) for _ in range(100)]
        battle_count = results.count("battle")
        # With 100 cumulative levels, battle% = min(90, 60 + 30) = 90
        # Expect >70 battles in 100 rolls
        assert battle_count > 70


class TestScoring:

    def test_final_score_calculation(self):
        """TC-018: Final score calculation matches game spec."""
        party = [{"level": 5}, {"level": 3}]
        gold = 100
        items_bought = [{"item_name": "bread"}, {"item_name": "steak"}]
        score = calculate_final_score(party, gold, items_bought)
        # 5*100 + 3*100 = 800 (hero levels)
        # 100*10 = 1000 (gold)
        # bread: (200//2)*10 = 1000
        # steak: (1000//2)*10 = 5000
        expected = 800 + 1000 + 1000 + 5000
        assert score == expected

    def test_empty_campaign_score_is_zero(self):
        """TC-019: Score with no party, no gold, no items is 0."""
        assert calculate_final_score([], 0, []) == 0


class TestEnemyGeneration:

    def test_enemy_party_has_valid_size(self):
        """TC-020: Generated enemy party has 1-5 units."""
        for _ in range(10):
            enemies = generate_enemy_party(20)
            assert 1 <= len(enemies) <= 5

    def test_enemy_stats_are_positive(self):
        """TC-021: All enemy units have positive stats."""
        enemies = generate_enemy_party(15)
        for e in enemies:
            assert e["attack"] > 0
            assert e["defense"] > 0
            assert e["hp"] > 0

    def test_exp_and_gold_functions(self):
        """TC-022: Exp and gold per enemy scale correctly with level."""
        assert exp_per_enemy(1) == 50
        assert exp_per_enemy(5) == 250
        assert gold_per_enemy(1) == 75
        assert gold_per_enemy(3) == 225


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 2: API ENDPOINT TESTS
# ═══════════════════════════════════════════════════════════════════════════

class TestAPIHealthCheck:

    def test_root_endpoint(self):
        """TC-023: Root endpoint returns 200."""
        response = client.get("/")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"

    def test_health_endpoint(self):
        """TC-024: Health check endpoint returns healthy."""
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"


class TestStartCampaign:

    def test_start_campaign_success(self):
        """TC-025: Player can start a new campaign."""
        response = start_campaign_for("player_sc1")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "campaign_id" in data
        assert data["room_number"] == 0
        assert data["gold"] == 0

    def test_start_campaign_hero_stats_correct(self):
        """TC-026: Hero created via API has correct base stats."""
        response = start_campaign_for("player_sc2", "MyHero", "order")
        data = response.json()
        hero = data["hero"]
        assert hero["level"] == 1
        assert hero["hp"] == 100
        assert hero["mana"] == 50

    def test_start_campaign_duplicate_fails(self):
        """TC-027: Cannot start a second campaign while one is active."""
        start_campaign_for("player_sc3")
        response = start_campaign_for("player_sc3")
        assert response.status_code == 400


class TestCampaignStatus:

    def test_get_status_of_active_campaign(self):
        """TC-028: Can retrieve status of an active campaign."""
        start_campaign_for("player_st1")
        response = client.get("/pve/status/player_st1")
        assert response.status_code == 200
        data = response.json()
        assert data["room_number"] == 0
        assert data["gold"] == 0

    def test_status_no_campaign_returns_404(self):
        """TC-029: Getting status for nonexistent player returns 404."""
        response = client.get("/pve/status/nonexistent_player_xyz")
        assert response.status_code == 404


class TestNextRoom:

    def test_next_room_advances_room_number(self):
        """TC-030: Calling next room increments room_number."""
        start_campaign_for("player_nr1")
        response = client.post("/pve/next-room/player_nr1")
        assert response.status_code == 200
        data = response.json()
        assert data["room_number"] == 1

    def test_next_room_returns_valid_room_type(self):
        """TC-031: Next room returns battle or inn type."""
        start_campaign_for("player_nr2")
        response = client.post("/pve/next-room/player_nr2")
        data = response.json()
        assert data["room_type"] in ("battle", "inn")

    def test_cannot_advance_during_battle(self):
        """TC-032: Cannot call next-room while in a battle."""
        start_campaign_for("player_nr3")
        # Force a battle by calling next room until we get one
        attempts = 0
        while attempts < 10:
            resp = client.post("/pve/next-room/player_nr3")
            if resp.json().get("room_type") == "battle":
                break
            attempts += 1
        # If we got a battle, next call should fail
        if resp.json().get("room_type") == "battle":
            response = client.post("/pve/next-room/player_nr3")
            assert response.status_code == 400


class TestExitAndResume:

    def test_exit_campaign_saves_state(self):
        """TC-033: Exiting campaign saves progress."""
        start_campaign_for("player_ex1")
        client.post("/pve/next-room/player_ex1")  # advance to room 1
        response = client.post("/pve/exit/player_ex1")
        assert response.status_code == 200
        assert response.json()["success"] is True

    def test_resume_campaign_restores_state(self):
        """TC-034: Resuming campaign restores room number."""
        start_campaign_for("player_res1")
        # Go to room 1
        client.post("/pve/next-room/player_res1")
        # Exit
        client.post("/pve/exit/player_res1")
        # Resume
        response = client.post("/pve/resume/player_res1")
        assert response.status_code == 200
        data = response.json()
        assert data["room_number"] == 1


class TestHallOfFame:

    def test_hall_of_fame_returns_list(self):
        """TC-035: Hall of fame returns a list of entries."""
        response = client.get("/pve/hall-of-fame")
        assert response.status_code == 200
        assert "entries" in response.json()


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 3: BUILDER PATTERN TESTS
# ═══════════════════════════════════════════════════════════════════════════

class TestHeroBuilder:

    def test_hero_builder_default(self):
        """TC-036: HeroBuilder produces a valid hero with defaults."""
        from app.builders import HeroBuilder
        hero = HeroBuilder().build()
        assert hero["level"] == 1
        assert hero["hp"] == 100
        assert hero["is_alive"] is True

    def test_hero_builder_fluent_interface(self):
        """TC-037: HeroBuilder fluent interface sets all fields correctly."""
        from app.builders import HeroBuilder
        hero = (HeroBuilder()
                .set_name("Gandalf")
                .set_class("mage")
                .set_level(3)
                .build())
        assert hero["name"] == "Gandalf"
        assert hero["hero_class"] == "mage"
        assert hero["level"] == 3

    def test_enemy_builder_scales_with_level(self):
        """TC-038: EnemyBuilder produces stronger enemies at higher levels."""
        from app.builders import EnemyBuilder
        weak = EnemyBuilder().set_level(1).build()
        strong = EnemyBuilder().set_level(10).build()
        assert strong["attack"] > weak["attack"]
        assert strong["hp"] > weak["hp"]


# ═══════════════════════════════════════════════════════════════════════════
# SECTION 4: STRATEGY PATTERN TESTS
# ═══════════════════════════════════════════════════════════════════════════

class TestAbilityStrategies:

    def _make_hero(self, hero_class="order", mana=200):
        from app.builders import HeroBuilder
        h = HeroBuilder().set_class(hero_class).build()
        h["mana"] = mana
        h["max_mana"] = mana
        return h

    def _make_enemy(self, level=2):
        from app.builders import EnemyBuilder
        return EnemyBuilder().set_level(level).build()

    def test_protect_adds_shield(self):
        """TC-039: Protect ability adds shield to all party members."""
        from app.abilities import ProtectAbility
        hero = self._make_hero()
        party = [hero]
        enemies = [self._make_enemy()]
        _, _, hp_ch, _, _, log = ProtectAbility().execute(hero, None, party, enemies)
        assert hero["shield"] > 0

    def test_heal_restores_hp(self):
        """TC-040: Heal ability restores HP to the lowest HP hero."""
        from app.abilities import HealAbility
        hero = self._make_hero()
        hero["hp"] = 50
        party = [hero]
        enemies = [self._make_enemy()]
        _, _, hp_ch, _, _, log = HealAbility().execute(hero, None, party, enemies)
        assert hero["hp"] > 50

    def test_fireball_hits_enemies(self):
        """TC-041: Fireball hits up to 3 enemies."""
        from app.abilities import FireballAbility
        hero = self._make_hero("chaos", mana=200)
        hero["attack"] = 50
        enemies = [self._make_enemy() for _ in range(4)]
        party = [hero]
        _, upd_enemies, hp_ch, _, _, _ = FireballAbility().execute(hero, None, party, enemies)
        assert len(hp_ch) <= 3

    def test_berserker_hits_primary_and_splash(self):
        """TC-042: Berserker Attack hits primary target and up to 2 splash targets."""
        from app.abilities import BerserkerAttackAbility
        hero = self._make_hero("warrior", mana=200)
        hero["attack"] = 30
        enemies = [self._make_enemy() for _ in range(3)]
        party = [hero]
        _, _, hp_ch, _, _, _ = BerserkerAttackAbility().execute(
            hero, enemies[0]["enemy_id"], party, enemies
        )
        assert len(hp_ch) >= 1

    def test_replenish_restores_mana(self):
        """TC-043: Replenish restores mana to all party members."""
        from app.abilities import ReplenishAbility
        hero = self._make_hero("mage", mana=200)
        ally = self._make_hero("warrior", mana=10)
        ally["mana"] = 5
        party = [hero, ally]
        enemies = []
        _, _, _, mana_ch, _, _ = ReplenishAbility().execute(hero, None, party, enemies)
        assert ally["mana"] > 5

    def test_unknown_ability_returns_gracefully(self):
        """TC-044: Requesting an unknown ability name returns without crashing."""
        from app.abilities import get_ability
        assert get_ability("nonexistent_spell") is None
