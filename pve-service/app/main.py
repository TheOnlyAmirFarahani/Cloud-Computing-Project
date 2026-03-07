from fastapi import FastAPI, HTTPException
from app.models import (
    StartCampaignRequest, StartCampaignResponse,
    NextRoomResponse,
    BuyItemRequest, BuyItemResponse,
    RecruitHeroRequest, RecruitHeroResponse,
    SavePartyRequest, SavePartyResponse,
    ExitCampaignResponse,
    ResumeCampaignResponse,
    HallOfFameResponse,
    CampaignStatusResponse,
    LevelUpRequest, LevelUpResponse
)
from app.campaign_service import CampaignService
from app.database import db

app = FastAPI(
    title="PvE Microservice",
    description="Handles the PvE campaign for Legends of Sword and Wand",
    version="1.0.0"
)

campaign_service = CampaignService(db)


@app.get("/")
def root():
    return {"message": "PvE Microservice is running", "status": "ok"}


@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "pve"}


@app.post("/pve/start", response_model=StartCampaignResponse)
def start_campaign(request: StartCampaignRequest):
    return campaign_service.start_campaign(request)


@app.get("/pve/status/{player_id}", response_model=CampaignStatusResponse)
def get_campaign_status(player_id: str):
    return campaign_service.get_campaign_status(player_id)


@app.post("/pve/next-room/{player_id}", response_model=NextRoomResponse)
def next_room(player_id: str):
    return campaign_service.next_room(player_id)


@app.post("/pve/battle/action/{player_id}")
def battle_action(player_id: str, request: dict):
    return campaign_service.execute_battle_action(player_id, request)


@app.post("/pve/inn/buy/{player_id}", response_model=BuyItemResponse)
def buy_item(player_id: str, request: BuyItemRequest):
    return campaign_service.buy_item(player_id, request)


@app.post("/pve/inn/recruit/{player_id}", response_model=RecruitHeroResponse)
def recruit_hero(player_id: str, request: RecruitHeroRequest):
    return campaign_service.recruit_hero(player_id, request)


@app.post("/pve/hero/levelup/{player_id}", response_model=LevelUpResponse)
def level_up_hero(player_id: str, request: LevelUpRequest):
    return campaign_service.level_up_hero(player_id, request)


@app.post("/pve/use-item/{player_id}")
def use_item(player_id: str, request: dict):
    return campaign_service.use_item(player_id, request)


@app.post("/pve/exit/{player_id}", response_model=ExitCampaignResponse)
def exit_campaign(player_id: str):
    return campaign_service.exit_campaign(player_id)


@app.post("/pve/resume/{player_id}", response_model=ResumeCampaignResponse)
def resume_campaign(player_id: str):
    return campaign_service.resume_campaign(player_id)


@app.post("/pve/save-party/{player_id}", response_model=SavePartyResponse)
def save_party(player_id: str, request: SavePartyRequest):
    return campaign_service.save_party(player_id, request)


@app.get("/pve/hall-of-fame", response_model=HallOfFameResponse)
def hall_of_fame():
    return campaign_service.get_hall_of_fame()


@app.get("/pve/score/{player_id}")
def get_player_score(player_id: str):
    return campaign_service.get_player_score(player_id)
