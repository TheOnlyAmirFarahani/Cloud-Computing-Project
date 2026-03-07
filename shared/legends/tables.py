from __future__ import annotations

from sqlalchemy import Boolean, DateTime, ForeignKey, JSON, String, Integer, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base


class UserTable(Base):
    __tablename__ = "users"
    username: Mapped[str] = mapped_column(String(64), primary_key=True)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    created_at: Mapped[str] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PartyTable(Base):
    __tablename__ = "parties"
    party_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    gold: Mapped[int] = mapped_column(Integer, default=0)
    inventory: Mapped[dict] = mapped_column(JSON, default=dict)
    heroes: Mapped[list] = mapped_column(JSON, default=list)
    is_saved: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[str] = mapped_column(DateTime(timezone=True), server_default=func.now())


class BattleTable(Base):
    __tablename__ = "battles"
    battle_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    state: Mapped[dict] = mapped_column(JSON, nullable=False)
    finished: Mapped[bool] = mapped_column(Boolean, default=False)
    winner: Mapped[str | None] = mapped_column(String(8), nullable=True)
    mode: Mapped[str] = mapped_column(String(16), default="pvp")
    owner_a: Mapped[str | None] = mapped_column(String(64), nullable=True)
    owner_b: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[str] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PvpInviteTable(Base):
    __tablename__ = "pvp_invites"
    invite_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    from_user: Mapped[str] = mapped_column(String(64), nullable=False)
    to_user: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    battle_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[str] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (
        UniqueConstraint("from_user", "to_user", "status", name="uniq_pending_pvp_pair"),
    )


class LeagueTable(Base):
    __tablename__ = "league"
    username: Mapped[str] = mapped_column(String(64), primary_key=True)
    wins: Mapped[int] = mapped_column(Integer, default=0)
    losses: Mapped[int] = mapped_column(Integer, default=0)
