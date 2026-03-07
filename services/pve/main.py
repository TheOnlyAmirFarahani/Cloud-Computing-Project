from fastapi import FastAPI
from shared.legends.db import init_db
from models import HealthOut
from routers import campaigns, rooms, battle, inn, scores

app = FastAPI(
    title="PvE Service",
    version="3.0.0",
    description="PvE campaign management for Legends of Sword and Wand.",
)

app.include_router(campaigns.router)
app.include_router(rooms.router)
app.include_router(battle.router)
app.include_router(inn.router)
app.include_router(scores.router)


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/health", response_model=HealthOut)
def health() -> HealthOut:
    return HealthOut(ok=True, service="pve")
