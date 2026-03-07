from __future__ import annotations
from fastapi import APIRouter, Depends
from models import ScoreRowOut
from dependencies import get_campaign_service
from services.campaign_service import CampaignService

router = APIRouter(prefix="/pve", tags=["scores"])


def _to_out(row) -> ScoreRowOut:
    return ScoreRowOut(
        username=row.username,
        score=row.score,
        rooms_completed=row.rooms_completed,
        campaign_id=row.campaign_id,
    )


@router.get("/scores/{username}", response_model=list[ScoreRowOut])
def get_scores(
    username: str,
    svc: CampaignService = Depends(get_campaign_service),
) -> list[ScoreRowOut]:
    return [_to_out(r) for r in svc._repo.scores_for_user(username)]


@router.get("/leaderboard", response_model=list[ScoreRowOut])
def leaderboard(
    svc: CampaignService = Depends(get_campaign_service),
) -> list[ScoreRowOut]:
    return [_to_out(r) for r in svc._repo.top_scores()]
