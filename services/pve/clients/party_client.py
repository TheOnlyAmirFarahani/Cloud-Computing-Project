
from __future__ import annotations
from typing import Any
import httpx
from fastapi import HTTPException


class PartyClient:
    """
    Adapter pattern: abstracts all HTTP communication with the Party Management Service.
    The PvE service never performs party/hero logic itself — it delegates here.
    """

    def __init__(self, base_url: str, timeout: float = 20.0) -> None:
        self._base = base_url.rstrip("/")
        self._timeout = timeout

    def _raise_for(self, response: httpx.Response) -> None:
        if response.status_code >= 400:
            try:
                detail = response.json().get("detail", response.text)
            except Exception:
                detail = response.text
            http_code = 502 if response.status_code >= 500 else response.status_code
            raise HTTPException(status_code=http_code,
                                detail=f"Party service: {detail}")

    async def _post(self, path: str, body: dict) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            r = await client.post(f"{self._base}{path}", json=body)
            self._raise_for(r)
            return r.json()

    async def _get(self, path: str) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            r = await client.get(f"{self._base}{path}")
            self._raise_for(r)
            return r.json()

    async def create_party(self, username: str, hero_class: str) -> dict[str, Any]:
        """Create a new party with one starting hero. Returns full PartyOut."""
        return await self._post("/parties", {"username": username, "hero_class": hero_class})

    async def get_party(self, party_id: str) -> dict[str, Any]:
        """Fetch current party state (gold, heroes, inventory, items_purchased)."""
        return await self._get(f"/party/{party_id}")

    async def save_party(self, party_id: str, username: str) -> dict[str, Any]:
        """Mark party as saved for PvP use."""
        return await self._post(f"/party/{party_id}/save", {"username": username})

    async def heal_all(self, party_id: str) -> dict[str, Any]:
        """Inn-style full heal: revive all heroes, restore full HP and mana."""
        return await self._post(f"/party/{party_id}/heal-all", {})

    async def apply_battle_result(
        self,
        party_id: str,
        heroes: list[dict],
        xp_per_surviving_hero: int,
        gold_delta: int,
    ) -> dict[str, Any]:
        """
        Apply battle outcome to the party atomically.
        xp_per_surviving_hero > 0 on victory; gold_delta < 0 on defeat (penalty).
        Returns {ok, gold, heroes, pending_levelups}.
        """
        return await self._post(
            f"/party/{party_id}/apply-battle-result",
            {
                "heroes": heroes,
                "xp_per_surviving_hero": xp_per_surviving_hero,
                "gold_delta": gold_delta,
            },
        )

    async def levelup(self, party_id: str, hero_id: str,
                      chosen_class: str) -> dict[str, Any]:
        """Level up a hero by one class step. Returns {ok, hero, level}."""
        return await self._post(
            f"/party/{party_id}/hero/{hero_id}/levelup",
            {"chosen_class": chosen_class},
        )

    async def buy_item(self, party_id: str, item_id: str,
                       quantity: int = 1) -> dict[str, Any]:
        """Deduct gold and add item to inventory. Returns {ok, gold_remaining, inventory}."""
        return await self._post(
            f"/party/{party_id}/inventory/buy",
            {"item_id": item_id, "quantity": quantity},
        )

    async def use_item(self, party_id: str, item_id: str,
                       hero_id: str | None = None) -> dict[str, Any]:
        """Apply one item from inventory to a hero (or all for elixir).
        Returns {ok, effect_description, heroes, inventory}."""
        body: dict[str, Any] = {"item_id": item_id}
        if hero_id is not None:
            body["hero_id"] = hero_id
        return await self._post(f"/party/{party_id}/inventory/use", body)

    async def adjust_gold(self, party_id: str, amount: int) -> dict[str, Any]:
        """Add or subtract gold. Returns {ok, gold}."""
        return await self._post(f"/party/{party_id}/gold", {"amount": amount})

    async def add_hero(self, party_id: str, hero_class: str,
                       level: int, hero_name: str | None = None) -> dict[str, Any]:
        """Recruit a new hero at the given level. Returns {ok, hero, heroes}."""
        body: dict[str, Any] = {"hero_class": hero_class, "level": level}
        if hero_name:
            body["hero_name"] = hero_name
        return await self._post(f"/party/{party_id}/heroes", body)
