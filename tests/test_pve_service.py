"""
PvE service tests.

Party Management Service calls are mocked via dependency override —
the PvE service should never compute hero stats itself.
Battle service calls are similarly mocked.
"""
from __future__ import annotations
import os
import sys
import uuid

import pytest
from fastapi.testclient import TestClient

# Make sure 'services/pve' is on the path (mirrors PYTHONPATH=. + service dir)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "pve"))
os.environ["DATABASE_URL"] = "sqlite+pysqlite:////tmp/pve_test_tmp.db"

from shared.legends.db import Base, SessionLocal, engine, init_db, reset_database
from shared.legends.tables import BattleTable, PveCampaignTable, PveScoreTable, UserTable

from main import app
from dependencies import get_campaign_service
from repositories.campaign_repository import CampaignRepository
from services.campaign_service import CampaignService
from clients.party_client import PartyClient
from clients.battle_client import BattleClient
from services.room_service import generate_enemies, is_battle_room, inn_hero_cost
from services.score_service import calculate_score


# ─────────────────────────────────────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    url = f"sqlite+pysqlite:///{tmp_path}/pve_test.db"
    monkeypatch.setenv("DATABASE_URL", url)
    reset_database(url)
    Base.metadata.drop_all(bind=engine)
    init_db()
    yield


def _make_hero(hero_class: str = "warrior") -> dict:
    """Minimal hero dict that the party service would return."""
    return {
        "hero_id":        str(uuid.uuid4()),
        "name":           "Brom",
        "initial_class":  hero_class,
        "class_levels":   {"order": 0, "chaos": 0, "warrior": 0, "mage": 0},
        "specialization": None,
        "hybrid_class":   None,
        "pending_levelup": False,
        "level":   1,
        "xp":      0,
        "xp_to_next": 645,
        "hp":      100,
        "max_hp":  100,
        "attack":  5,
        "defense": 5,
        "mana":    50,
        "max_mana": 50,
        "alive":   True,
        "shield":  0,
        "stunned": False,
    }


def _make_party(gold: int = 500, heroes: list | None = None) -> dict:
    return {
        "party_id":        str(uuid.uuid4()),
        "owner":           "alice",
        "gold":            gold,
        "heroes":          heroes or [_make_hero()],
        "inventory":       {},
        "items_purchased": [],
        "is_saved":        False,
        "is_active":       True,
    }


class FakePartyClient:
    """Stands in for the real PartyClient in all tests."""

    def __init__(self, party: dict | None = None):
        self.party      = party or _make_party()
        self.calls: list[tuple] = []

    async def create_party(self, username, hero_class):
        self.calls.append(("create_party", username, hero_class))
        return self.party

    async def get_party(self, party_id):
        self.calls.append(("get_party", party_id))
        return self.party

    async def heal_all(self, party_id):
        self.calls.append(("heal_all", party_id))
        for h in self.party["heroes"]:
            h["hp"]   = h["max_hp"]
            h["mana"] = h["max_mana"]
            h["alive"] = True
        return {"healing_log": [{"hero": "Brom", "action": "healed"}], "heroes": self.party["heroes"]}

    async def apply_battle_result(self, party_id, heroes, xp_per_surviving_hero, gold_delta):
        self.calls.append(("apply_battle_result", party_id, xp_per_surviving_hero, gold_delta))
        self.party["gold"] = max(0, self.party["gold"] + gold_delta)
        pending = []
        for h in heroes:
            if h.get("alive") and xp_per_surviving_hero > 0:
                h["xp"] = h.get("xp", 0) + xp_per_surviving_hero
                if h["xp"] >= h.get("xp_to_next", 9999):
                    h["pending_levelup"] = True
                    pending.append(h["name"])
        self.party["heroes"] = heroes
        return {"ok": True, "gold": self.party["gold"],
                "heroes": heroes, "pending_levelups": pending}

    async def levelup(self, party_id, hero_id, chosen_class):
        self.calls.append(("levelup", party_id, hero_id, chosen_class))
        hero = next(h for h in self.party["heroes"] if h["hero_id"] == hero_id)
        hero["level"]          += 1
        hero["pending_levelup"] = False
        return {"ok": True, "hero": hero, "level": hero["level"]}

    async def buy_item(self, party_id, item_id, quantity=1):
        self.calls.append(("buy_item", party_id, item_id))
        cost_map = {"bread": 200, "cheese": 500, "steak": 1000,
                    "water": 150, "juice": 400, "wine": 750, "elixir": 2000}
        self.party["gold"] -= cost_map.get(item_id, 0) * quantity
        inv = self.party.setdefault("inventory", {})
        inv[item_id] = inv.get(item_id, 0) + quantity
        return {"ok": True, "gold_remaining": self.party["gold"], "inventory": inv}

    async def use_item(self, party_id, item_id, hero_id=None):
        self.calls.append(("use_item", party_id, item_id, hero_id))
        return {"ok": True, "effect_description": f"Used {item_id}.",
                "heroes": self.party["heroes"],
                "gold_remaining": self.party["gold"],
                "inventory": self.party.get("inventory", {})}

    async def adjust_gold(self, party_id, amount):
        self.calls.append(("adjust_gold", party_id, amount))
        self.party["gold"] = max(0, self.party["gold"] + amount)
        return {"ok": True, "gold": self.party["gold"]}

    async def add_hero(self, party_id, hero_class, level, hero_name=None):
        self.calls.append(("add_hero", party_id, hero_class, level))
        new_hero = _make_hero(hero_class)
        new_hero["level"] = level
        new_hero["name"]  = hero_name or f"Recruit_{hero_class}"
        self.party["heroes"].append(new_hero)
        return {"ok": True, "hero": new_hero, "heroes": self.party["heroes"],
                "gold_remaining": self.party["gold"]}

    async def save_party(self, party_id, username):
        self.calls.append(("save_party", party_id, username))
        return {"ok": True, "party_id": party_id}


class FakeBattleClient:
    def __init__(self, battle_id: str = "battle-abc"):
        self.battle_id = battle_id

    async def start_battle(self, heroes, enemies, username):
        return {"battle_id": self.battle_id}


def _override(fake_party: FakePartyClient, fake_battle: FakeBattleClient | None = None):
    """Return a FastAPI dependency override for CampaignService."""
    def _dep():
        s = SessionLocal()
        try:
            svc = CampaignService(
                repo=CampaignRepository(s),
                party_client=fake_party,
                battle_client=fake_battle or FakeBattleClient(),
            )
            yield svc
        finally:
            s.close()
    return _dep


def _client(fake_party=None, fake_battle=None) -> TestClient:
    fp = fake_party or FakePartyClient()
    fb = fake_battle or FakeBattleClient()
    app.dependency_overrides[get_campaign_service] = _override(fp, fb)
    return TestClient(app)


def seed_user(username: str = "alice"):
    s = SessionLocal()
    try:
        if not s.get(UserTable, username):
            s.add(UserTable(username=username, password_hash="x"))
            s.commit()
    finally:
        s.close()


def seed_campaign(
    party_id: str,
    username: str = "alice",
    room: int = 0,
    room_type: str | None = None,
    battle_id: str | None = None,
    enemies: list | None = None,
    status: str = "active",
    last_inn_room: int = 0,
    score: int | None = None,
) -> str:
    s = SessionLocal()
    try:
        cid = str(uuid.uuid4())
        s.add(PveCampaignTable(
            campaign_id=cid, username=username, party_id=party_id,
            status=status, current_room=room, current_room_type=room_type,
            last_inn_room=last_inn_room, battle_id=battle_id,
            pending_enemies=enemies or [], score=score,
        ))
        s.commit()
        return cid
    finally:
        s.close()


def seed_battle(battle_id: str, finished: bool = True, winner: str = "A"):
    s = SessionLocal()
    try:
        s.add(BattleTable(
            battle_id=battle_id, state={}, finished=finished,
            winner=winner, mode="pve", owner_a="alice", owner_b="environment",
        ))
        s.commit()
    finally:
        s.close()


# ─────────────────────────────────────────────────────────────────────────────
# Unit tests — pure service logic (no HTTP, no DB)
# ─────────────────────────────────────────────────────────────────────────────

def test_is_battle_room_base_probability():
    """At cumulative level 0 the probability should be exactly 60 %."""
    hits = sum(1 for _ in range(10_000) if is_battle_room(0))
    assert 5500 < hits < 6500   # ±5% tolerance


def test_is_battle_room_caps_at_90():
    """Cumulative level 100 → 90 % battle, never higher."""
    hits = sum(1 for _ in range(10_000) if is_battle_room(100))
    assert 8500 < hits < 9500


def test_generate_enemies_count_in_range():
    for _ in range(50):
        enemies = generate_enemies(10)
        assert 1 <= len(enemies) <= 5


def test_generate_enemies_level_in_range():
    for _ in range(50):
        for e in generate_enemies(15):
            assert 1 <= e["level"] <= 10


def test_generate_enemies_scale_with_player():
    low_avg  = sum(sum(e["level"] for e in generate_enemies(5))  for _ in range(30)) / 30
    high_avg = sum(sum(e["level"] for e in generate_enemies(40)) for _ in range(30)) / 30
    assert high_avg > low_avg


def test_inn_hero_cost_level_1_free():
    assert inn_hero_cost(1) == 0


def test_inn_hero_cost_scales_with_level():
    assert inn_hero_cost(2) == 400
    assert inn_hero_cost(3) == 600
    assert inn_hero_cost(4) == 800


def test_score_formula():
    """score = 100×level + 10×gold + (cost//2)×10 per item."""
    party = {
        "heroes": [{"level": 5}],
        "gold":   200,
        "items_purchased": [{"cost": 200}],   # bread
    }
    assert calculate_score(party) == 500 + 2000 + 1000   # 3500


def test_score_formula_multiple_heroes():
    party = {
        "heroes": [{"level": 3}, {"level": 7}],
        "gold":   0,
        "items_purchased": [],
    }
    assert calculate_score(party) == (3 + 7) * 100   # 1000


# ─────────────────────────────────────────────────────────────────────────────
# Integration tests — HTTP endpoints
# ─────────────────────────────────────────────────────────────────────────────

def test_health():
    r = TestClient(app).get("/health")
    assert r.status_code == 200
    assert r.json() == {"ok": True, "service": "pve"}


# ── Start campaign ────────────────────────────────────────────────────────────

def test_start_campaign_unknown_user():
    c = _client()
    r = c.post("/pve/start", json={"username": "ghost", "hero_class": "warrior"})
    assert r.status_code == 404


def test_start_campaign_invalid_class():
    seed_user()
    c = _client()
    r = c.post("/pve/start", json={"username": "alice", "hero_class": "rogue"})
    assert r.status_code == 422


def test_start_campaign_delegates_to_party_service():
    """PvE service must call party_client.create_party — never build the hero itself."""
    seed_user()
    fp = FakePartyClient()
    c  = _client(fake_party=fp)
    r  = c.post("/pve/start", json={"username": "alice", "hero_class": "chaos"})
    assert r.status_code == 200
    assert any(call[0] == "create_party" for call in fp.calls)
    body = r.json()
    assert body["status"] == "active"
    assert body["current_room"] == 0


def test_get_campaign_not_found():
    c = _client()
    r = c.get("/pve/campaign/nope")
    assert r.status_code == 404


def test_list_campaigns_active_only():
    seed_user()
    party = _make_party()
    active_id  = seed_campaign(party["party_id"], status="active")
    exited_id  = seed_campaign(party["party_id"], status="exited")
    c = _client(FakePartyClient(party))
    r = c.get("/pve/campaigns/alice")
    ids = [x["campaign_id"] for x in r.json()]
    assert active_id in ids
    assert exited_id not in ids


# ── Next room ─────────────────────────────────────────────────────────────────

def test_next_room_blocked_during_battle():
    seed_user()
    party = _make_party()
    cid = seed_campaign(party["party_id"], room=1, room_type="battle", battle_id="b1")
    c   = _client(FakePartyClient(party))
    r   = c.post(f"/pve/campaign/{cid}/next-room")
    assert r.status_code == 409


def test_next_room_past_max_rooms():
    seed_user()
    party = _make_party()
    cid = seed_campaign(party["party_id"], room=30)
    c   = _client(FakePartyClient(party))
    r   = c.post(f"/pve/campaign/{cid}/next-room")
    assert r.status_code == 400


def test_next_room_battle_calls_battle_service(monkeypatch):
    seed_user()
    party = _make_party()
    cid   = seed_campaign(party["party_id"])
    monkeypatch.setattr("services.room_service.is_battle_room", lambda _: True)
    fb = FakeBattleClient("battle-xyz")
    c  = _client(FakePartyClient(party), fb)
    r  = c.post(f"/pve/campaign/{cid}/next-room")
    assert r.status_code == 200
    assert r.json()["room_type"] == "battle"
    assert r.json()["battle_id"] == "battle-xyz"


def test_next_room_inn_calls_party_heal(monkeypatch):
    """When an inn room is entered, party_client.heal_all must be called."""
    seed_user()
    party = _make_party()
    cid   = seed_campaign(party["party_id"])
    monkeypatch.setattr("services.room_service.is_battle_room", lambda _: False)
    fp = FakePartyClient(party)
    c  = _client(fp)
    r  = c.post(f"/pve/campaign/{cid}/next-room")
    assert r.status_code == 200
    assert r.json()["room_type"] == "inn"
    assert any(call[0] == "heal_all" for call in fp.calls)


def test_next_room_inn_healing_log_in_response(monkeypatch):
    seed_user()
    party = _make_party()
    cid   = seed_campaign(party["party_id"])
    monkeypatch.setattr("services.room_service.is_battle_room", lambda _: False)
    c = _client(FakePartyClient(party))
    r = c.post(f"/pve/campaign/{cid}/next-room")
    assert "healing_log" in r.json()
    assert "available_items" in r.json()


# ── Battle complete ───────────────────────────────────────────────────────────

def test_battle_complete_not_in_battle():
    seed_user()
    party = _make_party()
    cid   = seed_campaign(party["party_id"], room=1)
    r     = _client(FakePartyClient(party)).post(f"/pve/campaign/{cid}/battle/complete")
    assert r.status_code == 409


def test_battle_complete_battle_not_finished():
    seed_user()
    seed_battle("b1", finished=False, winner=None)
    party = _make_party()
    cid   = seed_campaign(party["party_id"], room=1, room_type="battle",
                           battle_id="b1", enemies=[{"level": 1}])
    r = _client(FakePartyClient(party)).post(f"/pve/campaign/{cid}/battle/complete")
    assert r.status_code == 400


def test_battle_complete_victory_calls_apply_battle_result():
    """On victory the PvE service must call party_client.apply_battle_result
    with xp > 0 and gold_delta > 0."""
    seed_user()
    seed_battle("b1", finished=True, winner="A")
    enemies = [{"level": 2}, {"level": 3}]
    party   = _make_party(gold=0)
    cid     = seed_campaign(party["party_id"], room=1, room_type="battle",
                             battle_id="b1", enemies=enemies)
    fp = FakePartyClient(party)
    r  = _client(fp).post(f"/pve/campaign/{cid}/battle/complete")
    assert r.status_code == 200
    body = r.json()
    assert body["outcome"]     == "victory"
    assert body["gold_gained"] == 375   # (2+3)*75
    assert body["xp_gained"]   == 250   # (2+3)*50, 1 survivor
    calls = [c for c in fp.calls if c[0] == "apply_battle_result"]
    assert len(calls) == 1
    _, _pid, xp, gold = calls[0]
    assert xp   == 250
    assert gold == 375


def test_battle_complete_defeat_calls_apply_with_negative_gold():
    """On defeat the gold_delta passed to apply_battle_result must be negative."""
    seed_user()
    seed_battle("b1", finished=True, winner="B")
    party = _make_party(gold=1000)
    cid   = seed_campaign(party["party_id"], room=3, room_type="battle",
                           battle_id="b1", enemies=[{"level": 1}],
                           last_inn_room=1)
    fp = FakePartyClient(party)
    r  = _client(fp).post(f"/pve/campaign/{cid}/battle/complete")
    assert r.status_code == 200
    body = r.json()
    assert body["outcome"]   == "defeat"
    assert body["gold_lost"] == 100   # 10% of 1000
    calls = [c for c in fp.calls if c[0] == "apply_battle_result"]
    assert calls[0][3] == -100   # gold_delta is negative


def test_battle_complete_defeat_reverts_to_last_inn():
    seed_user()
    seed_battle("b1", finished=True, winner="B")
    party = _make_party(gold=0)
    cid   = seed_campaign(party["party_id"], room=5, room_type="battle",
                           battle_id="b1", enemies=[{"level": 1}],
                           last_inn_room=2)
    _client(FakePartyClient(party)).post(f"/pve/campaign/{cid}/battle/complete")
    s   = SessionLocal()
    row = s.get(PveCampaignTable, cid)
    assert row.current_room == 2
    s.close()


def test_battle_complete_room30_victory_marks_completed():
    seed_user()
    seed_battle("b30", finished=True, winner="A")
    party = _make_party(gold=100)
    cid   = seed_campaign(party["party_id"], room=30, room_type="battle",
                           battle_id="b30", enemies=[{"level": 5}])
    r = _client(FakePartyClient(party)).post(f"/pve/campaign/{cid}/battle/complete")
    assert r.status_code == 200
    body = r.json()
    assert body["campaign_completed"] is True
    assert body["score"] is not None
    s     = SessionLocal()
    row   = s.get(PveCampaignTable, cid)
    score = s.query(PveScoreTable).filter(PveScoreTable.campaign_id == cid).first()
    assert row.status == "completed"
    assert score is not None
    s.close()


# ── Level-up (must delegate to party service) ─────────────────────────────────

def test_levelup_delegates_to_party_service():
    """The PvE service must NOT compute stat changes — it must call party_client.levelup."""
    seed_user()
    hero  = _make_hero()
    hero["pending_levelup"] = True
    party = _make_party(heroes=[hero])
    cid   = seed_campaign(party["party_id"])
    fp    = FakePartyClient(party)
    r = _client(fp).post(
        f"/pve/campaign/{cid}/hero/{hero['hero_id']}/levelup",
        json={"chosen_class": "warrior"},
    )
    assert r.status_code == 200
    assert r.json()["level"] == 2
    assert any(c[0] == "levelup" for c in fp.calls)


# ── Inn purchase (must delegate buy + use to party service) ───────────────────

def test_inn_purchase_not_at_inn():
    seed_user()
    party = _make_party()
    cid   = seed_campaign(party["party_id"], room=1, room_type=None)
    r     = _client(FakePartyClient(party)).post(
        f"/pve/campaign/{cid}/inn/purchase",
        json={"item_id": "bread", "hero_id": "x"},
    )
    assert r.status_code == 409


def test_inn_purchase_delegates_buy_and_use():
    """Purchase must call party_client.buy_item then party_client.use_item."""
    seed_user()
    hero  = _make_hero()
    party = _make_party(gold=500, heroes=[hero])
    cid   = seed_campaign(party["party_id"], room=1, room_type="inn")
    fp    = FakePartyClient(party)
    r     = _client(fp).post(
        f"/pve/campaign/{cid}/inn/purchase",
        json={"item_id": "bread", "hero_id": hero["hero_id"]},
    )
    assert r.status_code == 200
    assert any(c[0] == "buy_item"  for c in fp.calls)
    assert any(c[0] == "use_item"  for c in fp.calls)


# ── Inn recruit ───────────────────────────────────────────────────────────────

def test_inn_recruit_past_room_10():
    seed_user()
    party = _make_party()
    cid   = seed_campaign(party["party_id"], room=11, room_type="inn")
    r     = _client(FakePartyClient(party)).post(
        f"/pve/campaign/{cid}/inn/recruit",
        json={"hero_class": "mage"},
    )
    assert r.status_code == 400


def test_inn_recruit_delegates_add_hero():
    """Recruit must call party_client.add_hero."""
    seed_user()
    party = _make_party(gold=2000)
    cid   = seed_campaign(party["party_id"], room=3, room_type="inn")
    fp    = FakePartyClient(party)
    r     = _client(fp).post(
        f"/pve/campaign/{cid}/inn/recruit",
        json={"hero_class": "order"},
    )
    # May fail on gold if a level-4 hero was rolled (800g); party has 2000g so always fine
    assert r.status_code == 200
    assert any(c[0] == "add_hero" for c in fp.calls)


def test_inn_recruit_party_full():
    seed_user()
    heroes = [_make_hero() for _ in range(5)]
    party  = _make_party(gold=9999, heroes=heroes)
    cid    = seed_campaign(party["party_id"], room=3, room_type="inn")
    r      = _client(FakePartyClient(party)).post(
        f"/pve/campaign/{cid}/inn/recruit",
        json={"hero_class": "chaos"},
    )
    assert r.status_code == 400


# ── Exit / save ───────────────────────────────────────────────────────────────

def test_exit_during_battle():
    seed_user()
    party = _make_party()
    cid   = seed_campaign(party["party_id"], room=2, room_type="battle", battle_id="b1")
    r     = _client(FakePartyClient(party)).post(f"/pve/campaign/{cid}/exit")
    assert r.status_code == 409


def test_exit_happy_path():
    seed_user()
    party = _make_party()
    cid   = seed_campaign(party["party_id"], room=3)
    r     = _client(FakePartyClient(party)).post(f"/pve/campaign/{cid}/exit")
    assert r.status_code == 200
    s   = SessionLocal()
    row = s.get(PveCampaignTable, cid)
    assert row.status == "exited"
    s.close()


def test_save_party_not_completed():
    seed_user()
    party = _make_party()
    cid   = seed_campaign(party["party_id"], room=10, status="active")
    r     = _client(FakePartyClient(party)).post(
        f"/pve/campaign/{cid}/save-party",
        json={"username": "alice"},
    )
    assert r.status_code == 409


def test_save_party_delegates_to_party_service():
    """save-party must call party_client.save_party — PvE does not create PartyTable rows."""
    seed_user()
    party = _make_party()
    cid   = seed_campaign(party["party_id"], room=30, status="completed", score=5000)
    fp    = FakePartyClient(party)
    r     = _client(fp).post(
        f"/pve/campaign/{cid}/save-party",
        json={"username": "alice"},
    )
    assert r.status_code == 200
    assert any(c[0] == "save_party" for c in fp.calls)


# ── Scores / leaderboard ──────────────────────────────────────────────────────

def test_leaderboard_sorted_by_score():
    s = SessionLocal()
    s.add_all([
        PveScoreTable(score_id=str(uuid.uuid4()), username="alice",
                      score=9000, rooms_completed=30, campaign_id="c1"),
        PveScoreTable(score_id=str(uuid.uuid4()), username="bob",
                      score=3000, rooms_completed=20, campaign_id="c2"),
        PveScoreTable(score_id=str(uuid.uuid4()), username="charlie",
                      score=100,  rooms_completed=5,  campaign_id="c3"),
    ])
    s.commit()
    s.close()
    r = _client().get("/pve/leaderboard")
    assert r.status_code == 200
    assert [x["username"] for x in r.json()] == ["alice", "bob", "charlie"]
