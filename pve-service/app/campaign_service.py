import uuid
import random
from typing import Optional
from fastapi import HTTPException

from app.database import InMemoryDatabase
from app.models import (
    StartCampaignRequest, StartCampaignResponse,
    CampaignStatusResponse, NextRoomResponse,
    BuyItemRequest, BuyItemResponse,
    RecruitHeroRequest, RecruitHeroResponse,
    LevelUpRequest, LevelUpResponse,
    ExitCampaignResponse, ResumeCampaignResponse,
    SavePartyRequest, SavePartyResponse,
    HallOfFameResponse, HallOfFameEntry,
    HeroStats, EnemyUnit, BattleData, InnData, BattleResult,
    InventoryItem, CampaignState, RoomType
)
from app.game_logic import (
    create_hero, apply_level_up, generate_enemy_party, generate_inn_heroes,
    calculate_damage, apply_damage_to_unit, get_turn_order,
    calculate_room_encounter, calculate_final_score,
    apply_special_ability, INN_ITEMS, exp_per_enemy, gold_per_enemy,
    MAX_PARTY_SIZE
)


class CampaignService:
    
    def __init__(self, db: InMemoryDatabase):
        self.db = db

    
    def _get_active_campaign(self, player_id: str) -> dict:
        campaign_id = self.db.get_player_campaign_id(player_id)
        if not campaign_id:
            raise HTTPException(status_code=404, detail="No active campaign found for this player.")
        campaign = self.db.get_campaign(campaign_id)
        if not campaign:
            raise HTTPException(status_code=404, detail="Campaign data not found.")
        return campaign

    def _save_campaign(self, campaign: dict) -> None:
        self.db.save_campaign(campaign["campaign_id"], campaign)

    def _hero_to_model(self, h: dict) -> HeroStats:
        return HeroStats(**h)

    def _inventory_to_model(self, inv: dict) -> list:
        return [
            InventoryItem(
                item_name=name,
                quantity=data["quantity"],
                effect=INN_ITEMS.get(name, {}).get("effect", ""),
                cost=INN_ITEMS.get(name, {}).get("cost", 0)
            )
            for name, data in inv.items()
            if data["quantity"] > 0
        ]

    def _cumulative_level(self, party: list) -> int:
        return sum(h["level"] for h in party)


    def start_campaign(self, request: StartCampaignRequest) -> StartCampaignResponse:
        existing = self.db.get_player_campaign_id(request.player_id)
        if existing:
            raise HTTPException(
                status_code=400,
                detail="Player already has an active campaign. Resume or exit it first."
            )

        campaign_id = str(uuid.uuid4())
        hero_id = str(uuid.uuid4())
        hero = create_hero(hero_id, request.hero_name, request.hero_class.value)

        campaign = {
            "campaign_id": campaign_id,
            "player_id": request.player_id,
            "state": CampaignState.IN_PROGRESS.value,
            "room_number": 0,
            "gold": 0,
            "party": [hero],
            "inventory": {},
            "items_bought": [],
            "current_battle": None,
            "current_inn": None,
        }

        self.db.save_campaign(campaign_id, campaign)
        self.db.set_player_campaign(request.player_id, campaign_id)

        return StartCampaignResponse(
            success=True,
            message=f"Campaign started! Your hero {request.hero_name} begins their journey.",
            campaign_id=campaign_id,
            hero=self._hero_to_model(hero),
            room_number=0,
            gold=0
        )


    def get_campaign_status(self, player_id: str) -> CampaignStatusResponse:
        campaign = self._get_active_campaign(player_id)
        return CampaignStatusResponse(
            player_id=player_id,
            campaign_id=campaign["campaign_id"],
            state=CampaignState(campaign["state"]),
            room_number=campaign["room_number"],
            gold=campaign["gold"],
            party=[self._hero_to_model(h) for h in campaign["party"]],
            inventory=self._inventory_to_model(campaign["inventory"]),
            items_bought=campaign.get("items_bought", [])
        )


    def next_room(self, player_id: str) -> NextRoomResponse:
        campaign = self._get_active_campaign(player_id)

        if campaign["state"] == CampaignState.IN_BATTLE.value:
            raise HTTPException(status_code=400, detail="Cannot advance room: still in battle.")

        campaign["room_number"] += 1
        room_number = campaign["room_number"]

        if room_number > 30:
            score = calculate_final_score(
                campaign["party"], campaign["gold"], campaign.get("items_bought", [])
            )
            self.db.add_score(player_id, score, 30)
            campaign["state"] = CampaignState.COMPLETED.value
            self._save_campaign(campaign)
            return NextRoomResponse(
                room_number=room_number,
                room_type=RoomType.INN,
                campaign_complete=True,
                final_score=score
            )

        cum_level = self._cumulative_level(campaign["party"])
        room_type = calculate_room_encounter(cum_level)

        if room_type == "battle":
            enemies = generate_enemy_party(cum_level)
            battle_id = str(uuid.uuid4())

            turn_order = get_turn_order(campaign["party"], enemies)

            battle_state = {
                "battle_id": battle_id,
                "enemies": enemies,
                "turn_order": turn_order,
                "current_turn_index": 0,
                "wait_queue": [],
                "result": None,
            }
            campaign["current_battle"] = battle_state
            campaign["state"] = CampaignState.IN_BATTLE.value
            campaign["current_inn"] = None
            self._save_campaign(campaign)

            return NextRoomResponse(
                room_number=room_number,
                room_type=RoomType.BATTLE,
                battle_data=BattleData(
                    battle_id=battle_id,
                    player_party=[self._hero_to_model(h) for h in campaign["party"]],
                    enemy_party=[EnemyUnit(**e) for e in enemies],
                    turn_order=turn_order,
                    current_turn=turn_order[0] if turn_order else ""
                )
            )

        else:
            inn_heroes = generate_inn_heroes(room_number)
            revived = []
            healed = []
            mana_replenished = []

            for hero in campaign["party"]:
                if not hero["is_alive"]:
                    hero["is_alive"] = True
                    hero["hp"] = hero["max_hp"]
                    revived.append(hero["hero_id"])
                else:
                    old_hp = hero["hp"]
                    hero["hp"] = hero["max_hp"]
                    healed.append({"hero_id": hero["hero_id"], "hp_restored": hero["max_hp"] - old_hp})

                hero["mana"] = hero["max_mana"]
                mana_replenished.append(hero["hero_id"])

            available_items = [
                InventoryItem(
                    item_name=name,
                    quantity=99,
                    effect=INN_ITEMS[name]["effect"],
                    cost=INN_ITEMS[name]["cost"]
                )
                for name in INN_ITEMS
            ]

            inn_state = {
                "available_heroes": inn_heroes,
                "available_items": [item.model_dump() for item in available_items]
            }
            campaign["current_inn"] = inn_state
            campaign["state"] = CampaignState.AT_INN.value
            campaign["current_battle"] = None
            self._save_campaign(campaign)

            return NextRoomResponse(
                room_number=room_number,
                room_type=RoomType.INN,
                inn_data=InnData(
                    heroes_revived=revived,
                    heroes_healed=healed,
                    mana_replenished=mana_replenished,
                    available_items=available_items,
                    available_heroes=[self._hero_to_model(h) for h in inn_heroes]
                )
            )


    def execute_battle_action(self, player_id: str, request: dict) -> dict:
        campaign = self._get_active_campaign(player_id)

        if campaign["state"] != CampaignState.IN_BATTLE.value:
            raise HTTPException(status_code=400, detail="Not currently in a battle.")

        battle = campaign["current_battle"]
        party = campaign["party"]
        enemies = battle["enemies"]

        action = request.get("action")
        hero_id = request.get("hero_id")
        target_id = request.get("target_id")

        hero = next((h for h in party if h["hero_id"] == hero_id), None)
        if not hero:
            raise HTTPException(status_code=400, detail="Hero not found.")

        if hero.get("stunned"):
            hero["stunned"] = False
            self._save_campaign(campaign)
            return {"message": f"{hero['name']} is stunned and skips their turn.", "stunned": True}

        hp_changes = {}
        mana_changes = {}
        status_effects = {}
        log = ""

        if action == "attack":
            target = next((e for e in enemies if e["enemy_id"] == target_id and e["is_alive"]), None)
            if not target:
                raise HTTPException(status_code=400, detail="Invalid target.")
            dmg = calculate_damage(hero["attack"], target["defense"])
            target, _ = apply_damage_to_unit(target, dmg)
            hp_changes[target_id] = -dmg
            log = f"{hero['name']} attacked {target_id} for {dmg} damage."

        elif action == "defend":
            hero["hp"] = min(hero["max_hp"], hero["hp"] + 10)
            hero["mana"] = min(hero["max_mana"], hero["mana"] + 5)
            hp_changes[hero_id] = 10
            mana_changes[hero_id] = 5
            log = f"{hero['name']} defends: +10 HP, +5 mana."

        elif action == "wait":
            battle["wait_queue"].append(hero_id)
            log = f"{hero['name']} waits."

        elif action == "cast":
            ability = request.get("ability")
            if not ability:
                raise HTTPException(status_code=400, detail="Ability name required for cast action.")
            mana_cost_map = {"protect": 25, "heal": 35, "fireball": 30,
                             "chain_lightning": 40, "berserker_attack": 60, "replenish": 80}
            cost = mana_cost_map.get(ability, 0)
            if hero["mana"] < cost:
                raise HTTPException(status_code=400, detail="Not enough mana.")

            party, enemies, hp_changes, mana_changes, status_effects, log = apply_special_ability(
                hero, ability, target_id, party, enemies
            )

        campaign["party"] = party
        battle["enemies"] = enemies

        alive_enemies = [e for e in enemies if e.get("is_alive", True)]
        alive_heroes = [h for h in party if h.get("is_alive", True)]

        battle_over = False
        player_won = False

        if not alive_enemies:
            battle_over = True
            player_won = True
        elif not alive_heroes:
            battle_over = True
            player_won = False

        result = None
        if battle_over:
            if player_won:
                total_exp = sum(exp_per_enemy(e["level"]) for e in battle["enemies"])
                total_gold = sum(gold_per_enemy(e["level"]) for e in battle["enemies"])
                surviving = [h["hero_id"] for h in alive_heroes]
                exp_each = total_exp // max(1, len(surviving))
                for hero_data in party:
                    if hero_data["hero_id"] in surviving:
                        hero_data["experience"] = hero_data.get("experience", 0) + exp_each
                campaign["gold"] += total_gold
                result = {
                    "player_won": True,
                    "surviving_heroes": surviving,
                    "enemies_defeated": len(battle["enemies"]),
                    "exp_gained": total_exp,
                    "gold_gained": total_gold,
                }
            else:
                gold_loss = int(campaign["gold"] * 0.10)
                campaign["gold"] -= gold_loss
                for hero_data in party:
                    exp_loss = int(hero_data.get("experience", 0) * 0.30)
                    hero_data["experience"] = max(0, hero_data.get("experience", 0) - exp_loss)
                result = {
                    "player_won": False,
                    "surviving_heroes": [],
                    "enemies_defeated": 0,
                    "exp_gained": 0,
                    "gold_gained": 0,
                    "gold_lost": gold_loss,
                }

            campaign["state"] = CampaignState.IN_PROGRESS.value
            campaign["current_battle"] = None

        else:
            turn_order = battle["turn_order"]
            idx = battle["current_turn_index"]
            next_idx = (idx + 1) % len(turn_order)
            attempts = 0
            while attempts < len(turn_order):
                next_unit_id = turn_order[next_idx]
                is_alive = any(
                    h["hero_id"] == next_unit_id and h.get("is_alive", True) for h in party
                ) or any(
                    e["enemy_id"] == next_unit_id and e.get("is_alive", True) for e in enemies
                )
                if is_alive:
                    break
                next_idx = (next_idx + 1) % len(turn_order)
                attempts += 1
            battle["current_turn_index"] = next_idx

        campaign["current_battle"] = battle
        self._save_campaign(campaign)

        return {
            "log": log,
            "hp_changes": hp_changes,
            "mana_changes": mana_changes,
            "status_effects": status_effects,
            "battle_over": battle_over,
            "battle_result": result,
            "next_turn": battle.get("turn_order", [None])[battle.get("current_turn_index", 0)] if not battle_over else None,
            "party": [self._hero_to_model(h).model_dump() for h in campaign["party"]],
            "enemies": enemies
        }


    def buy_item(self, player_id: str, request: BuyItemRequest) -> BuyItemResponse:
        campaign = self._get_active_campaign(player_id)

        if campaign["state"] != CampaignState.AT_INN.value:
            raise HTTPException(status_code=400, detail="Can only buy items at an inn.")

        item_name = request.item_name.value
        item_info = INN_ITEMS.get(item_name)
        if not item_info:
            raise HTTPException(status_code=400, detail="Item not found.")

        total_cost = item_info["cost"] * request.quantity
        if campaign["gold"] < total_cost:
            raise HTTPException(status_code=400, detail="Not enough gold.")

        campaign["gold"] -= total_cost

        inv = campaign.get("inventory", {})
        if item_name not in inv:
            inv[item_name] = {"quantity": 0}
        inv[item_name]["quantity"] += request.quantity
        campaign["inventory"] = inv

        for _ in range(request.quantity):
            campaign.setdefault("items_bought", []).append({"item_name": item_name})

        self._save_campaign(campaign)

        return BuyItemResponse(
            success=True,
            message=f"Bought {request.quantity}x {item_name}",
            item_bought=item_name,
            quantity=request.quantity,
            gold_spent=total_cost,
            gold_remaining=campaign["gold"],
            inventory=self._inventory_to_model(campaign["inventory"])
        )


    def recruit_hero(self, player_id: str, request: RecruitHeroRequest) -> RecruitHeroResponse:
        campaign = self._get_active_campaign(player_id)

        if campaign["state"] != CampaignState.AT_INN.value:
            raise HTTPException(status_code=400, detail="Can only recruit heroes at an inn.")

        if len(campaign["party"]) >= MAX_PARTY_SIZE:
            raise HTTPException(status_code=400, detail="Party is full (max 5 heroes).")

        inn = campaign.get("current_inn", {})
        available = inn.get("available_heroes", [])

        if request.hero_index >= len(available):
            raise HTTPException(status_code=400, detail="Invalid hero index.")

        hero = available[request.hero_index]
        level = hero["level"]
        cost = 0 if level == 1 else 200 * level

        if campaign["gold"] < cost:
            raise HTTPException(status_code=400, detail=f"Not enough gold. Need {cost}g.")

        campaign["gold"] -= cost
        campaign["party"].append(hero)
        available.pop(request.hero_index)
        campaign["current_inn"]["available_heroes"] = available
        self._save_campaign(campaign)

        return RecruitHeroResponse(
            success=True,
            message=f"Recruited {hero['name']} (Level {level})",
            recruited_hero=self._hero_to_model(hero),
            gold_spent=cost,
            gold_remaining=campaign["gold"],
            party=[self._hero_to_model(h) for h in campaign["party"]]
        )


    def use_item(self, player_id: str, request: dict) -> dict:
        campaign = self._get_active_campaign(player_id)

        item_name = request.get("item_name")
        hero_id = request.get("hero_id")

        inv = campaign.get("inventory", {})
        if item_name not in inv or inv[item_name]["quantity"] < 1:
            raise HTTPException(status_code=400, detail="Item not in inventory.")

        hero = next((h for h in campaign["party"] if h["hero_id"] == hero_id), None)
        if not hero:
            raise HTTPException(status_code=400, detail="Hero not found.")

        item = INN_ITEMS.get(item_name)
        if not item:
            raise HTTPException(status_code=400, detail="Unknown item.")

        if item["hp"] >= 9999:
            hero["is_alive"] = True
            hero["hp"] = hero["max_hp"]
            hero["mana"] = hero["max_mana"]
        else:
            hero["hp"] = min(hero["max_hp"], hero["hp"] + item["hp"])
            hero["mana"] = min(hero["max_mana"], hero["mana"] + item["mana"])

        inv[item_name]["quantity"] -= 1
        campaign["inventory"] = inv
        self._save_campaign(campaign)

        return {
            "success": True,
            "message": f"Used {item_name} on {hero['name']}",
            "hero": self._hero_to_model(hero).model_dump()
        }


    def level_up_hero(self, player_id: str, request: LevelUpRequest) -> LevelUpResponse:
        campaign = self._get_active_campaign(player_id)

        hero = next((h for h in campaign["party"] if h["hero_id"] == request.hero_id), None)
        if not hero:
            raise HTTPException(status_code=404, detail="Hero not found.")

        if hero.get("experience", 0) < hero.get("exp_to_next_level", 9999):
            raise HTTPException(status_code=400, detail="Not enough experience to level up.")

        updated_hero, gained = apply_level_up(hero, request.class_to_level.value)

        for i, h in enumerate(campaign["party"]):
            if h["hero_id"] == request.hero_id:
                campaign["party"][i] = updated_hero

        self._save_campaign(campaign)

        return LevelUpResponse(
            success=True,
            message=f"{updated_hero['name']} levelled up to {updated_hero['level']}!",
            hero=self._hero_to_model(updated_hero),
            new_level=updated_hero["level"],
            stats_gained=gained,
            specialized=updated_hero.get("class_levels", {}).get(request.class_to_level.value, 0) == 5,
            hybridized=updated_hero.get("is_hybrid", False)
        )


    def exit_campaign(self, player_id: str) -> ExitCampaignResponse:
        campaign = self._get_active_campaign(player_id)

        if campaign["state"] == CampaignState.IN_BATTLE.value:
            raise HTTPException(status_code=400, detail="Cannot exit during a battle.")

        campaign["state"] = CampaignState.IN_PROGRESS.value
        self._save_campaign(campaign)

        return ExitCampaignResponse(
            success=True,
            message="Campaign saved. You can resume later.",
            saved_at_room=campaign["room_number"]
        )


    def resume_campaign(self, player_id: str) -> ResumeCampaignResponse:
        campaign = self._get_active_campaign(player_id)

        if campaign["state"] == CampaignState.COMPLETED.value:
            raise HTTPException(status_code=400, detail="Campaign is already completed.")

        return ResumeCampaignResponse(
            success=True,
            message=f"Resuming campaign at room {campaign['room_number']}",
            campaign_id=campaign["campaign_id"],
            state=CampaignState(campaign["state"]),
            room_number=campaign["room_number"],
            party=[self._hero_to_model(h) for h in campaign["party"]],
            gold=campaign["gold"],
            inventory=self._inventory_to_model(campaign["inventory"])
        )


    def save_party(self, player_id: str, request: SavePartyRequest) -> SavePartyResponse:
        campaign = self._get_active_campaign(player_id)

        if campaign["state"] != CampaignState.COMPLETED.value:
            raise HTTPException(status_code=400, detail="Can only save party after campaign is completed.")

        party_data = {"heroes": campaign["party"]}
        existing = self.db.get_saved_parties(player_id)

        if len(existing) >= 5:
            if request.replace_party_index is None:
                raise HTTPException(
                    status_code=400,
                    detail="Already have 5 parties saved. Provide replace_party_index (0-4) to replace one."
                )
            success = self.db.replace_party(player_id, request.replace_party_index, request.party_name, party_data)
        else:
            success = self.db.save_party(player_id, request.party_name, party_data)

        if not success:
            raise HTTPException(status_code=500, detail="Failed to save party.")

        parties = self.db.get_saved_parties(player_id)
        self.db.clear_player_campaign(player_id)

        return SavePartyResponse(
            success=True,
            message=f"Party '{request.party_name}' saved for PvP.",
            saved_party_name=request.party_name,
            total_saved_parties=len(parties)
        )


    def get_hall_of_fame(self) -> HallOfFameResponse:
        entries = self.db.get_hall_of_fame()
        return HallOfFameResponse(
            entries=[
                HallOfFameEntry(
                    rank=i + 1,
                    player_id=e["player_id"],
                    score=e["score"],
                    rooms_cleared=e["rooms_cleared"]
                )
                for i, e in enumerate(entries)
            ]
        )

    def get_player_score(self, player_id: str) -> dict:
        scores = self.db.get_player_scores(player_id)
        return {"player_id": player_id, "scores": scores}
