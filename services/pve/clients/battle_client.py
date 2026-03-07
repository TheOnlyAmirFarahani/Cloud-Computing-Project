from __future__ import annotations
from typing import Any
import httpx
from fastapi import HTTPException


class BattleClient:
    """Adapter: wraps HTTP communication with the Battle Service."""

    def __init__(self, base_url: str, timeout: float = 20.0) -> None:
        self._base = base_url.rstrip("/")
        self._timeout = timeout

    async def start_battle(
        self,
        heroes: list[dict],
        enemies: list[dict],
        username: str,
    ) -> dict[str, Any]:
        """Start a PvE battle. Returns {battle_id, ...}."""
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            r = await client.post(
                f"{self._base}/battles/start",
                json={
                    "team_a":  heroes,
                    "team_b":  enemies,
                    "mode":    "pve",
                    "owner_a": username,
                    "owner_b": "environment",
                },
            )
            if r.status_code >= 400:
                try:
                    detail = r.json().get("detail", r.text)
                except Exception:
                    detail = r.text
                raise HTTPException(status_code=502,
                                    detail=f"Battle service error: {detail}")
            return r.json()
