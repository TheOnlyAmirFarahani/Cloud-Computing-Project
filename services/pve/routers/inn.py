from __future__ import annotations
from fastapi import APIRouter, Depends
from models import ErrorOut, PurchaseIn, PurchaseOut, RecruitIn, RecruitOut
from dependencies import get_campaign_service
from services.campaign_service import CampaignService

router = APIRouter(prefix="/pve", tags=["inn"])


@router.post(
    "/campaign/{campaign_id}/inn/purchase",
    response_model=PurchaseOut,
    responses={400: {"model": ErrorOut}, 404: {"model": ErrorOut},
               409: {"model": ErrorOut}},
)
async def inn_purchase(
    campaign_id: str,
    payload: PurchaseIn,
    svc: CampaignService = Depends(get_campaign_service),
) -> PurchaseOut:
    """
    Buy and apply an item at the inn.
    Delegates gold deduction and item application to the Party Management Service.
    hero_id is required for all items except elixir (which targets all heroes).
    """
    result = await svc.inn_purchase(campaign_id, payload.item_id, payload.hero_id)
    return PurchaseOut(
        ok=True,
        gold_remaining=result.get("gold_remaining", 0),
        effect_description=result.get("effect_description", ""),
        heroes=result.get("heroes", []),
    )


@router.post(
    "/campaign/{campaign_id}/inn/recruit",
    response_model=RecruitOut,
    responses={400: {"model": ErrorOut}, 404: {"model": ErrorOut},
               409: {"model": ErrorOut}},
)
async def inn_recruit(
    campaign_id: str,
    payload: RecruitIn,
    svc: CampaignService = Depends(get_campaign_service),
) -> RecruitOut:
    """
    Recruit a hero from the inn (rooms 1-10 only).
    Hero level is random (1-4). Cost = 200g × level (level 1 is free).
    Delegates hero creation to the Party Management Service.
    """
    result = await svc.inn_recruit(campaign_id, payload.hero_class)
    return RecruitOut(
        ok=True,
        gold_remaining=result.get("gold_remaining", 0),
        heroes=result.get("heroes", []),
    )
