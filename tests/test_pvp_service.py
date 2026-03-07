import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

TEST_DB = Path("/tmp/pvp_service_test.db")
os.environ["DATABASE_URL"] = f"sqlite+pysqlite:///{TEST_DB}"

from shared.legends.db import SessionLocal, Base, engine, init_db, reset_database
from shared.legends.tables import BattleTable, LeagueTable, PartyTable, PvpInviteTable, UserTable
from services.pvp.main import app


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    db_path = tmp_path / "pvp_test.db"
    test_url = f"sqlite+pysqlite:///{db_path}"
    monkeypatch.setenv("DATABASE_URL", test_url)
    reset_database(test_url)
    Base.metadata.drop_all(bind=engine)
    init_db()
    yield


def seed_user(username: str):
    s = SessionLocal()
    try:
        if s.get(UserTable, username) is None:
            s.add(UserTable(username=username, password_hash="x"))
        s.commit()
    finally:
        s.close()


def seed_party(username: str, party_id: str, saved: bool = True):
    s = SessionLocal()
    try:
        if s.get(PartyTable, party_id) is None:
            s.add(PartyTable(party_id=party_id, owner=username, gold=0, inventory={}, heroes=[{"hero_id": f"{party_id}_hero"}], is_saved=saved))
        s.commit()
    finally:
        s.close()


def test_invite_requires_both_users():
    client = TestClient(app)
    seed_user("alice")
    seed_party("alice", "pa1")
    response = client.post("/pvp/invite", json={"from_user": "alice", "to_user": "bob"})
    assert response.status_code == 404
    assert response.json()["detail"] == "Invited user not found"


def test_invite_requires_saved_parties_for_both_players():
    client = TestClient(app)
    seed_user("alice")
    seed_user("bob")
    seed_party("alice", "pa1", saved=True)
    seed_party("bob", "pb1", saved=False)
    response = client.post("/pvp/invite", json={"from_user": "alice", "to_user": "bob"})
    assert response.status_code == 400


def test_invite_and_list_happy_path():
    client = TestClient(app)
    seed_user("alice")
    seed_user("bob")
    seed_party("alice", "pa1", saved=True)
    seed_party("bob", "pb1", saved=True)
    create_response = client.post("/pvp/invite", json={"from_user": "alice", "to_user": "bob"})
    assert create_response.status_code == 200
    invite_id = create_response.json()["invite_id"]
    list_response = client.get("/pvp/invites/bob")
    assert list_response.status_code == 200
    assert any(item["invite_id"] == invite_id for item in list_response.json())


@pytest.mark.asyncio
async def test_accept_happy_path(monkeypatch):
    client = TestClient(app)
    seed_user("alice")
    seed_user("bob")
    seed_party("alice", "pa1", saved=True)
    seed_party("bob", "pb1", saved=True)
    invite_id = client.post("/pvp/invite", json={"from_user": "alice", "to_user": "bob"}).json()["invite_id"]

    async def fake_start_remote_battle(pa, pb):
        return {"battle_id": "battle123"}

    monkeypatch.setattr("services.pvp.main._start_remote_battle", fake_start_remote_battle)
    response = client.post(f"/pvp/accept/{invite_id}", json={"to_user": "bob", "party_a_id": "pa1", "party_b_id": "pb1"})
    assert response.status_code == 200
    body = response.json()
    assert body["battle_id"] == "battle123"
    assert body["status"] == "active"


def test_accept_rejects_wrong_user(monkeypatch):
    client = TestClient(app)
    seed_user("alice")
    seed_user("bob")
    seed_user("charlie")
    seed_party("alice", "pa1", saved=True)
    seed_party("bob", "pb1", saved=True)
    invite_id = client.post("/pvp/invite", json={"from_user": "alice", "to_user": "bob"}).json()["invite_id"]

    async def fake_start_remote_battle(pa, pb):
        return {"battle_id": "battle123"}

    monkeypatch.setattr("services.pvp.main._start_remote_battle", fake_start_remote_battle)
    response = client.post(f"/pvp/accept/{invite_id}", json={"to_user": "charlie", "party_a_id": "pa1", "party_b_id": "pb1"})
    assert response.status_code == 403


def test_complete_rejects_non_participant():
    client = TestClient(app)
    seed_user("alice")
    seed_user("bob")
    seed_user("charlie")
    seed_party("alice", "pa1", saved=True)
    seed_party("bob", "pb1", saved=True)
    invite_id = client.post("/pvp/invite", json={"from_user": "alice", "to_user": "bob"}).json()["invite_id"]
    s = SessionLocal()
    try:
        invite_row = s.get(PvpInviteTable, invite_id)
        invite_row.status = "active"
        invite_row.battle_id = "b1"
        s.add(BattleTable(battle_id="b1", state={}, finished=True, winner="A", mode="pvp", owner_a="alice", owner_b="bob"))
        s.commit()
    finally:
        s.close()
    response = client.post(f"/pvp/complete/{invite_id}", json={"username": "charlie"})
    assert response.status_code == 403


def test_complete_requires_finished_battle():
    client = TestClient(app)
    seed_user("alice")
    seed_user("bob")
    seed_party("alice", "pa1", saved=True)
    seed_party("bob", "pb1", saved=True)
    invite_id = client.post("/pvp/invite", json={"from_user": "alice", "to_user": "bob"}).json()["invite_id"]
    s = SessionLocal()
    try:
        invite_row = s.get(PvpInviteTable, invite_id)
        invite_row.status = "active"
        invite_row.battle_id = "b1"
        s.add(BattleTable(battle_id="b1", state={}, finished=False, winner=None, mode="pvp", owner_a="alice", owner_b="bob"))
        s.commit()
    finally:
        s.close()
    response = client.post(f"/pvp/complete/{invite_id}", json={"username": "alice"})
    assert response.status_code == 400


def test_complete_updates_league_and_marks_done():
    client = TestClient(app)
    seed_user("alice")
    seed_user("bob")
    seed_party("alice", "pa1", saved=True)
    seed_party("bob", "pb1", saved=True)
    invite_id = client.post("/pvp/invite", json={"from_user": "alice", "to_user": "bob"}).json()["invite_id"]
    s = SessionLocal()
    try:
        invite_row = s.get(PvpInviteTable, invite_id)
        invite_row.status = "active"
        invite_row.battle_id = "b1"
        s.add(BattleTable(battle_id="b1", state={}, finished=True, winner="A", mode="pvp", owner_a="alice", owner_b="bob"))
        s.commit()
    finally:
        s.close()
    response = client.post(f"/pvp/complete/{invite_id}", json={"username": "alice"})
    assert response.status_code == 200
    s = SessionLocal()
    try:
        alice = s.get(LeagueTable, "alice")
        bob = s.get(LeagueTable, "bob")
        invite_row = s.get(PvpInviteTable, invite_id)
        assert alice.wins == 1
        assert bob.losses == 1
        assert invite_row.status == "done"
    finally:
        s.close()


def test_league_is_sorted_by_wins_then_losses():
    client = TestClient(app)
    s = SessionLocal()
    try:
        s.add_all([
            LeagueTable(username="charlie", wins=3, losses=2),
            LeagueTable(username="alice", wins=5, losses=3),
            LeagueTable(username="bob", wins=5, losses=1),
        ])
        s.commit()
    finally:
        s.close()
    response = client.get("/league")
    assert response.status_code == 200
    body = response.json()
    assert [row["username"] for row in body] == ["bob", "alice", "charlie"]
