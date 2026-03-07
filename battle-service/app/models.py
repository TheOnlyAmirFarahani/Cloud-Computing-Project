"""
Data models for the Battle System microservice.
"""

from pydantic import BaseModel
from typing import List, Optional, Dict


class Hero(BaseModel):
    hero_id: str
    name: str
    hero_class: str
    level: int
    attack: int
    defense: int
    hp: int
    max_hp: int
    mana: int
    max_mana: int
    shield: int = 0
    stunned: bool = False
    is_alive: bool = True


class Enemy(BaseModel):
    enemy_id: str
    level: int
    attack: int
    defense: int
    hp: int
    max_hp: int
    shield: int = 0
    stunned: bool = False
    is_alive: bool = True


class StartBattleRequest(BaseModel):
    battle_id: Optional[str] = None
    player_party: List[dict]
    enemy_party: List[dict]


class BattleActionRequest(BaseModel):
    unit_id: str
    action: str
    target_id: Optional[str] = None
    ability: Optional[str] = None


class BattleResult(BaseModel):
    player_won: bool
    surviving_heroes: List[str]
    enemies_defeated: int
    exp_gained: int
    gold_gained: int
    gold_lost: int = 0


class BattleStateResponse(BaseModel):
    battle_id: str
    player_party: List[dict]
    enemy_party: List[dict]
    turn_order: List[str]
    current_turn: str
    is_finished: bool
    result: Optional[dict] = None


class BattleActionResponse(BaseModel):
    log: str
    hp_changes: Dict[str, int]
    mana_changes: Dict[str, int]
    status_effects: Dict[str, str]
    battle_over: bool
    result: Optional[dict] = None
    next_turn: Optional[str]
    player_party: List[dict]
    enemy_party: List[dict]
