from __future__ import annotations
from fastapi import APIRouter, Depends
from models import CampaignOut, ErrorOut, ExitOut, SavePartyIn, SavePartyOut, StartIn
from dependencies import get_campaign_service
from services.campaign_service import CampaignService

router = APIRouter(prefix="/pve", tags=["campaigns"])


def _to_out(row) -> CampaignOut:
    return CampaignOut(
        campaign_id=row.campaign_id,
        username=row.username,
        party_id=row.party_id,
        status=row.status,
        current_room=row.current_room,
        current_room_type=row.current_room_type,
        score=row.score,
    )


@router.post("/start", response_model=CampaignOut,
             responses={404: {"model": ErrorOut}})
async def start_campaign(
    payload: StartIn,
    svc: CampaignService = Depends(get_campaign_service),
) -> CampaignOut:
    row = await svc.start_campaign(payload.username, payload.hero_class)
    return _to_out(row)


@router.get("/campaign/{campaign_id}", response_model=CampaignOut,
            responses={404: {"model": ErrorOut}})
def get_campaign(
    campaign_id: str,
    svc: CampaignService = Depends(get_campaign_service),
) -> CampaignOut:
    return _to_out(svc.get_campaign(campaign_id))


@router.get("/campaigns/{username}", response_model=list[CampaignOut])
def list_campaigns(
    username: str,
    svc: CampaignService = Depends(get_campaign_service),
) -> list[CampaignOut]:
    return [_to_out(r) for r in svc.list_campaigns(username)]


@router.post("/campaign/{campaign_id}/exit", response_model=ExitOut,
             responses={404: {"model": ErrorOut}, 409: {"model": ErrorOut}})
def exit_campaign(
    campaign_id: str,
    svc: CampaignService = Depends(get_campaign_service),
) -> ExitOut:
    row = svc.exit_campaign(campaign_id)
    return ExitOut(ok=True, campaign_id=row.campaign_id, current_room=row.current_room)


@router.post("/campaign/{campaign_id}/save-party", response_model=SavePartyOut,
             responses={403: {"model": ErrorOut}, 404: {"model": ErrorOut},
                        409: {"model": ErrorOut}})
async def save_party(
    campaign_id: str,
    payload: SavePartyIn,
    svc: CampaignService = Depends(get_campaign_service),
) -> SavePartyOut:
    result = await svc.save_party(campaign_id, payload.username)
    return SavePartyOut(ok=True, party_id=result["party_id"])
