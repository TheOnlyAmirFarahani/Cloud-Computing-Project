"""
Battle System Microservice — Legends of Sword and Wand.
Handles battle execution between two parties.
"""

import uuid
import httpx
from fastapi import FastAPI, HTTPException
from app.models import (
    StartBattleRequest,
    BattleActionRequest,
    BattleStateResponse,
    BattleActionResponse,
)
from app.battle_logic import (
    get_turn_order,
    is_battle_over,
    get_battle_result,
    execute_action,
)
from app.database import db

app = FastAPI(
    title="Battle System Service",
    description="Handles battle execution for Legends of Sword and Wand",
    version="1.0.0"
)


@app.get("/")
def root():
    return {"message": "Battle System Service is running", "status": "ok"}


@app.get("/health")
def health():
    return {"status": "healthy", "service": "battle"}


# Party Service URL — will be updated in Deliverable 2 once Party Service is deployed
PARTY_SERVICE_URL = "http://localhost:8004"


@app.get("/party/{player_id}/skills")
async def get_party_skills(player_id: str):
    """
    GET party skills from the Party Service.
    Stub for Deliverable 1 — will connect to real Party Service in Deliverable 2.
    """
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{PARTY_SERVICE_URL}/party/{player_id}/skills")
            return response.json()
    except Exception:
        return {
            "player_id": player_id,
            "skills": [],
            "note": "Party Service integration pending — will be completed in Deliverable 2"
        }


@app.post("/battle/start")
def start_battle(request: StartBattleRequest):
    """
    Start a new battle between a player party and an enemy party.
    Returns the battle ID, turn order, and initial state.
    """
    battle_id = request.battle_id or str(uuid.uuid4())

    player_party = [dict(h) for h in request.player_party]
    enemy_party = [dict(e) for e in request.enemy_party]

    turn_order = get_turn_order(player_party, enemy_party)
    if not turn_order:
        raise HTTPException(status_code=400, detail="Both parties are empty.")

    battle = {
        "battle_id": battle_id,
        "player_party": player_party,
        "enemy_party": enemy_party,
        "turn_order": turn_order,
        "current_turn_index": 0,
        "is_finished": False,
        "result": None,
    }

    db.save_battle(battle_id, battle)

    return {
        "battle_id": battle_id,
        "player_party": player_party,
        "enemy_party": enemy_party,
        "turn_order": turn_order,
        "current_turn": turn_order[0],
        "is_finished": False,
        "result": None,
    }


@app.get("/battle/{battle_id}")
def get_battle_state(battle_id: str):
    """
    Get the current state of a battle including parties, turn order, and status.
    """
    battle = db.get_battle(battle_id)
    if not battle:
        raise HTTPException(status_code=404, detail="Battle not found.")

    current_turn = battle["turn_order"][battle["current_turn_index"]] \
        if not battle["is_finished"] else None

    return {
        "battle_id": battle_id,
        "player_party": battle["player_party"],
        "enemy_party": battle["enemy_party"],
        "turn_order": battle["turn_order"],
        "current_turn": current_turn,
        "is_finished": battle["is_finished"],
        "result": battle["result"],
    }


@app.get("/battle/{battle_id}/available-actions")
def available_actions(battle_id: str, unit_id: str):
    """
    Returns the list of actions available for a given unit.
    Filters based on mana and alive status.
    """
    battle = db.get_battle(battle_id)
    if not battle:
        raise HTTPException(status_code=404, detail="Battle not found.")

    unit = None
    for h in battle["player_party"]:
        if h["hero_id"] == unit_id:
            unit = h
            break

    if not unit:
        raise HTTPException(status_code=404, detail="Unit not found in battle.")

    actions = ["attack", "defend", "wait"]

    mana_costs = {
        "protect": 25, "heal": 35, "fireball": 30,
        "chain_lightning": 40, "berserker_attack": 60, "replenish": 80
    }
    available_abilities = [
        ability for ability, cost in mana_costs.items()
        if unit.get("mana", 0) >= cost
    ]

    return {
        "unit_id": unit_id,
        "actions": actions,
        "abilities": available_abilities,
        "stunned": unit.get("stunned", False)
    }


@app.post("/battle/{battle_id}/action")
def battle_action(battle_id: str, request: BattleActionRequest):
    """
    Execute an action for the current unit's turn.
    After player action, automatically processes all enemy turns.
    """
    battle = db.get_battle(battle_id)
    if not battle:
        raise HTTPException(status_code=404, detail="Battle not found.")

    if battle["is_finished"]:
        raise HTTPException(status_code=400, detail="Battle is already finished.")

    current_turn = battle["turn_order"][battle["current_turn_index"]]
    if request.unit_id != current_turn:
        raise HTTPException(status_code=400, detail=f"It is not {request.unit_id}'s turn.")

    player_party = battle["player_party"]
    enemy_party = battle["enemy_party"]

    player_party, enemy_party, hp_changes, mana_changes, status_effects, log = execute_action(
        unit_id=request.unit_id,
        action=request.action,
        target_id=request.target_id,
        ability=request.ability,
        player_party=player_party,
        enemy_party=enemy_party
    )

    battle["player_party"] = player_party
    battle["enemy_party"] = enemy_party

    if is_battle_over(player_party, enemy_party):
        battle["is_finished"] = True
        battle["result"] = get_battle_result(player_party, enemy_party)
        db.save_battle(battle_id, battle)
        return {
            "log": log,
            "hp_changes": hp_changes,
            "mana_changes": mana_changes,
            "status_effects": status_effects,
            "battle_over": True,
            "result": battle["result"],
            "next_turn": None,
            "player_party": player_party,
            "enemy_party": enemy_party,
        }

    # advance turn
    battle["current_turn_index"] = (battle["current_turn_index"] + 1) % len(battle["turn_order"])

    # skip dead units
    attempts = 0
    while attempts < len(battle["turn_order"]):
        next_unit_id = battle["turn_order"][battle["current_turn_index"]]
        unit_alive = any(
            h["hero_id"] == next_unit_id and h.get("is_alive", True)
            for h in player_party
        ) or any(
            e["enemy_id"] == next_unit_id and e.get("is_alive", True)
            for e in enemy_party
        )
        if unit_alive:
            break
        battle["current_turn_index"] = (battle["current_turn_index"] + 1) % len(battle["turn_order"])
        attempts += 1

    next_turn = battle["turn_order"][battle["current_turn_index"]]

    # auto process enemy turn if next is enemy
    is_enemy_turn = any(e["enemy_id"] == next_turn for e in enemy_party if e.get("is_alive", True))
    enemy_log = ""
    if is_enemy_turn:
        player_party, enemy_party, e_hp, e_mana, e_status, enemy_log = execute_action(
            unit_id=next_turn,
            action="auto",
            target_id=None,
            ability=None,
            player_party=player_party,
            enemy_party=enemy_party
        )
        hp_changes.update(e_hp)
        mana_changes.update(e_mana)
        battle["player_party"] = player_party
        battle["enemy_party"] = enemy_party

        if is_battle_over(player_party, enemy_party):
            battle["is_finished"] = True
            battle["result"] = get_battle_result(player_party, enemy_party)
            db.save_battle(battle_id, battle)
            return {
                "log": log + " " + enemy_log,
                "hp_changes": hp_changes,
                "mana_changes": mana_changes,
                "status_effects": status_effects,
                "battle_over": True,
                "result": battle["result"],
                "next_turn": None,
                "player_party": player_party,
                "enemy_party": enemy_party,
            }

        battle["current_turn_index"] = (battle["current_turn_index"] + 1) % len(battle["turn_order"])
        next_turn = battle["turn_order"][battle["current_turn_index"]]

    db.save_battle(battle_id, battle)

    return {
        "log": log + (" " + enemy_log if enemy_log else ""),
        "hp_changes": hp_changes,
        "mana_changes": mana_changes,
        "status_effects": status_effects,
        "battle_over": False,
        "result": None,
        "next_turn": next_turn,
        "player_party": player_party,
        "enemy_party": enemy_party,
    }


@app.get("/battle/{battle_id}/result")
def get_result(battle_id: str):
    """
    Get the final result of a finished battle.
    Returns win/loss, surviving heroes, exp and gold gained.
    """
    battle = db.get_battle(battle_id)
    if not battle:
        raise HTTPException(status_code=404, detail="Battle not found.")
    if not battle["is_finished"]:
        raise HTTPException(status_code=400, detail="Battle is not finished yet.")
    return battle["result"]


@app.delete("/battle/{battle_id}")
def end_battle(battle_id: str):
    """
    Terminate and clean up a battle from memory.
    """
    battle = db.get_battle(battle_id)
    if not battle:
        raise HTTPException(status_code=404, detail="Battle not found.")
    db.delete_battle(battle_id)
    return {"success": True, "message": f"Battle {battle_id} ended and cleaned up."}
