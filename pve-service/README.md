# Made with AI
# PvE Service — Legends of Sword and Wand

## Purpose
This service implements user stories 2, 3, 4, 5, and 6 for Legends of Sword and Wand.

It supports:
1. Starting a new PvE campaign with a chosen hero class
2. Advancing through rooms, encountering battles and inns
3. Executing battle actions during combat
4. Interacting with the inn to buy items and recruit heroes
5. Saving and exiting a campaign
6. Resuming a previously saved campaign
7. Saving a party for PvP after campaign completion
8. Viewing scores and hall of fame

## Architecture choice
This service is stateless.
All campaign data is stored in the database.
Game logic is handled internally by the service.

## Project structure
```
pve-service/
├── app/
│   ├── main.py
│   ├── models.py
│   ├── game_logic.py
│   ├── campaign_service.py
│   ├── database.py
│   ├── abilities.py
│   └── builders.py
├── tests/
│   └── test_pve.py
├── .github/workflows/ci-cd.yml
├── Dockerfile
├── requirements.txt
└── README.md
```

## Run locally
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8002
```

Open docs at: http://localhost:8002/docs

## Run tests
```bash
pytest tests/ -v
```

## Docker
```bash
docker build -t legends-pve-service .
docker run -p 8002:8002 legends-pve-service
```

---

## Endpoints

### GET /
Purpose: health check
Method: GET
Input: none
Output:
```json
{
  "message": "PvE Microservice is running",
  "status": "ok"
}
```

---

### GET /health
Purpose: detailed health check
Method: GET
Input: none
Output:
```json
{
  "status": "healthy",
  "service": "pve"
}
```

---

### POST /pve/start
Purpose: start a new PvE campaign
Method: POST
Input JSON:
```json
{
  "player_id": "alice",
  "hero_name": "Aragorn",
  "hero_class": "warrior"
}
```
hero_class must be one of: order, chaos, warrior, mage

Output:
```json
{
  "success": true,
  "campaign_id": "uuid",
  "hero": {"name": "Aragorn", "level": 1, "hp": 100, "...": "..."},
  "room_number": 0,
  "gold": 0
}
```
Possible errors:
- 400 if player already has an active campaign
- 400 if hero_class is invalid

---

### GET /pve/status/{player_id}
Purpose: get current campaign status
Method: GET
Input: none
Output:
```json
{
  "player_id": "alice",
  "campaign_id": "uuid",
  "state": "in_progress",
  "room_number": 3,
  "gold": 150,
  "party": [{"...": "..."}],
  "inventory": [{"item_name": "bread", "quantity": 2}]
}
```
Possible errors:
- 404 if no active campaign found for player

---

### POST /pve/next-room/{player_id}
Purpose: advance to the next room
Method: POST
Input: none
Output (battle room):
```json
{
  "room_number": 4,
  "room_type": "battle",
  "battle_data": {
    "battle_id": "uuid",
    "player_party": [{"...": "..."}],
    "enemy_party": [{"enemy_id": "enemy_0", "level": 3, "hp": 130}],
    "turn_order": ["hero-uuid", "enemy_0"],
    "current_turn": "hero-uuid"
  },
  "inn_data": null,
  "campaign_complete": false,
  "final_score": null
}
```
Output (inn room):
```json
{
  "room_number": 4,
  "room_type": "inn",
  "battle_data": null,
  "inn_data": {
    "heroes_healed": [{"hero_id": "uuid", "hp_restored": 20}],
    "available_items": [{"item_name": "bread", "cost": 200}],
    "available_heroes": []
  },
  "campaign_complete": false,
  "final_score": null
}
```
Output (after room 30):
```json
{
  "room_number": 31,
  "campaign_complete": true,
  "final_score": 15400
}
```
Possible errors:
- 404 if no active campaign found
- 400 if currently in a battle

---

### POST /pve/battle/action/{player_id}
Purpose: execute a battle action for the current hero
Method: POST
Input JSON (attack):
```json
{
  "hero_id": "hero-uuid",
  "action": "attack",
  "target_id": "enemy_0"
}
```
Input JSON (defend or wait):
```json
{
  "hero_id": "hero-uuid",
  "action": "defend"
}
```
Input JSON (cast spell):
```json
{
  "hero_id": "hero-uuid",
  "action": "cast",
  "ability": "fireball",
  "target_id": "enemy_0"
}
```
Available abilities: protect, heal, fireball, chain_lightning, berserker_attack, replenish

Output:
```json
{
  "log": "Aragorn attacked enemy_0 for 6 damage.",
  "hp_changes": {"enemy_0": -6},
  "battle_over": false,
  "next_turn": "enemy_0"
}
```
Output (when battle ends):
```json
{
  "battle_over": true,
  "battle_result": {
    "player_won": true,
    "exp_gained": 150,
    "gold_gained": 225
  }
}
```
Possible errors:
- 404 if no active battle found
- 400 if it is not this hero's turn
- 400 if not enough mana for ability

---

### POST /pve/inn/buy/{player_id}
Purpose: buy an item from the inn
Method: POST
Input JSON:
```json
{
  "item_name": "bread",
  "quantity": 2
}
```
Available items: bread (200g), cheese (500g), steak (1000g), water (150g), juice (400g), wine (750g), elixir (2000g)

Output:
```json
{
  "success": true,
  "item_bought": "bread",
  "quantity": 2,
  "gold_spent": 400,
  "gold_remaining": 350
}
```
Possible errors:
- 404 if no active campaign found
- 400 if not enough gold
- 400 if item name is invalid

---

### POST /pve/inn/recruit/{player_id}
Purpose: recruit a hero from the inn
Method: POST
Input JSON:
```json
{
  "hero_index": 0
}
```
Only available in the first 10 rooms. Free if level 1, costs 200g per level otherwise.

Output:
```json
{
  "success": true,
  "message": "Recruited Hero_123 (Level 2)",
  "gold_spent": 400,
  "gold_remaining": 350
}
```
Possible errors:
- 400 if past room 10
- 400 if party is full (max 5 heroes)
- 400 if not enough gold

---

### POST /pve/use-item/{player_id}
Purpose: use an item from inventory on a hero
Method: POST
Input JSON:
```json
{
  "item_name": "bread",
  "hero_id": "hero-uuid"
}
```
Output:
```json
{
  "success": true,
  "message": "Used bread on Aragorn"
}
```
Possible errors:
- 404 if hero not found in party
- 400 if item not in inventory

---

### POST /pve/hero/levelup/{player_id}
Purpose: level up a hero after gaining enough experience
Method: POST
Input JSON:
```json
{
  "hero_id": "hero-uuid",
  "class_to_level": "warrior"
}
```
Output:
```json
{
  "success": true,
  "new_level": 3,
  "stats_gained": {"attack": 3, "defense": 4, "max_hp": 5, "mana": 2},
  "specialized": false,
  "hybridized": false
}
```
Possible errors:
- 404 if hero not found
- 400 if not enough experience to level up

---

### POST /pve/exit/{player_id}
Purpose: save and exit the campaign
Method: POST
Input: none
Output:
```json
{
  "success": true,
  "message": "Campaign saved. You can resume later.",
  "saved_at_room": 5
}
```
Possible errors:
- 400 if currently in a battle
- 404 if no active campaign found

---

### POST /pve/resume/{player_id}
Purpose: resume a previously saved campaign
Method: POST
Input: none
Output:
```json
{
  "success": true,
  "room_number": 5,
  "gold": 300,
  "party": [{"...": "..."}]
}
```
Possible errors:
- 404 if no saved campaign found for player

---

### POST /pve/save-party/{player_id}
Purpose: save current party for PvP after campaign completion
Method: POST
Input JSON:
```json
{
  "party_name": "My Team",
  "replace_party_index": null
}
```
Maximum 5 saved parties. Set replace_party_index to 0-4 to replace an existing one.

Output:
```json
{
  "success": true,
  "message": "Party saved for PvP.",
  "total_saved_parties": 1
}
```
Possible errors:
- 400 if campaign is not completed yet
- 400 if already have 5 parties and no replace index given

---

### GET /pve/hall-of-fame
Purpose: get top scores across all players
Method: GET
Input: none
Output:
```json
[
  {"rank": 1, "player_id": "alice", "score": 25400, "rooms_cleared": 30},
  {"rank": 2, "player_id": "bob",   "score": 18200, "rooms_cleared": 30}
]
```

---

### GET /pve/score/{player_id}
Purpose: get a player's score history
Method: GET
Input: none
Output:
```json
{
  "player_id": "alice",
  "scores": [{"score": 25400, "rooms_cleared": 30}]
}
```
Possible errors:
- 404 if player not found

---

## Design notes
1. Room type is determined randomly: 60% battle, 40% inn base rate, shifting toward battle as party level increases.
2. Enemies scale with the cumulative level of the player's party.
3. Hero specialization triggers at class level 5 and doubles stat bonuses.
4. Two classes at level 5 triggers hybridization with a combined class name.
5. Score is calculated as: 100 per hero level + 10 per gold + (item cost / 2) x 10 per item bought.