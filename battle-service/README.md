# README made with AI
# Battle Service — Legends of Sword and Wand

## Purpose
This service implements user story 3 for Legends of Sword and Wand.

It supports:
1. Starting a battle between two parties
2. Returning turn order and current unit
3. Executing battle actions (attack, defend, wait, cast)
4. Auto-processing enemy turns
5. Returning the battle result when finished
6. Cleaning up finished battles

## Architecture choice
This service is stateless.
Battle state is stored in memory during the battle.
Both the PvE service and PvP service call this service over HTTP.

## Project structure
```
battle-service/
├── app/
│   ├── main.py
│   ├── models.py
│   ├── battle_logic.py
│   ├── abilities.py
│   └── database.py
├── tests/
│   └── test_battle.py
├── .github/workflows/battle-ci.yml
├── Dockerfile
├── requirements.txt
└── README.md
```

## Run locally
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8003
```

Open docs at: http://localhost:8003/docs

## Run tests
```bash
pytest tests/ -v
```

## Docker
```bash
docker build -t battle-service .
docker run -p 8003:8003 battle-service
```

---

## Endpoints

### GET /
Purpose: health check
Method: GET
Input: none
Output:
```json
{"message": "Battle System Service is running", "status": "ok"}
```

---

### GET /health
Purpose: detailed health check
Method: GET
Input: none
Output:
```json
{"status": "healthy", "service": "battle"}
```

---

### POST /battle/start
Purpose: start a new battle between two parties
Method: POST
Input JSON:
```json
{
  "player_party": [
    {
      "hero_id": "hero-uuid",
      "name": "Aragorn",
      "hero_class": "warrior",
      "level": 3,
      "attack": 15,
      "defense": 8,
      "hp": 100,
      "max_hp": 100,
      "mana": 50,
      "max_mana": 50,
      "shield": 0,
      "stunned": false,
      "is_alive": true
    }
  ],
  "enemy_party": [
    {
      "enemy_id": "enemy_0",
      "level": 2,
      "attack": 10,
      "defense": 5,
      "hp": 80,
      "max_hp": 80,
      "shield": 0,
      "stunned": false,
      "is_alive": true
    }
  ]
}
```
Output:
```json
{
  "battle_id": "uuid",
  "player_party": [{"...": "..."}],
  "enemy_party": [{"...": "..."}],
  "turn_order": ["hero-uuid", "enemy_0"],
  "current_turn": "hero-uuid",
  "is_finished": false,
  "result": null
}
```
Possible errors:
- 400 if both parties are empty

---

### GET /battle/{battle_id}
Purpose: get the current state of a battle
Method: GET
Input: none
Output:
```json
{
  "battle_id": "uuid",
  "player_party": [{"...": "..."}],
  "enemy_party": [{"...": "..."}],
  "turn_order": ["hero-uuid", "enemy_0"],
  "current_turn": "hero-uuid",
  "is_finished": false,
  "result": null
}
```
Possible errors:
- 404 if battle not found

---

### GET /battle/{battle_id}/available-actions
Purpose: get available actions for a unit
Method: GET
Input: query param unit_id
Output:
```json
{
  "unit_id": "hero-uuid",
  "actions": ["attack", "defend", "wait"],
  "abilities": ["fireball", "heal"],
  "stunned": false
}
```
Possible errors:
- 404 if battle or unit not found

---

### POST /battle/{battle_id}/action
Purpose: execute an action for the current unit's turn
Method: POST
Input JSON (attack):
```json
{
  "unit_id": "hero-uuid",
  "action": "attack",
  "target_id": "enemy_0"
}
```
Input JSON (defend or wait):
```json
{
  "unit_id": "hero-uuid",
  "action": "defend"
}
```
Input JSON (cast spell):
```json
{
  "unit_id": "hero-uuid",
  "action": "cast",
  "ability": "fireball",
  "target_id": "enemy_0"
}
```
Available abilities: protect, heal, fireball, chain_lightning, berserker_attack, replenish

Output:
```json
{
  "log": "Aragorn attacked enemy_0 for 10 damage.",
  "hp_changes": {"enemy_0": -10},
  "mana_changes": {},
  "status_effects": {},
  "battle_over": false,
  "result": null,
  "next_turn": "hero-uuid",
  "player_party": [{"...": "..."}],
  "enemy_party": [{"...": "..."}]
}
```
Output (when battle ends):
```json
{
  "battle_over": true,
  "result": {
    "player_won": true,
    "surviving_heroes": ["hero-uuid"],
    "enemies_defeated": 1,
    "exp_gained": 100,
    "gold_gained": 150,
    "gold_lost": 0
  },
  "next_turn": null
}
```
Possible errors:
- 404 if battle not found
- 400 if battle is already finished
- 400 if it is not this unit's turn

---

### GET /battle/{battle_id}/result
Purpose: get the final result of a finished battle
Method: GET
Input: none
Output:
```json
{
  "player_won": true,
  "surviving_heroes": ["hero-uuid"],
  "enemies_defeated": 1,
  "exp_gained": 100,
  "gold_gained": 150,
  "gold_lost": 0
}
```
Possible errors:
- 404 if battle not found
- 400 if battle is not finished yet

---

### DELETE /battle/{battle_id}
Purpose: end and clean up a battle from memory
Method: DELETE
Input: none
Output:
```json
{"success": true, "message": "Battle uuid ended and cleaned up."}
```
Possible errors:
- 404 if battle not found

---

## Design notes
1. Enemy turns are processed automatically after each player action.
2. Dead units are skipped in the turn order automatically.
3. Abilities are implemented using the Strategy Pattern.
4. Battle state is stored in memory and cleaned up after the battle ends.
5. Exp gained = 50 x enemy level per enemy. Gold gained = 75 x enemy level per enemy.
