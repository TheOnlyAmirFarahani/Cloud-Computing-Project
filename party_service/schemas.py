from pydantic import BaseModel
from typing import List, Optional


# USER


class UserCreate(BaseModel):
    username: str
    password: str


class UserResponse(BaseModel):
    id: int
    username: str

    class Config:
        orm_mode = True


# PARTY


class PartyCreate(BaseModel):
    name: str
    user_id: int


class PartyResponse(BaseModel):
    id: int
    name: str
    gold: int
    user_id: int

    class Config:
        orm_mode = True


# CLASS LEVEL


class HeroClassLevelCreate(BaseModel):
    hero_id: int
    class_name: str


class HeroClassLevelResponse(BaseModel):
    id: int
    hero_id: int
    class_name: str
    level: int

    class Config:
        orm_mode = True


# HERO


class HeroCreate(BaseModel):
    name: str
    party_id: int


class HeroResponse(BaseModel):
    id: int
    name: str
    level: int
    experience: int
    attack: int
    defense: int
    hp: int
    max_hp: int
    mana: int
    max_mana: int
    hybrid_class: Optional[str] = None
    is_alive: bool
    party_id: int
    class_levels: List[HeroClassLevelResponse] = []

    class Config:
        orm_mode = True


# ITEMS


class ItemCreate(BaseModel):
    name: str
    cost: int
    hp_effect: int = 0
    mana_effect: int = 0
    revive: bool = False


class ItemResponse(BaseModel):
    id: int
    name: str
    cost: int
    hp_effect: int
    mana_effect: int
    revive: bool

    class Config:
        orm_mode = True


# INVENTORY


class InventoryCreate(BaseModel):
    party_id: int
    item_id: int
    quantity: int


class InventoryResponse(BaseModel):
    id: int
    party_id: int
    item_id: int
    quantity: int

    class Config:
        orm_mode = True
