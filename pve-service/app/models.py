from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from enum import Enum



class HeroClass(str, Enum):
    ORDER = "order"
    CHAOS = "chaos"
    WARRIOR = "warrior"
    MAGE = "mage"


class RoomType(str, Enum):
    BATTLE = "battle"
    INN = "inn"


class BattleAction(str, Enum):
    ATTACK = "attack"
    DEFEND = "defend"
    WAIT = "wait"
    CAST = "cast"


class ItemName(str, Enum):
    BREAD = "bread"
    CHEESE = "cheese"
    STEAK = "steak"
    WATER = "water"
    JUICE = "juice"
    WINE = "wine"
    ELIXIR = "elixir"


class CampaignState(str, Enum):
    IN_PROGRESS = "in_progress"
    IN_BATTLE = "in_battle"
    AT_INN = "at_inn"
    COMPLETED = "completed"
    NOT_STARTED = "not_started"



class HeroStats(BaseModel):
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
    experience: int
    exp_to_next_level: int
    class_levels: Dict[str, int] = {}
    is_hybrid: bool = False
    hybrid_class: Optional[str] = None
    is_alive: bool = True


class EnemyUnit(BaseModel):
    enemy_id: str
    level: int
    attack: int
    defense: int
    hp: int
    max_hp: int
    shield: int = 0
    stunned: bool = False
    is_alive: bool = True


class InventoryItem(BaseModel):
    item_name: str
    quantity: int
    effect: str
    cost: int


class StartCampaignRequest(BaseModel):
    player_id: str
    hero_name: str
    hero_class: HeroClass


class StartCampaignResponse(BaseModel):
    success: bool
    message: str
    campaign_id: str
    hero: HeroStats
    room_number: int = 0
    gold: int


class CampaignStatusResponse(BaseModel):
    player_id: str
    campaign_id: str
    state: CampaignState
    room_number: int
    gold: int
    party: List[HeroStats]
    inventory: List[InventoryItem]
    items_bought: List[Dict[str, Any]] = []



class BattleResult(BaseModel):
    player_won: bool
    surviving_heroes: List[str]
    enemies_defeated: int
    exp_gained: int
    gold_gained: int
    exp_lost: int = 0
    gold_lost: int = 0


class InnData(BaseModel):
    heroes_revived: List[str]
    heroes_healed: List[Dict[str, Any]]
    mana_replenished: List[str]
    available_items: List[InventoryItem]
    available_heroes: List[HeroStats]


class BattleData(BaseModel):
    battle_id: str
    player_party: List[HeroStats]
    enemy_party: List[EnemyUnit]
    turn_order: List[str]
    current_turn: str


class NextRoomResponse(BaseModel):
    room_number: int
    room_type: RoomType
    battle_data: Optional[BattleData] = None
    inn_data: Optional[InnData] = None
    campaign_complete: bool = False
    final_score: Optional[int] = None



class BattleActionRequest(BaseModel):
    hero_id: str
    action: BattleAction
    target_id: Optional[str] = None


class ActionResult(BaseModel):
    action: str
    actor: str
    targets: List[str]
    damage_dealt: int = 0
    hp_changes: Dict[str, int] = {}
    mana_changes: Dict[str, int] = {}
    shield_changes: Dict[str, int] = {}
    status_effects: Dict[str, str] = {}
    battle_over: bool = False
    battle_result: Optional[BattleResult] = None
    next_turn: Optional[str] = None



class BuyItemRequest(BaseModel):
    item_name: ItemName
    quantity: int = 1


class BuyItemResponse(BaseModel):
    success: bool
    message: str
    item_bought: str
    quantity: int
    gold_spent: int
    gold_remaining: int
    inventory: List[InventoryItem]


class RecruitHeroRequest(BaseModel):
    hero_index: int


class RecruitHeroResponse(BaseModel):
    success: bool
    message: str
    recruited_hero: Optional[HeroStats] = None
    gold_spent: int = 0
    gold_remaining: int = 0
    party: List[HeroStats] = []



class LevelUpRequest(BaseModel):
    hero_id: str
    class_to_level: HeroClass


class LevelUpResponse(BaseModel):
    success: bool
    message: str
    hero: HeroStats
    new_level: int
    stats_gained: Dict[str, int]
    specialized: bool = False
    hybridized: bool = False



class ExitCampaignResponse(BaseModel):
    success: bool
    message: str
    saved_at_room: int


class ResumeCampaignResponse(BaseModel):
    success: bool
    message: str
    campaign_id: str
    state: CampaignState
    room_number: int
    party: List[HeroStats]
    gold: int
    inventory: List[InventoryItem]



class SavePartyRequest(BaseModel):
    party_name: str
    replace_party_index: Optional[int] = None


class SavePartyResponse(BaseModel):
    success: bool
    message: str
    saved_party_name: str
    total_saved_parties: int


class HallOfFameEntry(BaseModel):
    rank: int
    player_id: str
    score: int
    rooms_cleared: int


class HallOfFameResponse(BaseModel):
    entries: List[HallOfFameEntry]
