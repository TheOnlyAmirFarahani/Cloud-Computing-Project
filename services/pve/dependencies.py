from __future__ import annotations
from fastapi import Depends
from sqlalchemy.orm import Session

from clients.battle_client import BattleClient
from clients.party_client import PartyClient
from config import BATTLE_URL, PARTY_URL
from repositories.campaign_repository import CampaignRepository
from services.campaign_service import CampaignService
from shared.legends.db import SessionLocal


def get_db():
    s = SessionLocal()
    try:
        yield s
    finally:
        s.close()


def get_campaign_service(db: Session = Depends(get_db)) -> CampaignService:
    return CampaignService(
        repo=CampaignRepository(db),
        party_client=PartyClient(PARTY_URL),
        battle_client=BattleClient(BATTLE_URL),
    )
