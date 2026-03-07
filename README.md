<<<<<<< HEAD
# Cloud-Computing-Project
=======
# PvE Service — Interface Documentation

Supports:
1. Starting a new PvE campaign with a chosen hero class
2. Advancing through 30 rooms (battle or inn, probability-driven)
3. Delegating battle execution to the Battle microservice
4. Applying XP, gold, and level-ups after a battle
5. Inn: auto-healing, item purchases, hero recruitment
6. Explicit hero level-up with class choice (and hybrid class progression)
7. Exiting and resuming incomplete campaigns
8. Saving a completed party to the player profile (max 5 saved parties)
9. Score storage and global leaderboard

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
export PYTHONPATH=.
export DATABASE_URL=sqlite+pysqlite:///./pve_service.db
export BATTLE_URL=http://localhost:8003
uvicorn services.pve.main:app --host 0.0.0.0 --port 8004
```

Interactive docs: http://localhost:8004/docs

## Docker

```bash
docker build -t pve-service ./services/pve

docker run -p 8004:8004 \
  -e DATABASE_URL=sqlite+pysqlite:////tmp/pve_service.db \
  -e BATTLE_URL=http://host.docker.internal:8003 \
  pve-service
```

## Tests

```bash
PYTHONPATH=. pytest -q
```

## Endpoints

### GET /health
```json
{ "ok": true, "service": "pve" }
```

### POST /pve/start
Start a new campaign.

**Input:** `{ "username": "alice", "hero_class": "warrior" }`
`hero_class` ∈ `order | chaos | warrior | mage`

**Output:** CampaignOut (see GET /pve/campaign/{id})

**Errors:** 404 user not found

### GET /pve/campaign/{campaign_id}
```json
{
  "campaign_id": "uuid",
  "username": "alice",
  "status": "active",
  "current_room": 3,
  "current_room_type": "battle",
  "party": { "gold": 300, "heroes": [...] },
  "score": null
}
```

### GET /pve/campaigns/{username}
List active (incomplete) campaigns. Used for the "continue" feature.

### POST /pve/campaign/{campaign_id}/next-room
Advance one room. Fails if a battle is in progress.

**Battle room response:**
```json
{
  "campaign_id": "...", "room_number": 4, "room_type": "battle",
  "battle_id": "uuid", "enemies": [...]
}
```

**Inn room response:**
```json
{
  "campaign_id": "...", "room_number": 5, "room_type": "inn",
  "healing_log": [...], "available_items": [...], "available_heroes": [...]
}
```

**Errors:** 400 all rooms done, 409 battle in progress, 502 battle service down

### POST /pve/campaign/{campaign_id}/battle/complete
Finalise a battle. Reads result from the shared `battles` DB table.

**Output:**
```json
{
  "ok": true,
  "outcome": "victory",
  "xp_gained": 150, "gold_gained": 225, "gold_lost": 0,
  "heroes": [...],
  "pending_levelups": ["Brom"],
  "campaign_completed": false,
  "score": null
}
```

On defeat: `outcome = "defeat"`, XP = 0, gold penalties applied, room reverts to last inn.

### POST /pve/campaign/{campaign_id}/hero/{hero_id}/levelup
Apply one pending level-up for a hero.

**Input:** `{ "chosen_class": "warrior" }`

**Output:**
```json
{ "ok": true, "hero": { ... }, "level": 3 }
```

Call repeatedly while `pending_levelup == true` (e.g. multiple levels banked at once).

**Errors:** 404 hero not found, 409 no pending level-up

### POST /pve/campaign/{campaign_id}/inn/purchase
Buy and apply an item at the inn.

**Input:** `{ "item_id": "bread", "hero_id": "uuid" }` (omit `hero_id` for elixir)

**Errors:** 400 not enough gold, 404 item/hero not found, 409 not at inn

### POST /pve/campaign/{campaign_id}/inn/recruit
Recruit a hero (rooms 1-10 only). Level randomly 1-4; cost = 200g × level (level 1 = free).

**Input:** `{ "hero_class": "mage" }`

**Errors:** 400 not enough gold / party full / past room 10, 409 not at inn

### POST /pve/campaign/{campaign_id}/exit
Exit and save the campaign. Cannot exit during a battle.

### POST /pve/campaign/{campaign_id}/save-party
Save completed party to profile (max 5 per player). Requires campaign status = `completed`.

**Input:** `{ "username": "alice" }`

### GET /pve/scores/{username}
All scores for a user, highest first.

### GET /pve/leaderboard
Global top-50 by score.

## Design notes

1. The PvE service is **stateless** — all campaign progress is persisted to the DB on every action.
2. Battle execution (turn order, spells, hybrid abilities) is owned by the **Battle service**. This service only reads the final result.
3. Heroes include full class/specialisation/hybrid data in the payload sent to the Battle service so it knows which spells are available.
4. Purchased items are recorded for the end-of-campaign score calculation.
5. On defeat, the player is sent back to the last inn room, not the start.
>>>>>>> 5325ff2 (Deliverable 1)
