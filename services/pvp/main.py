from __future__ import annotations

import os
import uuid
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from shared.legends.db import SessionLocal, init_db
from shared.legends.tables import BattleTable, LeagueTable, PartyTable, PvpInviteTable, UserTable

BATTLE_URL = os.environ.get("BATTLE_URL", "http://localhost:8003")

app = FastAPI(
    title="PvP Service",
    version="2.0.0",
    description="PvP invitation, accept flow, battle launch, and league standings for Legends of Sword and Wand.",
)


class ErrorOut(BaseModel):
    detail: str


class InviteIn(BaseModel):
    from_user: str = Field(..., min_length=1, max_length=64)
    to_user: str = Field(..., min_length=1, max_length=64)


class InviteOut(BaseModel):
    invite_id: str
    status: str


class InviteListRow(BaseModel):
    invite_id: str
    from_user: str
    status: str


class AcceptIn(BaseModel):
    to_user: str = Field(..., min_length=1, max_length=64)
    party_a_id: str = Field(..., min_length=1, max_length=64)
    party_b_id: str = Field(..., min_length=1, max_length=64)


class AcceptOut(BaseModel):
    invite_id: str
    battle_id: str
    status: str


class CompleteIn(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)


class CompleteOut(BaseModel):
    ok: bool
    winner: str
    loser: str


class LeagueRowOut(BaseModel):
    username: str
    wins: int
    losses: int


class HealthOut(BaseModel):
    ok: bool
    service: str


def db() -> Session:
    return SessionLocal()


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/health", response_model=HealthOut)
def health() -> HealthOut:
    return HealthOut(ok=True, service="pvp")


@app.post("/pvp/invite", response_model=InviteOut, responses={400: {"model": ErrorOut}, 404: {"model": ErrorOut}, 409: {"model": ErrorOut}})
def invite(payload: InviteIn) -> InviteOut:
    if payload.from_user == payload.to_user:
        raise HTTPException(status_code=400, detail="You cannot invite yourself")

    s = db()
    try:
        inviter = s.get(UserTable, payload.from_user)
        invitee = s.get(UserTable, payload.to_user)
        if inviter is None:
            raise HTTPException(status_code=404, detail="Inviter not found")
        if invitee is None:
            raise HTTPException(status_code=404, detail="Invited user not found")

        inviter_saved_count = s.query(PartyTable).filter(PartyTable.owner == payload.from_user, PartyTable.is_saved == True).count()
        invitee_saved_count = s.query(PartyTable).filter(PartyTable.owner == payload.to_user, PartyTable.is_saved == True).count()
        if inviter_saved_count < 1 or invitee_saved_count < 1:
            raise HTTPException(status_code=400, detail="Both players must have at least one saved party")

        existing = s.query(PvpInviteTable).filter(
            PvpInviteTable.from_user == payload.from_user,
            PvpInviteTable.to_user == payload.to_user,
            PvpInviteTable.status == "pending",
        ).first()
        if existing is not None:
            raise HTTPException(status_code=409, detail="A pending invite already exists for these users")

        invite_id = str(uuid.uuid4())
        row = PvpInviteTable(
            invite_id=invite_id,
            from_user=payload.from_user,
            to_user=payload.to_user,
            status="pending",
        )
        s.add(row)
        s.commit()
        return InviteOut(invite_id=invite_id, status="pending")
    finally:
        s.close()


@app.get("/pvp/invites/{username}", response_model=list[InviteListRow])
def list_invites(username: str) -> list[InviteListRow]:
    s = db()
    try:
        rows = (
            s.query(PvpInviteTable)
            .filter(PvpInviteTable.to_user == username, PvpInviteTable.status == "pending")
            .order_by(PvpInviteTable.created_at.desc())
            .all()
        )
        return [InviteListRow(invite_id=r.invite_id, from_user=r.from_user, status=r.status) for r in rows]
    finally:
        s.close()


async def _start_remote_battle(pa: PartyTable, pb: PartyTable) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            f"{BATTLE_URL}/battles/start",
            json={
                "team_a": pa.heroes,
                "team_b": pb.heroes,
                "mode": "pvp",
                "owner_a": pa.owner,
                "owner_b": pb.owner,
            },
        )
        if response.status_code >= 400:
            try:
                detail = response.json().get("detail", response.text)
            except Exception:
                detail = response.text
            raise HTTPException(status_code=502, detail=f"Battle service error: {detail}")
        return response.json()


@app.post("/pvp/accept/{invite_id}", response_model=AcceptOut, responses={400: {"model": ErrorOut}, 403: {"model": ErrorOut}, 404: {"model": ErrorOut}, 409: {"model": ErrorOut}, 502: {"model": ErrorOut}})
async def accept(invite_id: str, payload: AcceptIn) -> AcceptOut:
    s = db()
    try:
        invite_row = s.get(PvpInviteTable, invite_id)
        if invite_row is None:
            raise HTTPException(status_code=404, detail="Invite not found")
        if invite_row.status != "pending":
            raise HTTPException(status_code=409, detail="Invite is no longer pending")
        if invite_row.to_user != payload.to_user:
            raise HTTPException(status_code=403, detail="Only the invited user can accept this invite")

        party_a = s.get(PartyTable, payload.party_a_id)
        party_b = s.get(PartyTable, payload.party_b_id)
        if party_a is None or party_b is None:
            raise HTTPException(status_code=404, detail="Party not found")
        if not party_a.is_saved or not party_b.is_saved:
            raise HTTPException(status_code=400, detail="Both parties must be saved")
        if party_a.owner != invite_row.from_user or party_b.owner != invite_row.to_user:
            raise HTTPException(status_code=400, detail="Party ownership mismatch")

        battle_data = await _start_remote_battle(party_a, party_b)
        battle_id = battle_data.get("battle_id")
        if not battle_id:
            raise HTTPException(status_code=502, detail="Battle service did not return a battle_id")

        invite_row.status = "active"
        invite_row.battle_id = battle_id
        s.commit()
        return AcceptOut(invite_id=invite_id, battle_id=battle_id, status="active")
    finally:
        s.close()


@app.post("/pvp/complete/{invite_id}", response_model=CompleteOut, responses={400: {"model": ErrorOut}, 403: {"model": ErrorOut}, 404: {"model": ErrorOut}, 409: {"model": ErrorOut}})
def complete(invite_id: str, payload: CompleteIn) -> CompleteOut:
    s = db()
    try:
        invite_row = s.get(PvpInviteTable, invite_id)
        if invite_row is None:
            raise HTTPException(status_code=404, detail="Invite not found")
        if invite_row.status != "active":
            raise HTTPException(status_code=409, detail="Invite is not active")
        if payload.username not in {invite_row.from_user, invite_row.to_user}:
            raise HTTPException(status_code=403, detail="Only a participant can complete this invite")
        if not invite_row.battle_id:
            raise HTTPException(status_code=400, detail="Invite has no linked battle")

        battle_row = s.get(BattleTable, invite_row.battle_id)
        if battle_row is None:
            raise HTTPException(status_code=404, detail="Battle not found")
        if not battle_row.finished:
            raise HTTPException(status_code=400, detail="Battle not finished")
        if battle_row.winner not in {"A", "B"}:
            raise HTTPException(status_code=400, detail="Battle winner is invalid")

        winner_user = invite_row.from_user if battle_row.winner == "A" else invite_row.to_user
        loser_user = invite_row.to_user if battle_row.winner == "A" else invite_row.from_user

        winner_row = s.get(LeagueTable, winner_user)
        loser_row = s.get(LeagueTable, loser_user)
        if winner_row is None:
            winner_row = LeagueTable(username=winner_user, wins=0, losses=0)
            s.add(winner_row)
        if loser_row is None:
            loser_row = LeagueTable(username=loser_user, wins=0, losses=0)
            s.add(loser_row)

        winner_row.wins += 1
        loser_row.losses += 1
        invite_row.status = "done"
        s.commit()
        return CompleteOut(ok=True, winner=winner_user, loser=loser_user)
    finally:
        s.close()


@app.get("/league", response_model=list[LeagueRowOut])
def league() -> list[LeagueRowOut]:
    s = db()
    try:
        rows = s.execute(
            select(LeagueTable).order_by(LeagueTable.wins.desc(), LeagueTable.losses.asc(), LeagueTable.username.asc())
        ).scalars().all()
        return [LeagueRowOut(username=r.username, wins=r.wins, losses=r.losses) for r in rows]
    finally:
        s.close()
