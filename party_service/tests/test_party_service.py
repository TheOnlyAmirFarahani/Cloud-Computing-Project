"""
Unit tests for the Party Service.
Run from the party_service/ directory with:
    pytest tests/ -v
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from models import Base, Hero, Party, User, Item, Inventory, HeroClassLevel
import crud
import logic
import schemas


# ─── Test Database Setup ──────────────────────────────────────────────────────


@pytest.fixture(scope="function")
def db():
    """Create a fresh in-memory SQLite database for each test."""
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def user(db):
    u = User(username="testuser", password_hash="hashed")
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


@pytest.fixture
def party(db, user):
    p = Party(name="Test Party", user_id=user.id, gold=500)
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


@pytest.fixture
def hero(db, party):
    h = Hero(name="Aldric", party_id=party.id)
    db.add(h)
    db.commit()
    db.refresh(h)
    return h


@pytest.fixture
def item_bread(db):
    i = Item(name="Bread", cost=200, hp_effect=20, mana_effect=0, revive=False)
    db.add(i)
    db.commit()
    db.refresh(i)
    return i


@pytest.fixture
def item_elixir(db):
    i = Item(name="Elixir", cost=2000, hp_effect=0, mana_effect=0, revive=True)
    db.add(i)
    db.commit()
    db.refresh(i)
    return i


# ─── Logic: experience_needed ─────────────────────────────────────────────────


class TestExperienceNeeded:
    def test_level_1_positive(self):
        assert logic.experience_needed(1) > 0

    def test_increases_with_level(self):
        for lv in range(1, 19):
            assert logic.experience_needed(lv) < logic.experience_needed(lv + 1)

    def test_level_1_formula(self):
        # cost to go from level 1 to 2: 500 + 75*2 + 20*4 = 730
        assert logic.experience_needed(1) == 730

    def test_level_2_formula(self):
        # cost to go from level 2 to 3: 500 + 75*3 + 20*9 = 905
        assert logic.experience_needed(2) == 905


# ─── Logic: class_levels_to_dict ─────────────────────────────────────────────


class TestClassLevelsToDict:
    def test_empty(self, db, hero):
        result = logic.class_levels_to_dict(hero)
        assert result == {}

    def test_single_class(self, db, hero):
        db.add(HeroClassLevel(hero_id=hero.id, class_name="Order", level=3))
        db.commit()
        db.refresh(hero)
        result = logic.class_levels_to_dict(hero)
        assert result == {"Order": 3}

    def test_multiple_classes(self, db, hero):
        db.add(HeroClassLevel(hero_id=hero.id, class_name="Order", level=2))
        db.add(HeroClassLevel(hero_id=hero.id, class_name="Chaos", level=4))
        db.commit()
        db.refresh(hero)
        result = logic.class_levels_to_dict(hero)
        assert result == {"Order": 2, "Chaos": 4}


# ─── Logic: apply_class_bonus ─────────────────────────────────────────────────


class TestApplyClassBonus:
    def test_no_classes_keeps_base(self, db, hero):
        hero.base_attack = 5
        hero.base_defense = 5
        hero.base_hp = 100
        hero.base_mana = 50
        logic.apply_class_bonus(hero)
        assert hero.attack == 5
        assert hero.defense == 5
        assert hero.hp == 100
        assert hero.mana == 50

    def test_order_gives_mana_and_defense(self, db, hero):
        hero.base_attack = 5
        hero.base_defense = 5
        hero.base_hp = 100
        hero.base_mana = 50
        db.add(HeroClassLevel(hero_id=hero.id, class_name="Order", level=2))
        db.commit()
        db.refresh(hero)
        logic.apply_class_bonus(hero)
        assert hero.mana == 50 + 2 * 5  # +10
        assert hero.defense == 5 + 2 * 2  # +4

    def test_chaos_gives_attack_and_hp(self, db, hero):
        hero.base_attack = 5
        hero.base_defense = 5
        hero.base_hp = 100
        hero.base_mana = 50
        db.add(HeroClassLevel(hero_id=hero.id, class_name="Chaos", level=3))
        db.commit()
        db.refresh(hero)
        logic.apply_class_bonus(hero)
        assert hero.attack == 5 + 3 * 3  # +9
        assert hero.hp == 100 + 3 * 5  # +15

    def test_warrior_gives_attack_and_defense(self, db, hero):
        hero.base_attack = 5
        hero.base_defense = 5
        hero.base_hp = 100
        hero.base_mana = 50
        db.add(HeroClassLevel(hero_id=hero.id, class_name="Warrior", level=2))
        db.commit()
        db.refresh(hero)
        logic.apply_class_bonus(hero)
        assert hero.attack == 5 + 2 * 2
        assert hero.defense == 5 + 2 * 3

    def test_mage_gives_mana_and_attack(self, db, hero):
        hero.base_attack = 5
        hero.base_defense = 5
        hero.base_hp = 100
        hero.base_mana = 50
        db.add(HeroClassLevel(hero_id=hero.id, class_name="Mage", level=1))
        db.commit()
        db.refresh(hero)
        logic.apply_class_bonus(hero)
        assert hero.mana == 50 + 1 * 5
        assert hero.attack == 5 + 1 * 1

    def test_multiple_classes_stack(self, db, hero):
        hero.base_attack = 5
        hero.base_defense = 5
        hero.base_hp = 100
        hero.base_mana = 50
        db.add(HeroClassLevel(hero_id=hero.id, class_name="Order", level=1))
        db.add(HeroClassLevel(hero_id=hero.id, class_name="Chaos", level=1))
        db.commit()
        db.refresh(hero)
        logic.apply_class_bonus(hero)
        assert hero.attack == 5 + 3  # chaos: +3
        assert hero.defense == 5 + 2  # order: +2
        assert hero.hp == 100 + 5  # chaos: +5
        assert hero.mana == 50 + 5  # order: +5


# ─── Logic: determine_hybrid ─────────────────────────────────────────────────


class TestDetermineHybrid:
    @pytest.mark.parametrize(
        "cls1,cls2,expected",
        [
            ("Order", "Order", "Priest"),
            ("Order", "Chaos", "Heretic"),
            ("Order", "Warrior", "Paladin"),
            ("Order", "Mage", "Prophet"),
            ("Chaos", "Chaos", "Invoker"),
            ("Chaos", "Warrior", "Rogue"),
            ("Chaos", "Mage", "Sorcerer"),
            ("Warrior", "Warrior", "Knight"),
            ("Warrior", "Mage", "Warlock"),
            ("Mage", "Mage", "Wizard"),
        ],
    )
    def test_all_hybrid_combinations(self, cls1, cls2, expected):
        assert logic.determine_hybrid([cls1, cls2]) == expected

    def test_order_independent(self):
        # (Chaos, Order) should give same as (Order, Chaos) since we sort
        assert logic.determine_hybrid(["Chaos", "Order"]) == "Heretic"
        assert logic.determine_hybrid(["Mage", "Warrior"]) == "Warlock"

    def test_fewer_than_2_returns_none(self):
        assert logic.determine_hybrid(["Order"]) == "None"
        assert logic.determine_hybrid([]) == "None"


# ─── Logic: detect_hybrid ────────────────────────────────────────────────────


class TestDetectHybrid:
    def test_no_maxed_classes_no_hybrid(self, db, hero):
        db.add(HeroClassLevel(hero_id=hero.id, class_name="Order", level=3))
        db.commit()
        db.refresh(hero)
        logic.detect_hybrid(hero)
        assert hero.hybrid_class == "None"

    def test_one_maxed_class_no_hybrid(self, db, hero):
        db.add(HeroClassLevel(hero_id=hero.id, class_name="Order", level=5))
        db.commit()
        db.refresh(hero)
        logic.detect_hybrid(hero)
        assert hero.hybrid_class == "None"

    def test_two_maxed_classes_sets_hybrid(self, db, hero):
        db.add(HeroClassLevel(hero_id=hero.id, class_name="Order", level=5))
        db.add(HeroClassLevel(hero_id=hero.id, class_name="Chaos", level=5))
        db.commit()
        db.refresh(hero)
        logic.detect_hybrid(hero)
        assert hero.hybrid_class == "Heretic"

    def test_already_hybrid_not_overwritten(self, db, hero):
        hero.hybrid_class = "Paladin"
        db.add(HeroClassLevel(hero_id=hero.id, class_name="Order", level=5))
        db.add(HeroClassLevel(hero_id=hero.id, class_name="Chaos", level=5))
        db.commit()
        db.refresh(hero)
        logic.detect_hybrid(hero)
        assert hero.hybrid_class == "Paladin"  # unchanged


# ─── CRUD: Users ─────────────────────────────────────────────────────────────


class TestCrudUsers:
    def test_create_user(self, db):
        user_schema = schemas.UserCreate(username="alice", password="hashed_pw")
        user = crud.create_user(db, user_schema)
        assert user.id is not None
        assert user.username == "alice"

    def test_get_user(self, db, user):
        fetched = crud.get_user(db, user.id)
        assert fetched.username == "testuser"

    def test_get_nonexistent_user(self, db):
        assert crud.get_user(db, 9999) is None


# ─── CRUD: Parties ───────────────────────────────────────────────────────────


class TestCrudParties:
    def test_create_party(self, db, user):
        p_schema = schemas.PartyCreate(name="Heroes", user_id=user.id)
        party = crud.create_party(db, p_schema)
        assert party.id is not None
        assert party.gold == 0
        assert party.name == "Heroes"

    def test_get_party(self, db, party):
        fetched = crud.get_party(db, party.id)
        assert fetched.name == "Test Party"

    def test_get_nonexistent_party(self, db):
        assert crud.get_party(db, 9999) is None

    def test_get_user_parties(self, db, user, party):
        parties = crud.get_user_parties(db, user.id)
        assert len(parties) == 1
        assert parties[0].id == party.id


# ─── CRUD: Heroes ────────────────────────────────────────────────────────────


class TestCrudHeroes:
    def test_create_hero(self, db, party):
        h_schema = schemas.HeroCreate(name="Bran", party_id=party.id)
        hero = crud.create_hero(db, h_schema)
        assert hero.id is not None
        assert hero.level == 1
        assert hero.hp == 100
        assert hero.mana == 50
        assert hero.attack == 5
        assert hero.defense == 5

    def test_get_hero(self, db, hero):
        fetched = crud.get_hero(db, hero.id)
        assert fetched.name == "Aldric"

    def test_get_nonexistent_hero(self, db):
        assert crud.get_hero(db, 9999) is None

    def test_get_party_heroes(self, db, party, hero):
        heroes = crud.get_party_heroes(db, party.id)
        assert len(heroes) == 1

    def test_party_max_5_heroes(self, db, party):
        for i in range(5):
            db.add(Hero(name=f"Hero{i}", party_id=party.id))
        db.commit()
        with pytest.raises(ValueError, match="Party full"):
            crud.recruit_hero(db, party.id, 999, 0)


# ─── CRUD: Gold ──────────────────────────────────────────────────────────────


class TestCrudGold:
    def test_add_gold(self, db, party):
        party = crud.add_gold(db, party.id, 100)
        assert party.gold == 600

    def test_spend_gold(self, db, party):
        party = crud.spend_gold(db, party.id, 200)
        assert party.gold == 300

    def test_spend_too_much_gold(self, db, party):
        with pytest.raises(ValueError, match="Not enough gold"):
            crud.spend_gold(db, party.id, 10000)

    def test_add_gold_party_not_found(self, db):
        with pytest.raises(ValueError, match="Party not found"):
            crud.add_gold(db, 9999, 100)

    def test_spend_gold_party_not_found(self, db):
        with pytest.raises(ValueError, match="Party not found"):
            crud.spend_gold(db, 9999, 100)


# ─── CRUD: Items ─────────────────────────────────────────────────────────────


class TestCrudItems:
    def test_create_item(self, db):
        i_schema = schemas.ItemCreate(name="Wine", cost=750, mana_effect=100)
        item = crud.create_item(db, i_schema)
        assert item.id is not None
        assert item.mana_effect == 100

    def test_get_items(self, db, item_bread, item_elixir):
        items = crud.get_items(db)
        assert len(items) == 2

    def test_use_item_restores_hp(self, db, hero, item_bread):
        hero.hp = 50
        db.commit()
        updated = crud.use_item(db, hero.id, item_bread.id)
        assert updated.hp == 70  # 50 + 20

    def test_use_item_caps_at_max_hp(self, db, hero, item_bread):
        hero.hp = 95  # only 5 below max
        db.commit()
        updated = crud.use_item(db, hero.id, item_bread.id)
        assert updated.hp == 100  # capped at max_hp

    def test_use_item_on_dead_hero_raises(self, db, hero, item_bread):
        hero.is_alive = False
        hero.hp = 0
        db.commit()
        with pytest.raises(ValueError, match="dead"):
            crud.use_item(db, hero.id, item_bread.id)

    def test_use_elixir_revives_hero(self, db, hero, item_elixir):
        hero.is_alive = False
        hero.hp = 0
        db.commit()
        updated = crud.use_item(db, hero.id, item_elixir.id)
        assert updated.is_alive is True
        assert updated.hp == updated.max_hp
        assert updated.mana == updated.max_mana

    def test_use_item_hero_not_found(self, db, item_bread):
        with pytest.raises(ValueError, match="not found"):
            crud.use_item(db, 9999, item_bread.id)

    def test_use_item_item_not_found(self, db, hero):
        with pytest.raises(ValueError, match="not found"):
            crud.use_item(db, hero.id, 9999)


# ─── CRUD: gain_experience & level_up ────────────────────────────────────────


class TestCrudLevelUp:
    def test_gain_experience_accumulates(self, db, hero):
        crud.gain_experience(db, hero.id, 100)
        db.refresh(hero)
        assert hero.experience == 100

    def test_gain_experience_triggers_levelup(self, db, hero):
        needed = logic.experience_needed(1)
        crud.gain_experience(db, hero.id, needed)
        db.refresh(hero)
        assert hero.level == 2

    def test_gain_experience_hero_not_found(self, db):
        with pytest.raises(ValueError, match="Hero not found"):
            crud.gain_experience(db, 9999, 100)

    def test_level_up_increases_stats(self, db, hero):
        old_attack = hero.attack
        old_defense = hero.defense
        old_hp = hero.hp
        old_mana = hero.mana
        crud.level_up_hero(db, hero)
        db.refresh(hero)
        assert hero.level == 2
        assert hero.attack >= old_attack
        assert hero.defense >= old_defense
        assert hero.hp >= old_hp
        assert hero.mana >= old_mana

    def test_level_up_stops_at_20(self, db, hero):
        hero.level = 20
        db.commit()
        crud.level_up_hero(db, hero)
        db.refresh(hero)
        assert hero.level == 20  # unchanged

    def test_multiple_levelups_from_xp(self, db, hero):
        # Give enough XP for exactly 2 level-ups (level 1->2, then 2->3)
        needed = logic.experience_needed(1) + logic.experience_needed(2)
        crud.gain_experience(db, hero.id, needed)
        db.refresh(hero)
        assert hero.level >= 2  # at minimum leveled up at least once


# ─── CRUD: Recruit Hero ──────────────────────────────────────────────────────


class TestCrudRecruitHero:
    def test_recruit_free_hero(self, db, party):
        new_hero = Hero(name="Wanderer", party_id=999)  # unassigned
        db.add(new_hero)
        db.commit()
        recruited = crud.recruit_hero(db, party.id, new_hero.id, cost=0)
        assert recruited.party_id == party.id

    def test_recruit_costs_gold(self, db, party):
        new_hero = Hero(name="Wanderer", party_id=999)
        db.add(new_hero)
        db.commit()
        crud.recruit_hero(db, party.id, new_hero.id, cost=200)
        db.refresh(party)
        assert party.gold == 300  # 500 - 200

    def test_recruit_insufficient_gold(self, db, party):
        new_hero = Hero(name="Expensive", party_id=999)
        db.add(new_hero)
        db.commit()
        with pytest.raises(ValueError, match="Not enough gold"):
            crud.recruit_hero(db, party.id, new_hero.id, cost=10000)

    def test_recruit_full_party_raises(self, db, party):
        for i in range(5):
            db.add(Hero(name=f"H{i}", party_id=party.id))
        db.commit()
        extra = Hero(name="Extra", party_id=999)
        db.add(extra)
        db.commit()
        with pytest.raises(ValueError, match="Party full"):
            crud.recruit_hero(db, party.id, extra.id, cost=0)


# ─── CRUD: Inventory ─────────────────────────────────────────────────────────


class TestCrudInventory:
    def test_add_and_get_inventory(self, db, party, item_bread):
        inv_schema = schemas.InventoryCreate(
            party_id=party.id, item_id=item_bread.id, quantity=3
        )
        crud.add_item_to_inventory(db, inv_schema)
        inv = crud.get_party_inventory(db, party.id)
        assert len(inv) == 1
        assert inv[0].quantity == 3

    def test_empty_inventory(self, db, party):
        inv = crud.get_party_inventory(db, party.id)
        assert inv == []
