from __future__ import annotations
from sqlalchemy import Boolean, DateTime, JSON, String, Integer, func
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base


class UserTable(Base):
    __tablename__ = "users"
    username:      Mapped[str] = mapped_column(String(64), primary_key=True)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    created_at:    Mapped[str] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PartyTable(Base):
    __tablename__ = "parties"
    party_id:   Mapped[str]  = mapped_column(String(64), primary_key=True)
    owner:      Mapped[str]  = mapped_column(String(64), index=True, nullable=False)
    gold:       Mapped[int]  = mapped_column(Integer, default=0)
    inventory:  Mapped[dict] = mapped_column(JSON, default=dict)
    heroes:     Mapped[list] = mapped_column(JSON, default=list)
    is_saved:   Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[str]  = mapped_column(DateTime(timezone=True), server_default=func.now())


class BattleTable(Base):
    __tablename__ = "battles"
    battle_id:  Mapped[str]       = mapped_column(String(64), primary_key=True)
    state:      Mapped[dict]      = mapped_column(JSON, nullable=False)
    finished:   Mapped[bool]      = mapped_column(Boolean, default=False)
    winner:     Mapped[str | None] = mapped_column(String(8), nullable=True)
    mode:       Mapped[str]       = mapped_column(String(16), default="pve")
    owner_a:    Mapped[str | None] = mapped_column(String(64), nullable=True)
    owner_b:    Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[str]       = mapped_column(DateTime(timezone=True), server_default=func.now())


class PveCampaignTable(Base):
    __tablename__ = "pve_campaigns"
    campaign_id:       Mapped[str]       = mapped_column(String(64), primary_key=True)
    username:          Mapped[str]       = mapped_column(String(64), index=True, nullable=False)
    # party_id references the party owned by the Party Management Service
    party_id:          Mapped[str]       = mapped_column(String(64), nullable=False)
    status:            Mapped[str]       = mapped_column(String(16), default="active")
    current_room:      Mapped[int]       = mapped_column(Integer, default=0)
    current_room_type: Mapped[str | None] = mapped_column(String(16), nullable=True)
    last_inn_room:     Mapped[int]       = mapped_column(Integer, default=0)
    battle_id:         Mapped[str | None] = mapped_column(String(64), nullable=True)
    pending_enemies:   Mapped[list]      = mapped_column(JSON, default=list)
    score:             Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at:        Mapped[str]       = mapped_column(DateTime(timezone=True), server_default=func.now())


class PveScoreTable(Base):
    __tablename__ = "pve_scores"
    score_id:        Mapped[str] = mapped_column(String(64), primary_key=True)
    username:        Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    score:           Mapped[int] = mapped_column(Integer, default=0)
    rooms_completed: Mapped[int] = mapped_column(Integer, default=0)
    campaign_id:     Mapped[str] = mapped_column(String(64), nullable=False)
    created_at:      Mapped[str] = mapped_column(DateTime(timezone=True), server_default=func.now())
