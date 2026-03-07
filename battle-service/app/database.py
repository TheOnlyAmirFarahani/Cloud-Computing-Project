"""
In-memory storage for active battles.
Singleton pattern — one instance shared across the service.
"""

from typing import Dict, Optional


class BattleDatabase:

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.battles = {}
        return cls._instance

    def save_battle(self, battle_id: str, battle: dict):
        self.battles[battle_id] = battle

    def get_battle(self, battle_id: str) -> Optional[dict]:
        return self.battles.get(battle_id)

    def delete_battle(self, battle_id: str):
        self.battles.pop(battle_id, None)

    def list_battles(self):
        return list(self.battles.keys())


db = BattleDatabase()
