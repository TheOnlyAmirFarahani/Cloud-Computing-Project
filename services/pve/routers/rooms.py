from __future__ import annotations
from fastapi import APIRouter, Depends
from models import ErrorOut, NextRoomOut
from dependencies import get_campaign_service
from services.campaign_service import CampaignService

router = APIRouter(prefix="/pve", tags=["rooms"])


@router.post(
    "/campaign/{campaign_id}/next-room",
    response_model=NextRoomOut,
    responses={400: {"model": ErrorOut}, 404: {"model": ErrorOut},
               409: {"model": ErrorOut}, 502: {"model": ErrorOut}},
)
async def next_room(
    campaign_id: str,
    svc: CampaignService = Depends(get_campaign_service),
) -> NextRoomOut:
    result = await svc.enter_next_room(campaign_id)
    if result["type"] == "battle":
        return NextRoomOut(
            campaign_id=campaign_id,
            room_number=result["room"],
            room_type="battle",
            battle_id=result["battle_id"],
            enemies=result["enemies"],
        )
    return NextRoomOut(
        campaign_id=campaign_id,
        room_number=result["room"],
        room_type="inn",
        healing_log=result["healing_log"],
        available_items=result["available_items"],
        available_heroes=result["available_heroes"],
    )
