from typing import Optional, Dict, Any
import json


class InMemoryDatabase:
    
    def __init__(self):
        self._campaigns: Dict[str, dict] = {}
        self._player_campaigns: Dict[str, str] = {}
        self._saved_parties: Dict[str, list] = {}
        self._player_scores: Dict[str, list] = {}
        self._hall_of_fame: list = []


    def save_campaign(self, campaign_id: str, data: dict) -> None:
        self._campaigns[campaign_id] = data

    def get_campaign(self, campaign_id: str) -> Optional[dict]:
        return self._campaigns.get(campaign_id)

    def delete_campaign(self, campaign_id: str) -> None:
        self._campaigns.pop(campaign_id, None)


    def set_player_campaign(self, player_id: str, campaign_id: str) -> None:
        self._player_campaigns[player_id] = campaign_id

    def get_player_campaign_id(self, player_id: str) -> Optional[str]:
        return self._player_campaigns.get(player_id)

    def clear_player_campaign(self, player_id: str) -> None:
        self._player_campaigns.pop(player_id, None)


    def get_saved_parties(self, player_id: str) -> list:
        return self._saved_parties.get(player_id, [])

    def save_party(self, player_id: str, party_name: str, party_data: dict) -> bool:
        parties = self._saved_parties.get(player_id, [])
        if len(parties) < 5:
            parties.append({"name": party_name, "data": party_data})
            self._saved_parties[player_id] = parties
            return True
        return False

    def replace_party(self, player_id: str, index: int, party_name: str, party_data: dict) -> bool:
        parties = self._saved_parties.get(player_id, [])
        if 0 <= index < len(parties):
            parties[index] = {"name": party_name, "data": party_data}
            self._saved_parties[player_id] = parties
            return True
        return False


    def add_score(self, player_id: str, score: int, rooms_cleared: int) -> None:
        if player_id not in self._player_scores:
            self._player_scores[player_id] = []
        self._player_scores[player_id].append({
            "score": score,
            "rooms_cleared": rooms_cleared
        })

        self._hall_of_fame.append({
            "player_id": player_id,
            "score": score,
            "rooms_cleared": rooms_cleared
        })
        self._hall_of_fame.sort(key=lambda x: x["score"], reverse=True)
        self._hall_of_fame = self._hall_of_fame[:10]

    def get_player_scores(self, player_id: str) -> list:
        return self._player_scores.get(player_id, [])

    def get_hall_of_fame(self) -> list:
        return self._hall_of_fame


db = InMemoryDatabase()