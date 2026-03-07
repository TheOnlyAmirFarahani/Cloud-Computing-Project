from __future__ import annotations
from fastapi import APIRouter, Depends
from models import BattleCompleteOut, ErrorOut, LevelUpIn, LevelUpOut
from dependencies import get_campaign_service
from services.campaign_service import CampaignService

router = APIRouter(prefix="/pve", tags=["battle"])


@router.post(
    "/campaign/{campaign_id}/battle/complete",
    response_model=BattleCompleteOut,
    responses={400: {"model": ErrorOut}, 404: {"model": ErrorOut},
               409: {"model": ErrorOut}},
)
async def battle_complete(
    campaign_id: str,
    svc: CampaignService = Depends(get_campaign_service),
) -> BattleCompleteOut:
    result = await svc.complete_battle(campaign_id)
    return BattleCompleteOut(**result)


@router.post(
    "/campaign/{campaign_id}/hero/{hero_id}/levelup",
    response_model=LevelUpOut,
    responses={400: {"model": ErrorOut}, 404: {"model": ErrorOut},
               409: {"model": ErrorOut}},
)
async def levelup(
    campaign_id: str,
    hero_id: str,
    payload: LevelUpIn,
    svc: CampaignService = Depends(get_campaign_service),
) -> LevelUpOut:
    """
    Level up a hero by choosing which class to advance.
    Delegates entirely to the Party Management Service, which owns all
    class/specialisation/hybrid stat logic.
    Can be called repeatedly while pending_levelup is True.
    """
    result = await svc.levelup(campaign_id, hero_id, payload.chosen_class)
    return LevelUpOut(ok=result["ok"], hero=result["hero"], level=result["level"])
