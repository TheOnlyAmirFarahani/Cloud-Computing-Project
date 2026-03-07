from __future__ import annotations


def calculate_score(party: dict) -> int:
    """
    Final campaign score formula (per project spec):
      +100  per hero level
      +10   per gold piece
      +½ item_cost × 10  per purchased item
    """
    score  = sum(h.get("level", 1) * 100 for h in party.get("heroes", []))
    score += party.get("gold", 0) * 10
    score += sum((item["cost"] // 2) * 10
                 for item in party.get("items_purchased", []))
    return score
