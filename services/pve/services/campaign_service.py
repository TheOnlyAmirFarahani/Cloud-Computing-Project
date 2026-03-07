from __future__ import annotations

from fastapi import HTTPException

from clients.battle_client import BattleClient
from clients.party_client import PartyClient
from config import INN_MAX_ROOM, MAX_ROOMS, MAX_PARTY_SIZE
from repositories.campaign_repository import CampaignRepository
from services import room_service, score_service
from shared.legends.tables import PveCampaignTable


class CampaignService:
    """
    Service layer: orchestrates all PvE campaign business logic.
    Delegates party/hero operations to PartyClient and battle start to BattleClient.
    Never touches hero stat formulas — that belongs to the Party service.
    """

    def __init__(
        self,
        repo: CampaignRepository,
        party_client: PartyClient,
        battle_client: BattleClient,
    ) -> None:
        self._repo    = repo
        self._party   = party_client
        self._battle  = battle_client

    async def start_campaign(self, username: str, hero_class: str) -> PveCampaignTable:
        if not self._repo.user_exists(username):
            raise HTTPException(status_code=404, detail="User not found")

        party_data = await self._party.create_party(username, hero_class)
        campaign   = self._repo.create(username=username, party_id=party_data["party_id"])
        self._repo.save()
        return campaign

    def get_campaign(self, campaign_id: str) -> PveCampaignTable:
        row = self._repo.get(campaign_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Campaign not found")
        return row

    def list_campaigns(self, username: str) -> list[PveCampaignTable]:
        return self._repo.list_active(username)

    async def enter_next_room(self, campaign_id: str) -> dict:
        row = self._require_active(campaign_id)

        if row.current_room_type == "battle":
            raise HTTPException(status_code=409,
                                detail="Battle in progress — call /battle/complete first.")

        new_room = row.current_room + 1
        if new_room > MAX_ROOMS:
            raise HTTPException(status_code=400, detail="All 30 rooms already completed.")

        party_data       = await self._party.get_party(row.party_id)
        heroes           = party_data.get("heroes", [])
        cumulative_level = sum(h.get("level", 1) for h in heroes)

        if room_service.is_battle_room(cumulative_level):
            return await self._enter_battle_room(row, new_room, heroes, cumulative_level)
        else:
            return await self._enter_inn_room(row, new_room, heroes)

    async def _enter_battle_room(
        self, row: PveCampaignTable, room: int,
        heroes: list[dict], cumulative_level: int,
    ) -> dict:
        enemies   = room_service.generate_enemies(cumulative_level)
        battle    = await self._battle.start_battle(heroes, enemies, row.username)
        battle_id = battle.get("battle_id")
        if not battle_id:
            raise HTTPException(status_code=502,
                                detail="Battle service did not return a battle_id")

        row.current_room      = room
        row.current_room_type = "battle"
        row.battle_id         = battle_id
        row.pending_enemies   = enemies
        self._repo.save()

        return {
            "type": "battle",
            "room": room,
            "battle_id": battle_id,
            "enemies": enemies,
        }

    async def _enter_inn_room(
        self, row: PveCampaignTable, room: int, heroes: list[dict],
    ) -> dict:
        heal_result = await self._party.heal_all(row.party_id)

        row.current_room      = room
        row.current_room_type = "inn"
        row.last_inn_room     = room
        self._repo.save()

        available_heroes = room_service.generate_inn_heroes(room, len(heroes))

        return {
            "type":             "inn",
            "room":             room,
            "healing_log":      heal_result.get("healing_log", []),
            "available_items":  self._inn_item_catalogue(),
            "available_heroes": available_heroes,
        }

    @staticmethod
    def _inn_item_catalogue() -> list[dict]:
        return [
            {"item_id": "bread",  "name": "Bread",  "cost": 200,  "effect": "+20 HP"},
            {"item_id": "cheese", "name": "Cheese", "cost": 500,  "effect": "+50 HP"},
            {"item_id": "steak",  "name": "Steak",  "cost": 1000, "effect": "+200 HP"},
            {"item_id": "water",  "name": "Water",  "cost": 150,  "effect": "+10 mana"},
            {"item_id": "juice",  "name": "Juice",  "cost": 400,  "effect": "+30 mana"},
            {"item_id": "wine",   "name": "Wine",   "cost": 750,  "effect": "+100 mana"},
            {"item_id": "elixir", "name": "Elixir", "cost": 2000, "effect": "Revive + full heal all"},
        ]

    async def complete_battle(self, campaign_id: str) -> dict:
        row = self._require_active(campaign_id)

        if row.current_room_type != "battle":
            raise HTTPException(status_code=409, detail="No battle is currently in progress.")
        if not row.battle_id:
            raise HTTPException(status_code=400, detail="Campaign has no linked battle.")

        battle = self._repo.get_battle(row.battle_id)
        if battle is None:
            raise HTTPException(status_code=404, detail="Battle record not found.")
        if not battle.finished:
            raise HTTPException(status_code=400, detail="Battle is not yet finished.")
        if battle.winner not in {"A", "B"}:
            raise HTTPException(status_code=400, detail="Battle has an invalid winner value.")

        player_won  = battle.winner == "A"
        enemies     = row.pending_enemies or []
        party_data  = await self._party.get_party(row.party_id)
        heroes      = party_data.get("heroes", [])

        xp_per_hero = gold_gained = gold_lost = 0

        if player_won:
            total_xp    = sum(50 * e.get("level", 1) for e in enemies)
            gold_gained = sum(75 * e.get("level", 1) for e in enemies)
            survivors   = [h for h in heroes if h.get("alive", True)]
            xp_per_hero = total_xp // max(len(survivors), 1)
        else:
            gold_lost = party_data.get("gold", 0) // 10

        result = await self._party.apply_battle_result(
            party_id=row.party_id,
            heroes=heroes,
            xp_per_surviving_hero=xp_per_hero,
            gold_delta=gold_gained if player_won else -gold_lost,
        )

        row.current_room_type = None
        row.battle_id         = None
        row.pending_enemies   = []
        if not player_won:
            row.current_room = row.last_inn_room

        campaign_completed = False
        score: int | None  = None

        if player_won and row.current_room >= MAX_ROOMS:
            final_party = await self._party.get_party(row.party_id)
            score = score_service.calculate_score(final_party)
            row.status = "completed"
            row.score  = score
            self._repo.add_score(row.username, score, row.current_room, campaign_id)
            campaign_completed = True

        self._repo.save()

        return {
            "ok":                 True,
            "outcome":            "victory" if player_won else "defeat",
            "xp_gained":          xp_per_hero,
            "gold_gained":        gold_gained,
            "gold_lost":          gold_lost,
            "pending_levelups":   result.get("pending_levelups", []),
            "campaign_completed": campaign_completed,
            "score":              score,
        }

    async def levelup(self, campaign_id: str, hero_id: str,
                      chosen_class: str) -> dict:
        row = self._require_active(campaign_id)
        return await self._party.levelup(row.party_id, hero_id, chosen_class)

    async def inn_purchase(self, campaign_id: str,
                           item_id: str, hero_id: str | None) -> dict:
        row = self._require_active(campaign_id)
        if row.current_room_type != "inn":
            raise HTTPException(status_code=409, detail="Not currently at an inn.")

        await self._party.buy_item(row.party_id, item_id)
        use_result = await self._party.use_item(row.party_id, item_id, hero_id)
        return use_result

    async def inn_recruit(self, campaign_id: str, hero_class: str) -> dict:
        import random
        row = self._require_active(campaign_id)
        if row.current_room_type != "inn":
            raise HTTPException(status_code=409, detail="Not currently at an inn.")
        if row.current_room > INN_MAX_ROOM:
            raise HTTPException(status_code=400,
                                detail=f"Heroes only available for hire in rooms 1-{INN_MAX_ROOM}.")

        party_data = await self._party.get_party(row.party_id)
        if len(party_data.get("heroes", [])) >= MAX_PARTY_SIZE:
            raise HTTPException(status_code=400,
                                detail=f"Party is full (max {MAX_PARTY_SIZE} heroes).")

        level = random.randint(1, 4)
        cost  = room_service.inn_hero_cost(level)
        gold  = party_data.get("gold", 0)
        if gold < cost:
            raise HTTPException(status_code=400,
                                detail=f"Not enough gold (need {cost}, have {gold}).")

        await self._party.adjust_gold(row.party_id, -cost)
        result = await self._party.add_hero(row.party_id, hero_class, level)
        return result

    def exit_campaign(self, campaign_id: str) -> PveCampaignTable:
        row = self._require_active(campaign_id)
        if row.current_room_type == "battle":
            raise HTTPException(status_code=409, detail="Cannot exit during a battle.")
        row.status = "exited"
        self._repo.save()
        return row

    async def save_party(self, campaign_id: str, username: str) -> dict:
        row = self._repo.get(campaign_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Campaign not found.")
        if row.username != username:
            raise HTTPException(status_code=403,
                                detail="Only the campaign owner can save their party.")
        if row.status != "completed":
            raise HTTPException(status_code=409, detail="Campaign is not completed yet.")
        return await self._party.save_party(row.party_id, username)

    # helpers
    def _require_active(self, campaign_id: str) -> PveCampaignTable:
        row = self._repo.get(campaign_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Campaign not found")
        if row.status != "active":
            raise HTTPException(status_code=409,
                                detail=f"Campaign is not active (status: {row.status})")
        return row
