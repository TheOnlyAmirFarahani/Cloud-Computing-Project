# Party Service

Manages heroes, parties, items, inventory, and gold for the Legends of Sword and Wand game.
Built with FastAPI and SQLite.

---

## Requirements

- Docker and Docker Compose, or
- Python 3.13 and pip (for running locally)

---

## Running with Docker

From the `cloud/` directory:

    docker compose up --build

The service will be available at <http://localhost:8000>.

To stop:

    docker compose down

To wipe the database and start fresh:

    docker compose down -v

---

## Running Locally

From the `cloud/party_service/` directory:

    pip install -r requirements.txt
    python party_service.py

---

## Running Tests

From the `cloud/party_service/` directory:

    pip install -r requirements.txt
    pytest tests/ -v

---

## Interactive API Docs

Once the service is running, open in your browser:

    http://localhost:8000/docs

This shows all endpoints and lets you execute requests directly.

---

## API Reference

All endpoints accept and return JSON. Errors return { "detail": "message" }.

---

### Health

GET /health

Check that the service is running.

Response 200:
    { "status": "ok", "service": "party" }

---

### Parties

POST /parties/

Create a new party.

Query parameters:
  name     string  required
  user_id  int     required

Response 200:
    { "id": 1, "name": "The Fellowship", "gold": 0, "user_id": 1 }

---

GET /parties/{party_id}

Get a party by ID.

Response 200: party object
Response 404: party not found

---

GET /parties/user/{user_id}

Get all parties for a user.

Response 200: array of party objects

---

POST /parties/{party_id}/gold/add

Add gold to a party.

Query parameters:
  amount  int  required  must be > 0

Response 200:
    { "party_id": 1, "gold": 350 }

Response 400: amount not positive
Response 404: party not found

---

POST /parties/{party_id}/gold/spend

Deduct gold from a party.

Query parameters:
  amount  int  required  must be > 0

Response 200:
    { "party_id": 1, "gold": 150 }

Response 400: not enough gold

---

POST /parties/{party_id}/buy_item/{item_id}

Purchase an item and add it to the party inventory. Deducts gold automatically.

Response 200:
    { "party_id": 1, "gold": 300, "item": "Bread", "quantity": 2 }

Response 400: not enough gold
Response 404: party or item not found

---

GET /parties/{party_id}/inventory

List all items in the party inventory.

Response 200: array of inventory entries

---

POST /parties/{party_id}/recruit/{hero_id}

Recruit a hero into the party.

Query parameters:
  cost  int  optional  default 0

Response 200: hero object
Response 400: party full (max 5) or not enough gold

---

### Heroes

POST /heroes/

Create a new hero. Starts at level 1 with 5 attack, 5 defense, 100 HP, 50 mana.

Query parameters:
  name      string  required
  party_id  int     required

Response 200:
    {
      "id": 1, "name": "Aldric", "level": 1, "experience": 0,
      "attack": 5, "defense": 5, "hp": 100, "max_hp": 100,
      "mana": 50, "max_mana": 50, "is_alive": true,
      "hybrid_class": "None", "party_id": 1, "class_levels": []
    }

---

GET /heroes/{hero_id}

Get a hero by ID.

Response 200: hero object
Response 404: not found

---

GET /heroes/party/{party_id}

Get all heroes in a party.

Response 200: array of hero objects

---

POST /heroes/{hero_id}/levelup

Level up a hero by choosing a class. Deducts required XP, applies base gains
(+1 atk, +1 def, +5 HP, +2 mana), applies the class bonus, and checks for hybrid.

Required XP to level from L to L+1: 500 + 75*(L+1) + 20*(L+1)^2

Query parameters:
  class_name  string  required  Order | Chaos | Warrior | Mage

Class stat bonuses per class level:
  Order    +5 mana, +2 defense
  Chaos    +3 attack, +5 HP
  Warrior  +2 attack, +3 defense
  Mage     +5 mana, +1 attack

Response 200: updated hero object
Response 400: not enough XP, already max level, or invalid class
Response 404: not found

---

POST /heroes/{hero_id}/class

Directly increment a class level without XP check.

Query parameters:
  class_name  string  required  Order | Chaos | Warrior | Mage

Response 200: updated hero object

---

POST /heroes/{hero_id}/xp

Award XP to a hero. Triggers level-up automatically if threshold is crossed.

Query parameters:
  amount  int  required  must be > 0

Response 200: updated hero object

---

POST /heroes/{hero_id}/use_item/{item_id}

Apply an item effect directly to a hero (no inventory check).

Response 200: updated hero object
Response 400: hero is dead and item is not an Elixir

---

PATCH /heroes/{hero_id}/alive

Set a hero alive or dead. Setting false also sets HP to 0.

Query parameters:
  is_alive  bool  required

Response 200: updated hero object

---

PATCH /heroes/{hero_id}/stats

Sync a hero's HP and mana after a battle. Values are clamped to valid range.

Query parameters:
  hp    int  optional
  mana  int  optional

Response 200: updated hero object

---

### Items

POST /items/

Create an item definition.

Query parameters:
  name        string  required
  cost        int     required
  hp_effect   int     optional  default 0
  mana_effect int     optional  default 0
  revive      bool    optional  default false

Standard game items:
  Bread   cost 200   +20 HP
  Cheese  cost 500   +50 HP
  Steak   cost 1000  +200 HP
  Water   cost 150   +10 mana
  Juice   cost 400   +30 mana
  Wine    cost 750   +100 mana
  Elixir  cost 2000  full HP + full mana + revive

---

GET /items/

List all items.

Response 200: array of item objects

---

GET /items/{item_id}

Get an item by ID.

Response 200: item object
Response 404: not found

---

POST /items/use

Use one item from a party inventory on a hero. Decrements inventory quantity.

Query parameters:
  hero_id   int  required
  item_id   int  required
  party_id  int  required

Response 200: updated hero object
Response 400: item not in inventory, or hero is dead and item cannot revive

---

## Hybrid Classes

When a hero reaches level 5 in two different classes they permanently become a hybrid.

  Order   + Order    = Priest
  Order   + Chaos    = Heretic
  Order   + Warrior  = Paladin
  Order   + Mage     = Prophet
  Chaos   + Chaos    = Invoker
  Chaos   + Warrior  = Rogue
  Chaos   + Mage     = Sorcerer
  Warrior + Warrior  = Knight
  Warrior + Mage     = Warlock
  Mage    + Mage     = Wizard
