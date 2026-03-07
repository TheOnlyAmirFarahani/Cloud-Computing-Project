from __future__ import annotations
from pydantic import BaseModel, Field


class ErrorOut(BaseModel):
    detail: str

class HealthOut(BaseModel):
    ok: bool
    service: str

class StartIn(BaseModel):
    username:   str = Field(..., min_length=1, max_length=64)
    hero_class: str = Field(..., pattern="^(order|chaos|warrior|mage)$")

class CampaignOut(BaseModel):
    campaign_id:       str
    username:          str
    party_id:          str
    status:            str
    current_room:      int
    current_room_type: str | None
    score:             int | None

class NextRoomOut(BaseModel):
    campaign_id:      str
    room_number:      int
    room_type:        str
    # battle
    battle_id:        str | None = None
    enemies:          list | None = None
    # inn
    healing_log:      list | None = None
    available_items:  list | None = None
    available_heroes: list | None = None

class BattleCompleteOut(BaseModel):
    ok:                 bool
    outcome:            str           # "victory" | "defeat"
    xp_gained:          int
    gold_gained:        int
    gold_lost:          int
    pending_levelups:   list[str]     # hero names ready to level up
    campaign_completed: bool
    score:              int | None

class LevelUpIn(BaseModel):
    chosen_class: str = Field(..., pattern="^(order|chaos|warrior|mage)$")

class LevelUpOut(BaseModel):
    ok:    bool
    hero:  dict
    level: int

class PurchaseIn(BaseModel):
    item_id: str
    hero_id: str | None = None    # required for hero-targeted items

class PurchaseOut(BaseModel):
    ok:                 bool
    gold_remaining:     int
    effect_description: str
    heroes:             list

class RecruitIn(BaseModel):
    hero_class: str = Field(..., pattern="^(order|chaos|warrior|mage)$")

class RecruitOut(BaseModel):
    ok:             bool
    gold_remaining: int
    heroes:         list

class ExitOut(BaseModel):
    ok:           bool
    campaign_id:  str
    current_room: int

class SavePartyIn(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)

class SavePartyOut(BaseModel):
    ok:       bool
    party_id: str

class ScoreRowOut(BaseModel):
    username:        str
    score:           int
    rooms_completed: int
    campaign_id:     str
