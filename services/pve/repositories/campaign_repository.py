from __future__ import annotations
import uuid
from sqlalchemy.orm import Session
from shared.legends.tables import BattleTable, PveCampaignTable, PveScoreTable, UserTable


class CampaignRepository:
    """
    Repository pattern: all DB access for campaigns and scores lives here.
    Services and routers never import SQLAlchemy models directly.
    """

    def __init__(self, session: Session) -> None:
        self._s = session

    def user_exists(self, username: str) -> bool:
        return self._s.get(UserTable, username) is not None

    def get(self, campaign_id: str) -> PveCampaignTable | None:
        return self._s.get(PveCampaignTable, campaign_id)

    def list_active(self, username: str) -> list[PveCampaignTable]:
        return (
            self._s.query(PveCampaignTable)
            .filter(
                PveCampaignTable.username == username,
                PveCampaignTable.status == "active",
            )
            .order_by(PveCampaignTable.created_at.desc())
            .all()
        )

    def create(self, username: str, party_id: str) -> PveCampaignTable:
        row = PveCampaignTable(
            campaign_id=str(uuid.uuid4()),
            username=username,
            party_id=party_id,
            status="active",
            current_room=0,
            current_room_type=None,
            last_inn_room=0,
            pending_enemies=[],
        )
        self._s.add(row)
        self._s.flush()
        return row

    def save(self) -> None:
        self._s.commit()

    def get_battle(self, battle_id: str) -> BattleTable | None:
        return self._s.get(BattleTable, battle_id)

    def add_score(self, username: str, score: int,
                  rooms_completed: int, campaign_id: str) -> PveScoreTable:
        row = PveScoreTable(
            score_id=str(uuid.uuid4()),
            username=username,
            score=score,
            rooms_completed=rooms_completed,
            campaign_id=campaign_id,
        )
        self._s.add(row)
        return row

    def scores_for_user(self, username: str) -> list[PveScoreTable]:
        return (
            self._s.query(PveScoreTable)
            .filter(PveScoreTable.username == username)
            .order_by(PveScoreTable.score.desc())
            .all()
        )

    def top_scores(self, limit: int = 50) -> list[PveScoreTable]:
        return (
            self._s.query(PveScoreTable)
            .order_by(PveScoreTable.score.desc())
            .limit(limit)
            .all()
        )
